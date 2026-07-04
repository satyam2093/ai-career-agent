from __future__ import annotations

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from database.db import SessionLocal, engine
from database.models import Base


def init_db() -> None:
    """Initialize database with all tables."""
    Base.metadata.create_all(bind=engine)
    print("✅ Database initialized")


def reset_db() -> None:
    """Reset database (drop and recreate all tables)."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    print("✅ Database reset")


def check_env() -> None:
    """Check environment variables."""
    from config import TOKEN, GEMINI_API_KEY, DEBUG, LOG_LEVEL
    
    print("Environment check:")
    print(f"  TELEGRAM_TOKEN: {'✅ SET' if TOKEN else '❌ MISSING'}")
    print(f"  GEMINI_API_KEY: {'✅ SET' if GEMINI_API_KEY else '❌ MISSING'}")
    print(f"  DEBUG: {DEBUG}")
    print(f"  LOG_LEVEL: {LOG_LEVEL}")


def test_imports() -> None:
    """Test all imports."""
    try:
        from agent.hermes import Hermes
        print("✅ Hermes imports OK")
        
        from backend.main import app
        print("✅ FastAPI app imports OK")
        
        from bot.telegram_bot import run_bot
        print("✅ Telegram bot imports OK")
        
        from jobs.scrapers import RemoteOKScraper
        print("✅ Job scrapers import OK")
        
        from jobs.ranker import JobRanker
        print("✅ Job ranker imports OK")
        
    except Exception as exc:
        print(f"❌ Import failed: {exc}")
        sys.exit(1)


def main() -> None:
    """CLI entry point."""
    if len(sys.argv) < 2:
        print("""
Hermes Career OS - CLI

Usage:
  python cli.py init-db        Initialize database
  python cli.py reset-db       Reset database
  python cli.py check-env      Check environment variables
  python cli.py test-imports   Test all imports
  python cli.py setup          Full setup (check + init)
""")
        return
    
    command = sys.argv[1]
    
    if command == "init-db":
        init_db()
    elif command == "reset-db":
        reset_db()
    elif command == "check-env":
        check_env()
    elif command == "test-imports":
        test_imports()
    elif command == "setup":
        check_env()
        test_imports()
        init_db()
        print("\n✅ Setup complete! Run 'python main.py' to start the bot.")
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
