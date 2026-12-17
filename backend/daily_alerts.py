"""Run once daily with a single external scheduler, e.g. 03:30 UTC (09:00 IST)."""
import logging
import html
import os
import smtplib
import ssl
import requests
from datetime import datetime, timezone
from email.message import EmailMessage
from zoneinfo import ZoneInfo

from backend.accounts import AlertedJob, Profile, Session
from backend.website import Search, search

log = logging.getLogger('job_scout.alerts')

def send_alert(email, role, jobs):
    api_key = os.getenv('BREVO_API_KEY')
    sender = os.getenv('SMTP_FROM')
    if api_key and sender:
        lines = [f'Your latest opportunities for {role}:', '']
        for job in jobs[:10]:
            lines.extend([f"{job['title']} - {job['company']} ({job['location']})", job['link'], ''])
        lines += ['Manage or disable daily alerts in your Job Scout profile.']
        response = requests.post('https://api.brevo.com/v3/smtp/email', headers={'api-key': api_key}, json={'sender': {'name': 'Job Scout', 'email': sender}, 'to': [{'email': email}], 'subject': f'Job Scout: your daily {role} opportunities', 'textContent': '\n'.join(lines), 'htmlContent': '<html><body><pre>' + html.escape('\n'.join(lines)) + '</pre></body></html>'}, timeout=30)
        response.raise_for_status()
        return
    host, sender = os.getenv('SMTP_HOST'), sender
    if not host or not sender:
        raise RuntimeError('SMTP_HOST and SMTP_FROM must be configured')
    message = EmailMessage()
    message['Subject'] = f'Job Scout: your daily {role} opportunities'
    message['From'], message['To'] = sender, email
    lines = [f'Your latest opportunities for {role}:', '']
    for job in jobs[:10]:
        lines.extend([f"{job['title']} — {job['company']} ({job['location']})", job['link'], ''])
    lines += ['Manage or disable daily alerts in your Job Scout profile.']
    message.set_content('\n'.join(lines))
    port = int(os.getenv('SMTP_PORT', '587'))
    with smtplib.SMTP(host, port, timeout=30) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        if os.getenv('SMTP_USERNAME'):
            smtp.login(os.environ['SMTP_USERNAME'], os.getenv('SMTP_PASSWORD', ''))
        smtp.send_message(message)

def run():
    today = datetime.now(ZoneInfo(os.getenv('ALERT_TIMEZONE', 'Asia/Kolkata'))).date().isoformat()
    with Session() as db:
        users = [(p.user_id, p.email, p.resume, p.role, p.location) for p in db.query(Profile).filter(Profile.alerts_enabled.is_(True)).all() if p.last_alert_date != today]
    for user_id, email, resume, role, location in users:
        try:
            result = search(Search(text=resume, role=role, location=location), user={'id': user_id})
            # Never send empty or unrelated matches; retry on a later scheduler invocation.
            with Session() as db:
                seen = {row.link for row in db.query(AlertedJob).filter_by(user_id=user_id).all()}
            jobs = [job for job in result['jobs'] if job['shared_terms'] and job['link'] not in seen]
            if not jobs:
                log.info('No matching jobs available for account %s', user_id)
                continue
            with Session() as db:
                profile = db.get(Profile, user_id)
                if not profile or not profile.alerts_enabled or profile.email != email or profile.last_alert_date == today:
                    continue
            send_alert(email, role, jobs)
            with Session.begin() as db:
                profile = db.get(Profile, user_id)
                if profile:
                    profile.last_alert_date = today
                    for job in jobs[:10]:
                        if not db.get(AlertedJob, (user_id, job['link'])):
                            db.add(AlertedJob(user_id=user_id, link=job['link']))
        except Exception:
            log.exception('Alert failed for account %s', user_id)

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    run()



