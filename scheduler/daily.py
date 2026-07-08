from __future__ import annotations

import asyncio
import logging
from telegram import Bot

from database.crud import parse_skills
from database.db import SessionLocal
from database.models import User
from jobs.scraper import find_matching_jobs
from jobs.scout_manager import ScoutManager

logger = logging.getLogger(__name__)


async def _send_daily_jobs(bot: Bot) -> None:
    db = SessionLocal()
    try:
        users = db.query(User).all()
        for user in users:
            if not user.skills:
                continue

            try:
                skills = parse_skills(user.skills)
                jobs = find_matching_jobs(skills)
                if not jobs:
                    continue

                message = f"☀️ Good Morning {user.name}\n\nNew jobs matching your profile:\n\n"
                for job in jobs[:5]:
                    message += (
                        f"💼 {job['title']}\n"
                        f"🏢 {job['company']}\n"
                        f"📍 {job['location']}\n"
                        f"⭐ Match: {job['match']}\n"
                        f"🔗 {job['link']}\n"
                        "-----------------\n"
                    )

                await bot.send_message(chat_id=user.telegram_id, text=message)
            except Exception as exc:
                logger.exception("Daily notification failed for user %s: %s", user.telegram_id, exc)
    finally:
        db.close()


def send_daily_jobs(bot: Bot) -> None:
    """Sync entry point used by APScheduler."""
    asyncio.run(_send_daily_jobs(bot))


async def _send_scout_digest(bot: Bot) -> None:
    """Executes the job-scout search, filters/scores, and sends Telegram digest."""
    logger.info("Executing daily job-scout task...")
    try:
        manager = ScoutManager()
        if not manager.config:
            logger.error("Scout config not available. Skipping scout run.")
            return

        chat_id = manager.config.get("telegram_id")
        if not chat_id:
            logger.error("No Telegram ID found in scout config.")
            return

        results = manager.run_scout_job()
        if "error" in results:
            logger.error("Scout job error: %s", results["error"])
            return

        summary = results.get("summary", "No summary available.")
        grouped_jobs = results.get("grouped_jobs", {})
        site_statuses = results.get("site_statuses", {})

        # Format message
        message = f"🤖 *Job-Scout Daily Digest*\n"
        message += f"📊 {summary}\n\n"

        # List site statuses/blocks briefly
        status_lines = []
        for site, status in site_statuses.items():
            if status != "OK" and "Fallback" not in status:
                status_lines.append(f"⚠️ {site.capitalize()}: {status}")
        
        if status_lines:
            message += "*Source Status Updates:*\n" + "\n".join(status_lines) + "\n\n"

        message += "========================================\n\n"

        # If no jobs found, report it
        if not grouped_jobs:
            message += "No new jobs matching your profile score threshold (>= 60) were found today. We will search again tomorrow!"
            await bot.send_message(chat_id=chat_id, text=message, parse_mode="Markdown")
            return

        # Add jobs grouped by source website
        for site, jobs in grouped_jobs.items():
            message += f"🌐 *{site.upper()}*\n"
            message += "--------------------------------------------------\n"
            
            for idx, job in enumerate(jobs):
                # Format elements cleanly
                score = job.get('score', 0)
                title = job.get('title', 'Unknown')
                company = job.get('company', 'Unknown')
                loc = job.get('location', 'Remote')
                sal = job.get('salary', 'Not specified')
                why = job.get('why_matches', '')
                link = job.get('link', '')

                # Escape problematic Markdown characters in user-generated fields
                title_esc = title.replace('*', '').replace('_', '').replace('[', '(').replace(']', ')')
                company_esc = company.replace('*', '').replace('_', '').replace('[', '(').replace(']', ')')
                loc_esc = loc.replace('*', '').replace('_', '').replace('[', '(').replace(']', ')')
                sal_esc = sal.replace('*', '').replace('_', '').replace('[', '(').replace(']', ')')
                why_esc = why.replace('*', '').replace('_', '').replace('[', '(').replace(']', ')')

                row = f"{idx+1}. *{title_esc}*\n"
                row += f"   🏢 {company_esc} | 📍 {loc_esc} | 💰 {sal_esc}\n"
                row += f"   ⭐ *Score: {score}/100*\n"
                if why_esc:
                    row += f"   💡 _Why:_ {why_esc}\n"
                if link:
                    row += f"   🔗 [Apply Here]({link})\n"
                row += "--------------------------------------------------\n"

                # Check if adding this row exceeds Telegram's 4096 char limit. If so, send chunk first.
                if len(message) + len(row) > 4000:
                    await bot.send_message(chat_id=chat_id, text=message, parse_mode="Markdown")
                    message = f"🤖 *Job-Scout Daily Digest (Cont.)*\n\n"
                
                message += row
            message += "\n"

        # Send final chunk
        if message.strip():
            await bot.send_message(chat_id=chat_id, text=message, parse_mode="Markdown")
            logger.info("Scout digest Telegram message sent successfully to %s", chat_id)

    except Exception as exc:
        logger.exception("Scout digest generation or delivery failed: %s", exc)


def send_daily_scout(bot: Bot) -> None:
    """Sync entry point used by APScheduler for job-scout."""
    asyncio.run(_send_scout_digest(bot))
