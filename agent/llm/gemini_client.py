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

    def ask(self, prompt: str, timeout: Optional[float] = None) -> Optional[str]:
        if not prompt:
            return None
        if self.model is None:
            return "Gemini is not configured."
        try:
            response = self.model.generate_content(prompt, request_options={'timeout': timeout}) if timeout else self.model.generate_content(prompt)
            return getattr(response, "text", None) or ""
        except Exception as exc:
            logger.exception("Gemini API request failed: %s", exc)
            return None

    def ask_json(self, prompt: str, timeout: Optional[float] = None) -> Optional[Any]:
        prompt = f"{prompt}\n\nReturn ONLY valid JSON. Do not use markdown or code fences."
        text = self.ask(prompt, timeout=timeout) if timeout else self.ask(prompt)
        if not text:
            return None
        
        # Strip markdown code blocks if present
        clean_text = text.strip()
        if clean_text.startswith("```"):
            lines = clean_text.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            clean_text = "\n".join(lines).strip()
            
        try:
            # Some responses contain literal newlines inside JSON strings.
            return json.loads(clean_text, strict=False)
        except json.JSONDecodeError:
            # Regex fallback to find JSON array or object
            import re
            match = re.search(r'(\[.*\]|\{.*\})', clean_text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(1), strict=False)
                except json.JSONDecodeError:
                    pass
            # Model output may contain resume details; do not put it in logs.
            logger.warning("Gemini returned invalid JSON")
            return None
