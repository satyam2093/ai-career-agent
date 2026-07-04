from __future__ import annotations

from typing import Any, Dict

from agent.tools.base_tool import BaseTool


class ApplicationTool(BaseTool):
    def run(self, payload: Any) -> Dict[str, str]:
        return {
            "status": "simulated",
            "message": "Application workflow is ready for future browser automation integration.",
        }
