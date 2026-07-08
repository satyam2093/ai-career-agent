from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from telegram import Bot

from bot.telegram_bot import run_bot
from config import DAILY_JOBS_HOUR, DAILY_JOBS_MINUTE, DAILY_JOBS_TIMEZONE, TOKEN
from logging_config import setup_logging
from scheduler.daily import send_daily_jobs, send_daily_scout

logger = logging.getLogger(__name__)


def start_scheduler() -> BackgroundScheduler | None:
    if not TOKEN:
        logger.warning("Scheduler disabled because TELEGRAM_TOKEN is not set.")
        return None

    try:
        bot = Bot(TOKEN)
        scheduler = BackgroundScheduler(timezone=DAILY_JOBS_TIMEZONE)
        
        # Original daily jobs
        scheduler.add_job(
            send_daily_jobs,
            "cron",
            hour=DAILY_JOBS_HOUR,
            minute=DAILY_JOBS_MINUTE,
            args=[bot],
            id="daily_jobs",
            replace_existing=True,
        )
        
        # New job-scout daily scheduler
        scheduler.add_job(
            send_daily_scout,
            "cron",
            hour=DAILY_JOBS_HOUR,
            minute=DAILY_JOBS_MINUTE,
            args=[bot],
            id="job_scout",
            replace_existing=True,
        )
        
        scheduler.start()
        logger.info(
            "Daily job scheduler and job-scout started at %02d:%02d %s",
            DAILY_JOBS_HOUR,
            DAILY_JOBS_MINUTE,
            DAILY_JOBS_TIMEZONE,
        )
        return scheduler
    except Exception as exc:
        logger.exception("Scheduler startup failed: %s", exc)
        return None


if __name__ == "__main__":
    setup_logging()
    start_scheduler()
    run_bot()
