from __future__ import annotations

from typing import Any, Dict, Optional


class Memory:
    def __init__(self) -> None:
        self.data: Dict[str, Any] = {}

    def remember(self, key: str, value: Any) -> None:
        self.data[key] = value

    def recall(self, key: str) -> Optional[Any]:
        return self.data.get(key)

    def clear(self) -> None:
        self.data.clear()