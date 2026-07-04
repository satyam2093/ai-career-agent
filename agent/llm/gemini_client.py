from __future__ import annotations

import json
import logging
from typing import Any, Optional

import google.generativeai as genai

from config import GEMINI_API_KEY

logger = logging.getLogger(__name__)


class GeminiClient:
    def __init__(self) -> None:
        self.api_key = GEMINI_API_KEY
        if self.api_key:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel("gemini-2.5-flash")
        else:
            self.model = None

    def ask(self, prompt: str) -> Optional[str]:
        if not prompt:
            return None
        if self.model is None:
            return "Gemini is not configured."
        try:
            response = self.model.generate_content(prompt)
            return getattr(response, "text", None) or ""
        except Exception as exc:
            logger.exception("Gemini API request failed: %s", exc)
            return None

    def ask_json(self, prompt: str) -> Optional[Any]:
        prompt = f"{prompt}\n\nReturn ONLY valid JSON. Do not use markdown or code fences."
        text = self.ask(prompt)
        if not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            logger.exception("Invalid JSON returned from Gemini: %s", text)
            return None