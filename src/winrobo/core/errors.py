"""Custom exception hierarchy for WinRobo."""

from __future__ import annotations


class WinRoboError(Exception):
    """Base exception for all WinRobo errors."""


class WindowNotFoundError(WinRoboError):
    """Raised when a target window cannot be located."""


class ElementNotFoundError(WinRoboError):
    """Raised when a UI element cannot be found via native or vision backends."""


class ModelMissingError(WinRoboError):
    """Raised when required local ONNX model files are not installed."""

    def __init__(self, model_name: str, expected_path: str, hint: str = "") -> None:
        self.model_name = model_name
        self.expected_path = expected_path
        msg = f"Required ONNX model '{model_name}' not found at '{expected_path}'."
        if hint:
            msg = f"{msg} {hint}"
        super().__init__(msg)


class ExecutionCancelledError(WinRoboError):
    """Raised when a running automation script is cancelled."""


class ProviderConfigError(WinRoboError):
    """Raised when an LLM provider is misconfigured (e.g., missing API key)."""


class ScriptValidationError(WinRoboError):
    """Raised when a generated or user script fails syntax validation."""
