"""Verify strict zero-external-network guarantee in default offline mode."""

from pathlib import Path

import httpx
import pytest

from winrobo.ai.generator import AIScriptGenerator
from winrobo.config.settings import AppSettings, LLMProviderSettings
from winrobo.core.errors import ProviderConfigError
from winrobo.vision.model_manager import OnnxModelManager


def _fail_if_called(request: httpx.Request) -> httpx.Response:
    raise AssertionError(f"Unexpected network request in offline mode: {request.url}")


def test_offline_mode_blocks_all_external_llm_providers() -> None:
    client = httpx.Client(transport=httpx.MockTransport(_fail_if_called))
    for prov in ("openai", "gemini", "claude"):
        cfg = LLMProviderSettings(provider=prov, api_key="secret", offline_mode=True)
        with pytest.raises(ProviderConfigError, match="offline mode"):
            AIScriptGenerator(cfg, http_client=client).generate("hello")

    # Non-loopback custom URL is also blocked
    remote_local = LLMProviderSettings(
        provider="local", base_url="https://api.example.com/v1", offline_mode=True
    )
    with pytest.raises(ProviderConfigError, match="offline mode"):
        AIScriptGenerator(remote_local, http_client=client).generate("hello")


def test_offline_mode_allows_loopback_local_llm() -> None:
    def loopback_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host in ("127.0.0.1", "localhost")
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "import winrobo as wr\n"}}]}
        )

    client = httpx.Client(transport=httpx.MockTransport(loopback_handler))
    cfg = AppSettings().llm
    assert cfg.offline_mode is True
    res = AIScriptGenerator(cfg, http_client=client).generate("noop")
    assert res.is_valid is True


def test_offline_mode_blocks_online_model_download(tmp_path: Path) -> None:
    mgr = OnnxModelManager(models_dir=tmp_path / "models", offline_mode=True)
    with pytest.raises(ProviderConfigError, match="offline mode"):
        mgr.download_icon_detect()
    with pytest.raises(ProviderConfigError, match="offline mode"):
        mgr.download_icon_caption()
