from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from agent.llm.gemini_client import GeminiClient
from agent.llm.prompts import CAREER_ADVICE_PROMPT, JOB_RANKING_PROMPT, RESUME_ANALYSIS_PROMPT
from agent.memory import Memory
from agent.planner import Planner
from agent.tool_registry import ToolRegistry
from agent.tools.analytics_tool import AnalyticsTool
from agent.tools.application_tool import ApplicationTool
from agent.tools.email_tool import EmailTool
from agent.tools.interview_tool import InterviewTool
from agent.tools.jobs_tool import JobsTool
from agent.tools.recruiter_tool import RecruiterTool
from agent.tools.resume_tool import ResumeTool

logger = logging.getLogger(__name__)


class Hermes:
    def __init__(self) -> None:
        self.llm = GeminiClient()
        self.memory = Memory()
        self.planner = Planner()
        self.registry = ToolRegistry()
        self._register_default_tools()

    def _register_default_tools(self) -> None:
        self.registry.register("resume", ResumeTool(self))
        self.registry.register("jobs", JobsTool(self))
        self.registry.register("email", EmailTool(self))
        self.registry.register("recruiter", RecruiterTool(self))
        self.registry.register("interview", InterviewTool(self))
        self.registry.register("analytics", AnalyticsTool(self))
        self.registry.register("application", ApplicationTool(self))
        self.registry.register("chat", None)

    def execute(self, message: str, context: Optional[Any] = None) -> Any:
        try:
            action = self.planner.decide(message)
            tool = self.registry.get(action)
            if tool is not None:
                return tool.run(context or message)
            return self.ask(message)
        except Exception as exc:
            logger.exception("Hermes execution failed: %s", exc)
            return {"error": "Hermes execution failed", "details": str(exc)}

    def analyze_resume(self, resume_text: str) -> Dict[str, Any]:
        try:
            prompt = RESUME_ANALYSIS_PROMPT.format(resume_text=resume_text)
            result = self.llm.ask_json(prompt)
            if isinstance(result, dict):
                return result
            return {
                "skills": [],
                "roles": [],
                "projects": [],
                "education": [],
                "experience": [],
                "ats_score": 0,
                "summary": "",
            }
        except Exception as exc:
            logger.exception("Resume analysis failed: %s", exc)
            return {
                "skills": [],
                "roles": [],
                "projects": [],
                "education": [],
                "experience": [],
                "ats_score": 0,
                "summary": "",
            }

    def ask(self, question: str) -> str:
        try:
            return self.llm.ask(question) or "I’m here to help with your career workflow."
        except Exception as exc:
            logger.exception("Hermes chat failed: %s", exc)
            return "I’m here to help with your career workflow."

    def career_advice(self, question: str) -> str:
        try:
            prompt = CAREER_ADVICE_PROMPT.format(question=question)
            return self.llm.ask(prompt) or "I’m here to help with your career workflow."
        except Exception as exc:
            logger.exception("Career advice generation failed: %s", exc)
            return "I’m here to help with your career workflow."

    def rank_jobs(self, resume: str, jobs: Any) -> Any:
        try:
            prompt = JOB_RANKING_PROMPT.format(resume=resume, jobs=jobs)
            return self.llm.ask_json(prompt) or []
        except Exception as exc:
            logger.exception("Job ranking failed: %s", exc)
            return []