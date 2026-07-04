from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from agent.hermes import Hermes
from database.db import SessionLocal
from database.crud import get_or_create_user, log_event, update_user_profile
from jobs.ranker import JobRanker
from jobs.scrapers import RemoteOKScraper
from analytics import AnalyticsService
from schemas import (
    ResumeAnalysisResponse,
    ChatRequestModel,
    CareerAdviceRequestModel,
    JobModel,
)

app = FastAPI(title="Hermes Career OS", version="1.0.0", description="AI-powered career assistant")
hermes = Hermes()
job_ranker = JobRanker()
analytics = AnalyticsService()


class ResumeRequest(BaseModel):
    telegram_id: str
    name: str
    text: str


class ChatRequest(BaseModel):
    message: str


class JobsRequest(BaseModel):
    skills: list[str]


class CareerAdviceRequest(BaseModel):
    question: str


@app.get("/", tags=["Root"])
def root() -> dict[str, str]:
    return {"message": "Hermes Career OS API", "version": "1.0.0"}


@app.get("/health", tags=["Health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/resume/analyze", tags=["Resume"], response_model=dict)
def analyze_resume(payload: ResumeRequest) -> dict:
    try:
        analysis = hermes.analyze_resume(payload.text)
        db = SessionLocal()
        try:
            user = get_or_create_user(db, payload.telegram_id, payload.name)
            update_user_profile(
                db,
                user,
                skills=str(analysis.get("skills", [])),
                role=str(analysis.get("roles", [])),
                location=user.location or "",
                resume=payload.text,
            )
            log_event(db, user.id, "resume_uploaded_via_api", {"skills": analysis.get("skills", [])})
            analytics.track_event(user.id, "resume_analyzed")
        finally:
            db.close()
        return analysis
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Resume analysis failed: {str(exc)}")


@app.post("/chat", tags=["Chat"], response_model=dict)
def chat(payload: ChatRequest) -> dict:
    try:
        if not payload.message:
            raise HTTPException(status_code=400, detail="Message is required")
        response = hermes.ask(payload.message)
        return {"response": response}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(exc)}")


@app.post("/career/advice", tags=["Career"], response_model=dict)
def career_advice(payload: CareerAdviceRequest) -> dict:
    try:
        if not payload.question:
            raise HTTPException(status_code=400, detail="Question is required")
        advice = hermes.career_advice(payload.question)
        return {"advice": advice}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Career advice failed: {str(exc)}")


@app.post("/jobs/search", tags=["Jobs"], response_model=dict)
def search_jobs(payload: JobsRequest) -> dict:
    try:
        if not payload.skills:
            raise HTTPException(status_code=400, detail="Skills are required")
        scraper = RemoteOKScraper()
        jobs = scraper.scrape(max_results=20)
        job_list = [job.to_dict() for job in jobs]
        return {"jobs": job_list, "total": len(job_list)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Job search failed: {str(exc)}")


@app.post("/jobs/rank", tags=["Jobs"], response_model=dict)
def rank_jobs(resume: str, jobs: list[dict]) -> dict:
    try:
        if not resume or not jobs:
            raise HTTPException(status_code=400, detail="Resume and jobs are required")
        ranked = job_ranker.rank(resume, jobs)
        return {"ranked_jobs": ranked}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Job ranking failed: {str(exc)}")


@app.get("/analytics/user/{user_id}", tags=["Analytics"], response_model=dict)
def get_user_stats(user_id: int) -> dict:
    try:
        stats = analytics.get_user_stats(user_id)
        return stats or {"error": "User not found"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Stats retrieval failed: {str(exc)}")


@app.get("/analytics/export/{user_id}", tags=["Analytics"], response_model=dict)
def export_user_data(user_id: int) -> dict:
    try:
        data = analytics.export_user_data(user_id)
        return data
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Export failed: {str(exc)}")


