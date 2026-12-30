"""Local offline secret storage encrypted with Windows DPAPI (zero external dependencies)."""

from __future__ import annotations

import base64
import ctypes
import json
from pathlib import Path

from winrobo.config.settings import default_data_dir
from winrobo.scheduler.store import _atomic_write_text

CRYPTPROTECT_UI_FORBIDDEN = 0x01


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.c_ulong),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


def dpapi_encrypt(plaintext: str) -> str:
    """Encrypt UTF-8 plaintext using Windows DPAPI (current user scope) and return base64 string."""
    raw = plaintext.encode("utf-8")
    buf = (ctypes.c_ubyte * max(1, len(raw))).from_buffer_copy(raw if raw else b"\x00")
    in_blob = _DATA_BLOB(len(raw), buf)
    out_blob = _DATA_BLOB()

    crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    ok = crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "WinRoboSecret",
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise OSError("Windows DPAPI CryptProtectData failed")
    try:
        encrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        return base64.b64encode(encrypted).decode("ascii")
    finally:
        kernel32.LocalFree(out_blob.pbData)


def dpapi_decrypt(encoded: str) -> str:
    """Decrypt a base64 DPAPI ciphertext string back to UTF-8 plaintext."""
    raw = base64.b64decode(encoded.encode("ascii"))
    buf = (ctypes.c_ubyte * max(1, len(raw))).from_buffer_copy(raw)
    in_blob = _DATA_BLOB(len(raw), buf)
    out_blob = _DATA_BLOB()

    crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    ok = crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise OSError("Windows DPAPI CryptUnprotectData failed")
    try:
        decrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        return decrypted.decode("utf-8")
    finally:
        kernel32.LocalFree(out_blob.pbData)


class SecretStore:
    """Stores user-scoped DPAPI-encrypted secrets in <data_dir>/secrets.json."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (default_data_dir() / "secrets.json")

    def _load_raw(self) -> dict[str, str]:
        if not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items()}
        except (OSError, json.JSONDecodeError):
            pass
        return {}

    def set_secret(self, name: str, value: str) -> None:
        key = name.strip()
        if not key:
            raise ValueError("Secret name must not be empty")
        data = self._load_raw()
        data[key] = dpapi_encrypt(value)
        _atomic_write_text(self.path, json.dumps(data, indent=2, ensure_ascii=False))

    def get_secret(self, name: str, default: str | None = None) -> str | None:
        data = self._load_raw()
        blob = data.get(name.strip())
        if blob is None:
            return default
        return dpapi_decrypt(blob)

    def delete_secret(self, name: str) -> bool:
        key = name.strip()
        data = self._load_raw()
        if key not in data:
            return False
        del data[key]
        _atomic_write_text(self.path, json.dumps(data, indent=2, ensure_ascii=False))
        return True

    def list_secrets(self) -> list[str]:
        return sorted(self._load_raw().keys())
