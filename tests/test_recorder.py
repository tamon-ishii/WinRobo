import ast

from winrobo.recorder.codegen import generate_winrobo_script
from winrobo.recorder.hook import ActionRecorder, RecordedEvent
from winrobo.recorder.inspector import ElementSnapshot


def test_live_hook_discards_sensitive_keys_before_callbacks(monkeypatch):
    from winrobo.core import win32_hooks
    from winrobo.recorder import hook

    seen = []
    monkeypatch.setattr(win32_hooks.Win32InputHookListener, "start", lambda self: None)
    rec = ActionRecorder(on_event=seen.append)
    rec.start()
    monkeypatch.setattr(hook, "can_record_focused_input", lambda: False)
    assert rec.record_key_press(char="x") is None
    assert rec.record_key_press(key_name="enter") is None
    assert not rec.events and not seen and rec.suppressed_keys == 2
    monkeypatch.setattr(hook, "can_record_focused_input", lambda: True)
    rec.record_key_press(char="a")
    assert rec.stop() == seen and len(seen) == 1


def test_password_and_unknown_focus_are_not_recordable(monkeypatch):
    from types import SimpleNamespace

    from pywinauto import uia_defines

    from winrobo.recorder.inspector import can_record_focused_input

    field = SimpleNamespace(CurrentHasKeyboardFocus=True, CurrentIsPassword=True)
    automation = SimpleNamespace(get_focused_element=lambda: field)
    monkeypatch.setattr(uia_defines, "IUIA", lambda: automation)
    assert not can_record_focused_input()
    field.CurrentIsPassword = False
    assert can_record_focused_input()
    field.CurrentHasKeyboardFocus = False
    assert not can_record_focused_input()
    automation.get_focused_element = lambda: None
    assert not can_record_focused_input()


def test_recorder_excludes_own_window() -> None:
    def fake_inspector(x: int, y: int) -> ElementSnapshot:
        if x < 100:
            return ElementSnapshot("WinRobo", 999, "Stop", "Button", x, y, x, y)
        return ElementSnapshot("Notepad", 101, "OK", "Button", x, y, x - 100, y)

    rec = ActionRecorder(excluded_hwnds={999}, excluded_titles={"WinRobo"}, inspector=fake_inspector)
    rec.start(attach_hooks=False)
    assert rec.record_mouse_click(50, 50) is None
    ev = rec.record_mouse_click(250, 120)
    assert ev is not None
    assert ev.window_title == "Notepad"
    assert ev.element_name == "OK"
    events = rec.stop()
    assert len(events) == 1


def test_recorder_coalesces_chars_and_generates_valid_script() -> None:
    events = [
        RecordedEvent(kind="click", timestamp=1.0, window_title="Notepad", element_name="Edit", abs_x=200, abs_y=150),
        RecordedEvent(kind="char", timestamp=1.1, key="h"),
        RecordedEvent(kind="char", timestamp=1.2, key="e"),
        RecordedEvent(kind="char", timestamp=1.3, key="l"),
        RecordedEvent(kind="char", timestamp=1.4, key="l"),
        RecordedEvent(kind="char", timestamp=1.5, key="o"),
        RecordedEvent(kind="key", timestamp=1.6, key="enter"),
        # Canvas fallback without element_name -> double click
        RecordedEvent(kind="click", timestamp=2.0, window_title="CanvasApp", element_name="", abs_x=400, abs_y=300),
        RecordedEvent(kind="click", timestamp=2.2, window_title="CanvasApp", element_name="", abs_x=401, abs_y=300),
    ]
    code = generate_winrobo_script(events)
    ast.parse(code)
    assert "win = wr.window('Notepad')" in code
    assert "win.click('Edit')" in code
    assert "win.type_text('hello')" in code
    assert "win.press('enter')" in code
    assert "win = wr.window('CanvasApp')" in code
    assert "win.double_click((400, 300))" in code
