from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List

import requests

logger = logging.getLogger(__name__)

CONFIG_FILE = Path("config/scraper_config.json")


def load_config() -> Dict[str, Any]:
    with CONFIG_FILE.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def fetch_jobs() -> List[Dict[str, Any]]:
    jobs: List[Dict[str, Any]] = []
    try:
        config = load_config()
    except FileNotFoundError:
        logger.warning("Scraper config not found at %s", CONFIG_FILE)
        return jobs

    for source in config.get("sources", []):
        try:
            response = requests.get(source.get("url", ""), timeout=10)
            response.raise_for_status()
            data = response.json()
            for job in data:
                if not isinstance(job, dict) or not job.get("position"):
                    continue
                jobs.append(
                    {
                        "title": job.get("position", "Unknown"),
                        "company": job.get("company", "Unknown"),
                        "location": job.get("location", "Remote"),
                        "skills": job.get("tags", []),
                        "link": job.get("url") or f"https://remoteok.com/remote-jobs/{job.get('slug', '')}",
                    }
                )
                if len(jobs) >= 20:
                    break
        except Exception as exc:
            logger.exception("Scraper error for %s: %s", source.get("name", "unknown"), exc)

    return jobs


def find_matching_jobs(user_skills: Any) -> List[Dict[str, Any]]:
    skills = [str(skill).strip().lower() for skill in (user_skills or []) if str(skill).strip()]
    all_jobs = fetch_jobs()
    matched: List[Dict[str, Any]] = []

    for job in all_jobs:
        job_skills = [str(skill).strip().lower() for skill in job.get("skills", [])]
        score = sum(1 for skill in skills if skill in job_skills)
        if score > 0:
            job_copy = dict(job)
            job_copy["match"] = f"{score} matched skills"
            matched.append(job_copy)

    return matched