from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from database.models import AnalyticsEntry, Application, Job, User


def get_or_create_user(db: Session, telegram_id: str, name: str) -> User:
    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    if user is None:
        user = User(telegram_id=telegram_id, name=name, role="", skills="", location="", resume="")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def update_user_profile(db: Session, user: User, *, skills: str, role: str, location: str, resume: str) -> User:
    user.skills = skills
    user.role = role
    user.location = location
    user.resume = resume
    db.commit()
    db.refresh(user)
    return user


def save_application(db: Session, user_id: int, job_id: int, status: str = "Not Applied", date: str = "") -> Application:
    application = Application(user_id=user_id, job_id=job_id, status=status, date=date)
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


def save_job(db: Session, *, title: str, company: str, location: str, skills: str, link: str, source: str = "") -> Job:
    job = Job(title=title, company=company, location=location, skills=skills, link=link, source=source)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def log_event(db: Session, user_id: int, event_type: str, payload: Any) -> AnalyticsEntry:
    entry = AnalyticsEntry(user_id=user_id, event_type=event_type, payload=str(payload))
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
