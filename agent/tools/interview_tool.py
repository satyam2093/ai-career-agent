from __future__ import annotations

from typing import Any, Dict, List

from agent.tools.base_tool import BaseTool


class InterviewTool(BaseTool):
    def run(self, payload: Any) -> Dict[str, List[str]]:
        role = str(payload or "software engineer").strip() or "software engineer"
        return {
            "technical_questions": [
                f"Explain your approach to building a scalable {role} system.",
                f"Describe how you would debug a production issue in a {role} service.",
            ],
            "hr_questions": [
                "Tell me about yourself.",
                "Why do you want this role?",
            ],
        }
