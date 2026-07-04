from __future__ import annotations

from typing import Any, Dict, Optional


class ToolRegistry:
    def __init__(self) -> None:
        self.tools: Dict[str, Any] = {}

    def register(self, name: str, tool: Any) -> None:
        self.tools[name] = tool

    def get(self, name: str) -> Optional[Any]:
        return self.tools.get(name)

    def list_tools(self) -> list[str]:
        return list(self.tools.keys())