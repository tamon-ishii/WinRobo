---
name: pyside-ui
description: >-
  Guides the implementation, modification, theming, and offscreen testing of PySide6 GUI
  components in WinRobo using pyside6-base-main-window and pyside6-dark-theme. Use this skill
  whenever adding or updating views, dialogs, menus, tray actions, SVG icons, QThread workers,
  or PySide6 GUI tests in src/winrobo/gui/ and tests/test_gui.py.
---

# WinRobo PySide6 UI Development Skill

Follow this workflow when building or modifying PySide6 UI components in WinRobo.
For copy-ready code patterns, icon catalog, and test templates, see [patterns.md](./references/patterns.md).

## Dependencies & Setup

### Required UI Packages
Always use the following libraries for the main window foundation and theming:
- `pyside6-base-main-window`: `https://github.com/tamon-ishii/pyside6-base-main-window.git`
- `pyside6-dark-theme`: `https://github.com/tamon-ishii/pyside6-dark-theme.git`

```powershell
uv add PySide6 `
  "pyside6-base-main-window @ git+https://github.com/tamon-ishii/pyside6-base-main-window.git" `
  "pyside6-dark-theme @ git+https://github.com/tamon-ishii/pyside6-dark-theme.git"
```

### Dev / Test Dependencies (`--dev`)
Include `pytest` and PySide testing packages (e.g., `pytest-qt`) in the `dev` dependency group:

```powershell
uv add --dev pytest pytest-qt
```

## Architecture Overview

- **Bootstrap**: `src/winrobo/gui/app.py` (`enable_dpi_awareness()`, Win32 Named Mutex single-instance guard, `apply_dark_theme(app)`, `app.setQuitOnLastWindowClosed(False)`).
- **Main Window**: `src/winrobo/gui/main_window.py` (`WinRoboMainWindow(BaseMainWindow)` with `SettingsStorage.INI`, `DarkThemeManager`, `QTabWidget`, menus, and `WinRoboTrayIcon`).
- **Views**: `src/winrobo/gui/views/*.py` (one `QWidget` subclass per tab; communicate with siblings via `Signal` wired in `WinRoboMainWindow`, never direct cross-view imports).
- **Dialogs & Helpers**: `src/winrobo/gui/inspector_dialog.py`, `src/winrobo/gui/icons.py`, `src/winrobo/gui/tray.py`, `src/winrobo/gui/highlighter.py`.
- **Icons**: Theme-adaptive monochrome SVGs in `src/winrobo/assets/icons/` (`tab_*.svg`, `btn_*.svg`).

## Implementation Workflow

### 1. Theme & Window Conventions (`pyside6-base-main-window` / `pyside6-dark-theme`)

- Inherit the main window from `pyside6_base_main_window.BaseMainWindow` with `use_qt_color_scheme=False` and custom `theme_applier` delegating to `pyside6_dark_theme`.
- Call `self.finalize_setup()` at the end of `WinRoboMainWindow.__init__()` after menus and central widgets are constructed.
- Avoid hardcoding hex colors in `setStyleSheet(...)` for standard widgets so Dark/Light/custom preset switching via `DarkThemeManager` and `open_color_settings_dialog(...)` works cleanly.
- Persist user-customized theme configs into `AppSettings.theme_config` via `SettingsManager`.

### 2. Theme-Adaptive SVG Icons

- Always bind icons through `src/winrobo/gui/icons.py` so they automatically recolor on theme switches:
  - Buttons (`QPushButton` / `QAbstractButton`): `bind_button_icon(btn, "btn_xxx.svg", size=16)`
  - Menu & Tray actions (`QAction`): `bind_action_icon(action, "btn_xxx.svg")`
  - Tabs (`QTabWidget`): load `SvgPictogramIcon`, **keep a strong reference** (e.g. `self._tab_icons.append(icon)`), and call `icon.bind_tab(self.tabs, page)`.
- If adding a new icon, place a monochrome SVG under `src/winrobo/assets/icons/` using `btn_<name>.svg` or `tab_<name>.svg` naming.

### 3. UI Layout Definition (`.ui` Files Required)

- **Define UI layouts using Qt Designer `.ui` files** rather than building widget trees purely in Python code (e.g., place `.ui` files alongside views/dialogs or in a dedicated `ui/` directory).
- Either loading strategy is acceptable depending on the component's needs:
  - **Runtime loading (`QUiLoader`)**: Load `.ui` files dynamically via `PySide6.QtUiTools.QUiLoader` (no codegen step; ideal for rapid iteration).
  - **Ahead-of-time compilation (`pyside6-uic`)**: Compile `*.ui` to `ui_*.py` via `uv run pyside6-uic <file>.ui -o ui_<file>.py` (strong IDE completion and static type checking; convenient for Nuitka/frozen builds).
- Keep Python view/dialog classes focused on signal/slot wiring, icon binding (`bind_button_icon` / `bind_action_icon`), state management, and controller logic.

### 4. Views, Dialogs, and Non-Blocking Execution (`QThread` / `Signal`)

- Keep `QWidget` views self-contained: load the `.ui` definition in `__init__` / `_setup_ui`, expose state transitions and cross-view notifications as typed `Signal(...)` attributes, and connect them in `WinRoboMainWindow`.
- Always pass `parent` (`self` or enclosing container) to child widgets to ensure proper Qt ownership and cleanup.
- Use Qt6 scoped enums explicitly (e.g., `Qt.DropAction.CopyAction`, `QHeaderView.ResizeMode.Stretch`, `QTableWidget.SelectionBehavior.SelectRows`).
- Never block the GUI event loop with long-running tasks (script execution, model downloads, network/IO, background callbacks):
  - Wrap background work in a `QThread` subclass emitting `Signal`s for progress/logs/completion, keep a reference on `self` (e.g. `self._worker`), and provide a `cancel()` path.
  - Bridge non-Qt background thread callbacks (e.g., `SchedulerEngine`, `GlobalEmergencyStop`) through `Signal.emit` on `QObject`/`QWidget` before touching UI widgets.
- Respect tray residency and clean shutdown: `closeEvent` hides to tray when `minimize_to_tray_on_close` is enabled unless `_force_quit` is set; `quit_application()` stops failsafe, running workers, scheduler, and hides tray.

### 5. Offscreen GUI Verification (`QT_QPA_PLATFORM=offscreen`)

Every UI change must be verified with automated offscreen tests in `tests/test_gui.py` using `pytest` and `pytest-qt` (`qtbot`) where helpful:

1. Ensure `os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")` is set before importing `PySide6.QtWidgets` (or configure `QT_QPA_PLATFORM=offscreen` in the test environment).
2. Reuse the singleton `QApplication` (via `pytest-qt`'s `qapp`/`qtbot` fixtures or `_get_app()`) and isolate workspace data with pytest's `tmp_path` (`WinRoboMainWindow(data_dir=tmp_path, start_scheduler=...)`).
3. Exercise real widget interactions:
   - Tab/button/menu actions (`qtbot.mouseClick(...)` / `.click()` / `.trigger()`) and icon presence (`not icon.isNull()`).
   - Dynamic theme switching (`ThemeMode.DARK` ↔ `ThemeMode.LIGHT`) and icon recoloring (`cacheKey()` diff).
   - Modal dialogs: monkeypatch `QDialog.exec` or instantiate + `show()` + `app.processEvents()` + `close()` so tests never hang.
   - Async `QThread` workers: use `qtbot.waitSignal(...)` / `qtbot.waitUntil(...)` or drive the event loop with `app.processEvents()` up to a deadline until completion signal fires.
4. Always clean up in a `finally:` block (`win._force_quit = True`, stop failsafe/scheduler, `win.tray.hide()`, `win.close()`, `app.processEvents()`).

### 6. Validation Commands

Run GUI tests and linter after changes:

```powershell
uv run pytest tests/test_gui.py
```

If broader regressions are possible, run the full test suite and ruff check:

```powershell
uv run pytest
uv run ruff check src/winrobo/gui tests/test_gui.py
```
