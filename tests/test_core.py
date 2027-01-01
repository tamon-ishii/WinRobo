import threading
import time

import pytest
from PIL import Image

from winrobo.core.errors import ElementNotFoundError, ExecutionCancelledError
from winrobo.core.input_driver import InputDriver, resolve_vk
from winrobo.core.native_backend import NativeElementMatch, NativeWindowRef
from winrobo.core.resolver import HybridElementResolver
from winrobo.core.robot import Robot
from winrobo.core.runner import ScriptProcessRunner, execute_script_in_process
from winrobo.vision.pipeline import VisualElement
from winrobo.vision.screen_capture import CapturedScreen


class FakeNativeBackend:
    def __init__(self, elements: dict[str, NativeElementMatch] | None = None) -> None:
        self.elements = elements or {}
        self.find_calls = 0

    def find_window(self, title: str, **_kwargs) -> NativeWindowRef:
        return NativeWindowRef(hwnd=1234, title=title, wrapper=object())

    def focus(self, _window: NativeWindowRef) -> None:
        pass

    def close(self, _window: NativeWindowRef) -> None:
        pass

    def find_element(self, _window, label: str, **_kwargs):
        self.find_calls += 1
        return self.elements.get(label)


class FakeVisionPipeline:
    def __init__(self, elements: dict[str, VisualElement] | None = None) -> None:
        self.elements = elements or {}
        self.find_calls = 0

    def find_element(self, _image, query: str, **_kwargs):
        self.find_calls += 1
        return self.elements.get(query)


def _dummy_capture(_win):
    return CapturedScreen(image=Image.new("RGB", (200, 100)), left=10, top=20, width=200, height=100)


def test_input_driver_dry_run_and_keys() -> None:
    drv = InputDriver(dry_run=True)
    drv.click(10, 20)
    drv.double_click(30, 40)
    drv.right_click(50, 60)
    drv.type_text("abc")
    drv.press("ctrl+s")
    assert len(drv.recorded_actions) == 5
    assert resolve_vk("enter") == 0x0D
    with pytest.raises(ValueError):
        resolve_vk("nonexistent_key_xyz")


def test_hybrid_resolver_native_first_and_vision_fallback() -> None:
    native = FakeNativeBackend(
        elements={
            "OK": NativeElementMatch("OK", "Button", (10, 10, 50, 30), wrapper=object()),
        }
    )
    vision = FakeVisionPipeline(
        elements={
            "CanvasPlay": VisualElement("CanvasPlay", "icon_caption", (100, 100, 140, 140), 0.91),
        }
    )
    resolver = HybridElementResolver(
        native_backend=native,  # type: ignore[arg-type]
        vision_pipeline=vision,  # type: ignore[arg-type]
        capture_fn=_dummy_capture,
    )
    win_ref = NativeWindowRef(hwnd=1, title="App", wrapper=object())

    # Native element resolves without calling vision
    r1 = resolver.resolve(win_ref, "OK", mode="auto", timeout=0.2)
    assert r1.backend == "native"
    assert r1.center == (30, 20)
    assert vision.find_calls == 0

    # Undetectable element falls back to vision
    r2 = resolver.resolve(win_ref, "CanvasPlay", mode="auto", timeout=0.2)
    assert r2.backend == "vision"
    assert r2.center == (120, 120)
    assert vision.find_calls == 1

    # Explicit mode="native" does NOT fall back to vision
    with pytest.raises(ElementNotFoundError):
        resolver.resolve(win_ref, "CanvasPlay", mode="native", timeout=0.05)

    # Explicit mode="vision" skips native
    prev_native = native.find_calls
    r3 = resolver.resolve(win_ref, "CanvasPlay", mode="vision", timeout=0.2)
    assert r3.backend == "vision"
    assert native.find_calls == prev_native


def test_robot_facade_and_cancellation() -> None:
    native = FakeNativeBackend(
        elements={"Save": NativeElementMatch("Save", "Button", (0, 0, 40, 20), wrapper=object())}
    )
    vision = FakeVisionPipeline()
    drv = InputDriver(dry_run=True)
    resolver = HybridElementResolver(
        native_backend=native,  # type: ignore[arg-type]
        vision_pipeline=vision,  # type: ignore[arg-type]
        capture_fn=_dummy_capture,
    )
    bot = Robot(
        native_backend=native,  # type: ignore[arg-type]
        vision_pipeline=vision,  # type: ignore[arg-type]
        resolver=resolver,
        input_driver=drv,
    )
    win = bot.window("Demo")
    win.click("Save")
    win.type_text("hello")
    assert len(bot.steps) >= 3
    assert drv.recorded_actions[0] == ("click", (20, 10))

    bot.cancel()
    with pytest.raises(ExecutionCancelledError):
        bot.sleep(1.0)


def test_app_context_manager_launch_and_cleanup() -> None:
    import sys

    native = FakeNativeBackend()
    bot = Robot(
        native_backend=native,  # type: ignore[arg-type]
        vision_pipeline=FakeVisionPipeline(),  # type: ignore[arg-type]
        input_driver=InputDriver(dry_run=True),
    )
    with bot.app([sys.executable, "-c", "import time; time.sleep(10)"], title="FakeWin") as win:
        assert win is not None
        assert win.title == "FakeWin"
    # Process should have been terminated cleanly on exit


def test_in_process_exec_runner_success_and_error() -> None:
    res = execute_script_in_process(
        "import winrobo as wr\nprint('HELLO_WINROBO', wr.__version__)\n",
        script_name="test_ok.py",
    )
    assert res.success is True
    assert "HELLO_WINROBO" in res.stdout

    bad = execute_script_in_process("raise RuntimeError('boom')\n", script_name="test_bad.py")
    assert bad.success is False
    assert "RuntimeError: boom" in bad.error


def test_process_runner_exec_and_cancel() -> None:
    runner = ScriptProcessRunner()
    logs: list[str] = []
    res = runner.run_code(
        "import winrobo as wr\nprint('SUBPROCESS_OK')\nwr.sleep(0.05)\n",
        log_callback=logs.append,
    )
    assert res.success is True
    assert res.exit_code == 0
    assert "SUBPROCESS_OK" in res.stdout

    # Cancellation test
    def _cancel_soon():
        time.sleep(0.3)
        runner.cancel()

    t = threading.Thread(target=_cancel_soon, daemon=True)
    t.start()
    res_cancel = runner.run_code("import time\ntime.sleep(30)\n")
    t.join(timeout=2.0)
    assert res_cancel.cancelled is True
    assert res_cancel.success is False


def test_session_guard_blocks_worker_and_resets_after_stop():
    from winrobo.core.execution_guard import execution_guard, request_stop, stop_requested

    with execution_guard() as acquired:
        assert acquired
        busy = ScriptProcessRunner().run_code("print('unexpected')")
        assert busy.exit_code == 75 and not busy.stdout
        request_stop()
        assert stop_requested()
        assert Robot().is_cancelled()
    assert not stop_requested()
    assert execute_script_in_process("pass").success


def test_drag_releases_mouse_on_stop(monkeypatch):
    import pytest

    from winrobo.core import input_driver as driver
    from winrobo.core.errors import ExecutionCancelledError

    sent = []
    monkeypatch.setattr(driver.ctypes.windll.user32, "SetCursorPos", lambda *args: None)
    monkeypatch.setattr(driver, "_send_inputs", lambda inputs: sent.extend(inputs))
    monkeypatch.setattr(driver, "stop_requested", lambda: True)
    with pytest.raises(ExecutionCancelledError):
        InputDriver().drag(0, 0, 1, 1)
    assert [item.mi.dwFlags for item in sent] == [driver.MOUSEEVENTF_LEFTDOWN, driver.MOUSEEVENTF_LEFTUP]
