from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TELEGRAM_TOKEN", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///users.db")

DEBUG = os.getenv("DEBUG", "false").lower() == "true"
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

DAILY_JOBS_HOUR = int(os.getenv("DAILY_JOBS_HOUR", "9"))
DAILY_JOBS_MINUTE = int(os.getenv("DAILY_JOBS_MINUTE", "0"))
DAILY_JOBS_TIMEZONE = os.getenv("DAILY_JOBS_TIMEZONE", "Asia/Kolkata")

PROJECT_ROOT = Path(__file__).parent.resolve()
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
