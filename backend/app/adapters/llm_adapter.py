"""LLM adapter interface (provider-independent).

NOT_IMPLEMENTED until Milestone 2/3. Pre-M1 this returned hardcoded Telugu
strings even when an API key was configured, which looked like real output.
It now raises instead of fabricating text.
"""

from typing import Any, Dict

from backend.app.core.config import settings


class LLMNotAvailable(RuntimeError):
    pass


class LLMAdapter:
    def __init__(self):
        if settings.ANTHROPIC_API_KEY.get_secret_value():
            self.configured_provider = "anthropic"
        elif settings.GEMINI_API_KEY.get_secret_value():
            self.configured_provider = "gemini"
        elif settings.OPENAI_API_KEY.get_secret_value():
            self.configured_provider = "openai"
        else:
            self.configured_provider = None

    def get_status(self) -> Dict[str, Any]:
        return {
            "status": "NOT_IMPLEMENTED",
            "configured_provider": self.configured_provider,
            "milestone": "M2 (topic ranking) / M3 (research + Telugu script)",
        }

    async def generate_telugu_text(self, prompt: str, system_prompt: str) -> str:
        raise LLMNotAvailable(
            "LLM generation is not implemented yet (Milestone 2/3). "
            "No text is fabricated in its place."
        )
