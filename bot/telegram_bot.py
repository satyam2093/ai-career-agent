from __future__ import annotations

import logging

from telegram import BotCommand, KeyboardButton, ReplyKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from agent.hermes import Hermes
from config import TOKEN
from database.crud import get_or_create_user, log_event, parse_skills, update_user_profile
from database.db import SessionLocal
from emails.hr_finder import generate_application_email
from jobs.scraper import find_matching_jobs
from resume.parser import extract_text

logger = logging.getLogger(__name__)

hermes = Hermes()

HELP_TEXT = (
    "🤖 Hermes Career OS\n\n"
    "Commands:\n"
    "/start - welcome message and menu\n"
    "/menu - show menu buttons\n"
    "/upload - upload resume PDF\n"
    "/profile - view your profile\n"
    "/jobs - find matching jobs\n"
    "/email - generate application email\n"
    "/help - show this help message\n\n"
    "You can also tap menu buttons or ask Hermes anything in plain text."
)

MENU_KEYBOARD = ReplyKeyboardMarkup(
    [
        [KeyboardButton("📄 Upload Resume"), KeyboardButton("👤 My Profile")],
        [KeyboardButton("🎯 Find Jobs"), KeyboardButton("✉️ Generate Email")],
        [KeyboardButton("💬 Ask Hermes"), KeyboardButton("ℹ️ Help")],
    ],
    resize_keyboard=True,
)

BOT_COMMANDS = [
    BotCommand("start", "Start Hermes Career OS"),
    BotCommand("menu", "Show menu buttons"),
    BotCommand("upload", "Upload your resume"),
    BotCommand("profile", "View your profile"),
    BotCommand("jobs", "Find matching jobs"),
    BotCommand("email", "Generate application email"),
    BotCommand("help", "Show all commands"),
]


async def post_init(application: Application) -> None:
    await application.bot.set_my_commands(BOT_COMMANDS)
    logger.info("Telegram command menu registered")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🤖 Hermes Career OS is running!\n\n"
        "Use the menu below or type /help to see all commands.",
        reply_markup=MENU_KEYBOARD,
    )


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Choose an option:", reply_markup=MENU_KEYBOARD)


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT, reply_markup=MENU_KEYBOARD)


async def upload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("📄 Please upload your resume PDF now.", reply_markup=MENU_KEYBOARD)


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
        await update.message.reply_text(message, reply_markup=MENU_KEYBOARD)
    except Exception as exc:
        logger.exception("Profile handler failed: %s", exc)
        await update.message.reply_text("Unable to load profile right now.", reply_markup=MENU_KEYBOARD)
    finally:
        db.close()


async def resume_upload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    document = update.message.document
    if document is None or not document.file_name.lower().endswith(".pdf"):
        await update.message.reply_text("Only PDF resume files are supported.", reply_markup=MENU_KEYBOARD)
        return

    try:
        file = await document.get_file()
        path = f"resume_{update.effective_user.id}.pdf"
        await file.download_to_drive(path)
        await update.message.reply_text("⏳ Reading your resume...", reply_markup=MENU_KEYBOARD)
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
                f"Suggested Roles: {analysis.get('roles', [])}",
                reply_markup=MENU_KEYBOARD,
            )
        finally:
            db.close()
    except Exception as exc:
        logger.exception("Resume upload failed: %s", exc)
        await update.message.reply_text("Resume processing failed. Please try again later.", reply_markup=MENU_KEYBOARD)


async def jobs(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = SessionLocal()
    try:
        user = get_or_create_user(db, str(update.effective_user.id), update.effective_user.first_name or "User")
        if not user.skills:
            await update.message.reply_text("Upload your resume first.", reply_markup=MENU_KEYBOARD)
            return

        skills = parse_skills(user.skills)
        results = find_matching_jobs(skills)
        if not results:
            await update.message.reply_text("No matching jobs found.", reply_markup=MENU_KEYBOARD)
            return

        message = "🎯 Matching Jobs\n\n"
        for job in results[:10]:
            message += (
                f"💼 {job.get('title', 'Unknown')}\n"
                f"🏢 {job.get('company', 'Unknown')}\n"
                f"📍 {job.get('location', 'Remote')}\n"
                f"⭐ {job.get('match', 'Match available')}\n"
                f"🔗 {job.get('link', '')}\n"
                "----------------\n"
            )
        await update.message.reply_text(message, reply_markup=MENU_KEYBOARD)
    except Exception as exc:
        logger.exception("Jobs handler failed: %s", exc)
        await update.message.reply_text("Unable to fetch jobs right now.", reply_markup=MENU_KEYBOARD)
    finally:
        db.close()


async def email(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    db = SessionLocal()
    try:
        user = get_or_create_user(db, str(update.effective_user.id), update.effective_user.first_name or "User")
        if not user.resume:
            await update.message.reply_text("Upload your resume first.", reply_markup=MENU_KEYBOARD)
            return

        mail = generate_application_email(user.name, user.role or "Role", "Company", user.skills or "")
        await update.message.reply_text(mail, reply_markup=MENU_KEYBOARD)
    except Exception as exc:
        logger.exception("Email handler failed: %s", exc)
        await update.message.reply_text("Unable to generate an email right now.", reply_markup=MENU_KEYBOARD)
    finally:
        db.close()


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (update.message.text or "").strip()

    menu_actions = {
        "📄 Upload Resume": upload,
        "👤 My Profile": profile,
        "🎯 Find Jobs": jobs,
        "✉️ Generate Email": email,
        "ℹ️ Help": help_cmd,
    }

    handler = menu_actions.get(text)
    if handler is not None:
        await handler(update, context)
        return

    if text == "💬 Ask Hermes":
        await update.message.reply_text(
            "Ask me anything about your career, resume, interviews, or job search.",
            reply_markup=MENU_KEYBOARD,
        )
        return

    try:
        response = hermes.ask(text)
        await update.message.reply_text(response, reply_markup=MENU_KEYBOARD)
    except Exception as exc:
        logger.exception("Hermes chat failed: %s", exc)
        await update.message.reply_text(
            "Hermes is temporarily unavailable. Please try again shortly.",
            reply_markup=MENU_KEYBOARD,
        )


def run_bot() -> None:
    if not TOKEN:
        raise RuntimeError("TELEGRAM_TOKEN is not set. Add it to your .env file.")

    app = (
        Application.builder()
        .token(TOKEN)
        .post_init(post_init)
        .build()
    )
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("menu", menu))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("upload", upload))
    app.add_handler(CommandHandler("profile", profile))
    app.add_handler(CommandHandler("jobs", jobs))
    app.add_handler(CommandHandler("email", email))
    app.add_handler(MessageHandler(filters.Document.ALL, resume_upload))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    logger.info("Bot started")
    app.run_polling()
