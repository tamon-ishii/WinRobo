"""Base LLM provider abstraction and provider factory."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from winrobo.config.settings import LLMProviderSettings
from winrobo.core.errors import ProviderConfigError

LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def enforce_offline_policy(url: str, *, offline_mode: bool) -> None:
    """Block any non-loopback network request when offline_mode is enabled."""
    if not offline_mode:
        return
    host = (urlparse(url).hostname or "").strip().lower()
    if host not in LOOPBACK_HOSTS:
        raise ProviderConfigError(
            f"External network communication to '{url}' is blocked in offline mode. "
            "Use a localhost LLM endpoint (127.0.0.1/localhost) or disable offline mode explicitly."
        )


@dataclass(frozen=True)
class LLMResponse:
    content: str
    provider: str
    model: str


class BaseLLMProvider(ABC):
    """Abstract base class for LLM script generation providers."""

    name: str = "base"

    def __init__(
        self,
        settings: LLMProviderSettings,
        client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings
        self._client = client

    def _get_client(self) -> httpx.Client:
        if self._client is not None:
            return self._client
        return httpx.Client(timeout=self.settings.timeout_seconds)

    def _close_if_owned(self, client: httpx.Client) -> None:
        if self._client is None:
            client.close()

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """Send a prompt to the provider and return the raw text response."""


def create_provider(
    settings: LLMProviderSettings,
    *,
    client: httpx.Client | None = None,
) -> BaseLLMProvider:
    from winrobo.ai.providers.claude import ClaudeProvider
    from winrobo.ai.providers.gemini import GeminiProvider
    from winrobo.ai.providers.openai_compat import OpenAICompatProvider

    key = settings.provider.strip().lower()
    if settings.offline_mode and key not in ("local", "openai-compatible"):
        raise ProviderConfigError(
            f"Cloud provider {settings.provider!r} is blocked in offline mode. "
            "Use provider='local' with a localhost endpoint or disable offline mode explicitly."
        )
    if key in ("openai", "local", "openai-compatible"):
        return OpenAICompatProvider(settings, client=client)
    if key == "gemini":
        return GeminiProvider(settings, client=client)
    if key in ("claude", "anthropic"):
        return ClaudeProvider(settings, client=client)
    raise ProviderConfigError(f"Unsupported LLM provider: {settings.provider!r}")
