import httpx
import pytest

from winrobo.ai.generator import AIScriptGenerator
from winrobo.config.settings import LLMProviderSettings
from winrobo.core.errors import ProviderConfigError


def _mock_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_openai_provider_generates_and_extracts_valid_code() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/chat/completions")
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": "```python\nimport winrobo as wr\nwin = wr.window('Notepad')\nwin.type_text('テスト')\n```"
                        }
                    }
                ]
            },
        )

    settings = LLMProviderSettings(
        provider="openai", model="gpt-4o-mini", api_key="sk-test", offline_mode=False
    )
    gen = AIScriptGenerator(settings, http_client=_mock_client(handler))
    res = gen.generate("メモ帳にテストと入力して")
    assert res.is_valid is True
    assert "win.type_text('テスト')" in res.code


def test_local_llm_works_without_api_key() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "127.0.0.1:11434" in str(request.url) or "localhost:11434" in str(request.url)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "import winrobo as wr\nwr.sleep(1)"}}]},
        )

    settings = LLMProviderSettings(provider="local", model="qwen2.5-coder", api_key="")
    gen = AIScriptGenerator(settings, http_client=_mock_client(handler))
    res = gen.generate("1秒待つ")
    assert res.is_valid is True
    assert "wr.sleep(1)" in res.code


def test_gemini_and_claude_providers() -> None:
    def gemini_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": "```python\nimport winrobo as wr\n```"}]}}
                ]
            },
        )

    g_res = AIScriptGenerator(
        LLMProviderSettings(
            provider="gemini", model="gemini-2.5-flash", api_key="g-key", offline_mode=False
        ),
        http_client=_mock_client(gemini_handler),
    ).generate("init")
    assert g_res.is_valid is True
    assert g_res.provider == "gemini"

    def claude_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"content": [{"type": "text", "text": "```python\ndef broken(:\n```"}]},
        )

    c_res = AIScriptGenerator(
        LLMProviderSettings(
            provider="claude", model="claude-3-5-sonnet", api_key="c-key", offline_mode=False
        ),
        http_client=_mock_client(claude_handler),
    ).generate("broken")
    assert c_res.is_valid is False
    assert "SyntaxError" in c_res.syntax_error


def test_missing_api_key_raises_without_network() -> None:
    for prov in ("openai", "gemini", "claude"):
        with pytest.raises(ProviderConfigError):
            AIScriptGenerator(
                LLMProviderSettings(provider=prov, api_key="", offline_mode=False)
            ).generate("hi")
