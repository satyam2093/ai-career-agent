from __future__ import annotations

from typing import Dict


class Planner:
    def __init__(self) -> None:
        self.intent_map: Dict[str, str] = {
            "resume": "resume",
            "cv": "resume",
            "job": "jobs",
            "jobs": "jobs",
            "email": "email",
            "recruiter": "recruiter",
            "interview": "interview",
            "analytics": "analytics",
            "application": "application",
        }

    def decide(self, message: str) -> str:
        if not isinstance(message, str) or not message.strip():
            return "chat"

        lowered = message.lower()
        for keyword, intent in self.intent_map.items():
            if keyword in lowered:
                return intent
        return "chat"