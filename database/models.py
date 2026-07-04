from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(String(64), unique=True, nullable=False)
    name = Column(String(255), nullable=False, default="")
    role = Column(String(255), default="")
    skills = Column(Text, default="")
    location = Column(String(255), default="")
    resume = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    company = Column(String(255), nullable=False)
    location = Column(String(255), default="")
    skills = Column(Text, default="")
    link = Column(String(512), default="")
    source = Column(String(100), default="")
    created_at = Column(DateTime, default=datetime.utcnow)


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False)
    job_id = Column(Integer, nullable=False)
    status = Column(String(100), default="Not Applied")
    date = Column(String(50), default="")
    created_at = Column(DateTime, default=datetime.utcnow)


class AnalyticsEntry(Base):
    __tablename__ = "analytics"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False)
    event_type = Column(String(100), nullable=False)
    payload = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
