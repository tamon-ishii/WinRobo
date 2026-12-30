"""Coalesces raw recorded events into clean high-level automation actions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Sequence

from winrobo.recorder.hook import RecordedEvent


@dataclass(frozen=True)
class CoalescedAction:
    kind: Literal["click", "double_click", "right_click", "type_text", "press", "scroll", "drag", "sleep"]
    window_title: str = ""
    target: str | None = None
    control_type: str = ""
    coords: tuple[int, int] | None = None
    end_coords: tuple[int, int] | None = None
    text: str = ""
    key: str = ""
    mode: str = "auto"
    scroll_clicks: int = 0
    sleep_seconds: float = 0.0


def coalesce_events(
    events: Sequence[RecordedEvent],
    *,
    insert_sleeps: bool = False,
    min_sleep_seconds: float = 1.0,
) -> list[CoalescedAction]:
    """Merge consecutive typed characters, scrolls, and double-clicks into clean high-level actions."""
    actions: list[CoalescedAction] = []
    i = 0
    n = len(events)
    last_ts: float | None = None

    def _maybe_insert_sleep(ts: float) -> None:
        nonlocal last_ts
        if insert_sleeps and last_ts is not None:
            gap = ts - last_ts
            if gap >= min_sleep_seconds:
                actions.append(CoalescedAction(kind="sleep", sleep_seconds=round(gap, 2)))
        last_ts = ts

    while i < n:
        ev = events[i]
        _maybe_insert_sleep(ev.timestamp)

        if ev.kind == "char":
            chars = [ev.key]
            j = i + 1
            while j < n and events[j].kind == "char":
                chars.append(events[j].key)
                last_ts = events[j].timestamp
                j += 1
            actions.append(CoalescedAction(kind="type_text", text="".join(chars)))
            i = j
            continue

        if ev.kind == "key":
            actions.append(CoalescedAction(kind="press", key=ev.key))
            i += 1
            continue

        if ev.kind == "scroll":
            total_clicks = ev.scroll_clicks
            j = i + 1
            while (
                j < n
                and events[j].kind == "scroll"
                and events[j].window_title == ev.window_title
                and (events[j].timestamp - events[j - 1].timestamp) <= 0.6
            ):
                total_clicks += events[j].scroll_clicks
                last_ts = events[j].timestamp
                j += 1
            if total_clicks != 0:
                actions.append(
                    CoalescedAction(
                        kind="scroll",
                        window_title=ev.window_title,
                        scroll_clicks=total_clicks,
                    )
                )
            i = j
            continue

        if ev.kind == "drag":
            actions.append(
                CoalescedAction(
                    kind="drag",
                    window_title=ev.window_title,
                    coords=(ev.abs_x, ev.abs_y),
                    end_coords=(ev.end_x, ev.end_y),
                )
            )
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
                    last_ts = nxt.timestamp
            target = ev.element_name or ev.vision_label or None
            mode = "vision" if (not ev.element_name and ev.vision_label) else "auto"
            coords = (ev.abs_x, ev.abs_y)
            actions.append(
                CoalescedAction(
                    kind="double_click" if is_double else "click",
                    window_title=ev.window_title,
                    target=target,
                    control_type=ev.control_type,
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
                    control_type=ev.control_type,
                    coords=(ev.abs_x, ev.abs_y),
                    mode=mode,
                )
            )
            i += 1
            continue

        i += 1

    return actions
