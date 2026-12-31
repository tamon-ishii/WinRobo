"""Unit tests for WinRobo MCP client helpers (presets, config, prompt building, script extraction)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from winrobo.mcp_client import (
    AI_PROVIDER_PRESETS,
    build_interactive_invocation,
    build_prompt_invocation,
    build_script_generation_prompt,
    build_winrobo_mcp_config,
    extract_python_script,
    get_provider_preset,
    strip_ansi,
    validate_python_script,
    write_winrobo_mcp_config,
)


def test_provider_presets_include_common_ais() -> None:
    ids = {p.id for p in AI_PROVIDER_PRESETS}
    assert {"agy", "codex", "claude", "gemini", "custom"}.issubset(ids)
    assert get_provider_preset("agy").default_command == "agy"
    assert get_provider_preset("codex").default_command == "codex"
    assert get_provider_preset("claude").default_command == "claude"
    assert get_provider_preset("unknown_id").id == "custom"


def test_winrobo_mcp_config_generation(tmp_path: Path) -> None:
    cfg = build_winrobo_mcp_config(data_dir=tmp_path)
    srv = cfg["mcpServers"]["winrobo"]
    assert srv["command"] == sys.executable
    assert "--mcp" in srv["args"]
    assert "--data-dir" in srv["args"]

    out = write_winrobo_mcp_config(tmp_path, data_dir=tmp_path)
    assert out.is_file()
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded == cfg


def test_invocations_and_claude_mcp_flag(tmp_path: Path) -> None:
    cfg_path = tmp_path / "winrobo_mcp.json"
    prog, args = build_interactive_invocation(
        "claude",
        sys.executable,
        extra_args="--verbose",
        mcp_config_path=cfg_path,
    )
    assert prog == sys.executable
    assert "--mcp-config" in args
    assert str(cfg_path) in args
    assert "--verbose" in args

    prog2, args2, stdin_payload = build_prompt_invocation(
        "codex",
        sys.executable,
        "メモ帳を開く",
        extra_args="",
    )
    assert prog2 == sys.executable
    assert args2 == ["exec", "-"]
    assert stdin_payload == "メモ帳を開く"

    prog3, args3, stdin_payload3 = build_prompt_invocation(
        "custom",
        sys.executable,
        "hello",
        extra_args="--prompt {prompt}",
    )
    assert prog3 == sys.executable
    assert args3 == ["--prompt", "hello"]
    assert stdin_payload3 is None


def test_prompt_builder_and_script_extraction() -> None:
    prompt = build_script_generation_prompt(
        "メモ帳に Hello を入力する",
        include_manual=True,
        script_name="NotepadHello",
    )
    assert "import winrobo as wr" in prompt
    assert "NotepadHello" in prompt
    assert "WinRobo AI スクリプト実装マニュアル" in prompt
    assert "メモ帳に Hello を入力する" in prompt

    raw_response = (
        "\x1b[32m以下が生成したスクリプトです:\x1b[0m\n"
        "```python\n"
        "import winrobo as wr\n"
        "print('GENERATED_OK')\n"
        "```\n"
    )
    extracted = extract_python_script(raw_response)
    assert extracted is not None
    assert "print('GENERATED_OK')" in extracted
    valid, err = validate_python_script(extracted)
    assert valid is True
    assert err == ""

    assert strip_ansi("\x1b[31mERROR\x1b[0m") == "ERROR"
    assert extract_python_script("コードブロックなしの通常テキスト") is None
