from __future__ import annotations

import os
import hmac
import threading
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fitz
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agent.llm.gemini_client import GeminiClient
from jobs.scout_scraper import ScoutScraper
from backend.accounts import Credentials, ProfileInput, Session, WebsiteAlert, auth_request, current_user, read_profile, save_profile

app = FastAPI(title="Job Scout API")
origins = [origin.strip() for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000").split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["Content-Type", "Authorization"])

class Resume(BaseModel):
    text: str = Field(min_length=30, max_length=50000)

class Search(Resume):
    role: str = Field(min_length=2, max_length=100)
    location: str = Field(default="India", max_length=100)

class Tailor(Resume):
    title: str = Field(min_length=1, max_length=200)
    company: str = Field(default="", max_length=200)
    description: str = Field(min_length=20, max_length=20000)

_alert_lock = threading.Lock()

def _run_alerts():
    try:
        from backend.daily_alerts import run
        run()
    finally:
        _alert_lock.release()

@app.post('/api/internal/daily-alerts', status_code=202)
def trigger_alerts(background_tasks: BackgroundTasks, authorization: str = Header(default='')):
    secret = os.getenv('ALERT_TRIGGER_SECRET', '')
    if not secret or not hmac.compare_digest(authorization, 'Bearer ' + secret):
        raise HTTPException(401, 'Unauthorized')
    if not _alert_lock.acquire(blocking=False):
        return {'status': 'already running'}
    background_tasks.add_task(_run_alerts)
    return {'status': 'started'}
@app.post('/api/account/signup')
def signup(payload: Credentials):
    auth_request('signup', payload.model_dump())
    return {'message': 'If registration succeeds, check your email for a confirmation link.'}

@app.post('/api/account/login')
def login(payload: Credentials):
    result = auth_request('token?grant_type=password', payload.model_dump())
    if not result.get('user', {}).get('email_confirmed_at'):
        raise HTTPException(403, 'Confirm your email before signing in.')
    return {'access_token': result.get('access_token'), 'refresh_token': result.get('refresh_token')}

@app.get('/api/account/profile')
def get_profile(user=Depends(current_user)):
    return read_profile(user)

@app.post('/api/account/profile')
def update_profile(payload: ProfileInput, user=Depends(current_user)):
    return save_profile(payload, user)

@app.get('/api/alerts')
def list_alerts(user=Depends(current_user)):
    with Session() as db:
        alerts = db.query(WebsiteAlert).filter_by(user_id=user['id']).order_by(WebsiteAlert.created_at.desc()).limit(100).all()
        return {'alerts': [{'title': a.title, 'company': a.company, 'location': a.location, 'source': a.source, 'description': a.description, 'link': a.link, 'shared_terms': json.loads(a.shared_terms), 'created_at': a.created_at.isoformat() + 'Z'} for a in alerts]}
@app.get('/api/health')
def health():
    return {"status": "ok"}

@app.post('/api/resume/extract')
async def extract_resume(request: Request, user=Depends(current_user)):
    data = await request.body()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "PDF must be smaller than 5 MB.")
    try:
        with fitz.open(stream=data, filetype='pdf') as pdf:
            text = '\n'.join(page.get_text() for page in pdf).strip()
    except Exception:
        raise HTTPException(400, "Could not read this PDF. Please upload a valid PDF.")
    if len(text) < 30:
        raise HTTPException(400, "No readable text found. Please use a text-based PDF or paste your resume.")
    return {"text": text[:50000]}

@app.post('/api/resume/analyze')
def analyze(payload: Resume, user=Depends(current_user)):
    llm = GeminiClient()
    if llm.model is None:
        raise HTTPException(503, "Resume analysis requires GEMINI_API_KEY on the server.")
    result = llm.ask_json('Analyze this resume. Return a JSON object with keys summary (string), skills (array of strings), roles (array of short job titles). Use only evidence in the resume. Resume:\n' + payload.text)
    if not isinstance(result, dict):
        raise HTTPException(502, "Resume analysis is temporarily unavailable. Please try again.")
    return result

@app.post('/api/jobs/search')
def search(payload: Search, user=Depends(current_user)):
    scraper = ScoutScraper()
    # Call source implementations directly: aggregate fallbacks can mislabel their source.
    sources = {
        'RemoteOK': lambda: scraper._scrape_remoteok(payload.role),
        'Remotive': lambda: scraper._scrape_remotive(payload.role),
        'LinkedIn': lambda: scraper._scrape_linkedin(payload.role, payload.location),
        'Internshala': lambda: scraper._scrape_internshala(payload.role, payload.location),
        'Unstop': lambda: scraper._scrape_unstop(payload.role, payload.location),
        'Indeed': lambda: scraper._scrape_indeed(payload.role, payload.location),
    }
    def fetch(item):
        name, call = item
        try:
            jobs, status = call()
            return name, jobs, status
        except Exception:
            return name, [], 'Unavailable'
    jobs, statuses, seen = [], {}, set()
    with ThreadPoolExecutor(max_workers=6) as executor:
        for name, found, status in executor.map(fetch, sources.items()):
            statuses[name] = str(status)
            for job in found:
                link = str(job.get('link') or '')
                if not link.startswith(('https://', 'http://')) or link in seen:
                    continue
                seen.add(link)
                jobs.append({k: str(job.get(k) or '')[:20000] for k in ('title', 'company', 'location', 'description', 'link', 'source')})
    # Score only observable resume terms; this is a heuristic, not an AI assessment.
    import re
    words = set(re.findall(r'[a-z][a-z0-9+#.]{2,}', payload.text.lower()))
    for job in jobs:
        content = set(re.findall(r'[a-z][a-z0-9+#.]{2,}', (job['title'] + ' ' + job['description']).lower()))
        job['shared_terms'] = sorted((words & content) - {'the', 'and', 'with', 'for', 'you', 'your', 'are', 'our', 'that', 'will', 'have', 'experience', 'work', 'from', 'this', 'team', 'job', 'role', 'using', 'skills', 'years'})[:8]
    jobs.sort(key=lambda j: len(j['shared_terms']), reverse=True)
    return {"jobs": jobs[:50], "sources": statuses}

@app.post('/api/resume/tailor')
def tailor(payload: Tailor, user=Depends(current_user)):
    llm = GeminiClient()
    if llm.model is None:
        raise HTTPException(503, "Resume tailoring requires GEMINI_API_KEY on the server.")
    prompt = f'''You are a careful resume editor. Tailor the candidate's resume to the job. Never invent experience, skills, qualifications, dates or achievements. Preserve truthful facts and contact information. Return JSON with keys resume (plain text), changes (array of strings), gaps (array of strings identifying job requirements not evidenced). Resume: {payload.text}\nJob: {payload.title} at {payload.company}\nDescription: {payload.description}'''
    result = llm.ask_json(prompt)
    if not isinstance(result, dict) or not isinstance(result.get('resume'), str) or not result['resume'].strip():
        raise HTTPException(502, "Resume tailoring is temporarily unavailable. Please try again.")
    return result

app.mount('/', StaticFiles(directory=str(Path(__file__).resolve().parent.parent / 'frontend'), html=True), name='frontend')



