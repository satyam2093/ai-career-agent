from __future__ import annotations

from typing import Any, Dict

from agent.tools.base_tool import BaseTool


class ResumeTool(BaseTool):
    def run(self, resume_text: Any) -> Dict[str, Any]:
        text = str(resume_text or "")
        return self.hermes.analyze_resume(text)