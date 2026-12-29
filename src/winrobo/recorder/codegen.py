"""Generates clean, AST-validated WinRobo Python scripts from recorded events."""

from __future__ import annotations

import ast
from typing import Sequence

from winrobo.core.errors import ScriptValidationError
from winrobo.recorder.coalescer import coalesce_events
from winrobo.recorder.hook import RecordedEvent


def generate_winrobo_script(events: Sequence[RecordedEvent]) -> str:
    """Convert recorded user actions into an executable WinRobo Python script."""
    actions = coalesce_events(events)
    lines: list[str] = [
        '"""Recorded WinRobo automation script."""',
        "",
        "import winrobo as wr",
        "",
    ]

    if not actions:
        lines.append("# No actions were recorded.")
        code = "\n".join(lines) + "\n"
        ast.parse(code)
        return code

    current_window: str | None = None
    for act in actions:
        if act.window_title and act.window_title != current_window:
            lines.append(f"win = wr.window({act.window_title!r})")
            current_window = act.window_title

        prefix = "win" if current_window else "wr"
        if act.kind in ("click", "double_click", "right_click"):
            if act.target:
                if act.mode == "vision":
                    lines.append(f"{prefix}.{act.kind}({act.target!r}, mode='vision')")
                else:
                    lines.append(f"{prefix}.{act.kind}({act.target!r})")
            elif act.coords is not None:
                lines.append(f"{prefix}.{act.kind}({act.coords!r})")
        elif act.kind == "type_text":
            lines.append(f"{prefix}.type_text({act.text!r})")
        elif act.kind == "press":
            lines.append(f"{prefix}.press({act.key!r})")

    code = "\n".join(lines) + "\n"
    try:
        ast.parse(code)
    except SyntaxError as exc:
        raise ScriptValidationError(f"Generated code has syntax error: {exc}") from exc
    return code
