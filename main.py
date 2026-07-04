from __future__ import annotations

import logging

from bot.telegram_bot import run_bot
from config import TOKEN

logger = logging.getLogger(__name__)

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from scheduler.daily import send_daily_jobs
    from telegram import Bot
except Exception as exc:
    BackgroundScheduler = None
    send_daily_jobs = None
    Bot = None
    logger.warning("Scheduler dependencies unavailable: %s", exc)


def start_scheduler() -> None:
    if BackgroundScheduler is None or send_daily_jobs is None or Bot is None or not TOKEN:
        logger.info("Scheduler disabled because required dependencies or token are unavailable.")
        return

    try:
        bot = Bot(TOKEN)
        scheduler = BackgroundScheduler()
        scheduler.add_job(send_daily_jobs, "cron", hour=9, minute=0, args=[bot])
        scheduler.start()
        logger.info("Daily job scheduler started")
    except Exception as exc:
        logger.exception("Scheduler startup failed: %s", exc)


if __name__ == "__main__":
    start_scheduler()
    run_bot()