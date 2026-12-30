"""Generates clean, AST-validated WinRobo Python scripts from recorded events."""

from __future__ import annotations

import ast
from typing import Sequence

from winrobo.core.errors import ScriptValidationError
from winrobo.recorder.coalescer import coalesce_events
from winrobo.recorder.hook import RecordedEvent


def generate_winrobo_script(
    events: Sequence[RecordedEvent],
    *,
    insert_sleeps: bool = False,
    min_sleep_seconds: float = 1.0,
) -> str:
    """Convert recorded user actions into an executable WinRobo Python script."""
    actions = coalesce_events(
        events,
        insert_sleeps=insert_sleeps,
        min_sleep_seconds=min_sleep_seconds,
    )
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
        if act.kind == "sleep":
            lines.append(f"wr.sleep({act.sleep_seconds})")
            continue

        if act.window_title and act.window_title != current_window:
            lines.append(f"win = wr.window({act.window_title!r})")
            current_window = act.window_title

        prefix = "win" if current_window else "wr"
        ctype = act.control_type.strip()
        if act.kind == "click" and act.target and prefix == "win" and act.mode != "vision":
            if ctype.lower() == "tabitem":
                lines.append(f"win.select_tab({act.target!r})")
                continue
            if ctype.lower() == "checkbox":
                lines.append(f"win.toggle({act.target!r})")
                continue
            if ctype.lower() == "button":
                lines.append(f"win.click({act.target!r}, control_type='Button')")
                continue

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
        elif act.kind == "scroll":
            if prefix == "win":
                lines.append(f"win.scroll({act.scroll_clicks})")
            else:
                lines.append(f"wr.get_default_robot().input_driver.scroll({act.scroll_clicks})")
        elif act.kind == "drag" and act.coords is not None and act.end_coords is not None:
            if prefix == "win":
                lines.append(f"win.drag({act.coords!r}, {act.end_coords!r})")
            else:
                lines.append(
                    f"wr.get_default_robot().input_driver.drag({act.coords[0]}, {act.coords[1]}, {act.end_coords[0]}, {act.end_coords[1]})"
                )

    code = "\n".join(lines) + "\n"
    try:
        ast.parse(code)
    except SyntaxError as exc:
        raise ScriptValidationError(f"Generated code has syntax error: {exc}") from exc
    return code
