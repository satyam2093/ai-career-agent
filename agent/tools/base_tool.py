from __future__ import annotations

from typing import Any, Optional


class BaseTool:
    def __init__(self, hermes: Any) -> None:
        self.hermes = hermes

    def run(self, payload: Any) -> Any:
        raise NotImplementedError("Tool must implement run().")
