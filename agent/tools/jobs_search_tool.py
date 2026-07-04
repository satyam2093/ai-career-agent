from __future__ import annotations

from typing import Any, Dict, List

from agent.tools.base_tool import BaseTool
from jobs.ranker import JobRanker
from jobs.scrapers import RemoteOKScraper


class JobsSearchTool(BaseTool):
    def run(self, skills: Any) -> List[Dict[str, Any]]:
        scraper = RemoteOKScraper()
        jobs = scraper.scrape(max_results=20)
        job_dicts = [job.to_dict() for job in jobs]
        
        if not isinstance(skills, list):
            skills = [str(skills)] if skills else []
        
        matched = []
        for job in job_dicts:
            job_skills = job.get("description", "").lower().split()
            score = sum(1 for skill in skills if str(skill).lower() in job_skills)
            if score > 0 or not skills:
                job_copy = dict(job)
                job_copy["match_score"] = score
                matched.append(job_copy)
        
        return matched[:10]


class JobsRankTool(BaseTool):
    def run(self, payload: Any) -> List[Dict[str, Any]]:
        if isinstance(payload, dict) and "resume" in payload and "jobs" in payload:
            ranker = JobRanker()
            return ranker.rank(payload["resume"], payload["jobs"])
        return []
