"""Background execution adapter for the script editor."""

from __future__ import annotations

import threading

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QWidget

from winrobo.core.runner import ScriptProcessRunner, ScriptRunResult
from winrobo.scheduler.engine import SchedulerEngine


class ScriptRunWorker(QThread):
    log_line = Signal(str)
    finished_result = Signal(object)

    def __init__(
        self,
        code: str,
        runner: ScriptProcessRunner,
        *,
        scheduler: SchedulerEngine | None = None,
        script_id: str | None = None,
        script_name: str = "Untitled",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._code = code
        self._cancelled = threading.Event()
        self._runner = runner
        self._scheduler = scheduler
        self._script_id = script_id
        self._script_name = script_name

    def run(self) -> None:
        try:
            result = self._execute()
        except Exception as exc:
            result = ScriptRunResult(False, False, 1, "", "", error=f"{type(exc).__name__}: {exc}")
        self.finished_result.emit(result)

    def _execute(self) -> ScriptRunResult:
        if self._scheduler is not None:
            return self._scheduler.run_manual(
                self._code,
                cancel_event=self._cancelled,
                script_id=self._script_id,
                script_name=self._script_name,
                log_callback=self.log_line.emit,
            )
        return self._runner.run_code(self._code, log_callback=self.log_line.emit, cancel_event=self._cancelled)

    def cancel(self) -> None:
        self._cancelled.set()
        if self._scheduler is not None:
            self._scheduler.cancel_current()
        self._runner.cancel()
