"""AI-assisted WinRobo Python script generation with AST validation (never auto-executes)."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from typing import Sequence

import httpx

from winrobo.ai.prompt_builder import WINROBO_SYSTEM_PROMPT, build_user_prompt
from winrobo.ai.provider import BaseLLMProvider, create_provider
from winrobo.config.settings import LLMProviderSettings

_CODE_FENCE_RE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


@dataclass(frozen=True)
class GeneratedScriptResult:
    code: str
    raw_response: str
    provider: str
    model: str
    is_valid: bool
    syntax_error: str = ""


def extract_python_code(raw_text: str) -> str:
    match = _CODE_FENCE_RE.search(raw_text)
    if match:
        return match.group(1).strip() + "\n"
    return raw_text.strip() + "\n"


def validate_python_syntax(code: str) -> tuple[bool, str]:
    try:
        ast.parse(code)
        return (True, "")
    except SyntaxError as exc:
        return (False, f"SyntaxError at line {exc.lineno}: {exc.msg}")


class AIScriptGenerator:
    """Generates and syntax-validates WinRobo scripts without auto-executing them."""

    def __init__(
        self,
        settings: LLMProviderSettings | None = None,
        *,
        provider: BaseLLMProvider | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings or LLMProviderSettings()
        self._provider = provider
        self._http_client = http_client

    def generate(
        self,
        instruction: str,
        *,
        open_windows: Sequence[str] | None = None,
        screen_elements: Sequence[str] | None = None,
    ) -> GeneratedScriptResult:
        provider = self._provider or create_provider(self.settings, client=self._http_client)
        user_prompt = build_user_prompt(
            instruction, open_windows=open_windows, screen_elements=screen_elements
        )
        resp = provider.generate(WINROBO_SYSTEM_PROMPT, user_prompt)
        code = extract_python_code(resp.content)
        ok, err = validate_python_syntax(code)
        return GeneratedScriptResult(
            code=code,
            raw_response=resp.content,
            provider=resp.provider,
            model=resp.model,
            is_valid=ok,
            syntax_error=err,
        )
