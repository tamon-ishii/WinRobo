"""Window-appearance condition trigger."""

from __future__ import annotations

import re
import threading
from typing import Any, Callable

from winrobo.scheduler.trigger import BaseTrigger, TriggerCallback, TriggerEvent


class WindowTrigger(BaseTrigger):
    """Fires when a window matching `title` (substring or regex) newly appears."""

    trigger_type = "window"

    def __init__(
        self,
        job_id: str,
        config: dict[str, Any],
        *,
        list_windows_fn: Callable[[], list[dict[str, Any]]] | None = None,
    ) -> None:
        super().__init__(job_id, config)
        self._list_windows_fn = list_windows_fn or self._default_list_windows
        self._stop_ev = threading.Event()
        self._thread: threading.Thread | None = None
        self._seen_hwnds: set[int] = set()

    @staticmethod
    def _default_list_windows() -> list[dict[str, Any]]:
        from winrobo.core.native_backend import PywinautoBackend

        return PywinautoBackend().list_windows()

    def _matches(self, title: str) -> bool:
        target = str(self.config.get("title", "")).strip()
        if not target:
            return False
        if self.config.get("regex", False):
            return bool(re.search(target, title, re.IGNORECASE))
        return target.lower() in title.lower()

    def start(self, callback: TriggerCallback) -> None:
        if self._running:
            return
        self._stop_ev.clear()
        # Snapshot existing matching windows so only newly appearing windows trigger
        try:
            self._seen_hwnds = {
                int(w["hwnd"]) for w in self._list_windows_fn() if self._matches(str(w.get("title", "")))
            }
        except Exception:
            self._seen_hwnds = set()

        poll = float(self.config.get("poll_interval", 0.5) or 0.5)

        def _loop() -> None:
            while not self._stop_ev.is_set():
                try:
                    current_matching: dict[int, str] = {}
                    for w in self._list_windows_fn():
                        t = str(w.get("title", ""))
                        if self._matches(t):
                            current_matching[int(w["hwnd"])] = t
                    for hwnd, title in current_matching.items():
                        if hwnd not in self._seen_hwnds:
                            callback(
                                TriggerEvent(
                                    job_id=self.job_id,
                                    trigger_type=self.trigger_type,
                                    payload={"hwnd": hwnd, "title": title},
                                )
                            )
                    self._seen_hwnds = set(current_matching.keys())
                except Exception:
                    pass
                self._stop_ev.wait(timeout=max(0.05, poll))

        self._running = True
        self._thread = threading.Thread(target=_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_ev.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        self._running = False

    def describe(self) -> str:
        return f"ウィンドウ出現: {self.config.get('title', '')}"
