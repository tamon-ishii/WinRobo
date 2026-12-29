import ast

from winrobo.recorder.codegen import generate_winrobo_script
from winrobo.recorder.hook import ActionRecorder, RecordedEvent
from winrobo.recorder.inspector import ElementSnapshot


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
