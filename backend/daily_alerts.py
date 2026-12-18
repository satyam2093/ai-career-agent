"""Collect opted-in users' fresh matches into their private website inbox."""
import json
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from backend.accounts import AlertedJob, Profile, Session, WebsiteAlert
from backend.website import Search, search

log = logging.getLogger('job_scout.alerts')

def run():
    today = datetime.now(ZoneInfo(os.getenv('ALERT_TIMEZONE', 'Asia/Kolkata'))).date().isoformat()
    with Session() as db:
        users = [(p.user_id, p.resume, p.role, p.location) for p in db.query(Profile).filter(Profile.alerts_enabled.is_(True)).all() if p.last_alert_date != today]
    for user_id, resume, role, location in users:
        try:
            result = search(Search(text=resume, role=role, location=location), user={'id': user_id})
            with Session.begin() as db:
                profile = db.get(Profile, user_id)
                if not profile or not profile.alerts_enabled or profile.last_alert_date == today or (profile.resume, profile.role, profile.location) != (resume, role, location):
                    continue
                seen = {row.link for row in db.query(AlertedJob).filter_by(user_id=user_id).all()}
                jobs = []
                for job in result['jobs']:
                    if job['shared_terms'] and job['link'] not in seen:
                        seen.add(job['link'])
                        jobs.append(job)
                        if len(jobs) == 10:
                            break
                for job in jobs:
                    metadata = {k: job.get(k, '') for k in ('shared_terms', 'stipend', 'duration', 'deadline',
                                                           'eligibility_text', 'applicant_location_scope', 'location_evidence')}
                    db.add(WebsiteAlert(user_id=user_id, link=job['link'], title=job['title'][:200], company=job['company'][:200], location=job['location'][:200], source=job['source'][:100], description=job['description'], shared_terms=json.dumps(metadata)))
                    db.add(AlertedJob(user_id=user_id, link=job['link']))
                # Only mark a successful search; retry if every source failed.
                if jobs or any(status == 'OK' for status in result.get('sources', {}).values()):
                    profile.last_alert_date = today
        except Exception:
            log.exception('Alert search failed for account %s', user_id)

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    run()
