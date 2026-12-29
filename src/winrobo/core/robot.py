"""Simple high-level WinRobo automation facade unifying pywinauto and ONNX OmniParser."""

from __future__ import annotations

import re
import subprocess
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from winrobo.core.errors import ElementNotFoundError, ExecutionCancelledError
from winrobo.core.failsafe import is_cursor_in_failsafe_corner
from winrobo.core.input_driver import InputDriver
from winrobo.core.native_backend import NativeWindowRef, PywinautoBackend
from winrobo.core.resolver import DetectionMode, HybridElementResolver, ResolvedElement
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

    def paste(
        self,
        text: str,
        target: str | tuple[int, int] | None = None,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
        clear: bool = False,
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
        self._robot.input_driver.clipboard_set(text)
        time.sleep(0.02)
        self._robot.input_driver.press("ctrl+v")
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
    ) -> None:
        self.native_backend = native_backend or PywinautoBackend()
        self.vision_pipeline = vision_pipeline or OmniParserOnnxPipeline()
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
            timestamp=datetime.now(timezone.utc).isoformat(),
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
