from __future__ import annotations

from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, validator


class SkillModel(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    level: str = Field(default="intermediate", pattern="^(beginner|intermediate|advanced|expert)$")
    years: int = Field(default=0, ge=0, le=70)


class ResumeAnalysisResponse(BaseModel):
    skills: list[str]
    roles: list[str]
    projects: list[str]
    education: list[str]
    experience: list[str]
    ats_score: int = Field(ge=0, le=100)
    summary: str


class JobModel(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    company: str = Field(..., min_length=1, max_length=255)
    location: str = Field(default="Remote")
    url: str = Field(default="")
    description: str = Field(default="")
    salary: str = Field(default="")
    source: str = Field(default="unknown")

    @validator("url")
    def validate_url(cls, v: str) -> str:
        if v and not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v


class UserProfileModel(BaseModel):
    telegram_id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=255)
    role: str = Field(default="")
    skills: str = Field(default="")
    location: str = Field(default="")
    resume: str = Field(default="")


class ChatRequestModel(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000)
    user_id: Optional[str] = None


class CareerAdviceRequestModel(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)


class AnalyticsEventModel(BaseModel):
    event_type: str = Field(..., min_length=1, max_length=100)
    user_id: int
    payload: Dict[str, Any] = Field(default_factory=dict)
