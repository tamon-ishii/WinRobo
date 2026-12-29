"""OpenAI and OpenAI-compatible (Ollama, LM Studio, vLLM) provider adapter."""

from __future__ import annotations

from winrobo.ai.provider import BaseLLMProvider, LLMResponse, enforce_offline_policy
from winrobo.core.errors import ProviderConfigError


class OpenAICompatProvider(BaseLLMProvider):
    name = "openai"

    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        is_local = self.settings.provider.strip().lower() in ("local", "openai-compatible")
        base_url = (
            self.settings.base_url.strip().rstrip("/")
            or ("http://127.0.0.1:11434/v1" if is_local else "https://api.openai.com/v1")
        )
        enforce_offline_policy(base_url, offline_mode=self.settings.offline_mode)
        if not is_local and not self.settings.api_key.strip():
            raise ProviderConfigError(
                "OpenAI API key is not configured. Please set it in Settings."
            )

        url = f"{base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self.settings.api_key.strip():
            headers["Authorization"] = f"Bearer {self.settings.api_key.strip()}"

        payload = {
            "model": self.settings.model or ("llama3.1" if is_local else "gpt-4o-mini"),
            "temperature": self.settings.temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        client = self._get_client()
        try:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return LLMResponse(
                content=str(text),
                provider=self.settings.provider,
                model=payload["model"],
            )
        finally:
            self._close_if_owned(client)
