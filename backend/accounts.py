"""Account profiles are keyed by verified Supabase Auth user IDs."""
import os
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv
load_dotenv()

import requests
from fastapi import Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.engine import make_url

url = os.getenv('SUPABASE_URL', '').rstrip('/')
key = os.getenv('SUPABASE_ANON_KEY', '')
database_url = os.getenv('JOB_SCOUT_DATABASE_URL', 'sqlite:///./job_scout.db')
if database_url.startswith('postgres://'):
    database_url = 'postgresql://' + database_url[len('postgres://'):]
def connection_url(url_value, password):
    parsed = make_url(url_value)
    return parsed.set(password=password) if password and parsed.drivername.startswith('postgresql') else parsed

database_url = connection_url(database_url, os.getenv('JOB_SCOUT_DATABASE_PASSWORD'))
engine = create_engine(database_url, connect_args={'check_same_thread': False} if database_url.drivername.startswith('sqlite') else {}, pool_pre_ping=True)
Session = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()

class Profile(Base):
    __tablename__ = 'job_scout_profiles'
    user_id = Column(String(64), primary_key=True)
    email = Column(String(320), nullable=False)
    resume = Column(Text, default='', nullable=False)
    role = Column(String(100), default='', nullable=False)
    location = Column(String(100), default='India', nullable=False)
    alerts_enabled = Column(Boolean, default=False, nullable=False)
    last_alert_date = Column(String(10), default='', nullable=False)

class AlertedJob(Base):
    __tablename__ = 'job_scout_alerted_jobs'
    user_id = Column(String(64), primary_key=True)
    link = Column(String(2048), primary_key=True)

class WebsiteAlert(Base):
    __tablename__ = 'job_scout_website_alerts'
    id = Column(Integer, primary_key=True)
    user_id = Column(String(64), nullable=False, index=True)
    link = Column(String(2048), nullable=False)
    title = Column(String(200), nullable=False)
    company = Column(String(200), default='', nullable=False)
    location = Column(String(200), default='', nullable=False)
    source = Column(String(100), default='', nullable=False)
    description = Column(Text, default='', nullable=False)
    shared_terms = Column(Text, default='[]', nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
Base.metadata.create_all(engine)
# Supabase exposes public-schema tables through its data API. Without policies,
# RLS denies access to anonymous and authenticated data-API roles.
if engine.dialect.name == 'postgresql':
    with engine.begin() as connection:
        connection.execute(text('ALTER TABLE job_scout_profiles ENABLE ROW LEVEL SECURITY'))
        connection.execute(text('ALTER TABLE job_scout_alerted_jobs ENABLE ROW LEVEL SECURITY'))
        connection.execute(text('ALTER TABLE job_scout_website_alerts ENABLE ROW LEVEL SECURITY'))

class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)

class ProfileInput(BaseModel):
    resume: str = Field(default='', max_length=50000)
    role: str = Field(default='', max_length=100)
    location: str = Field(default='India', max_length=100)
    alerts_enabled: bool = False

def auth_request(path, payload):
    if not url or not key:
        raise HTTPException(503, 'Account service is not configured.')
    try:
        response = requests.post(url + '/auth/v1/' + path, headers={'apikey': key}, json=payload, timeout=15)
        data = response.json()
    except (requests.RequestException, ValueError):
        raise HTTPException(503, 'Account service is unavailable.')
    if not response.ok:
        raise HTTPException(400, str(data.get('error_description') or data.get('msg') or data.get('message') or 'Account request failed.'))
    return data

def current_user(authorization: str = Header(default='')):
    if not url or not key:
        raise HTTPException(503, 'Account service is not configured.')
    if not authorization.startswith('Bearer '):
        raise HTTPException(401, 'Please sign in.')
    try:
        response = requests.get(url + '/auth/v1/user', headers={'apikey': key, 'Authorization': authorization}, timeout=10)
        if response.status_code != 200:
            raise HTTPException(401, 'Your session expired. Please sign in again.')
        user = response.json()
    except (requests.RequestException, ValueError):
        raise HTTPException(503, 'Account service is unavailable.')
    if not user.get('id') or not user.get('email') or not user.get('email_confirmed_at'):
        raise HTTPException(403, 'Confirm your email before using your account.')
    return user

def read_profile(user):
    with Session() as db:
        profile = db.get(Profile, user['id'])
        if not profile:
            return {'email': user['email'], 'resume': '', 'role': '', 'location': 'India', 'alerts_enabled': False}
        return {name: getattr(profile, name) for name in ('email', 'resume', 'role', 'location', 'alerts_enabled')}

def save_profile(payload, user):
    if payload.alerts_enabled and (len(payload.resume.strip()) < 30 or len(payload.role.strip()) < 2):
        raise HTTPException(400, 'Add a resume and target role before enabling alerts.')
    with Session.begin() as db:
        profile = db.get(Profile, user['id'])
        if not profile:
            profile = Profile(user_id=user['id'], email=user['email'])
            db.add(profile)
        profile.email = user['email']
        for name in ('resume', 'role', 'location', 'alerts_enabled'):
            setattr(profile, name, getattr(payload, name))
    return read_profile(user)




