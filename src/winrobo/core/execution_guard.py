"""One active WinRobo script per interactive Windows session."""

import sys
from collections.abc import Iterator
from contextlib import contextmanager

if sys.platform == "win32":
    import win32api
    import win32event
    import winerror

_NAME = r"Local\WinRobo.Script.Stop.v1"


@contextmanager
def execution_guard() -> Iterator[bool]:
    if sys.platform != "win32":
        yield True
        return
    # The event exists only while an execution holds its handle. A crash
    # releases the handle without leaving a lock file behind.
    event = win32event.CreateEvent(None, True, False, _NAME)
    try:
        yield win32api.GetLastError() != winerror.ERROR_ALREADY_EXISTS
    finally:
        event.Close()


def _open_event(access: int):
    try:
        return win32event.OpenEvent(access, False, _NAME)
    except win32api.error as exc:
        if exc.winerror != winerror.ERROR_FILE_NOT_FOUND:
            raise OSError(exc.winerror, "Cannot open WinRobo stop event") from exc
        return None


def request_stop() -> None:
    if sys.platform == "win32":
        event = _open_event(0x0002)  # EVENT_MODIFY_STATE
        if event is not None:
            try:
                win32event.SetEvent(event)
            finally:
                event.Close()


def stop_requested() -> bool:
    if sys.platform != "win32":
        return False
    event = _open_event(0x00100000)  # SYNCHRONIZE
    if event is None:
        return False
    try:
        return win32event.WaitForSingleObject(event, 0) == win32event.WAIT_OBJECT_0
    finally:
        event.Close()
