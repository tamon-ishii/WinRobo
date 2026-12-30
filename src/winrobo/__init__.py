"""WinRobo: Simple unified Windows GUI automation (pywinauto + local ONNX OmniParser)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from winrobo.core.errors import (
    ElementNotFoundError,
    ExecutionCancelledError,
    ModelMissingError,
    ProviderConfigError,
    ScriptValidationError,
    WindowNotFoundError,
    WinRoboError,
)
from winrobo.core.resolver import DetectionMode, ResolvedElement
from winrobo.core.robot import AppSession, Robot, StepLog, Window
from winrobo.core.secrets import SecretStore

__version__ = "0.1.0"

_default_robot: Robot | None = None


def get_default_robot() -> Robot:
    global _default_robot
    if _default_robot is None:
        _default_robot = Robot()
    return _default_robot


def set_default_robot(robot: Robot | None) -> None:
    global _default_robot
    _default_robot = robot


def launch(
    command: str | list[str], *, title: str | None = None, timeout: float = 10.0
) -> Window | None:
    return get_default_robot().launch(command, title=title, timeout=timeout)


def app(
    command: str | list[str],
    *,
    title: str | None = None,
    timeout: float = 10.0,
    regex: bool = False,
    close_on_exit: bool = True,
) -> AppSession:
    return get_default_robot().app(
        command, title=title, timeout=timeout, regex=regex, close_on_exit=close_on_exit
    )


def window(title: str, *, timeout: float = 5.0, regex: bool = False) -> Window:
    return get_default_robot().window(title, timeout=timeout, regex=regex)


def click(
    target: str | tuple[int, int], *, mode: DetectionMode = "auto", timeout: float = 5.0
) -> ResolvedElement | None:
    return get_default_robot().click(target, mode=mode, timeout=timeout)


def double_click(
    target: str | tuple[int, int], *, mode: DetectionMode = "auto", timeout: float = 5.0
) -> ResolvedElement | None:
    return get_default_robot().double_click(target, mode=mode, timeout=timeout)


def right_click(
    target: str | tuple[int, int], *, mode: DetectionMode = "auto", timeout: float = 5.0
) -> ResolvedElement | None:
    return get_default_robot().right_click(target, mode=mode, timeout=timeout)


def type_text(text: str) -> None:
    get_default_robot().type_text(text)


def press(key_combo: str) -> None:
    get_default_robot().press(key_combo)


def sleep(seconds: float) -> None:
    get_default_robot().sleep(seconds)


def retry(fn: Any, *, attempts: int = 3, delay: float = 0.5) -> Any:
    return get_default_robot().retry(fn, attempts=attempts, delay=delay)


def list_windows() -> list[dict[str, Any]]:
    return get_default_robot().list_windows()


def clipboard_set(text: str) -> None:
    get_default_robot().input_driver.clipboard_set(text)


def clipboard_get() -> str:
    return get_default_robot().input_driver.clipboard_get()


def set_secret(name: str, value: str) -> None:
    SecretStore().set_secret(name, value)


def get_secret(name: str, default: str | None = None) -> str | None:
    return SecretStore().get_secret(name, default=default)


def delete_secret(name: str) -> bool:
    return SecretStore().delete_secret(name)


def list_secrets() -> list[str]:
    return SecretStore().list_secrets()


def unique_path(directory: str | Path, stem: str, suffix: str = ".txt") -> Path:
    """Return a non-duplicate file path in `directory` (stem.ext, stem_1.ext, stem_2.ext, ...)."""
    base = Path(directory)
    base.mkdir(parents=True, exist_ok=True)
    ext = suffix if suffix.startswith(".") or not suffix else f".{suffix}"
    candidate = base / f"{stem}{ext}"
    if not candidate.exists():
        return candidate
    idx = 1
    while True:
        candidate = base / f"{stem}_{idx}{ext}"
        if not candidate.exists():
            return candidate
        idx += 1


__all__ = [
    "AppSession",
    "DetectionMode",
    "ElementNotFoundError",
    "ExecutionCancelledError",
    "ModelMissingError",
    "ProviderConfigError",
    "ResolvedElement",
    "Robot",
    "ScriptValidationError",
    "StepLog",
    "WinRoboError",
    "Window",
    "WindowNotFoundError",
    "__version__",
    "app",
    "click",
    "clipboard_get",
    "clipboard_set",
    "delete_secret",
    "double_click",
    "get_default_robot",
    "get_secret",
    "launch",
    "list_secrets",
    "list_windows",
    "press",
    "retry",
    "right_click",
    "set_default_robot",
    "set_secret",
    "sleep",
    "type_text",
    "unique_path",
    "window",
]
