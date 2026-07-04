from __future__ import annotations

from typing import Any, Dict

from agent.tools.base_tool import BaseTool
from agent.llm.gemini_client import GeminiClient


class ResumOptimizerTool(BaseTool):
    def run(self, resume_text: Any) -> Dict[str, Any]:
        llm = GeminiClient()
        prompt = f"""
You are an expert ATS optimization specialist.
Analyze this resume and provide optimization suggestions.
Return JSON with: current_score, suggested_improvements (list), optimized_version.

Resume:
{resume_text}
"""
        result = llm.ask_json(prompt)
        return result or {"score": 0, "improvements": [], "optimized": ""}
