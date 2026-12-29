"""Coalesces raw recorded events into clean high-level automation actions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Sequence

from winrobo.recorder.hook import RecordedEvent


@dataclass(frozen=True)
class CoalescedAction:
    kind: Literal["click", "double_click", "right_click", "type_text", "press"]
    window_title: str = ""
    target: str | None = None
    coords: tuple[int, int] | None = None
    text: str = ""
    key: str = ""
    mode: str = "auto"


def coalesce_events(events: Sequence[RecordedEvent]) -> list[CoalescedAction]:
    """Merge consecutive typed characters and double-clicks into clean high-level actions."""
    actions: list[CoalescedAction] = []
    i = 0
    n = len(events)

    while i < n:
        ev = events[i]
        if ev.kind == "char":
            chars = [ev.key]
            j = i + 1
            while j < n and events[j].kind == "char":
                chars.append(events[j].key)
                j += 1
            actions.append(CoalescedAction(kind="type_text", text="".join(chars)))
            i = j
            continue

        if ev.kind == "key":
            actions.append(CoalescedAction(kind="press", key=ev.key))
            i += 1
            continue

        if ev.kind == "click":
            # Detect double click within 400ms and 4px
            is_double = False
            if i + 1 < n:
                nxt = events[i + 1]
                if (
                    nxt.kind == "click"
                    and (nxt.timestamp - ev.timestamp) <= 0.4
                    and abs(nxt.abs_x - ev.abs_x) <= 4
                    and abs(nxt.abs_y - ev.abs_y) <= 4
                ):
                    is_double = True
            target = ev.element_name or ev.vision_label or None
            mode = "vision" if (not ev.element_name and ev.vision_label) else "auto"
            coords = (ev.abs_x, ev.abs_y)
            actions.append(
                CoalescedAction(
                    kind="double_click" if is_double else "click",
                    window_title=ev.window_title,
                    target=target,
                    coords=coords,
                    mode=mode,
                )
            )
            i += 2 if is_double else 1
            continue

        if ev.kind == "right_click":
            target = ev.element_name or ev.vision_label or None
            mode = "vision" if (not ev.element_name and ev.vision_label) else "auto"
            actions.append(
                CoalescedAction(
                    kind="right_click",
                    window_title=ev.window_title,
                    target=target,
                    coords=(ev.abs_x, ev.abs_y),
                    mode=mode,
                )
            )
            i += 1
            continue

        i += 1

    return actions
