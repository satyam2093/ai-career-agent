from __future__ import annotations

RESUME_ANALYSIS_PROMPT = """
You are an expert ATS and recruiting analyst.
Analyze the resume below and return a concise JSON object with:
- skills: list[str]
- roles: list[str]
- projects: list[str]
- education: list[str]
- experience: list[str]
- ats_score: int
- summary: str

Resume:
{resume_text}
"""

CAREER_ADVICE_PROMPT = """
You are Hermes, an AI career operating system. Provide concise, actionable guidance.
Question: {question}
"""

JOB_RANKING_PROMPT = """
You are a senior recruiter. Rank the jobs below against the candidate resume.
Return a JSON array with objects containing title, company, location, score, and explanation.
Resume:
{resume}

Jobs:
{jobs}
"""
