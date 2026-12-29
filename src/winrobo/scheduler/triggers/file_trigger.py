"""Directory file-creation / modification condition trigger."""

from __future__ import annotations

import fnmatch
import threading
from pathlib import Path
from typing import Any

from winrobo.scheduler.trigger import BaseTrigger, TriggerCallback, TriggerEvent


class FileTrigger(BaseTrigger):
    """Fires when a new or updated file matching `pattern` appears in `directory`."""

    trigger_type = "file"

    def __init__(self, job_id: str, config: dict[str, Any]) -> None:
        super().__init__(job_id, config)
        self._stop_ev = threading.Event()
        self._thread: threading.Thread | None = None
        self._seen: dict[str, float] = {}

    def _scan(self) -> dict[str, float]:
        directory = Path(str(self.config.get("directory", ".")))
        pattern = str(self.config.get("pattern", "*")).strip() or "*"
        if not directory.is_dir():
            return {}
        found: dict[str, float] = {}
        for item in directory.iterdir():
            if item.is_file() and fnmatch.fnmatch(item.name, pattern):
                try:
                    found[str(item)] = item.stat().st_mtime
                except OSError:
                    continue
        return found

    def start(self, callback: TriggerCallback) -> None:
        if self._running:
            return
        self._stop_ev.clear()
        self._seen = self._scan()
        poll = float(self.config.get("poll_interval", 0.5) or 0.5)
        detect_modify = bool(self.config.get("detect_modify", False))

        def _loop() -> None:
            while not self._stop_ev.is_set():
                try:
                    current = self._scan()
                    for path_str, mtime in current.items():
                        prev = self._seen.get(path_str)
                        if prev is None or (detect_modify and mtime > prev):
                            callback(
                                TriggerEvent(
                                    job_id=self.job_id,
                                    trigger_type=self.trigger_type,
                                    payload={"path": path_str},
                                )
                            )
                    self._seen = current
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
        d = self.config.get("directory", "")
        p = self.config.get("pattern", "*")
        return f"ファイル監視: {d} ({p})"
