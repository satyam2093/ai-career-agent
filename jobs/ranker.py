from __future__ import annotations

import logging
from typing import Any, Dict, List

from agent.llm.gemini_client import GeminiClient

logger = logging.getLogger(__name__)


class JobRanker:
    def __init__(self) -> None:
        self.llm = GeminiClient()

    def rank(self, resume: str, jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not jobs or not resume:
            return []

        prompt = f"""
You are a senior recruiter. Rank these jobs against the candidate's resume.
Return a JSON array with objects containing: title, company, location, score (0-100), and explanation.

Resume:
{resume}

Jobs:
{str(jobs)}

Return ONLY valid JSON array. No markdown.
"""

        try:
            result = self.llm.ask_json(prompt)
            if isinstance(result, list):
                return result
        except Exception as exc:
            logger.exception("Job ranking failed: %s", exc)

        return jobs
