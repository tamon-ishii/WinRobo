"""Anthropic Claude REST API provider adapter."""

from __future__ import annotations

from winrobo.ai.provider import BaseLLMProvider, LLMResponse, enforce_offline_policy
from winrobo.core.errors import ProviderConfigError


class ClaudeProvider(BaseLLMProvider):
    name = "claude"

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        base_url = (
            self.settings.base_url.strip().rstrip("/") or "https://api.anthropic.com/v1"
        )
        enforce_offline_policy(base_url, offline_mode=self.settings.offline_mode)
        api_key = self.settings.api_key.strip()
        if not api_key:
            raise ProviderConfigError(
                "Claude (Anthropic) API key is not configured. Please set it in Settings."
            )

        model = self.settings.model or "claude-3-5-sonnet-latest"
        url = f"{base_url}/messages"
        headers = {
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        }
        payload = {
            "model": model,
            "max_tokens": 2048,
            "temperature": self.settings.temperature,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        client = self._get_client()
        try:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = "".join(
                str(block.get("text", ""))
                for block in data.get("content", [])
                if block.get("type") == "text"
            )
            return LLMResponse(content=text, provider="claude", model=model)
        finally:
            self._close_if_owned(client)
