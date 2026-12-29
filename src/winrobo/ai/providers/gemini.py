"""Google Gemini REST API provider adapter."""

from __future__ import annotations

from winrobo.ai.provider import BaseLLMProvider, LLMResponse, enforce_offline_policy
from winrobo.core.errors import ProviderConfigError


class GeminiProvider(BaseLLMProvider):
    name = "gemini"

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        base_url = (
            self.settings.base_url.strip().rstrip("/")
            or "https://generativelanguage.googleapis.com/v1beta"
        )
        enforce_offline_policy(base_url, offline_mode=self.settings.offline_mode)
        api_key = self.settings.api_key.strip()
        if not api_key:
            raise ProviderConfigError(
                "Gemini API key is not configured. Please set it in Settings."
            )

        model = self.settings.model or "gemini-2.5-flash"
        url = f"{base_url}/models/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": self.settings.temperature},
        }
        client = self._get_client()
        try:
            resp = client.post(url, params={"key": api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(str(p.get("text", "")) for p in parts)
            return LLMResponse(content=text, provider="gemini", model=model)
        finally:
            self._close_if_owned(client)
