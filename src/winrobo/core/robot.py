"""Simple high-level WinRobo automation facade unifying pywinauto and ONNX OmniParser."""

from __future__ import annotations

import re
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from winrobo.config.settings import AppSettings, SettingsManager
from winrobo.core.errors import ElementNotFoundError, ExecutionCancelledError
from winrobo.core.failsafe import is_cursor_in_failsafe_corner
from winrobo.core.input_driver import InputDriver
from winrobo.core.native_backend import NativeWindowRef, PywinautoBackend
from winrobo.core.resolver import DetectionMode, HybridElementResolver, ResolvedElement
from winrobo.vision.model_manager import OnnxModelManager
from winrobo.vision.pipeline import OmniParserOnnxPipeline


@dataclass(frozen=True)
class StepLog:
    timestamp: str
    action: str
    target: str
    backend: str
    duration_ms: int
    success: bool
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class Window:
    """Represents a target Windows application window with simple automation methods."""

    def __init__(self, robot: Robot, ref: NativeWindowRef) -> None:
        self._robot = robot
        self._ref = ref

    @property
    def title(self) -> str:
        return self._ref.title

    @property
    def hwnd(self) -> int:
        return self._ref.hwnd

    def focus(self) -> Window:
        self._robot._check_cancelled()
        self._robot.native_backend.focus(self._ref)
        return self

    def close(self) -> None:
        self._robot._check_cancelled()
        self._robot.native_backend.close(self._ref)

    def maximize(self) -> Window:
        self._robot._check_cancelled()
        self._robot.native_backend.maximize(self._ref)
        return self

    def minimize(self) -> Window:
        self._robot._check_cancelled()
        self._robot.native_backend.minimize(self._ref)
        return self

    def restore(self) -> Window:
        self._robot._check_cancelled()
        self._robot.native_backend.restore(self._ref)
        return self

    def move_resize(self, x: int, y: int, width: int, height: int) -> Window:
        self._robot._check_cancelled()
        self._robot.native_backend.move_resize(self._ref, x, y, width, height)
        return self

    def click(
        self,
        target: str | tuple[int, int],
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
        control_type: str | None = None,
        retries: int = 1,
        verify_appear: str | None = None,
        verify_gone: str | None = None,
    ) -> ResolvedElement | None:
        attempts = max(1, int(retries))
        last_res: ResolvedElement | None = None
        for attempt in range(1, attempts + 1):
            last_res = self._robot._perform_pointer(
                self._ref, "click", target, mode=mode, timeout=timeout, control_type=control_type
            )
            if verify_appear is None and verify_gone is None:
                return last_res
            ok = True
            if verify_appear is not None and not self.exists(verify_appear, timeout=1.5):
                ok = False
            if verify_gone is not None and self.exists(verify_gone, timeout=0.5):
                ok = False
            if ok:
                return last_res
            if attempt < attempts:
                self.focus()
                self._robot.sleep(0.25)
        raise ElementNotFoundError(
            f"Click on {target!r} did not satisfy post-condition "
            f"(verify_appear={verify_appear!r}, verify_gone={verify_gone!r}) after {attempts} attempts"
        )

    def double_click(
        self,
        target: str | tuple[int, int],
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
        control_type: str | None = None,
    ) -> ResolvedElement | None:
        return self._robot._perform_pointer(
            self._ref,
            "double_click",
            target,
            mode=mode,
            timeout=timeout,
            control_type=control_type,
        )

    def right_click(
        self,
        target: str | tuple[int, int],
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
        control_type: str | None = None,
    ) -> ResolvedElement | None:
        return self._robot._perform_pointer(
            self._ref,
            "right_click",
            target,
            mode=mode,
            timeout=timeout,
            control_type=control_type,
        )

    def type_text(
        self,
        text: str,
        target: str | tuple[int, int] | None = None,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
        clear: bool = False,
    ) -> None:
        self._robot._check_cancelled()
        if target is not None:
            self.click(target, mode=mode, timeout=timeout)
            time.sleep(0.05)
        else:
            self.focus()
        if clear:
            self._robot.input_driver.press("ctrl+a")
            self._robot.input_driver.press("backspace")
        start = time.monotonic()
        self._robot.input_driver.type_text(text)
        self._robot._emit_step(
            action="type_text",
            target=str(target or self.title),
            backend="input",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"len={len(text)}",
        )

    def press(self, key_combo: str) -> None:
        self._robot._check_cancelled()
        self.focus()
        start = time.monotonic()
        self._robot.input_driver.press(key_combo)
        self._robot._emit_step(
            action="press",
            target=key_combo,
            backend="input",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
        )

    def wait_for(
        self,
        target: str,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 10.0,
        control_type: str | None = None,
    ) -> ResolvedElement:
        self._robot._check_cancelled()
        start = time.monotonic()
        try:
            resolved = self._robot.resolver.resolve(
                self._ref,
                target,
                mode=mode,
                timeout=timeout,
                control_type=control_type,
                cancel_check=self._robot.is_cancelled,
            )
            self._robot._emit_step(
                action="wait_for",
                target=target,
                backend=resolved.backend,
                duration_ms=int((time.monotonic() - start) * 1000),
                success=True,
                detail=resolved.detail,
            )
            return resolved
        except Exception as exc:
            self._robot._emit_step(
                action="wait_for",
                target=target,
                backend=mode,
                duration_ms=int((time.monotonic() - start) * 1000),
                success=False,
                detail=str(exc),
            )
            raise

    def exists(
        self,
        target: str,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 1.0,
        control_type: str | None = None,
    ) -> bool:
        try:
            self.wait_for(target, mode=mode, timeout=timeout, control_type=control_type)
            return True
        except ElementNotFoundError:
            return False

    def wait_until_gone(
        self,
        target: str,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 10.0,
        poll_interval: float = 0.25,
    ) -> None:
        """Wait until the target element disappears from the window."""
        deadline = time.monotonic() + max(0.0, timeout)
        while True:
            self._robot._check_cancelled()
            if not self.exists(target, mode=mode, timeout=0.05):
                return
            if time.monotonic() >= deadline:
                raise ElementNotFoundError(f"Element {target!r} remained visible after {timeout}s")
            time.sleep(poll_interval)

    def wait_for_any(
        self,
        targets: Sequence[str],
        *,
        mode: DetectionMode = "auto",
        timeout: float = 10.0,
        control_type: str | None = None,
        poll_interval: float = 0.2,
    ) -> tuple[str, ResolvedElement]:
        """Wait until any one of `targets` appears and return (matched_target, ResolvedElement)."""
        items = [str(t) for t in targets if str(t).strip()]
        if not items:
            raise ValueError("targets must not be empty")
        start = time.monotonic()
        deadline = start + max(0.0, timeout)
        while True:
            self._robot._check_cancelled()
            for tgt in items:
                try:
                    resolved = self._robot.resolver.resolve(
                        self._ref,
                        tgt,
                        mode=mode,
                        timeout=0.0,
                        control_type=control_type,
                        cancel_check=self._robot.is_cancelled,
                    )
                    self._robot._emit_step(
                        action="wait_for_any",
                        target=tgt,
                        backend=resolved.backend,
                        duration_ms=int((time.monotonic() - start) * 1000),
                        success=True,
                        detail=f"matched={tgt!r}",
                    )
                    return (tgt, resolved)
                except ElementNotFoundError:
                    continue
            if time.monotonic() >= deadline:
                raise ElementNotFoundError(
                    f"None of {items!r} appeared within {timeout}s (mode={mode})"
                )
            time.sleep(min(poll_interval, max(0.01, deadline - time.monotonic())))

    def find_image(
        self,
        template_path: str | Path,
        *,
        threshold: float = 0.85,
        timeout: float = 5.0,
        poll_interval: float = 0.2,
    ) -> ResolvedElement:
        """Locate a template image inside this window via OpenCV template matching."""
        from winrobo.vision.template_match import find_template

        start = time.monotonic()
        deadline = start + max(0.0, timeout)
        while True:
            self._robot._check_cancelled()
            shot = self._robot.resolver._capture_fn(self._ref)
            vis = find_template(shot.image, template_path, threshold=threshold, offset=shot.offset)
            if vis is not None:
                res = ResolvedElement(
                    label=vis.label,
                    backend="vision",
                    bbox=vis.bbox,
                    center=vis.center,
                    confidence=vis.confidence,
                    detail=f"template:{vis.confidence:.3f}",
                )
                self._robot._emit_step(
                    action="find_image",
                    target=str(template_path),
                    backend="vision",
                    duration_ms=int((time.monotonic() - start) * 1000),
                    success=True,
                    detail=res.detail,
                )
                return res
            if time.monotonic() >= deadline:
                raise ElementNotFoundError(
                    f"Template image {template_path!r} not found (threshold={threshold}, timeout={timeout}s)"
                )
            time.sleep(min(poll_interval, max(0.01, deadline - time.monotonic())))

    def wait_for_image(
        self,
        template_path: str | Path,
        *,
        threshold: float = 0.85,
        timeout: float = 10.0,
    ) -> ResolvedElement:
        """Wait until a template image appears inside this window."""
        return self.find_image(template_path, threshold=threshold, timeout=timeout)

    def click_image(
        self,
        template_path: str | Path,
        *,
        threshold: float = 0.85,
        timeout: float = 5.0,
    ) -> ResolvedElement:
        """Find a template image inside this window and click its center."""
        start = time.monotonic()
        res = self.find_image(template_path, threshold=threshold, timeout=timeout)
        cx, cy = res.center
        self._robot.input_driver.click(cx, cy)
        self._robot._emit_step(
            action="click_image",
            target=str(template_path),
            backend="vision",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"{res.detail} @ ({cx},{cy})",
        )
        return res

    def paste(
        self,
        text: str,
        target: str | tuple[int, int] | None = None,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
        clear: bool = False,
        restore_clipboard: bool = True,
    ) -> None:
        """Paste text via Windows clipboard (fast and reliable for multi-line / Japanese text)."""
        self._robot._check_cancelled()
        if target is not None:
            self.click(target, mode=mode, timeout=timeout)
            time.sleep(0.05)
        else:
            self.focus()
        if clear:
            self._robot.input_driver.press("ctrl+a")
            self._robot.input_driver.press("backspace")
        start = time.monotonic()
        prev_clip: str | None = None
        if restore_clipboard:
            try:
                prev_clip = self._robot.input_driver.clipboard_get()
            except Exception:
                prev_clip = None
        try:
            self._robot.input_driver.clipboard_set(text)
            time.sleep(0.02)
            self._robot.input_driver.press("ctrl+v")
            if restore_clipboard and prev_clip is not None:
                time.sleep(0.05)
        finally:
            if restore_clipboard and prev_clip is not None:
                try:
                    self._robot.input_driver.clipboard_set(prev_clip)
                except Exception:
                    pass
        self._robot._emit_step(
            action="paste",
            target=str(target or self.title),
            backend="clipboard",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"len={len(text)}",
        )

    def scroll(
        self,
        clicks: int,
        target: str | tuple[int, int] | None = None,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
    ) -> None:
        """Scroll vertically (positive=up, negative=down) at target or window center."""
        self._robot._check_cancelled()
        start = time.monotonic()
        x: int | None = None
        y: int | None = None
        if isinstance(target, tuple):
            x, y = int(target[0]), int(target[1])
        elif isinstance(target, str):
            res = self._robot.resolver.resolve(
                self._ref, target, mode=mode, timeout=timeout, cancel_check=self._robot.is_cancelled
            )
            x, y = res.center
        self._robot.input_driver.scroll(clicks, x=x, y=y)
        self._robot._emit_step(
            action="scroll",
            target=str(target or self.title),
            backend="input",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"clicks={clicks}",
        )

    def hscroll(
        self,
        clicks: int,
        target: str | tuple[int, int] | None = None,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
    ) -> None:
        """Scroll horizontally (positive=right, negative=left) at target or current cursor."""
        self._robot._check_cancelled()
        start = time.monotonic()
        x: int | None = None
        y: int | None = None
        if isinstance(target, tuple):
            x, y = int(target[0]), int(target[1])
        elif isinstance(target, str):
            res = self._robot.resolver.resolve(
                self._ref, target, mode=mode, timeout=timeout, cancel_check=self._robot.is_cancelled
            )
            x, y = res.center
        self._robot.input_driver.hscroll(clicks, x=x, y=y)
        self._robot._emit_step(
            action="hscroll",
            target=str(target or self.title),
            backend="input",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"clicks={clicks}",
        )

    def scroll_until_visible(
        self,
        target: str,
        *,
        clicks: int = -3,
        max_scrolls: int = 10,
        mode: DetectionMode = "auto",
        control_type: str | None = None,
        scroll_target: str | tuple[int, int] | None = None,
    ) -> ResolvedElement:
        """Scroll repeatedly until `target` becomes visible and return the resolved element."""
        self._robot._check_cancelled()
        for step_idx in range(max(0, int(max_scrolls)) + 1):
            self._robot._check_cancelled()
            try:
                return self.wait_for(target, mode=mode, timeout=0.25, control_type=control_type)
            except ElementNotFoundError:
                if step_idx >= max_scrolls:
                    raise
                self.scroll(clicks, target=scroll_target, mode=mode, timeout=1.0)
                self._robot.sleep(0.15)
        raise ElementNotFoundError(f"Element {target!r} not found after {max_scrolls} scrolls")

    def drag(
        self,
        source: str | tuple[int, int],
        destination: str | tuple[int, int],
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
        duration: float = 0.25,
    ) -> None:
        """Drag from source element/coords to destination element/coords."""
        self._robot._check_cancelled()
        start = time.monotonic()
        if isinstance(source, tuple):
            x1, y1 = int(source[0]), int(source[1])
        else:
            r1 = self._robot.resolver.resolve(
                self._ref, source, mode=mode, timeout=timeout, cancel_check=self._robot.is_cancelled
            )
            x1, y1 = r1.center
        if isinstance(destination, tuple):
            x2, y2 = int(destination[0]), int(destination[1])
        else:
            r2 = self._robot.resolver.resolve(
                self._ref, destination, mode=mode, timeout=timeout, cancel_check=self._robot.is_cancelled
            )
            x2, y2 = r2.center
        self._robot.input_driver.drag(x1, y1, x2, y2, duration=duration)
        self._robot._emit_step(
            action="drag",
            target=f"{source}->{destination}",
            backend="input",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"({x1},{y1})->({x2},{y2})",
        )

    def ui_map(
        self,
        *,
        control_type: str | None = None,
        include_unnamed: bool = False,
        max_elements: int = 500,
    ) -> list[dict[str, Any]]:
        """Return a structured UIA element map (name, control_type, automation_id, bbox, center, enabled)."""
        self._robot._check_cancelled()
        start = time.monotonic()
        elems = self._robot.native_backend.list_elements(
            self._ref,
            control_type=control_type,
            include_unnamed=include_unnamed,
            max_elements=max_elements,
        )
        items = [e.to_dict() for e in elems]
        self._robot._emit_step(
            action="ui_map",
            target=control_type or self.title,
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"count={len(items)}",
        )
        return items

    def list_buttons(self) -> list[dict[str, Any]]:
        """Return all visible UIA Button elements in this window."""
        return self.ui_map(control_type="Button")

    def select(
        self,
        target: str | tuple[int, int],
        option: str | int,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
    ) -> ResolvedElement | None:
        """Select an option from a ComboBox / dropdown (native UIA select -> expand+ListItem -> vision fallback)."""
        self._robot._check_cancelled()
        start = time.monotonic()

        # 1. Try native UIA ComboBox direct select() first
        if mode in ("auto", "native") and isinstance(target, str):
            combo_match = self._robot.native_backend.find_element(
                self._ref, target, control_type="ComboBox"
            ) or self._robot.native_backend.find_element(self._ref, target)
            if combo_match is not None:
                if self._robot.native_backend.select_option(combo_match, option):
                    res = ResolvedElement(
                        label=str(option),
                        backend="native",
                        bbox=combo_match.bbox,
                        center=combo_match.center,
                        confidence=1.0,
                        native_wrapper=combo_match.wrapper,
                        detail=f"combobox:select({option!r})",
                    )
                    self._robot._emit_step(
                        action="select",
                        target=f"{target} -> {option}",
                        backend="native",
                        duration_ms=int((time.monotonic() - start) * 1000),
                        success=True,
                        detail=res.detail,
                    )
                    return res

                # Fallback 1b: expand combo (or click its center) then click the ListItem
                expanded = self._robot.native_backend.expand_element(combo_match)
                if not expanded:
                    cx, cy = combo_match.center
                    self._robot.input_driver.click(cx, cy)
                self._robot.sleep(0.15)

                if isinstance(option, str):
                    opt_match = self._robot.native_backend.find_element(
                        self._ref, option, control_type="ListItem"
                    ) or self._robot.native_backend.find_element(
                        self._ref, option, control_type="MenuItem"
                    ) or self._robot.native_backend.find_element(self._ref, option)
                    if opt_match is not None:
                        ox, oy = opt_match.center
                        self._robot.input_driver.click(ox, oy)
                        res = ResolvedElement(
                            label=opt_match.label,
                            backend="native",
                            bbox=opt_match.bbox,
                            center=opt_match.center,
                            confidence=1.0,
                            native_wrapper=opt_match.wrapper,
                            detail=f"combobox:item({opt_match.control_type})",
                        )
                        self._robot._emit_step(
                            action="select",
                            target=f"{target} -> {option}",
                            backend="native",
                            duration_ms=int((time.monotonic() - start) * 1000),
                            success=True,
                            detail=res.detail,
                        )
                        return res
                    if mode == "auto":
                        # Dropdown popup may be drawn on Canvas or in a separate top-level popup
                        vis = self._robot.click(option, mode="vision", timeout=max(1.0, timeout))
                        self._robot._emit_step(
                            action="select",
                            target=f"{target} -> {option}",
                            backend="vision",
                            duration_ms=int((time.monotonic() - start) * 1000),
                            success=True,
                            detail="combobox:vision_item",
                        )
                        return vis
                raise ElementNotFoundError(
                    f"Option {option!r} not found in ComboBox {target!r} (mode={mode})"
                )
            if mode == "native":
                raise ElementNotFoundError(
                    f"ComboBox {target!r} not found (mode=native, timeout={timeout}s)"
                )

        # 2. Coordinate or vision fallback: click target to open dropdown, then click option on screen
        self.click(target, mode=mode, timeout=timeout)
        self._robot.sleep(0.15)
        if isinstance(option, int):
            for _ in range(max(0, option)):
                self._robot.input_driver.press("down")
            self._robot.input_driver.press("enter")
            self._robot._emit_step(
                action="select",
                target=f"{target} -> #{option}",
                backend="input",
                duration_ms=int((time.monotonic() - start) * 1000),
                success=True,
            )
            return None

        vis_mode: DetectionMode = "vision" if mode == "vision" else "auto"
        res = self._robot.click(option, mode=vis_mode, timeout=timeout)
        self._robot._emit_step(
            action="select",
            target=f"{target} -> {option}",
            backend=res.backend if res else "vision",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail="dropdown:click_option",
        )
        return res

    def set_checked(
        self,
        target: str,
        checked: bool = True,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
    ) -> bool:
        """Ensure a CheckBox is checked (True) or unchecked (False), avoiding redundant toggles when UIA state is readable."""
        self._robot._check_cancelled()
        start = time.monotonic()
        desired = bool(checked)

        if mode in ("auto", "native"):
            cb_match = self._robot.native_backend.find_element(
                self._ref, target, control_type="CheckBox"
            ) or self._robot.native_backend.find_element(self._ref, target)
            if cb_match is not None:
                cur_state = self._robot.native_backend.get_toggle_state(cb_match)
                if cur_state is not None and cur_state == desired:
                    self._robot._emit_step(
                        action="set_checked",
                        target=target,
                        backend="native",
                        duration_ms=int((time.monotonic() - start) * 1000),
                        success=True,
                        detail=f"already_{'checked' if desired else 'unchecked'}",
                    )
                    return desired
                cx, cy = cb_match.center
                self._robot.input_driver.click(cx, cy)
                self._robot._emit_step(
                    action="set_checked",
                    target=target,
                    backend="native",
                    duration_ms=int((time.monotonic() - start) * 1000),
                    success=True,
                    detail=f"toggled_to_{'checked' if desired else 'unchecked'}",
                )
                return desired
            if mode == "native":
                raise ElementNotFoundError(
                    f"CheckBox {target!r} not found (mode=native, timeout={timeout}s)"
                )

        self.click(target, mode=mode, timeout=timeout)
        self._robot._emit_step(
            action="set_checked",
            target=target,
            backend="vision",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"clicked_for_{'checked' if desired else 'unchecked'}",
        )
        return desired

    def is_checked(
        self,
        target: str,
        *,
        control_type: str | None = None,
        timeout: float = 5.0,
    ) -> bool:
        """Read the ON/OFF (checked/selected) state of a CheckBox, ToggleButton, or RadioButton via UIA."""
        self._robot._check_cancelled()
        start = time.monotonic()
        deadline = time.monotonic() + max(0.0, timeout)
        match = None
        while True:
            self._robot._check_cancelled()
            if control_type:
                match = self._robot.native_backend.find_element(
                    self._ref, target, control_type=control_type
                )
            else:
                match = (
                    self._robot.native_backend.find_element(
                        self._ref, target, control_type="CheckBox"
                    )
                    or self._robot.native_backend.find_element(
                        self._ref, target, control_type="RadioButton"
                    )
                    or self._robot.native_backend.find_element(self._ref, target)
                )
            if match is not None:
                break
            if time.monotonic() >= deadline:
                raise ElementNotFoundError(
                    f"Toggle/CheckBox {target!r} not found (mode=native, timeout={timeout}s)"
                )
            time.sleep(0.15)

        state = self._robot.native_backend.get_toggle_state(match)
        if state is None:
            raise ElementNotFoundError(
                f"Element {target!r} does not expose a readable toggle/selection state"
            )
        self._robot._emit_step(
            action="is_checked",
            target=target,
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"checked={state}",
        )
        return state

    def toggle(
        self,
        target: str,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
    ) -> bool | None:
        """Flip a CheckBox or ToggleButton state. Returns the new bool state if UIA state is readable."""
        self._robot._check_cancelled()
        start = time.monotonic()
        if mode in ("auto", "native"):
            match = self._robot.native_backend.find_element(
                self._ref, target, control_type="CheckBox"
            ) or self._robot.native_backend.find_element(self._ref, target)
            if match is not None:
                prev = self._robot.native_backend.get_toggle_state(match)
                cx, cy = match.center
                self._robot.input_driver.click(cx, cy)
                new_state = (not prev) if prev is not None else None
                self._robot._emit_step(
                    action="toggle",
                    target=target,
                    backend="native",
                    duration_ms=int((time.monotonic() - start) * 1000),
                    success=True,
                    detail=f"new_state={new_state}",
                )
                return new_state
            if mode == "native":
                raise ElementNotFoundError(
                    f"Toggle/CheckBox {target!r} not found (mode=native, timeout={timeout}s)"
                )

        self.click(target, mode=mode, timeout=timeout)
        self._robot._emit_step(
            action="toggle",
            target=target,
            backend="vision",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail="clicked",
        )
        return None

    def get_value(
        self,
        target: str,
        *,
        control_type: str | None = None,
        timeout: float = 5.0,
    ) -> str:
        """Read the current value/selected text of a native UIA Edit, ComboBox, or Text element."""
        self._robot._check_cancelled()
        start = time.monotonic()
        resolved = self._robot.resolver.resolve(
            self._ref,
            target,
            mode="native",
            timeout=timeout,
            control_type=control_type,
            cancel_check=self._robot.is_cancelled,
        )
        from winrobo.core.native_backend import NativeElementMatch

        match = NativeElementMatch(
            label=resolved.label,
            control_type=control_type or "",
            bbox=resolved.bbox,
            wrapper=resolved.native_wrapper,
        )
        value = self._robot.native_backend.get_element_value(match)
        self._robot._emit_step(
            action="get_value",
            target=target,
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"len={len(value)}",
        )
        return value

    def select_tab(
        self,
        tab_name: str,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
    ) -> ResolvedElement | None:
        """Select a tab by name (prefers UIA TabItem, falls back to vision if mode='auto')."""
        return self.click(tab_name, mode=mode, timeout=timeout, control_type="TabItem")

    def menu_select(
        self,
        path: str | Sequence[str],
        *,
        separator: str = "->",
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
    ) -> None:
        """Click through a hierarchical menu path, e.g. 'ファイル->エクスポート->CSV'."""
        self._robot._check_cancelled()
        parts = (
            [p.strip() for p in path.split(separator) if p.strip()]
            if isinstance(path, str)
            else [str(p).strip() for p in path if str(p).strip()]
        )
        if not parts:
            raise ValueError("Menu path must not be empty")
        start = time.monotonic()
        self.focus()
        for idx, part in enumerate(parts):
            self._robot._check_cancelled()
            # First try MenuItem inside this window, then fallback to screen-level popup click
            clicked = False
            if mode in ("auto", "native"):
                m = self._robot.native_backend.find_element(
                    self._ref, part, control_type="MenuItem"
                ) or self._robot.native_backend.find_element(self._ref, part)
                if m is not None:
                    cx, cy = m.center
                    self._robot.input_driver.click(cx, cy)
                    clicked = True
            if not clicked:
                if mode == "native":
                    raise ElementNotFoundError(
                        f"MenuItem {part!r} not found in path {path!r} (mode=native)"
                    )
                self._robot.click(part, mode="vision" if mode == "vision" else "auto", timeout=timeout)
            if idx < len(parts) - 1:
                self._robot.sleep(0.15)
        self._robot._emit_step(
            action="menu_select",
            target=separator.join(parts),
            backend=mode,
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
        )

    def expand_tree(
        self,
        path: str | Sequence[str],
        *,
        separator: str = "->",
        click_leaf: bool = True,
        timeout: float = 5.0,
    ) -> ResolvedElement | None:
        """Expand intermediate TreeItems along a path (e.g. 'プロジェクト->src->main.py') and optionally click the leaf."""
        self._robot._check_cancelled()
        parts = (
            [p.strip() for p in path.split(separator) if p.strip()]
            if isinstance(path, str)
            else [str(p).strip() for p in path if str(p).strip()]
        )
        if not parts:
            raise ValueError("Tree path must not be empty")
        start = time.monotonic()
        last_res: ResolvedElement | None = None
        for idx, part in enumerate(parts):
            self._robot._check_cancelled()
            is_last = idx == len(parts) - 1
            match = self._robot.native_backend.find_element(
                self._ref, part, control_type="TreeItem"
            ) or self._robot.native_backend.find_element(self._ref, part)
            if match is None:
                raise ElementNotFoundError(f"TreeItem {part!r} not found (timeout={timeout}s)")
            last_res = ResolvedElement(
                label=match.label,
                backend="native",
                bbox=match.bbox,
                center=match.center,
                confidence=1.0,
                native_wrapper=match.wrapper,
                detail=f"pywinauto:{match.control_type}",
            )
            if not is_last:
                if not self._robot.native_backend.expand_element(match):
                    cx, cy = match.center
                    self._robot.input_driver.double_click(cx, cy)
                self._robot.sleep(0.15)
            elif click_leaf:
                cx, cy = match.center
                self._robot.input_driver.click(cx, cy)
        self._robot._emit_step(
            action="expand_tree",
            target=separator.join(parts),
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
        )
        return last_res

    def set_slider(
        self,
        target: str,
        value: float,
        *,
        timeout: float = 5.0,
    ) -> float:
        """Set a Slider or Spinner value via UIA RangeValuePattern (with text-input fallback for Spinners)."""
        self._robot._check_cancelled()
        start = time.monotonic()
        match = (
            self._robot.native_backend.find_element(self._ref, target, control_type="Slider")
            or self._robot.native_backend.find_element(self._ref, target, control_type="Spinner")
            or self._robot.native_backend.find_element(self._ref, target)
        )
        if match is None:
            raise ElementNotFoundError(f"Slider/Spinner {target!r} not found (timeout={timeout}s)")
        if not self._robot.native_backend.set_range_value(match, float(value)):
            # Fallback for editable SpinBox: click, select all, type numeric value, Enter
            cx, cy = match.center
            self._robot.input_driver.click(cx, cy)
            self._robot.input_driver.press("ctrl+a")
            self._robot.input_driver.type_text(str(value))
            self._robot.input_driver.press("enter")
        self._robot._emit_step(
            action="set_slider",
            target=f"{target}={value}",
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
        )
        return float(value)

    def get_slider(self, target: str, *, timeout: float = 5.0) -> float:
        """Read numeric value from a Slider or Spinner via UIA RangeValuePattern."""
        self._robot._check_cancelled()
        match = (
            self._robot.native_backend.find_element(self._ref, target, control_type="Slider")
            or self._robot.native_backend.find_element(self._ref, target, control_type="Spinner")
            or self._robot.native_backend.find_element(self._ref, target)
        )
        if match is None:
            raise ElementNotFoundError(f"Slider/Spinner {target!r} not found (timeout={timeout}s)")
        val = self._robot.native_backend.get_range_value(match)
        if val is None:
            raw = self._robot.native_backend.get_element_value(match)
            val = float(raw)
        return float(val)

    def read_table_cell(self, row: int, col: int, *, table: str | None = None) -> str:
        """Read text from cell (0-indexed row, col) of a UIA Table / DataGrid."""
        self._robot._check_cancelled()
        start = time.monotonic()
        cell = self._robot.native_backend.get_table_cell(self._ref, row, col, table_target=table)
        if cell is None:
            raise ElementNotFoundError(f"Table cell ({row}, {col}) not found (table={table!r})")
        val = self._robot.native_backend.get_element_value(cell)
        self._robot._emit_step(
            action="read_table_cell",
            target=f"({row},{col})",
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=val[:60],
        )
        return val

    def click_table_cell(self, row: int, col: int, *, table: str | None = None) -> ResolvedElement:
        """Click cell (0-indexed row, col) of a UIA Table / DataGrid."""
        self._robot._check_cancelled()
        start = time.monotonic()
        cell = self._robot.native_backend.get_table_cell(self._ref, row, col, table_target=table)
        if cell is None:
            raise ElementNotFoundError(f"Table cell ({row}, {col}) not found (table={table!r})")
        cx, cy = cell.center
        self._robot.input_driver.click(cx, cy)
        res = ResolvedElement(
            label=cell.label,
            backend="native",
            bbox=cell.bbox,
            center=cell.center,
            confidence=1.0,
            native_wrapper=cell.wrapper,
            detail=f"table:cell({row},{col})",
        )
        self._robot._emit_step(
            action="click_table_cell",
            target=f"({row},{col})",
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"{cell.label} @ ({cx},{cy})",
        )
        return res

    def read_texts(self) -> list[str]:
        """Extract all visible text strings from this window via local ONNX OCR."""
        self._robot._check_cancelled()
        start = time.monotonic()
        shot = self._robot.resolver._capture_fn(self._ref)
        boxes = self._robot.vision_pipeline._get_ocr().recognize(shot.image)
        texts = [b.text for b in boxes]
        self._robot._emit_step(
            action="read_texts",
            target=self.title,
            backend="vision",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"count={len(texts)}",
        )
        return texts

    def read_text(self, pattern: str | None = None, *, timeout: float = 5.0) -> str:
        """Read text from the window via local ONNX OCR, optionally matching a regex pattern."""
        deadline = time.monotonic() + max(0.0, timeout)
        regex = re.compile(pattern) if pattern else None
        while True:
            self._robot._check_cancelled()
            texts = self.read_texts()
            joined = "\n".join(texts)
            if regex is None:
                if joined.strip():
                    return joined
            else:
                m = regex.search(joined)
                if m:
                    return m.group(0)
            if time.monotonic() >= deadline:
                raise ElementNotFoundError(
                    f"OCR text matching {pattern!r} not found within {timeout}s (saw: {texts[:10]})"
                )
            time.sleep(0.25)

    def save_file_dialog(
        self,
        target_path: str | Path,
        *,
        dialog_title: str | None = None,
        timeout: float = 10.0,
    ) -> Path:
        """Interact with a Windows Save As / 名前を付けて保存 dialog to save to target_path."""
        self._robot._check_cancelled()
        start = time.monotonic()
        dest = Path(target_path).resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)

        # Locate the Save dialog (Japanese or English Windows standard titles, or custom)
        title_pattern = dialog_title or r"(名前を付けて保存|Save As|Save File|保存)"
        dlg_ref = self._robot.native_backend.find_window(
            title_pattern, timeout=timeout, regex=True, parent=self._ref
        )
        dlg = Window(self._robot, dlg_ref)
        dlg.focus()
        time.sleep(0.15)

        # Locate filename edit box (Win32 Common File Dialog uses automation_id "1001" or "File name:" / "ファイル名(N):")
        edit_matched = False
        for candidate in ("1001", "ファイル名(N):", "ファイル名", "File name:", "File name"):
            elem = self._robot.native_backend.find_element(
                dlg._ref, candidate, control_type="Edit"
            )
            if elem is not None:
                cx, cy = elem.center
                self._robot.input_driver.click(cx, cy)
                time.sleep(0.05)
                edit_matched = True
                break

        if not edit_matched:
            # Fallback: Alt+N focuses filename box in standard Windows file dialogs
            self._robot.input_driver.press("alt+n")
            time.sleep(0.08)

        self._robot.input_driver.press("ctrl+a")
        time.sleep(0.03)
        self._robot.input_driver.clipboard_set(str(dest))
        time.sleep(0.03)
        self._robot.input_driver.press("ctrl+v")
        time.sleep(0.08)

        # Click Save / 保存 button or press Enter
        saved_btn = False
        for btn_label in ("1", "保存(S)", "保存", "Save"):
            btn = self._robot.native_backend.find_element(
                dlg._ref, btn_label, control_type="Button"
            )
            if btn is not None:
                bx, by = btn.center
                self._robot.input_driver.click(bx, by)
                saved_btn = True
                break
        if not saved_btn:
            self._robot.input_driver.press("enter")

        # Wait until the file appears on disk
        deadline = time.monotonic() + max(2.0, timeout)
        while not dest.is_file() and time.monotonic() < deadline:
            self._robot._check_cancelled()
            time.sleep(0.1)

        self._robot._emit_step(
            action="save_file_dialog",
            target=str(dest),
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=dest.is_file(),
            detail=f"dialog={dlg.title}",
        )
        if not dest.is_file():
            raise ElementNotFoundError(f"Save dialog did not produce file: {dest}")
        return dest

    def open_file_dialog(
        self,
        target_path: str | Path,
        *,
        dialog_title: str | None = None,
        timeout: float = 10.0,
        restore_clipboard: bool = True,
    ) -> Path:
        """Interact with a Windows Open / ファイルを開く dialog to select target_path."""
        self._robot._check_cancelled()
        start = time.monotonic()
        src = Path(target_path).resolve()

        title_pattern = dialog_title or r"(開く|ファイルを開く|Open|Select File)"
        dlg_ref = self._robot.native_backend.find_window(
            title_pattern, timeout=timeout, regex=True, parent=self._ref
        )
        dlg = Window(self._robot, dlg_ref)
        dlg.focus()
        time.sleep(0.15)

        edit_matched = False
        for candidate in ("1148", "1001", "ファイル名(N):", "ファイル名", "File name:", "File name"):
            elem = self._robot.native_backend.find_element(
                dlg._ref, candidate, control_type="Edit"
            )
            if elem is not None:
                cx, cy = elem.center
                self._robot.input_driver.click(cx, cy)
                time.sleep(0.05)
                edit_matched = True
                break

        if not edit_matched:
            self._robot.input_driver.press("alt+n")
            time.sleep(0.08)

        prev_clip: str | None = None
        if restore_clipboard:
            try:
                prev_clip = self._robot.input_driver.clipboard_get()
            except Exception:
                prev_clip = None

        try:
            self._robot.input_driver.press("ctrl+a")
            time.sleep(0.03)
            self._robot.input_driver.clipboard_set(str(src))
            time.sleep(0.03)
            self._robot.input_driver.press("ctrl+v")
            time.sleep(0.08)
        finally:
            if restore_clipboard and prev_clip is not None:
                try:
                    self._robot.input_driver.clipboard_set(prev_clip)
                except Exception:
                    pass

        opened_btn = False
        for btn_label in ("1", "開く(O)", "開く", "Open"):
            btn = self._robot.native_backend.find_element(
                dlg._ref, btn_label, control_type="Button"
            )
            if btn is not None:
                bx, by = btn.center
                self._robot.input_driver.click(bx, by)
                opened_btn = True
                break
        if not opened_btn:
            self._robot.input_driver.press("enter")

        self._robot._emit_step(
            action="open_file_dialog",
            target=str(src),
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"dialog={dlg.title}",
        )
        return src


class Robot:
    """Main entry point for WinRobo scripts."""

    def __init__(
        self,
        *,
        native_backend: PywinautoBackend | None = None,
        vision_pipeline: OmniParserOnnxPipeline | None = None,
        resolver: HybridElementResolver | None = None,
        input_driver: InputDriver | None = None,
        cancel_event: threading.Event | None = None,
        step_callback: Callable[[StepLog], None] | None = None,
        corner_failsafe: bool = False,
        settings: AppSettings | None = None,
    ) -> None:
        self.settings = settings or SettingsManager().load()
        self.native_backend = native_backend or PywinautoBackend()
        if vision_pipeline is not None:
            self.vision_pipeline = vision_pipeline
        else:
            model_mgr = OnnxModelManager(
                vision_settings=self.settings.vision,
                offline_mode=self.settings.offline_mode,
            )
            self.vision_pipeline = OmniParserOnnxPipeline(
                model_manager=model_mgr,
                vision_settings=self.settings.vision,
            )
        self.resolver = resolver or HybridElementResolver(
            native_backend=self.native_backend,
            vision_pipeline=self.vision_pipeline,
        )
        self.input_driver = input_driver or InputDriver()
        self._cancel_event = cancel_event or threading.Event()
        self._step_callback = step_callback
        self.corner_failsafe = corner_failsafe
        self.steps: list[StepLog] = []

    def cancel(self) -> None:
        self._cancel_event.set()

    def reset_cancel(self) -> None:
        self._cancel_event.clear()

    def is_cancelled(self) -> bool:
        from winrobo.core.execution_guard import stop_requested

        if stop_requested():
            self._cancel_event.set()
        if self.corner_failsafe and is_cursor_in_failsafe_corner():
            self._cancel_event.set()
        return self._cancel_event.is_set()

    def _check_cancelled(self) -> None:
        if self.is_cancelled():
            raise ExecutionCancelledError("Automation script execution cancelled")

    def retry(
        self,
        fn: Callable[[], Any],
        *,
        attempts: int = 3,
        delay: float = 0.5,
    ) -> Any:
        """Retry an automation step callable up to `attempts` times on WinRoboError."""
        last_exc: Exception | None = None
        for idx in range(1, max(1, attempts) + 1):
            self._check_cancelled()
            try:
                return fn()
            except ExecutionCancelledError:
                raise
            except Exception as exc:
                last_exc = exc
                if idx < attempts:
                    self.sleep(delay)
        assert last_exc is not None
        raise last_exc

    def _emit_step(
        self,
        *,
        action: str,
        target: str,
        backend: str,
        duration_ms: int,
        success: bool,
        detail: str = "",
    ) -> StepLog:
        step = StepLog(
            timestamp=datetime.now(UTC).isoformat(),
            action=action,
            target=target,
            backend=backend,
            duration_ms=duration_ms,
            success=success,
            detail=detail,
        )
        self.steps.append(step)
        if self._step_callback is not None:
            self._step_callback(step)
        return step

    def list_windows(self) -> list[dict[str, Any]]:
        return self.native_backend.list_windows()

    def launch(
        self,
        command: str | list[str],
        *,
        title: str | None = None,
        timeout: float = 10.0,
    ) -> Window | None:
        self._check_cancelled()
        start = time.monotonic()
        ref = self.native_backend.launch(command, title=title, timeout=timeout)
        self._emit_step(
            action="launch",
            target=str(command),
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"title={ref.title}" if ref else "",
        )
        return Window(self, ref) if ref is not None else None

    def app(
        self,
        command: str | list[str],
        *,
        title: str | None = None,
        timeout: float = 10.0,
        regex: bool = False,
        close_on_exit: bool = True,
    ) -> AppSession:
        """Context manager to launch a process, attach to its window, and optionally close on exit."""
        return AppSession(
            self,
            command=command,
            title=title,
            timeout=timeout,
            regex=regex,
            close_on_exit=close_on_exit,
        )

    def window(self, title: str, *, timeout: float = 5.0, regex: bool = False) -> Window:
        self._check_cancelled()
        start = time.monotonic()
        ref = self.native_backend.find_window(title, timeout=timeout, regex=regex)
        self._emit_step(
            action="window",
            target=title,
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=ref.title,
        )
        return Window(self, ref)

    def _perform_pointer(
        self,
        window_ref: NativeWindowRef | None,
        action: str,
        target: str | tuple[int, int],
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
        control_type: str | None = None,
    ) -> ResolvedElement | None:
        self._check_cancelled()
        start = time.monotonic()
        if isinstance(target, tuple):
            x, y = int(target[0]), int(target[1])
            getattr(self.input_driver, action)(x, y)
            self._emit_step(
                action=action,
                target=f"({x}, {y})",
                backend="coords",
                duration_ms=int((time.monotonic() - start) * 1000),
                success=True,
            )
            return None

        try:
            resolved = self.resolver.resolve(
                window_ref,
                target,
                mode=mode,
                timeout=timeout,
                control_type=control_type,
                cancel_check=self.is_cancelled,
            )
            cx, cy = resolved.center
            getattr(self.input_driver, action)(cx, cy)
            self._emit_step(
                action=action,
                target=target,
                backend=resolved.backend,
                duration_ms=int((time.monotonic() - start) * 1000),
                success=True,
                detail=f"{resolved.detail} @ ({cx},{cy})",
            )
            return resolved
        except Exception as exc:
            self._emit_step(
                action=action,
                target=target,
                backend=mode,
                duration_ms=int((time.monotonic() - start) * 1000),
                success=False,
                detail=str(exc),
            )
            raise

    def click(
        self,
        target: str | tuple[int, int],
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
    ) -> ResolvedElement | None:
        return self._perform_pointer(None, "click", target, mode=mode, timeout=timeout)

    def double_click(
        self,
        target: str | tuple[int, int],
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
    ) -> ResolvedElement | None:
        return self._perform_pointer(None, "double_click", target, mode=mode, timeout=timeout)

    def right_click(
        self,
        target: str | tuple[int, int],
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
    ) -> ResolvedElement | None:
        return self._perform_pointer(None, "right_click", target, mode=mode, timeout=timeout)

    def type_text(self, text: str) -> None:
        self._check_cancelled()
        start = time.monotonic()
        self.input_driver.type_text(text)
        self._emit_step(
            action="type_text",
            target="<focused>",
            backend="input",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"len={len(text)}",
        )

    def press(self, key_combo: str) -> None:
        self._check_cancelled()
        start = time.monotonic()
        self.input_driver.press(key_combo)
        self._emit_step(
            action="press",
            target=key_combo,
            backend="input",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
        )

    def sleep(self, seconds: float) -> None:
        end = time.monotonic() + max(0.0, seconds)
        while time.monotonic() < end:
            self._check_cancelled()
            time.sleep(min(0.05, max(0.0, end - time.monotonic())))


class AppSession:
    """Context manager for `with wr.app('notepad.exe', title='メモ帳') as win:` syntax."""

    def __init__(
        self,
        robot: Robot,
        *,
        command: str | list[str],
        title: str | None = None,
        timeout: float = 10.0,
        regex: bool = False,
        close_on_exit: bool = True,
    ) -> None:
        self._robot = robot
        self.command = command
        self.title = title
        self.timeout = timeout
        self.regex = regex
        self.close_on_exit = close_on_exit
        self.process: subprocess.Popen[Any] | None = None
        self.window: Window | None = None

    def __enter__(self) -> Window | None:
        self._robot._check_cancelled()
        start = time.monotonic()
        if isinstance(self.command, str):
            self.process = subprocess.Popen(self.command, shell=True)
        else:
            self.process = subprocess.Popen(self.command)

        if self.title:
            self.window = self._robot.window(self.title, timeout=self.timeout, regex=self.regex)
            self.window.focus()

        self._robot._emit_step(
            action="app_enter",
            target=str(self.command),
            backend="native",
            duration_ms=int((time.monotonic() - start) * 1000),
            success=True,
            detail=f"title={self.window.title}" if self.window else "",
        )
        return self.window

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if not self.close_on_exit:
            return
        if self.window is not None:
            try:
                self.window.close()
            except Exception:
                pass
        if self.process is not None and self.process.poll() is None:
            try:
                self.process.terminate()
                self.process.wait(timeout=3.0)
            except Exception:
                try:
                    self.process.kill()
                except Exception:
                    pass
