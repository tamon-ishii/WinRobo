"""Tests for UIMap/button inspection, settings propagation, store safety, GUI enhancements, and MCP server."""

from __future__ import annotations

import io
import json
import os
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from pyside6_dark_theme import apply_dark_theme

from winrobo.cli import run_cli_action
from winrobo.config.settings import AppSettings, SettingsManager, VisionSettings
from winrobo.core.errors import ElementNotFoundError
from winrobo.core.input_driver import EXTENDED_VKS, InputDriver, resolve_vk
from winrobo.core.native_backend import NativeWindowRef, PywinautoBackend
from winrobo.core.resolver import HybridElementResolver
from winrobo.core.robot import Robot, Window
from winrobo.gui.app import SingleInstanceGuard, build_instance_server_name
from winrobo.gui.inspector_dialog import UiInspectorDialog
from winrobo.gui.main_window import WinRoboMainWindow
from winrobo.mcp_server import handle_mcp_request, run_mcp_stdio
from winrobo.scheduler.engine import SchedulerEngine
from winrobo.scheduler.store import RunHistoryRecord, WorkspaceStore
from winrobo.vision.screen_capture import CapturedScreen


class _FakeRect:
    def __init__(self, left: int, top: int, right: int, bottom: int) -> None:
        self.left = left
        self.top = top
        self.right = right
        self.bottom = bottom


class _FakeElem:
    def __init__(
        self,
        name: str,
        control_type: str,
        rect: tuple[int, int, int, int],
        *,
        automation_id: str = "",
        enabled: bool = True,
    ) -> None:
        self._name = name
        self._rect = _FakeRect(*rect)
        self._enabled = enabled
        self.element_info = SimpleNamespace(
            name=name,
            control_type=control_type,
            automation_id=automation_id,
        )

    def window_text(self) -> str:
        return self._name

    def rectangle(self) -> _FakeRect:
        return self._rect

    def is_enabled(self) -> bool:
        return self._enabled


class _FakeWindowWrapper:
    def __init__(self, elems: list[_FakeElem]) -> None:
        self._elems = elems
        self.last_control_type_arg: str | None = None

    def descendants(self, control_type: str | None = None) -> list[_FakeElem]:
        self.last_control_type_arg = control_type
        if control_type is None:
            return list(self._elems)
        return [
            e
            for e in self._elems
            if str(e.element_info.control_type).lower() == control_type.lower()
        ]


def _make_fake_window() -> tuple[NativeWindowRef, _FakeWindowWrapper]:
    elems = [
        _FakeElem("保存", "Button", (10, 10, 110, 50), automation_id="btn_save", enabled=True),
        _FakeElem("キャンセル", "Button", (120, 10, 220, 50), automation_id="btn_cancel", enabled=False),
        _FakeElem("ファイル名", "Edit", (10, 60, 220, 90), automation_id="edit_name", enabled=True),
        _FakeElem("", "Pane", (0, 0, 300, 200), automation_id="", enabled=True),
    ]
    wrapper = _FakeWindowWrapper(elems)
    return NativeWindowRef(hwnd=12345, title="FakeApp", wrapper=wrapper), wrapper


def test_uimap_and_list_buttons() -> None:
    ref, wrapper = _make_fake_window()
    backend = PywinautoBackend()
    bot = Robot(native_backend=backend, input_driver=InputDriver(dry_run=True))
    win = Window(bot, ref)

    all_items = win.ui_map()
    assert len(all_items) == 3  # unnamed Pane excluded by default
    assert any(i["label"] == "ファイル名" and i["control_type"] == "Edit" for i in all_items)

    buttons = win.list_buttons()
    assert wrapper.last_control_type_arg == "Button"
    assert len(buttons) == 2
    assert buttons[0]["label"] == "保存"
    assert buttons[0]["automation_id"] == "btn_save"
    assert buttons[0]["center"] == [60, 30]
    assert buttons[0]["enabled"] is True
    assert buttons[1]["label"] == "キャンセル"
    assert buttons[1]["enabled"] is False


def test_cli_inspect_ui_json(monkeypatch, capsys) -> None:
    ref, _ = _make_fake_window()
    monkeypatch.setattr(PywinautoBackend, "find_window", lambda self, title, **kw: ref)

    args = SimpleNamespace(
        inspect_ui=True,
        window="FakeApp",
        control_type="Button",
        json=True,
        data_dir=None,
    )
    rc = run_cli_action(args)
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["window"]["title"] == "FakeApp"
    assert out["count"] == 2
    assert [e["label"] for e in out["elements"]] == ["保存", "キャンセル"]


def test_robot_loads_saved_app_settings(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("WINROBO_DATA_DIR", str(tmp_path))
    mgr = SettingsManager(tmp_path / "settings.json")
    mgr.save(
        AppSettings(
            offline_mode=True,
            vision=VisionSettings(
                execution_provider="cpu",
                models_dir=str(tmp_path / "custom_models"),
                lazy_captioning=False,
            ),
        )
    )

    bot = Robot(input_driver=InputDriver(dry_run=True))
    assert bot.settings.vision.execution_provider == "cpu"
    assert bot.settings.vision.lazy_captioning is False
    assert bot.vision_pipeline.settings.models_dir == str(tmp_path / "custom_models")


def test_workspace_store_thread_safe_atomic_writes(tmp_path: Path) -> None:
    store = WorkspaceStore(tmp_path)
    errors: list[Exception] = []

    def worker(idx: int) -> None:
        try:
            for j in range(10):
                store.save_script(f"S-{idx}-{j}", f"print({idx * 100 + j})")
                store.append_history(
                    RunHistoryRecord(
                        id=f"h_{idx}_{j}",
                        job_id=None,
                        script_id=None,
                        script_name=f"S-{idx}-{j}",
                        trigger_type="manual",
                        started_at="2026-12-30T00:00:00+00:00",
                        finished_at="2026-12-30T00:00:01+00:00",
                        success=True,
                        cancelled=False,
                    )
                )
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert len(store.list_scripts()) == 40
    assert len(store.list_history(limit=100)) == 40


def test_resolver_frame_diff_skips_redundant_vision_inference() -> None:
    class _CountingVision:
        def __init__(self) -> None:
            self.calls = 0

        def parse(self, image, *, offset=(0, 0), query=None):
            self.calls += 1
            return []

        def select_best(self, elements, query):
            return None

    img = Image.new("RGB", (64, 64), (20, 30, 40))
    shot = CapturedScreen(image=img, left=0, top=0, width=64, height=64)
    vis = _CountingVision()
    resolver = HybridElementResolver(
        vision_pipeline=vis,  # type: ignore[arg-type]
        capture_fn=lambda _w: shot,
        save_debug_on_failure=False,
    )

    with pytest.raises(ElementNotFoundError):
        resolver.resolve(None, "MissingButton", mode="vision", timeout=0.35, poll_interval=0.05)

    # Identical frames across multiple polls should trigger inference only once
    assert vis.calls == 1


def test_extended_vks_and_paste_restore_clipboard() -> None:
    assert resolve_vk("delete") in EXTENDED_VKS
    assert resolve_vk("left") in EXTENDED_VKS
    assert resolve_vk("enter") not in EXTENDED_VKS

    class _MemClipboardDriver(InputDriver):
        def __init__(self) -> None:
            super().__init__(dry_run=True)
            self.clip = "ORIGINAL_CLIP"

        def clipboard_get(self) -> str:
            self.recorded_actions.append(("clipboard_get", ()))
            return self.clip

        def clipboard_set(self, text: str) -> None:
            self.recorded_actions.append(("clipboard_set", (text,)))
            self.clip = text

    drv = _MemClipboardDriver()
    ref, _ = _make_fake_window()
    bot = Robot(input_driver=drv)
    win = Window(bot, ref)
    win.paste("NEW_TEXT", restore_clipboard=True)
    assert drv.clip == "ORIGINAL_CLIP"


def test_scheduler_run_manual_records_history(tmp_path: Path) -> None:
    store = WorkspaceStore(tmp_path)
    recorded: list[RunHistoryRecord] = []
    engine = SchedulerEngine(store, on_history=recorded.append)
    res = engine.run_manual("print('MANUAL_HISTORY_OK')", script_name="ManualJob")
    assert res.success is True
    assert "MANUAL_HISTORY_OK" in res.stdout
    assert len(recorded) == 1
    assert recorded[0].trigger_type == "manual"
    assert store.list_history()[-1].script_name == "ManualJob"


def test_single_instance_guard_notifies_existing(tmp_path: Path) -> None:
    mutex_name = build_instance_server_name(tmp_path)
    hwnd_file = tmp_path / "instance.hwnd"
    guard1 = SingleInstanceGuard(mutex_name, hwnd_file=hwnd_file)
    guard2 = SingleInstanceGuard(mutex_name, hwnd_file=hwnd_file)
    try:
        assert guard1.acquire() is True
        guard1.register_hwnd(999999)
        assert hwnd_file.is_file()
        assert guard2.acquire() is False
    finally:
        guard1.release()
    assert not hwnd_file.is_file()
    # After release, a new instance can acquire the mutex again
    guard3 = SingleInstanceGuard(mutex_name, hwnd_file=hwnd_file)
    try:
        assert guard3.acquire() is True
    finally:
        guard3.release()


def test_gui_editor_syntax_check_log_detail_and_inspector(tmp_path: Path) -> None:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
        apply_dark_theme(app)

    win = WinRoboMainWindow(data_dir=tmp_path, start_scheduler=False)
    try:
        # 0. Verify primary buttons across all views have bound SVG icons
        for btn in (
            win.scripts_view.btn_new,
            win.scripts_view.btn_delete,
            win.scripts_view.btn_save,
            win.scripts_view.btn_check,
            win.scripts_view.btn_run,
            win.scripts_view.btn_stop,
            win.scripts_view.btn_insert_snippet,
            win.scripts_view.btn_inspector,
            win.recorder_view.btn_start,
            win.recorder_view.btn_pause,
            win.recorder_view.btn_stop,
            win.recorder_view.btn_send,
            win.schedule_view.btn_add,
            win.schedule_view.btn_update,
            win.schedule_view.btn_run_now,
            win.schedule_view.btn_toggle,
            win.schedule_view.btn_delete,
            win.schedule_view.btn_refresh,
            win.logs_view.btn_clear,
            win.logs_view.btn_refresh,
            win.logs_view.btn_open_debug,
            win.settings_view.btn_import_local,
            win.settings_view.btn_download,
            win.settings_view.btn_refresh_models,
            win.settings_view.btn_theme_dialog,
            win.settings_view.btn_save,
        ):
            assert not btn.icon().isNull(), f"Missing icon on button: {btn.text()}"
        for act in (
            win.tray.act_show,
            win.tray.act_pause,
            win.tray.act_record,
            win.tray.act_quit,
        ):
            assert not act.icon().isNull(), f"Missing icon on tray action: {act.text()}"

        # 1. Dirty flag & syntax check in ScriptsView
        win.scripts_view.new_script()
        assert win.scripts_view.has_unsaved_changes is False
        win.scripts_view.code_editor.setPlainText("x = 1\n")
        assert win.scripts_view.has_unsaved_changes is True
        assert win.scripts_view.check_syntax() is True

        win.scripts_view.code_editor.setPlainText("def broken(:\n")
        assert win.scripts_view.check_syntax() is False

        # 2. History detail viewer in LogsView
        win.workspace.append_history(
            RunHistoryRecord(
                id="hist1",
                job_id=None,
                script_id=None,
                script_name="DetailScript",
                trigger_type="manual",
                started_at="2026-12-30T01:00:00+00:00",
                finished_at="2026-12-30T01:00:02+00:00",
                success=True,
                cancelled=False,
                stdout="HELLO_STDOUT_DETAIL",
                stderr="",
            )
        )
        win.logs_view.refresh_history()
        win.logs_view.history_table.setCurrentCell(0, 0)
        app.processEvents()
        assert "HELLO_STDOUT_DETAIL" in win.logs_view.history_detail.toPlainText()

        # 3. UiInspectorDialog scanning mocked UIA elements and building snippet
        ref, _ = _make_fake_window()
        backend = PywinautoBackend()
        backend.list_windows = lambda: [{"hwnd": 12345, "title": "FakeApp"}]  # type: ignore[method-assign]
        backend.find_window = lambda title, **kw: ref  # type: ignore[method-assign]

        dlg = UiInspectorDialog(app_settings=win.app_settings, native_backend=backend, parent=win)
        dlg.control_combo.setCurrentIndex(1)  # Button
        elems = dlg.scan_uia()
        assert len(elems) == 2
        dlg.table.setCurrentCell(0, 0)
        emitted: list[str] = []
        dlg.snippet_selected.connect(emitted.append)
        snippet = dlg.emit_selected_snippet()
        assert snippet == "win.click('保存', mode=\"native\", control_type='Button')\n"
        assert emitted == [snippet]
        dlg.close()
    finally:
        win._force_quit = True
        win.failsafe.stop()
        win.scheduler.stop()
        win.tray.hide()
        win.close()
        app.processEvents()


def test_mcp_server_protocol_and_tools(monkeypatch) -> None:
    ref, _ = _make_fake_window()
    monkeypatch.setattr(PywinautoBackend, "find_window", lambda self, title, **kw: ref)

    init_resp = handle_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "winrobo"

    list_resp = handle_mcp_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    assert list_resp is not None
    tool_names = {t["name"] for t in list_resp["result"]["tools"]}
    assert {"get_ai_manual", "list_windows", "inspect_ui", "inspect_screen", "check_script", "run_code", "run_script"} <= tool_names

    # Test inspect_ui via stdio transport
    requests = [
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "inspect_ui", "arguments": {"window": "FakeApp", "control_type": "Button"}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "check_script", "arguments": {"code": "x = 1 + 2"}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "run_code", "arguments": {"code": "print('MCP_OK')"}}},
    ]
    in_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    out_buf = io.StringIO()
    assert run_mcp_stdio(stdin=in_buf, stdout=out_buf) == 0

    responses = [json.loads(line) for line in out_buf.getvalue().splitlines() if line.strip()]
    assert len(responses) == 3

    ui_payload = json.loads(responses[0]["result"]["content"][0]["text"])
    assert ui_payload["count"] == 2
    assert ui_payload["elements"][0]["label"] == "保存"

    chk_payload = json.loads(responses[1]["result"]["content"][0]["text"])
    assert chk_payload["valid"] is True

    run_payload = json.loads(responses[2]["result"]["content"][0]["text"])
    assert run_payload["success"] is True
    assert "MCP_OK" in run_payload["stdout"]


def test_combobox_select_checkbox_and_get_value() -> None:
    class _ComboElem(_FakeElem):
        def __init__(self, *, direct_select: bool = True) -> None:
            super().__init__("出力形式", "ComboBox", (20, 20, 180, 50), automation_id="cmb_fmt")
            self.selected = "CSV"
            self.expanded = False
            self._direct = direct_select

        def select(self, opt: str | int) -> None:
            if not self._direct:
                raise RuntimeError("direct select unsupported")
            self.selected = str(opt)

        def expand(self) -> None:
            self.expanded = True

        def selected_text(self) -> str:
            return self.selected

    class _CheckBoxElem(_FakeElem):
        def __init__(self, checked: bool) -> None:
            super().__init__("上書き保存", "CheckBox", (20, 80, 140, 100), automation_id="chk_overwrite")
            self._checked = checked

        def get_toggle_state(self) -> int:
            return 1 if self._checked else 0

    # 1. Direct native ComboBox.select() + get_value()
    combo = _ComboElem(direct_select=True)
    chk_on = _CheckBoxElem(checked=True)
    wrapper = _FakeWindowWrapper([combo, chk_on])
    ref = NativeWindowRef(hwnd=1, title="FormApp", wrapper=wrapper)
    drv = InputDriver(dry_run=True)
    bot = Robot(native_backend=PywinautoBackend(), input_driver=drv)
    win = Window(bot, ref)

    res = win.select("出力形式", "PDF")
    assert res is not None and res.backend == "native"
    assert combo.selected == "PDF"
    assert win.get_value("出力形式", control_type="ComboBox") == "PDF"

    # 2. CheckBox already checked -> set_checked(True) skips click; set_checked(False) clicks
    drv.recorded_actions.clear()
    assert win.set_checked("上書き保存", True) is True
    assert drv.recorded_actions == []

    assert win.set_checked("上書き保存", False) is False
    assert drv.recorded_actions == [("click", (80, 90))]

    # 3. Fallback: ComboBox where direct select() fails -> expand() + ListItem click
    combo_fb = _ComboElem(direct_select=False)
    list_item = _FakeElem("Excel", "ListItem", (20, 120, 180, 150))
    wrapper_fb = _FakeWindowWrapper([combo_fb, list_item])
    ref_fb = NativeWindowRef(hwnd=2, title="FormApp2", wrapper=wrapper_fb)
    drv2 = InputDriver(dry_run=True)
    bot2 = Robot(native_backend=PywinautoBackend(), input_driver=drv2)
    win2 = Window(bot2, ref_fb)

    res2 = win2.select("出力形式", "Excel")
    assert combo_fb.expanded is True
    assert res2 is not None and res2.label == "Excel"
    assert drv2.recorded_actions == [("click", (100, 135))]


def test_toggle_button_is_checked_toggle_and_selection_item() -> None:
    class _ToggleBtnElem(_FakeElem):
        def __init__(self, on: bool) -> None:
            super().__init__("ダークモード", "Button", (10, 10, 110, 40), automation_id="btn_dark")
            self._on = on

        def get_toggle_state(self) -> int:
            return 1 if self._on else 0

    class _RadioElem(_FakeElem):
        def __init__(self, selected: bool) -> None:
            super().__init__("高速モード", "RadioButton", (10, 60, 110, 90), automation_id="rad_fast")
            self._selected = selected

        def is_selected(self) -> bool:
            return self._selected

    tbtn = _ToggleBtnElem(on=False)
    radio = _RadioElem(selected=True)
    wrapper = _FakeWindowWrapper([tbtn, radio])
    ref = NativeWindowRef(hwnd=3, title="ToggleApp", wrapper=wrapper)
    drv = InputDriver(dry_run=True)
    bot = Robot(native_backend=PywinautoBackend(), input_driver=drv)
    win = Window(bot, ref)

    assert win.is_checked("ダークモード") is False
    assert win.is_checked("高速モード") is True

    # toggle() flips False -> True and clicks center (60, 25)
    new_state = win.toggle("ダークモード")
    assert new_state is True
    assert drv.recorded_actions == [("click", (60, 25))]

    # RadioButton already selected -> set_checked(True) skips click
    drv.recorded_actions.clear()
    assert win.set_checked("高速モード", True) is True
    assert drv.recorded_actions == []


def test_extended_controls_tab_menu_tree_slider_table_scroll_window_and_open_dialog(
    tmp_path: Path, monkeypatch
) -> None:
    class _SliderElem(_FakeElem):
        def __init__(self) -> None:
            super().__init__("音量", "Slider", (10, 10, 210, 40))
            self._val = 20.0
            self.iface_range_value = SimpleNamespace(
                SetValue=self._set_val,
                CurrentValue=self._val,
            )

        def _set_val(self, v: float) -> None:
            self._val = float(v)
            self.iface_range_value.CurrentValue = self._val

    class _TreeNode(_FakeElem):
        def __init__(self, name: str, rect: tuple[int, int, int, int]) -> None:
            super().__init__(name, "TreeItem", rect)
            self.expanded = False

        def expand(self) -> None:
            self.expanded = True

    class _TableElem(_FakeElem):
        def __init__(self) -> None:
            super().__init__("明細表", "Table", (0, 200, 400, 400))
            self._cell_1_2 = _FakeElem("¥12,800", "DataItem", (100, 250, 200, 280))
            self.iface_grid = SimpleNamespace(
                GetItem=lambda r, c: self._cell_1_2 if (r, c) == (1, 2) else None
            )

    class _StatefulWindowWrapper(_FakeWindowWrapper):
        def __init__(self, elems: list[_FakeElem]) -> None:
            super().__init__(elems)
            self.states: list[str] = []

        def maximize(self) -> None:
            self.states.append("maximize")

        def minimize(self) -> None:
            self.states.append("minimize")

        def restore(self) -> None:
            self.states.append("restore")

        def move_window(self, x: int, y: int, width: int, height: int, repaint: bool = True) -> None:
            self.states.append(f"move:{x},{y},{width},{height}")

        def set_focus(self) -> None:
            pass

    tab = _FakeElem("詳細設定", "TabItem", (10, 50, 110, 80))
    menu_file = _FakeElem("ファイル", "MenuItem", (10, 90, 70, 110))
    menu_export = _FakeElem("エクスポート", "MenuItem", (10, 120, 90, 140))
    tree_root = _TreeNode("プロジェクト", (200, 10, 300, 30))
    tree_leaf = _TreeNode("main.py", (220, 40, 300, 60))
    slider = _SliderElem()
    table = _TableElem()
    hidden_item = _FakeElem("最下部項目", "ListItem", (10, 500, 150, 530))

    wrapper = _StatefulWindowWrapper([tab, menu_file, menu_export, tree_root, tree_leaf, slider, table])
    ref = NativeWindowRef(hwnd=10, title="RichApp", wrapper=wrapper)
    drv = InputDriver(dry_run=True)
    bot = Robot(native_backend=PywinautoBackend(), input_driver=drv)
    win = Window(bot, ref)

    # 1. Window state methods
    win.maximize().minimize().restore().move_resize(100, 50, 1280, 720)
    assert wrapper.states == ["maximize", "minimize", "restore", "move:100,50,1280,720"]

    # 2. Tab selection
    drv.recorded_actions.clear()
    win.select_tab("詳細設定", mode="native")
    assert drv.recorded_actions == [("click", (60, 65))]

    # 3. Hierarchical menu_select
    drv.recorded_actions.clear()
    win.menu_select("ファイル->エクスポート", mode="native")
    assert drv.recorded_actions == [("click", (40, 100)), ("click", (50, 130))]

    # 4. Tree expand_tree
    drv.recorded_actions.clear()
    win.expand_tree("プロジェクト->main.py")
    assert tree_root.expanded is True
    assert drv.recorded_actions == [("click", (260, 50))]

    # 5. Slider set_slider / get_slider
    assert win.set_slider("音量", 75.0) == 75.0
    assert win.get_slider("音量") == 75.0

    # 6. Table read_table_cell / click_table_cell
    assert win.read_table_cell(1, 2, table="明細表") == "¥12,800"
    drv.recorded_actions.clear()
    win.click_table_cell(1, 2, table="明細表")
    assert drv.recorded_actions == [("click", (150, 265))]

    # 7. Horizontal scroll & scroll_until_visible
    drv.recorded_actions.clear()
    win.hscroll(3)
    assert drv.recorded_actions == [("hscroll", (3, None, None))]

    orig_scroll = drv.scroll

    def _scroll_and_reveal(clicks: int, x=None, y=None) -> None:
        orig_scroll(clicks, x=x, y=y)
        if hidden_item not in wrapper._elems:
            wrapper._elems.append(hidden_item)

    drv.scroll = _scroll_and_reveal  # type: ignore[method-assign]
    found = win.scroll_until_visible("最下部項目", mode="native", max_scrolls=3)
    assert found.label == "最下部項目"

    # 8. open_file_dialog
    sample_file = tmp_path / "input.csv"
    sample_file.write_text("a,b\n1,2\n", encoding="utf-8")
    dlg_edit = _FakeElem("ファイル名(N):", "Edit", (50, 100, 300, 120), automation_id="1148")
    dlg_open = _FakeElem("開く(O)", "Button", (320, 100, 380, 120), automation_id="1")
    dlg_wrapper = _StatefulWindowWrapper([dlg_edit, dlg_open])
    dlg_ref = NativeWindowRef(hwnd=11, title="開く", wrapper=dlg_wrapper)
    monkeypatch.setattr(bot.native_backend, "find_window", lambda *a, **kw: dlg_ref)

    drv.recorded_actions.clear()
    opened = win.open_file_dialog(sample_file, restore_clipboard=False)
    assert opened == sample_file.resolve()
    assert ("clipboard_set", (str(sample_file.resolve()),)) in drv.recorded_actions
    assert ("click", (350, 110)) in drv.recorded_actions


def test_dpapi_secret_store_roundtrip(tmp_path: Path) -> None:
    from winrobo.core.secrets import SecretStore

    store = SecretStore(tmp_path / "secrets.json")
    store.set_secret("erp_pass", "SuperSecret!123")
    raw_text = (tmp_path / "secrets.json").read_text(encoding="utf-8")
    assert "SuperSecret!123" not in raw_text  # must be encrypted on disk
    assert store.get_secret("erp_pass") == "SuperSecret!123"
    assert store.list_secrets() == ["erp_pass"]
    assert store.delete_secret("erp_pass") is True
    assert store.get_secret("erp_pass", "fallback") == "fallback"


def test_template_matching_and_wait_for_any(tmp_path: Path) -> None:
    from PIL import ImageDraw

    bg = Image.new("RGB", (200, 160), (240, 240, 240))
    draw = ImageDraw.Draw(bg)
    draw.rectangle((60, 40, 100, 80), fill=(30, 120, 220), outline=(10, 10, 10), width=2)
    draw.line((65, 45, 95, 75), fill=(255, 255, 255), width=3)

    tpl_path = tmp_path / "icon.png"
    bg.crop((60, 40, 100, 80)).save(tpl_path)

    shot = CapturedScreen(image=bg, left=10, top=20, width=200, height=160)
    ref, _ = _make_fake_window()
    drv = InputDriver(dry_run=True)
    resolver = HybridElementResolver(capture_fn=lambda _w: shot, save_debug_on_failure=False)
    bot = Robot(resolver=resolver, input_driver=drv)
    win = Window(bot, ref)

    res = win.click_image(tpl_path, threshold=0.9, timeout=1.0)
    # Absolute center = (10 + 60 + 20, 20 + 40 + 20) = (90, 80)
    assert res.center == (90, 80)
    assert drv.recorded_actions == [("click", (90, 80))]

    matched, elem = win.wait_for_any(["存在しない要素", "保存"], mode="native", timeout=1.0)
    assert matched == "保存"
    assert elem.label == "保存"


def test_recorder_smart_control_type_scroll_drag_and_sleeps() -> None:
    from winrobo.recorder.codegen import generate_winrobo_script
    from winrobo.recorder.hook import RecordedEvent

    events = [
        RecordedEvent(kind="click", timestamp=1.0, window_title="App", element_name="設定", control_type="TabItem"),
        RecordedEvent(kind="click", timestamp=2.5, window_title="App", element_name="自動保存", control_type="CheckBox"),
        RecordedEvent(kind="scroll", timestamp=2.6, window_title="App", scroll_clicks=-2),
        RecordedEvent(kind="scroll", timestamp=2.8, window_title="App", scroll_clicks=-3),
        RecordedEvent(kind="drag", timestamp=3.0, window_title="App", abs_x=10, abs_y=20, end_x=110, end_y=120),
        RecordedEvent(kind="click", timestamp=3.2, window_title="App", element_name="保存", control_type="Button"),
    ]
    code = generate_winrobo_script(events, insert_sleeps=True, min_sleep_seconds=1.0)
    assert "win.select_tab('設定')" in code
    assert "wr.sleep(1.5)" in code
    assert "win.toggle('自動保存')" in code
    assert "win.scroll(-5)" in code
    assert "win.drag((10, 20), (110, 120))" in code
    assert "win.click('保存', control_type='Button')" in code


def test_runner_timeout_and_scheduler_job_edit_and_run_now(tmp_path: Path) -> None:
    from winrobo.core.runner import ScriptProcessRunner

    runner = ScriptProcessRunner(data_dir=tmp_path)
    res = runner.run_code("import time; time.sleep(10)", timeout_seconds=0.4)
    assert res.success is False
    assert "timed out" in res.error.lower()

    store = WorkspaceStore(tmp_path)
    script = store.save_script("QuickJob", "print('RUN_NOW_OK')")
    engine = SchedulerEngine(store)
    from winrobo.scheduler.store import JobRecord

    job = store.save_job(
        JobRecord(
            id="job1",
            name="TestJob",
            script_id=script.id,
            trigger_type="time",
            trigger_config={"schedule_kind": "interval", "seconds": 60},
            timeout_seconds=5.0,
        )
    )
    rec = engine.run_job_now(job.id)
    assert rec is not None
    assert rec.success is True
    assert rec.trigger_type == "manual_test"
    assert "RUN_NOW_OK" in rec.stdout




