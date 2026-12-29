"""Hybrid UI element resolver: pywinauto first, local ONNX OmniParser fallback."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, Literal

from winrobo.core.errors import ElementNotFoundError, ExecutionCancelledError
from winrobo.core.native_backend import NativeWindowRef, PywinautoBackend
from winrobo.vision.pipeline import OmniParserOnnxPipeline
from winrobo.vision.screen_capture import CapturedScreen, capture_screen, capture_window

DetectionMode = Literal["auto", "native", "vision"]


@dataclass(frozen=True)
class ResolvedElement:
    label: str
    backend: Literal["native", "vision"]
    bbox: tuple[int, int, int, int]
    center: tuple[int, int]
    confidence: float
    native_wrapper: Any = None
    detail: str = ""


class HybridElementResolver:
    """Resolves UI elements via native pywinauto first, then ONNX OmniParser fallback."""

    def __init__(
        self,
        native_backend: PywinautoBackend | None = None,
        vision_pipeline: OmniParserOnnxPipeline | None = None,
        capture_fn: Callable[[NativeWindowRef | None], CapturedScreen] | None = None,
    ) -> None:
        self.native_backend = native_backend or PywinautoBackend()
        self.vision_pipeline = vision_pipeline or OmniParserOnnxPipeline()
        self._capture_fn = capture_fn or self._default_capture

    @staticmethod
    def _default_capture(window: NativeWindowRef | None) -> CapturedScreen:
        if window is not None and window.hwnd:
            try:
                return capture_window(window.hwnd)
            except OSError:
                pass
        return capture_screen()

    def resolve(
        self,
        window: NativeWindowRef | None,
        label: str,
        *,
        mode: DetectionMode = "auto",
        timeout: float = 5.0,
        control_type: str | None = None,
        poll_interval: float = 0.25,
        cancel_check: Callable[[], bool] | None = None,
    ) -> ResolvedElement:
        if mode not in ("auto", "native", "vision"):
            raise ValueError(f"Invalid detection mode: {mode!r}")

        deadline = time.monotonic() + max(0.0, timeout)
        while True:
            if cancel_check and cancel_check():
                raise ExecutionCancelledError("Execution cancelled while resolving element")

            # 1. Native UIA detection (when mode is "auto" or "native")
            if mode in ("auto", "native") and window is not None:
                native_match = self.native_backend.find_element(
                    window, label, control_type=control_type
                )
                if native_match is not None:
                    return ResolvedElement(
                        label=native_match.label,
                        backend="native",
                        bbox=native_match.bbox,
                        center=native_match.center,
                        confidence=1.0,
                        native_wrapper=native_match.wrapper,
                        detail=f"pywinauto:{native_match.control_type}",
                    )

            # 2. Local ONNX OmniParser fallback (when mode is "auto" or "vision")
            if mode in ("auto", "vision"):
                shot = self._capture_fn(window)
                visual = self.vision_pipeline.find_element(
                    shot.image, label, offset=shot.offset
                )
                if visual is not None:
                    return ResolvedElement(
                        label=visual.label,
                        backend="vision",
                        bbox=visual.bbox,
                        center=visual.center,
                        confidence=visual.confidence,
                        native_wrapper=None,
                        detail=f"omniparser:{visual.source}",
                    )

            if time.monotonic() >= deadline:
                raise ElementNotFoundError(
                    f"Element {label!r} not found (mode={mode}, timeout={timeout}s)"
                )
            time.sleep(min(poll_interval, max(0.01, deadline - time.monotonic())))
