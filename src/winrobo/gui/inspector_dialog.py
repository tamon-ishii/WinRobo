"""GUI UIMap / Screen Inspector dialog for discovering UIA buttons and ONNX visual elements."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from winrobo.config.settings import AppSettings, SettingsManager
from winrobo.core.native_backend import PywinautoBackend
from winrobo.gui.icons import bind_button_icon
from winrobo.vision.model_manager import OnnxModelManager
from winrobo.vision.pipeline import OmniParserOnnxPipeline
from winrobo.vision.screen_capture import capture_screen, capture_window

CONTROL_TYPE_FILTERS: list[tuple[str, str | None]] = [
    ("すべて", None),
    ("Button (ボタン)", "Button"),
    ("Edit (入力欄)", "Edit"),
    ("MenuItem (メニュー)", "MenuItem"),
    ("CheckBox (チェックボックス)", "CheckBox"),
    ("ComboBox (コンボボックス)", "ComboBox"),
    ("TabItem (タブ)", "TabItem"),
    ("ListItem (リスト項目)", "ListItem"),
    ("Text (テキスト)", "Text"),
]


class UiInspectorDialog(QDialog):
    """Interactive inspector to read UIMap (UIA buttons/controls) and ONNX visual elements."""

    snippet_selected = Signal(str)

    def __init__(
        self,
        *,
        app_settings: AppSettings | None = None,
        native_backend: PywinautoBackend | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("WinRobo - UIMap / 画面インスペクタ")
        self.resize(860, 560)
        self._settings = app_settings or SettingsManager().load()
        self._backend = native_backend or PywinautoBackend()
        self._items: list[dict[str, Any]] = []

        self._build_ui()
        self.refresh_windows()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        top.addWidget(QLabel("対象ウィンドウ:", self))
        self.window_combo = QComboBox(self)
        top.addWidget(self.window_combo, 1)

        self.btn_refresh_win = QPushButton("ウィンドウ再読込", self)
        bind_button_icon(self.btn_refresh_win, "btn_refresh.svg")
        self.btn_refresh_win.clicked.connect(self.refresh_windows)
        top.addWidget(self.btn_refresh_win)
        layout.addLayout(top)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("ControlType:", self))
        self.control_combo = QComboBox(self)
        for label, value in CONTROL_TYPE_FILTERS:
            self.control_combo.addItem(label, value)
        filter_row.addWidget(self.control_combo)

        self.btn_scan_ui = QPushButton("UIMap 取得 (UIA)", self)
        self.btn_scan_vision = QPushButton("視覚認識 (ONNX)", self)
        self.btn_scan_both = QPushButton("統合スキャン", self)
        bind_button_icon(self.btn_scan_ui, "btn_inspect.svg")
        bind_button_icon(self.btn_scan_vision, "btn_inspect.svg")
        bind_button_icon(self.btn_scan_both, "btn_inspect.svg")
        self.btn_scan_ui.clicked.connect(self.scan_uia)
        self.btn_scan_vision.clicked.connect(self.scan_vision)
        self.btn_scan_both.clicked.connect(self.scan_hybrid)

        filter_row.addWidget(self.btn_scan_ui)
        filter_row.addWidget(self.btn_scan_vision)
        filter_row.addWidget(self.btn_scan_both)
        filter_row.addStretch(1)
        layout.addLayout(filter_row)

        self.table = QTableWidget(0, 6, self)
        self.table.setHorizontalHeaderLabels(
            ["ソース", "ControlType", "ラベル", "AutomationId", "中心座標", "状態"]
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        self.status_label = QLabel("ウィンドウを選択してスキャンしてください", self)
        bottom.addWidget(self.status_label, 1)

        self.btn_copy_code = QPushButton("コードをコピー", self)
        self.btn_insert_code = QPushButton("エディタに挿入", self)
        self.btn_close = QPushButton("閉じる", self)
        bind_button_icon(self.btn_copy_code, "btn_copy.svg")
        bind_button_icon(self.btn_insert_code, "btn_insert.svg")
        bind_button_icon(self.btn_close, "btn_clear.svg")
        self.btn_copy_code.clicked.connect(self.copy_selected_snippet)
        self.btn_insert_code.clicked.connect(self.emit_selected_snippet)
        self.btn_close.clicked.connect(self.accept)

        bottom.addWidget(self.btn_copy_code)
        bottom.addWidget(self.btn_insert_code)
        bottom.addWidget(self.btn_close)
        layout.addLayout(bottom)

    def refresh_windows(self) -> None:
        self.window_combo.clear()
        windows = self._backend.list_windows()
        for w in windows:
            self.window_combo.addItem(f"[{w['hwnd']}] {w['title']}", w["title"])
        self.status_label.setText(f"{len(windows)} 件のウィンドウを検出しました")

    def _populate_table(self, items: list[dict[str, Any]]) -> None:
        self._items = items
        self.table.setRowCount(len(items))
        for row, item in enumerate(items):
            center = item.get("center", [0, 0])
            source = str(item.get("source", ""))
            ctype = str(item.get("control_type", ""))
            label = str(item.get("label", ""))
            auto_id = str(item.get("automation_id", ""))
            if "enabled" in item:
                state = "有効" if item["enabled"] else "無効"
            elif "confidence" in item:
                state = f"conf={item['confidence']:.2f}"
            else:
                state = ""

            self.table.setItem(row, 0, QTableWidgetItem(source))
            self.table.setItem(row, 1, QTableWidgetItem(ctype))
            self.table.setItem(row, 2, QTableWidgetItem(label))
            self.table.setItem(row, 3, QTableWidgetItem(auto_id))
            self.table.setItem(row, 4, QTableWidgetItem(f"({center[0]}, {center[1]})"))
            self.table.setItem(row, 5, QTableWidgetItem(state))

    def scan_uia(self) -> list[dict[str, Any]]:
        title = self.window_combo.currentData()
        if not title:
            self.status_label.setText("対象ウィンドウが選択されていません")
            return []
        control_type = self.control_combo.currentData()
        try:
            ref = self._backend.find_window(str(title), timeout=2.0)
            elems = [e.to_dict() for e in self._backend.list_elements(ref, control_type=control_type)]
            self._populate_table(elems)
            self.status_label.setText(f"UIA 要素を {len(elems)} 件取得しました")
            return elems
        except Exception as exc:
            self.status_label.setText(f"UIA 取得エラー: {exc}")
            return []

    def scan_vision(self) -> list[dict[str, Any]]:
        title = self.window_combo.currentData()
        try:
            if title:
                ref = self._backend.find_window(str(title), timeout=2.0)
                shot = capture_window(ref.hwnd)
            else:
                shot = capture_screen()
            pipeline = OmniParserOnnxPipeline(
                model_manager=OnnxModelManager(
                    vision_settings=self._settings.vision,
                    offline_mode=self._settings.offline_mode,
                ),
                vision_settings=self._settings.vision,
            )
            vis = pipeline.parse(shot.image, offset=shot.offset)
            items = [
                {
                    "source": e.source,
                    "control_type": "",
                    "label": e.label,
                    "automation_id": "",
                    "bbox": list(e.bbox),
                    "center": list(e.center),
                    "confidence": e.confidence,
                }
                for e in vis
            ]
            self._populate_table(items)
            self.status_label.setText(f"視覚認識要素を {len(items)} 件取得しました")
            return items
        except Exception as exc:
            self.status_label.setText(f"視覚認識エラー: {exc}")
            return []

    def scan_hybrid(self) -> list[dict[str, Any]]:
        uia_items = self.scan_uia()
        vis_items = self.scan_vision()
        combined = uia_items + vis_items
        self._populate_table(combined)
        self.status_label.setText(
            f"統合スキャン完了: UIA {len(uia_items)} 件 + 視覚認識 {len(vis_items)} 件"
        )
        return combined

    def build_selected_snippet(self) -> str:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._items):
            return ""
        item = self._items[row]
        label = str(item.get("label") or item.get("automation_id") or "")
        source = str(item.get("source", ""))
        ctype = str(item.get("control_type", ""))
        if source == "uia":
            if ctype:
                return f'win.click({label!r}, mode="native", control_type={ctype!r})\n'
            return f'win.click({label!r}, mode="native")\n'
        return f'win.click({label!r}, mode="vision")\n'

    def copy_selected_snippet(self) -> str:
        snippet = self.build_selected_snippet()
        if not snippet:
            self.status_label.setText("要素行を選択してください")
            return ""
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.clipboard().setText(snippet)
        self.status_label.setText(f"クリップボードにコピーしました: {snippet.strip()}")
        return snippet

    def emit_selected_snippet(self) -> str:
        snippet = self.build_selected_snippet()
        if not snippet:
            self.status_label.setText("要素行を選択してください")
            return ""
        self.snippet_selected.emit(snippet)
        self.status_label.setText(f"エディタに挿入しました: {snippet.strip()}")
        return snippet
