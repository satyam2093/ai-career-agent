from __future__ import annotations

from typing import Any, List

from jobs.scraper import find_matching_jobs

from agent.tools.base_tool import BaseTool


class JobsTool(BaseTool):
    def run(self, skills: Any) -> List[dict]:
        if isinstance(skills, str):
            skills = [skills]
        return find_matching_jobs(list(skills or []))