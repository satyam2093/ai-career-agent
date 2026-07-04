from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from agent.hermes import Hermes
from config import TOKEN
from database.crud import get_or_create_user, log_event, update_user_profile
from database.db import SessionLocal
from emails.hr_finder import generate_application_email
from jobs.scraper import find_matching_jobs
from resume.parser import extract_text

logger = logging.getLogger(__name__)

hermes = Hermes()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🤖 Hermes Career OS is running!\n\n"
        "Commands:\n"
        "/upload - upload resume\n"
        "/profile - see profile\n"
        "/jobs - find jobs\n"
        "/email - generate application email"
    )


async def upload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("📄 Please upload your resume PDF now.")


async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = SessionLocal()
    try:
        user = get_or_create_user(db, str(update.effective_user.id), update.effective_user.first_name or "User")
        message = (
            "👤 Profile\n\n"
            f"Name: {user.name}\n"
            f"Role: {user.role or 'Not set'}\n"
            f"Skills: {user.skills or 'Not set'}\n"
            f"Location: {user.location or 'Not set'}"
        )
        await update.message.reply_text(message)
    except Exception as exc:
        logger.exception("Profile handler failed: %s", exc)
        await update.message.reply_text("Unable to load profile right now.")
    finally:
        db.close()


async def resume_upload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    document = update.message.document
    if document is None or not document.file_name.lower().endswith(".pdf"):
        await update.message.reply_text("Only PDF resume files are supported.")
        return

    try:
        file = await document.get_file()
        path = f"resume_{update.effective_user.id}.pdf"
        await file.download_to_drive(path)
        await update.message.reply_text("⏳ Reading your resume...")
        text = extract_text(path)
        analysis = hermes.analyze_resume(text)

        db = SessionLocal()
        try:
            user = get_or_create_user(db, str(update.effective_user.id), update.effective_user.first_name or "User")
            update_user_profile(
                db,
                user,
                skills=str(analysis.get("skills", [])),
                role=str(analysis.get("roles", [])),
                location=user.location or "",
                resume=text,
            )
            log_event(db, user.id, "resume_uploaded", {"skills": analysis.get("skills", [])})
            await update.message.reply_text(
                "✅ Resume analyzed\n\n"
                f"Skills: {analysis.get('skills', [])}\n\n"
                f"Suggested Roles: {analysis.get('roles', [])}"
            )
        finally:
            db.close()
    except Exception as exc:
        logger.exception("Resume upload failed: %s", exc)
        await update.message.reply_text("Resume processing failed. Please try again later.")


async def jobs(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = SessionLocal()
    try:
        user = get_or_create_user(db, str(update.effective_user.id), update.effective_user.first_name or "User")
        if not user.skills:
            await update.message.reply_text("Upload your resume first.")
            return

        skills = [skill.strip() for skill in user.skills.replace("[", "").replace("]", "").split(",") if skill.strip()]
        results = find_matching_jobs(skills)
        if not results:
            await update.message.reply_text("No matching jobs found.")
            return

        message = "🎯 Matching Jobs\n\n"
        for job in results:
            message += (
                f"💼 {job.get('title', 'Unknown')}\n"
                f"🏢 {job.get('company', 'Unknown')}\n"
                f"📍 {job.get('location', 'Remote')}\n"
                f"⭐ {job.get('match', 'Match available')}\n"
                f"🔗 {job.get('link', '')}\n"
                "----------------\n"
            )
        await update.message.reply_text(message)
    except Exception as exc:
        logger.exception("Jobs handler failed: %s", exc)
        await update.message.reply_text("Unable to fetch jobs right now.")
    finally:
        db.close()


async def email(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = SessionLocal()
    try:
        user = get_or_create_user(db, str(update.effective_user.id), update.effective_user.first_name or "User")
        if not user.resume:
            await update.message.reply_text("Upload your resume first.")
            return

        mail = generate_application_email(user.name, user.role or "Role", "Company", user.skills or "")
        await update.message.reply_text(mail)
    except Exception as exc:
        logger.exception("Email handler failed: %s", exc)
        await update.message.reply_text("Unable to generate an email right now.")
    finally:
        db.close()


async def ask(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text or ""
    response = hermes.ask(text)
    await update.message.reply_text(response)


def run_bot() -> None:
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("upload", upload))
    app.add_handler(CommandHandler("profile", profile))
    app.add_handler(CommandHandler("jobs", jobs))
    app.add_handler(CommandHandler("email", email))
    app.add_handler(MessageHandler(filters.Document.ALL, resume_upload))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, ask))
    logger.info("Bot started")
    app.run_polling()
