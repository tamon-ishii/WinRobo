"""Comprehensive unit tests for all WinRobo v0.2 improvements."""

from __future__ import annotations

import ast
import threading
import time
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from winrobo.config.startup import build_startup_command
from winrobo.core.errors import ElementNotFoundError
from winrobo.core.failsafe import GlobalEmergencyStop
from winrobo.core.input_driver import InputDriver
from winrobo.core.native_backend import NativeElementMatch, NativeWindowRef
from winrobo.core.resolver import HybridElementResolver
from winrobo.core.robot import Robot
from winrobo.recorder.codegen import generate_winrobo_script
from winrobo.recorder.hook import ActionRecorder
from winrobo.recorder.inspector import ElementSnapshot
from winrobo.scheduler.trigger import create_default_trigger_registry
from winrobo.scheduler.triggers.file_trigger import FileTrigger
from winrobo.scheduler.triggers.hotkey_trigger import HotkeyTrigger
from winrobo.scheduler.triggers.window_trigger import WindowTrigger
from winrobo.vision.debug_overlay import render_debug_overlay, save_debug_capture
from winrobo.vision.model_manager import OnnxModelManager
from winrobo.vision.pipeline import VisualElement
from winrobo.vision.screen_capture import CapturedScreen


def test_global_emergency_stop_trigger() -> None:
    fired = threading.Event()
    fs = GlobalEmergencyStop(fired.set)
    fs.trigger()
    assert fired.is_set()


def test_debug_overlay_saved_on_resolver_failure(tmp_path: Path) -> None:
    class EmptyNative:
        def find_element(self, *_a, **_kw):
            return None

    class DummyVision:
        def parse(self, _img, offset=(0, 0), query=None):
            return [VisualElement("Cancel", "ocr", (10, 10, 70, 35), 0.95)]

        def select_best(self, _elems, _q):
            return None

    def dummy_cap(_w):
        return CapturedScreen(Image.new("RGB", (200, 100), (30, 30, 30)), 0, 0, 200, 100)

    resolver = HybridElementResolver(
        native_backend=EmptyNative(),  # type: ignore[arg-type]
        vision_pipeline=DummyVision(),  # type: ignore[arg-type]
        capture_fn=dummy_cap,
        save_debug_on_failure=True,
        debug_dir=tmp_path,
    )
    with pytest.raises(ElementNotFoundError, match="debug overlay saved"):
        resolver.resolve(NativeWindowRef(1, "App", object()), "MissingBtn", mode="auto", timeout=0.05)

    assert resolver.last_debug_capture is not None
    assert resolver.last_debug_capture.is_file()


def test_robot_retry_and_click_verify_appear() -> None:
    attempts = {"n": 0}

    class FlakyNative:
        def find_window(self, title, **_kw):
            return NativeWindowRef(1, title, object())

        def focus(self, _w):
            pass

        def find_element(self, _w, label, **_kw):
            if label == "Go":
                return NativeElementMatch("Go", "Button", (0, 0, 40, 20), object())
            if label == "DoneBanner":
                attempts["n"] += 1
                if attempts["n"] >= 2:
                    return NativeElementMatch("DoneBanner", "Text", (0, 30, 80, 50), object())
            return None

    class NoVision:
        def find_element(self, *_a, **_kw):
            return None

    bot = Robot(
        native_backend=FlakyNative(),  # type: ignore[arg-type]
        vision_pipeline=NoVision(),  # type: ignore[arg-type]
        resolver=HybridElementResolver(
            native_backend=FlakyNative(),  # type: ignore[arg-type]
            vision_pipeline=NoVision(),  # type: ignore[arg-type]
            capture_fn=lambda _w: CapturedScreen(Image.new("RGB", (10, 10)), 0, 0, 10, 10),
            save_debug_on_failure=False,
        ),
        input_driver=InputDriver(dry_run=True),
    )
    win = bot.window("Demo")
    win.click("Go", mode="native", retries=2, verify_appear="DoneBanner")
    assert attempts["n"] >= 2

    # Direct retry helper
    counter = {"c": 0}

    def flaky_fn():
        counter["c"] += 1
        if counter["c"] < 3:
            raise RuntimeError("not ready")
        return "SUCCESS"

    assert bot.retry(flaky_fn, attempts=3, delay=0.01) == "SUCCESS"


def test_recorder_modifier_shortcuts_and_ocr_vision_label() -> None:
    def fake_inspector(x: int, y: int) -> ElementSnapshot:
        return ElementSnapshot("CanvasApp", 55, "", "", x, y, x, y, vision_label="確定")

    rec = ActionRecorder(inspector=fake_inspector)
    rec.start(attach_hooks=False)
    rec.record_mouse_click(120, 80)
    # Simulate Ctrl+S (Windows sends '\x13' with ctrl held)
    rec.record_key_press(char="\x13", modifiers={"ctrl"})
    rec.record_key_press(key_name="f4", modifiers={"alt"})
    events = rec.stop()

    code = generate_winrobo_script(events)
    ast.parse(code)
    assert "win.click('確定', mode='vision')" in code
    assert "win.press('ctrl+s')" in code
    assert "win.press('alt+f4')" in code


def test_offline_model_import_from_zip_and_folder(tmp_path: Path) -> None:
    zpath = tmp_path / "models_bundle.zip"
    with zipfile.ZipFile(zpath, "w") as zf:
        zf.writestr("icon_detect/model.onnx", b"FAKE_YOLO")
        zf.writestr("icon_caption/tokenizer.json", "{}")
        zf.writestr("icon_caption/onnx/vision_encoder.onnx", b"FAKE_VISION")

    mgr = OnnxModelManager(models_dir=tmp_path / "local_models", offline_mode=True)
    imported = mgr.import_local_models(zpath)
    assert len(imported) == 3
    st = mgr.status()
    assert st.icon_detect_ready is True
    assert st.icon_caption_ready is True


def test_condition_triggers_window_file_hotkey(tmp_path: Path) -> None:
    reg = create_default_trigger_registry()
    assert set(reg.available_types()) >= {"time", "window", "file", "hotkey"}

    # 1. WindowTrigger edge detection
    windows_state = [{"hwnd": 1, "title": "Desktop"}]
    win_fired = threading.Event()
    wt = WindowTrigger(
        "jw", {"title": "AlertPopup", "poll_interval": 0.05}, list_windows_fn=lambda: list(windows_state)
    )
    wt.start(lambda ev: win_fired.set() if ev.payload.get("hwnd") == 2 else None)
    try:
        time.sleep(0.08)
        assert not win_fired.is_set()
        windows_state.append({"hwnd": 2, "title": "System AlertPopup"})
        assert win_fired.wait(timeout=1.5)
    finally:
        wt.stop()

    # 2. FileTrigger new CSV detection
    watch_dir = tmp_path / "inbox"
    watch_dir.mkdir()
    file_fired = threading.Event()
    ft = FileTrigger("jf", {"directory": str(watch_dir), "pattern": "*.csv", "poll_interval": 0.05})
    ft.start(lambda ev: file_fired.set() if ev.payload.get("path", "").endswith(".csv") else None)
    try:
        (watch_dir / "ignore.txt").write_text("x", encoding="utf-8")
        time.sleep(0.1)
        assert not file_fired.is_set()
        (watch_dir / "orders.csv").write_text("a,b\n1,2\n", encoding="utf-8")
        assert file_fired.wait(timeout=1.5)
    finally:
        ft.stop()

    # 3. HotkeyTrigger lifecycle + simulate_fire
    hk_fired = threading.Event()
    ht = HotkeyTrigger("jh", {"hotkey": "<ctrl>+<alt>+9", "attach_hook": False})
    ht.start(lambda _ev: hk_fired.set())
    try:
        ht.simulate_fire()
        assert hk_fired.is_set()
    finally:
        ht.stop()


def test_startup_command_format() -> None:
    cmd = build_startup_command(minimized=True)
    assert "--minimized" in cmd


def test_win32_native_hotkey_parser_and_no_pynput() -> None:
    from winrobo.core.win32_hooks import MOD_ALT, MOD_CONTROL, parse_hotkey_spec

    mods, vk = parse_hotkey_spec("<ctrl>+<alt>+<esc>")
    assert (mods & MOD_CONTROL) != 0
    assert (mods & MOD_ALT) != 0
    assert vk == 0x1B

    with pytest.raises(ImportError):
        __import__("pynput")
