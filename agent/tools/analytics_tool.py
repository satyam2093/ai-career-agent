from __future__ import annotations

from typing import Any, Dict

from agent.tools.base_tool import BaseTool


class AnalyticsTool(BaseTool):
    def run(self, payload: Any) -> Dict[str, int]:
        return {
            "applications": 0,
            "interviews": 0,
            "offers": 0,
            "rejections": 0,
        }
