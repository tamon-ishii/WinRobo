"""Script runner supporting exec()-based execution and Nuitka-compatible worker subprocesses."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import winrobo
from winrobo.core.errors import ExecutionCancelledError
from winrobo.core.execution_guard import execution_guard
from winrobo.core.robot import Robot, StepLog
from winrobo.vision.screen_capture import enable_dpi_awareness

STEP_PREFIX = "__WINROBO_STEP__:"


@dataclass
class ScriptRunResult:
    success: bool
    cancelled: bool
    exit_code: int
    stdout: str
    stderr: str
    steps: list[StepLog] = field(default_factory=list)
    duration_ms: int = 0
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "cancelled": self.cancelled,
            "exit_code": self.exit_code,
            "duration_ms": self.duration_ms,
            "error": self.error,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "steps": [s.to_dict() for s in self.steps],
        }


def execute_script_in_process(
    code: str,
    *,
    script_name: str = "<winrobo_script>",
    cancel_event: threading.Event | None = None,
    step_callback: Callable[[StepLog], None] | None = None,
    robot: Robot | None = None,
    extra_globals: dict[str, Any] | None = None,
) -> ScriptRunResult:
    """Execute a Python automation script via compile()+exec() with a bound Robot instance."""
    with execution_guard() as acquired:
        if not acquired:
            message = "Another WinRobo script is running in this Windows session"
            return ScriptRunResult(False, False, 75, "", message + "\n", error=message)
        return _execute(code, script_name, cancel_event, step_callback, robot, extra_globals)


def _execute(
    code: str,
    script_name: str,
    cancel_event: threading.Event | None,
    step_callback: Callable[[StepLog], None] | None,
    robot: Robot | None,
    extra_globals: dict[str, Any] | None,
) -> ScriptRunResult:
    start = time.monotonic()
    ev = cancel_event or threading.Event()
    bot = robot or Robot(cancel_event=ev, step_callback=step_callback)

    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    prev_default = winrobo.get_default_robot()
    winrobo.set_default_robot(bot)

    namespace: dict[str, Any] = {
        "__name__": "__main__",
        "__file__": script_name,
        "winrobo": winrobo,
        "wr": winrobo,
        "robot": bot,
    }
    if extra_globals:
        namespace.update(extra_globals)

    try:
        compiled = compile(code, script_name, "exec")
        with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
            exec(compiled, namespace, namespace)  # noqa: S102
        return ScriptRunResult(
            success=True,
            cancelled=False,
            exit_code=0,
            stdout=stdout_buf.getvalue(),
            stderr=stderr_buf.getvalue(),
            steps=list(bot.steps),
            duration_ms=int((time.monotonic() - start) * 1000),
        )
    except ExecutionCancelledError as exc:
        return ScriptRunResult(
            success=False,
            cancelled=True,
            exit_code=130,
            stdout=stdout_buf.getvalue(),
            stderr=stderr_buf.getvalue(),
            steps=list(bot.steps),
            duration_ms=int((time.monotonic() - start) * 1000),
            error=str(exc),
        )
    except (Exception, SystemExit) as exc:
        tb = traceback.format_exc()
        return ScriptRunResult(
            success=False,
            cancelled=False,
            exit_code=1,
            stdout=stdout_buf.getvalue(),
            stderr=stderr_buf.getvalue() + tb,
            steps=list(bot.steps),
            duration_ms=int((time.monotonic() - start) * 1000),
            error=f"{type(exc).__name__}: {exc}",
        )
    finally:
        winrobo.set_default_robot(prev_default)


def execute_script_file_cli(script_path: Path) -> int:
    """Worker entrypoint for `WinRobo.exe --run-script <path>` (exec() inside child process)."""
    enable_dpi_awareness()
    path = Path(script_path)
    if not path.is_file():
        print(f"Script file not found: {path}", file=sys.stderr, flush=True)
        return 2

    code = path.read_text(encoding="utf-8")

    output = sys.stdout

    def _emit(step: StepLog) -> None:
        print(STEP_PREFIX + json.dumps(step.to_dict(), ensure_ascii=True), file=output, flush=True)

    result = execute_script_in_process(code, script_name=str(path), step_callback=_emit)
    if result.stdout:
        sys.stdout.write(result.stdout)
        sys.stdout.flush()
    if result.stderr:
        sys.stderr.write(result.stderr)
        sys.stderr.flush()
    return result.exit_code


def build_worker_command(script_path: Path, entry_script: Path | None = None) -> list[str]:
    """Build the self-invocation command compatible with both Nuitka EXE and Python source."""
    is_compiled = bool(getattr(sys, "frozen", False)) or "__compiled__" in globals()
    if is_compiled:
        return [sys.executable, "--run-script", str(script_path)]
    if entry_script is not None and entry_script.is_file():
        return [sys.executable, str(entry_script), "--run-script", str(script_path)]
    return [sys.executable, "-m", "winrobo", "--run-script", str(script_path)]


class ScriptProcessRunner:
    """Runs automation scripts in an isolated self-invoked worker process (Nuitka-compatible)."""

    def __init__(
        self, entry_script: Path | None = None, *, data_dir: Path | None = None
    ) -> None:
        self.entry_script = entry_script
        self.data_dir = Path(data_dir) if data_dir is not None else None
        self._proc: subprocess.Popen[str] | None = None
        self._cancelled = False
        self._timed_out = False
        self._lock = threading.Lock()

    def cancel(self) -> None:
        with self._lock:
            self._cancelled = True
            proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                proc.wait(timeout=0.15)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def run_code(
        self,
        code: str,
        *,
        log_callback: Callable[[str], None] | None = None,
        step_callback: Callable[[StepLog], None] | None = None,
        timeout_seconds: float = 0.0,
        cancel_event: threading.Event | None = None,
    ) -> ScriptRunResult:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", prefix="winrobo_run_", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(code)
            tmp_path = Path(tmp.name)
        try:
            return self.run_file(
                tmp_path,
                log_callback=log_callback,
                step_callback=step_callback,
                timeout_seconds=timeout_seconds,
                cancel_event=cancel_event,
            )
        finally:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass

    def run_file(
        self,
        script_path: Path,
        *,
        log_callback: Callable[[str], None] | None = None,
        step_callback: Callable[[StepLog], None] | None = None,
        timeout_seconds: float = 0.0,
        cancel_event: threading.Event | None = None,
    ) -> ScriptRunResult:
        start = time.monotonic()
        with self._lock:
            if cancel_event is not None and cancel_event.is_set():
                return ScriptRunResult(False, True, 130, "", "", error="Execution cancelled")
            self._cancelled = False
            self._timed_out = False
        cmd = build_worker_command(script_path, self.entry_script)
        stdout_lines: list[str] = []
        stderr_lines: list[str] = []
        steps: list[StepLog] = []

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        child_env = os.environ.copy()
        child_env["PYTHONIOENCODING"] = "utf-8"
        if self.data_dir is not None:
            child_env["WINROBO_DATA_DIR"] = str(self.data_dir.resolve())
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=creationflags,
            env=child_env,
        )
        with self._lock:
            self._proc = proc
            cancelled_at_launch = self._cancelled
        if cancelled_at_launch:
            proc.terminate()

        timer: threading.Timer | None = None
        if timeout_seconds and timeout_seconds > 0:
            def _on_timeout() -> None:
                with self._lock:
                    if self._proc is not proc or proc.poll() is not None:
                        return
                    self._timed_out = True
                proc.terminate()

            timer = threading.Timer(float(timeout_seconds), _on_timeout)
            timer.daemon = True
            timer.start()

        def _read_stderr() -> None:
            assert proc.stderr is not None
            for line in proc.stderr:
                stderr_lines.append(line)
                if log_callback:
                    log_callback(f"[stderr] {line.rstrip()}")

        err_thread = threading.Thread(target=_read_stderr, daemon=True)
        err_thread.start()

        assert proc.stdout is not None
        for line in proc.stdout:
            if line.startswith(STEP_PREFIX):
                raw_json = line[len(STEP_PREFIX) :].strip()
                try:
                    data = json.loads(raw_json)
                    step = StepLog(**data)
                    steps.append(step)
                    if step_callback:
                        step_callback(step)
                    if log_callback:
                        status = "OK" if step.success else "FAIL"
                        log_callback(
                            f"[{status}] {step.action}({step.target}) via {step.backend} "
                            f"({step.duration_ms}ms) {step.detail}".strip()
                        )
                except Exception:
                    stdout_lines.append(line)
            else:
                stdout_lines.append(line)
                if log_callback:
                    log_callback(line.rstrip())

        exit_code = proc.wait()
        if timer is not None:
            timer.cancel()
        err_thread.join(timeout=2.0)

        with self._lock:
            cancelled = self._cancelled
            timed_out = self._timed_out
            self._proc = None

        stderr_text = "".join(stderr_lines)
        stdout_text = "".join(stdout_lines)
        success = (exit_code == 0) and not cancelled and not timed_out
        error = ""
        if timed_out:
            error = f"Execution timed out after {timeout_seconds}s"
            cancelled = False
        elif cancelled:
            error = "Execution cancelled"
        elif exit_code != 0:
            error = stderr_text.strip().splitlines()[-1] if stderr_text.strip() else f"Exit code {exit_code}"

        return ScriptRunResult(
            success=success,
            cancelled=cancelled,
            exit_code=exit_code,
            stdout=stdout_text,
            stderr=stderr_text,
            steps=steps,
            duration_ms=int((time.monotonic() - start) * 1000),
            error=error,
        )
