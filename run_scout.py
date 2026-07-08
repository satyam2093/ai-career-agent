from __future__ import annotations

import argparse
import sys
import asyncio
import logging
from telegram import Bot

from config import TOKEN
from logging_config import setup_logging
from jobs.scout_manager import ScoutManager
from scheduler.daily import _send_scout_digest

logger = logging.getLogger(__name__)

async def test_telegram_connection(bot_token: str, chat_id: str) -> None:
    """Sends a test message to the Telegram chat ID."""
    print(f"Sending test Telegram message to chat ID: {chat_id}...")
    try:
        bot = Bot(token=bot_token)
        # Try to resolve or query bot info to confirm token is valid first
        me = await bot.get_me()
        print(f"[BOT] Bot verified: @{me.username} ({me.first_name})")
        
        test_msg = (
            "🤖 *Job-Scout Verification*\n\n"
            "This is a test message to confirm your Telegram connection is working correctly!\n"
            "Daily job-scout digests will be sent to this chat daily."
        )
        await bot.send_message(chat_id=chat_id, text=test_msg, parse_mode="Markdown")
        print("[SUCCESS] Test Telegram message sent successfully!")
    except Exception as e:
        print(f"[ERROR] Failed to send Telegram message: {e}")
        logger.exception("Telegram test message failed: %s", e)

def test_scrapers() -> None:
    """Verifies each scraper runs and fetches data (or triggers fallback)."""
    print("Testing scrapers for all 7 sites...")
    manager = ScoutManager()
    roles = manager.config.get("roles", ["Data Analyst"])[:1]
    locations = manager.config.get("locations", ["Remote"])[:1]
    
    sites = ["unstop", "linkedin", "wellfound", "internshala", "naukri", "indeed", "glassdoor"]
    
    for site in sites:
        print(f"\n--- Testing Scraper: {site} ---")
        for role in roles:
            for loc in locations:
                jobs, status = manager.scraper.scrape_site(site, role, loc)
                print(f"Query: '{role}' in '{loc}'")
                print(f"Status: {status}")
                print(f"Jobs Found: {len(jobs)}")
                if jobs:
                    print("Sample Job:")
                    print(f"  Title: {jobs[0].get('title')}")
                    print(f"  Company: {jobs[0].get('company')}")
                    print(f"  Link: {jobs[0].get('link')}")

def main() -> None:
    setup_logging()
    
    parser = argparse.ArgumentParser(description="Job-Scout CLI Helper")
    parser.add_argument("--test-msg", action="store_true", help="Send a test message to Telegram")
    parser.add_argument("--test-scrapers", action="store_true", help="Test each scraper and print counts")
    parser.add_argument("--run-now", action="store_true", help="Run the full job-scout task and send digest")
    parser.add_argument("--reset-history", action="store_true", help="Clear the search history to test deduplication")
    
    args = parser.parse_args()
    
    if not TOKEN:
        print("[ERROR] TELEGRAM_TOKEN is not set in your .env file!")
        sys.exit(1)
        
    manager = ScoutManager()
    chat_id = manager.config.get("telegram_id")
    if not chat_id:
        print("[ERROR] No telegram_id found in config/scout_config.json")
        sys.exit(1)
        
    bot = Bot(token=TOKEN)
    
    if args.test_msg:
        asyncio.run(test_telegram_connection(TOKEN, chat_id))
    elif args.test_scrapers:
        test_scrapers()
    elif args.run_now:
        print("Starting full job-scout execution...")
        asyncio.run(_send_scout_digest(bot))
        print("Done!")
    elif args.reset_history or (hasattr(args, "reset_history") and args.reset_history):
        from jobs.scout_manager import HISTORY_PATH
        if HISTORY_PATH.exists():
            HISTORY_PATH.unlink()
            print("[SUCCESS] Deduplication history cleared!")
        else:
            print("History already empty.")
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
