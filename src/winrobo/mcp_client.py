"""AI CLI & MCP client integration helpers for WinRobo.

Provides provider presets (AGY, Codex, Claude Code, Gemini CLI, Custom),
WinRobo MCP server config generation, prompt construction for WinRobo script
generation, ANSI escape stripping, and Python code extraction / validation.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shlex
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from winrobo.cli import get_ai_manual_text

_ANSI_ESCAPE_RE = re.compile(
    r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~]|\][^\x07\x1B]*(?:\x07|\x1B\\))"
)
_FENCED_CODE_RE = re.compile(
    r"```(?:python|py)?[ \t]*\r?\n(.*?)```",
    re.DOTALL | re.IGNORECASE,
)


@dataclass(frozen=True)
class AiProviderPreset:
    """Preset definition for launching a common AI CLI."""

    id: str
    display_name: str
    default_command: str
    interactive_args: tuple[str, ...] = field(default_factory=tuple)
    prompt_args: tuple[str, ...] = field(default_factory=tuple)
    mcp_config_flag: str | None = None
    description: str = ""


AI_PROVIDER_PRESETS: tuple[AiProviderPreset, ...] = (
    AiProviderPreset(
        id="agy",
        display_name="AGY (Antigravity)",
        default_command="agy",
        interactive_args=(),
        prompt_args=("-p",),
        mcp_config_flag=None,
        description="Google Antigravity CLI (agy)",
    ),
    AiProviderPreset(
        id="codex",
        display_name="Codex (OpenAI)",
        default_command="codex",
        interactive_args=(),
        prompt_args=("exec", "-"),
        mcp_config_flag=None,
        description="OpenAI Codex CLI (codex)",
    ),
    AiProviderPreset(
        id="claude",
        display_name="Claude Code (Anthropic)",
        default_command="claude",
        interactive_args=(),
        prompt_args=("-p",),
        mcp_config_flag="--mcp-config",
        description="Anthropic Claude Code CLI (claude)",
    ),
    AiProviderPreset(
        id="gemini",
        display_name="Gemini CLI (Google)",
        default_command="gemini",
        interactive_args=(),
        prompt_args=("-p", ""),
        mcp_config_flag=None,
        description="Google Gemini CLI (gemini)",
    ),
    AiProviderPreset(
        id="custom",
        display_name="カスタム (Custom)",
        default_command="",
        interactive_args=(),
        prompt_args=(),
        mcp_config_flag=None,
        description="任意の AI CLI コマンドを指定",
    ),
)

_PRESETS_BY_ID: dict[str, AiProviderPreset] = {p.id: p for p in AI_PROVIDER_PRESETS}


def get_provider_preset(provider_id: str) -> AiProviderPreset:
    """Return the AiProviderPreset matching provider_id (falling back to custom)."""
    return _PRESETS_BY_ID.get(provider_id, _PRESETS_BY_ID["custom"])


def strip_ansi(text: str) -> str:
    """Remove ANSI terminal escape sequences for clean QPlainTextEdit output."""
    return _ANSI_ESCAPE_RE.sub("", text)


def parse_extra_args(raw: str) -> list[str]:
    """Split user-supplied extra CLI arguments safely."""
    text = raw.strip()
    if not text:
        return []
    try:
        tokens = shlex.split(text, posix=(os.name != "nt"))
    except ValueError:
        tokens = text.split()
    if os.name == "nt":
        unquoted: list[str] = []
        for tok in tokens:
            if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in {'"', "'"}:
                unquoted.append(tok[1:-1])
            else:
                unquoted.append(tok)
        return unquoted
    return tokens


def resolve_ai_command(command: str) -> str | None:
    """Resolve an AI CLI command or executable path via PATH or filesystem."""
    cmd = command.strip().strip('"').strip("'")
    if not cmd:
        return None
    p = Path(cmd)
    if p.is_file():
        return str(p.resolve())
    found = shutil.which(cmd)
    if found:
        return found
    return None


def build_winrobo_mcp_config(
    *,
    entry_script: Path | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Build standard mcpServers JSON configuration pointing to WinRobo's stdio MCP server."""
    is_frozen = bool(getattr(sys, "frozen", False)) or bool(globals().get("__compiled__"))
    if is_frozen:
        cmd = sys.executable
        args: list[str] = ["--mcp"]
    elif entry_script is not None and Path(entry_script).is_file():
        cmd = sys.executable
        args = [str(Path(entry_script).resolve()), "--mcp"]
    else:
        cmd = sys.executable
        args = ["-m", "winrobo", "--mcp"]

    if data_dir is not None:
        args.extend(["--data-dir", str(Path(data_dir).resolve())])

    return {
        "mcpServers": {
            "winrobo": {
                "command": cmd,
                "args": args,
            }
        }
    }


def write_winrobo_mcp_config(
    dest_dir: Path,
    *,
    entry_script: Path | None = None,
    data_dir: Path | None = None,
) -> Path:
    """Write winrobo_mcp.json to dest_dir and return the created file path."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    cfg = build_winrobo_mcp_config(entry_script=entry_script, data_dir=data_dir)
    out_path = dest_dir / "winrobo_mcp.json"
    out_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def build_interactive_invocation(
    provider_id: str,
    command: str,
    *,
    extra_args: str = "",
    mcp_config_path: Path | None = None,
) -> tuple[str, list[str]]:
    """Build (program, args) for launching an interactive AI CLI session."""
    preset = get_provider_preset(provider_id)
    resolved = resolve_ai_command(command) or command.strip()
    args: list[str] = list(preset.interactive_args)
    if mcp_config_path is not None and preset.mcp_config_flag:
        args.extend([preset.mcp_config_flag, str(mcp_config_path)])
    args.extend(parse_extra_args(extra_args))
    return _wrap_windows_cmd_if_needed(resolved, args)


def build_prompt_invocation(
    provider_id: str,
    command: str,
    prompt: str,
    *,
    extra_args: str = "",
    mcp_config_path: Path | None = None,
) -> tuple[str, list[str], str | None]:
    """Build (program, args, stdin_payload) for one-shot prompt-to-script execution.

    By default, passes the prompt via stdin (`stdin_payload`) to avoid Windows
    8191-character command-line limits on `.cmd`/`.bat` CLI wrappers.
    If `{prompt}` is explicitly present in `extra_args`, substitutes it in-place
    and returns `stdin_payload=None`.
    """
    preset = get_provider_preset(provider_id)
    resolved = resolve_ai_command(command) or command.strip()
    parsed_extra = parse_extra_args(extra_args)

    uses_placeholder = any("{prompt}" in tok for tok in parsed_extra)
    args: list[str] = []
    if mcp_config_path is not None and preset.mcp_config_flag:
        args.extend([preset.mcp_config_flag, str(mcp_config_path)])

    if uses_placeholder:
        args.extend(tok.replace("{prompt}", prompt) for tok in parsed_extra)
        stdin_payload: str | None = None
    else:
        args.extend(preset.prompt_args)
        args.extend(parsed_extra)
        stdin_payload = prompt

    prog, final_args = _wrap_windows_cmd_if_needed(resolved, args)
    return prog, final_args, stdin_payload


def _wrap_windows_cmd_if_needed(program: str, args: list[str]) -> tuple[str, list[str]]:
    """Wrap .cmd/.bat executables with cmd.exe /c on Windows for reliable QProcess execution."""
    if os.name == "nt" and Path(program).suffix.lower() in {".cmd", ".bat"}:
        comspec = os.environ.get("COMSPEC", "cmd.exe")
        return comspec, ["/c", program, *args]
    return program, args


def build_script_generation_prompt(
    user_prompt: str,
    *,
    include_manual: bool = True,
    script_name: str = "",
) -> str:
    """Construct a structured prompt instructing the AI to generate a WinRobo Python script."""
    parts: list[str] = [
        "あなたは Windows GUI 自動化ツール WinRobo のスクリプト生成アシスタントです。",
        "ユーザーの要望を実現する実行可能な Python スクリプトを1つ生成してください。",
        "ルール:",
        "- 必ず `import winrobo as wr` を使用してください。",
        "- 出力には必ず ```python と ``` で囲んだ完全な Python コードブロックを含めてください。",
        "- 構文エラーのない Python 3.12+ コードのみを出力してください。",
    ]
    if script_name.strip():
        parts.append(f"- スクリプト名: {script_name.strip()}")
    if include_manual:
        manual = get_ai_manual_text().strip()
        if manual:
            parts.append("")
            parts.append("### WinRobo API リファレンス")
            parts.append(manual)
    parts.append("")
    parts.append("### ユーザーの要望")
    parts.append(user_prompt.strip())
    return "\n".join(parts) + "\n"


def extract_python_script(response_text: str) -> str | None:
    """Extract Python script code from an AI response (fenced code block or raw Python)."""
    cleaned = strip_ansi(response_text).strip()
    if not cleaned:
        return None

    blocks = _FENCED_CODE_RE.findall(cleaned)
    if blocks:
        # Prefer the last block that parses as valid Python, or the longest block
        valid_blocks: list[str] = []
        for blk in blocks:
            candidate = blk.strip()
            if not candidate:
                continue
            try:
                ast.parse(candidate)
                valid_blocks.append(candidate)
            except SyntaxError:
                pass
        if valid_blocks:
            return valid_blocks[-1] + "\n"
        longest = max((b.strip() for b in blocks if b.strip()), key=len, default="")
        return (longest + "\n") if longest else None

    # Fallback: if the entire response itself is valid Python code
    try:
        ast.parse(cleaned)
        if "import " in cleaned or "winrobo" in cleaned or "def " in cleaned or "print(" in cleaned:
            return cleaned + "\n"
    except SyntaxError:
        pass
    return None


def validate_python_script(code: str) -> tuple[bool, str]:
    """Validate Python syntax using ast.parse. Returns (is_valid, error_message)."""
    try:
        ast.parse(code, filename="<ai_generated>")
        return True, ""
    except SyntaxError as exc:
        return False, f"SyntaxError at line {exc.lineno}: {exc.msg}"
