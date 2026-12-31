# WinRobo PySide6 UI Patterns & Reference

Concrete patterns extracted from `src/winrobo/gui/` and `tests/test_gui.py`.

---

## 1. Available SVG Icon Assets (`src/winrobo/assets/icons/`)

### Tab Icons (`tab_*.svg`)
- `tab_scripts.svg`
- `tab_recorder.svg`
- `tab_schedule.svg`
- `tab_logs.svg`
- `tab_settings.svg`

### Button / Action Icons (`btn_*.svg`)
- Actions: `btn_new.svg`, `btn_save.svg`, `btn_delete.svg`, `btn_clear.svg`, `btn_copy.svg`, `btn_insert.svg`, `btn_import.svg`, `btn_download.svg`, `btn_refresh.svg`, `btn_check.svg`
- Execution / Media: `btn_play.svg`, `btn_pause.svg`, `btn_stop.svg`, `btn_record.svg`, `btn_toggle.svg`
- Inspection / Window / Theme: `btn_inspect.svg`, `btn_palette.svg`, `btn_window.svg`, `btn_minimize_tray.svg`, `btn_info.svg`

### Binding Patterns

```python
from winrobo.gui.icons import bind_action_icon, bind_button_icon

# Button
self.btn_save = QPushButton("保存", self)
bind_button_icon(self.btn_save, "btn_save.svg")

# Menu / Tray QAction
act_inspect = QAction("インスペクタ...", self)
bind_action_icon(act_inspect, "btn_inspect.svg")

# Tab icon (MUST keep a strong reference on self)
icon = SvgPictogramIcon(str(icon_path))
self._tab_icons.append(icon)
icon.bind_tab(self.tabs, page_widget)
```

---

## 2. `.ui` File Loading Patterns (`QUiLoader` or `pyside6-uic`)

Define layouts in `.ui` (Qt Designer XML) files instead of hand-coding widget trees in Python.

### Option A: Runtime Loading with `QUiLoader`

```python
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QFile, QIODevice, Signal
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from winrobo.gui.icons import bind_button_icon

_UI_PATH = Path(__file__).resolve().parent / "example_view.ui"


class ExampleView(QWidget):
    log_emitted = Signal(str)
    data_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._load_ui()

    def _load_ui(self) -> None:
        loader = QUiLoader()
        ui_file = QFile(str(_UI_PATH))
        if not ui_file.open(QIODevice.OpenModeFlag.ReadOnly):
            raise RuntimeError(f"Failed to open UI file: {_UI_PATH}")
        try:
            self.ui = loader.load(ui_file, self)
        finally:
            ui_file.close()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.ui)

        self.btn_action: QPushButton = self.ui.findChild(QPushButton, "btnAction")
        bind_button_icon(self.btn_action, "btn_play.svg")
        self.btn_action.clicked.connect(self._on_action)

    def _on_action(self) -> None:
        self.log_emitted.emit("[example] 実行しました")
        self.data_changed.emit()
```

### Option B: Compiled UI with `pyside6-uic`

Compile the `.ui` file:

```powershell
uv run pyside6-uic src/winrobo/gui/views/example_view.ui -o src/winrobo/gui/views/ui_example_view.py
```

Then wire the generated `Ui_*` class in Python:

```python
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from winrobo.gui.icons import bind_button_icon
from winrobo.gui.views.ui_example_view import Ui_ExampleView


class ExampleView(QWidget):
    log_emitted = Signal(str)
    data_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ui = Ui_ExampleView()
        self.ui.setupUi(self)
        bind_button_icon(self.ui.btnAction, "btn_play.svg")
        self.ui.btnAction.clicked.connect(self._on_action)

    def _on_action(self) -> None:
        self.log_emitted.emit("[example] 実行しました")
        self.data_changed.emit()
```

### Dialog Pattern
- Design dialogs as `.ui` (`QDialog`), load via `QUiLoader` or `pyside6-uic`, emit result payloads via a custom `Signal` (e.g., `snippet_selected = Signal(str)`), and call `dlg.exec()` from `WinRoboMainWindow`.
- Use `QFont("Consolas", 9)` for monospace code/log viewers (`QPlainTextEdit`).

---

## 3. Non-Blocking `QThread` Worker Pattern

```python
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QWidget


class BackgroundTaskWorker(QThread):
    progress = Signal(str)
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        try:
            self.progress.emit("処理開始...")
            # Perform blocking work off the GUI thread
            result = None
            if not self._cancelled:
                self.finished_ok.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))
```

Key rules:
- Store the running worker on `self._worker` so Python GC does not destroy a running `QThread`.
- Disable trigger buttons while running; re-enable in both `finished_ok` and `failed` slots.
- Never manipulate `QWidget` methods directly inside `run()` — emit `Signal`s instead.

---

## 4. `BaseMainWindow` & `DarkThemeManager` Wiring

- `WinRoboMainWindow` passes `storage=SettingsStorage.INI`, `ini_path=self.workspace.data_dir / "window.ini"`, `theme_applier=_winrobo_theme_applier`, `use_qt_color_scheme=False`.
- Attach built-in menus via `self.attach_theme_menu(view_menu)` and `self.attach_layout_menu(view_menu)`.
- Open color customization via `open_color_settings_dialog(self.dark_theme_manager, self, title=..., show_app_icon_option=False)` and persist returned `dict` to `self.app_settings.theme_config`.

---

## 5. Offscreen GUI Test Template (`tests/test_gui.py`)

With `pytest` + `pytest-qt` (`--dev`):

```python
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog
from pyside6_dark_theme import apply_dark_theme

from winrobo.gui.main_window import WinRoboMainWindow


def test_new_feature(qtbot, tmp_path: Path, monkeypatch) -> None:
    app = QApplication.instance()
    if app is not None:
        apply_dark_theme(app)

    win = WinRoboMainWindow(data_dir=tmp_path, start_scheduler=False)
    qtbot.addWidget(win)
    try:
        # Avoid blocking on modal dialogs
        opened: list[QDialog] = []
        monkeypatch.setattr(QDialog, "exec", lambda self: (opened.append(self), 1)[1])

        # Trigger UI interaction via qtbot
        # qtbot.mouseClick(win.scripts_view.btn_new, Qt.MouseButton.LeftButton)

        # Waiting for QThread / Signal completion:
        # with qtbot.waitSignal(win.scripts_view.run_state_changed, timeout=15_000):
        #     win.scripts_view.run_current_script()
    finally:
        win._force_quit = True
        win.failsafe.stop()
        win.scheduler.stop()
        win.tray.hide()
        win.close()
        if app is not None:
            app.processEvents()
```
