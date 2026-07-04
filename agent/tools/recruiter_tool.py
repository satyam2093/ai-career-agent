from __future__ import annotations

from typing import Any, Dict, List

from agent.tools.base_tool import BaseTool


class RecruiterTool(BaseTool):
    def run(self, payload: Any) -> Dict[str, List[str]]:
        company = str(payload or "").strip() or "your target company"
        return {
            "recruiters": [f"recruiter@{company.lower().replace(' ', '')}.com"],
            "hiring_managers": [f"hiring-manager@{company.lower().replace(' ', '')}.com"],
            "careers_page": f"https://{company.lower().replace(' ', '')}.com/careers",
        }
