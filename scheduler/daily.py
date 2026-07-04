from database.db import SessionLocal, User
from jobs.scraper import find_matching_jobs
from telegram import Bot
from config import TOKEN



async def send_daily_jobs(bot):

    db = SessionLocal()


    users = db.query(User).all()


    for user in users:


        if not user.skills:
            continue


        try:

            skills = eval(user.skills)


            jobs = find_matching_jobs(skills)


            if not jobs:
                continue



            message = f"""
☀️ Good Morning {user.name}

New jobs matching your profile:

"""


            for job in jobs[:5]:

                message += f"""
💼 {job['title']}

🏢 {job['company']}

📍 {job['location']}

⭐ Match:
{job['match']} skills

🔗 {job['link']}

-----------------
"""


            await bot.send_message(
                chat_id=user.telegram_id,
                text=message
            )


        except Exception as e:

            print(
                "Notification error:",
                e
            )


    db.close()