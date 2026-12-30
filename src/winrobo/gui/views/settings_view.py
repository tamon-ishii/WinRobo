"""Application settings view (local ONNX OmniParser models, offline policy, tray & startup)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from winrobo.config.settings import AppSettings, SettingsManager
from winrobo.config.startup import is_startup_enabled, set_startup_enabled
from winrobo.gui.icons import bind_button_icon
from winrobo.vision.model_manager import OnnxModelManager


class ModelDownloadWorker(QThread):
    progress = Signal(str)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, mgr: OnnxModelManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._mgr = mgr

    def run(self) -> None:
        try:
            self._mgr.download_icon_detect(progress_cb=self.progress.emit)
            self._mgr.download_icon_caption(progress_cb=self.progress.emit)
            self.finished_ok.emit("ONNX モデルのダウンロードが完了しました。")
        except Exception as exc:
            self.failed.emit(str(exc))


class SettingsView(QWidget):
    settings_saved = Signal(object)
    theme_dialog_requested = Signal()

    def __init__(
        self,
        settings_manager: SettingsManager,
        settings: AppSettings,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.settings_manager = settings_manager
        self.settings = settings
        self._dl_worker: ModelDownloadWorker | None = None
        self._build_ui()
        self.load_from_settings(settings)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Vision ONNX group
        vis_box = QGroupBox("ローカル ONNX OmniParser 設定", self)
        vis_form = QFormLayout(vis_box)
        self.ep_combo = QComboBox(vis_box)
        self.ep_combo.addItems(["auto", "dml", "cuda", "cpu"])
        self.models_dir_edit = QLineEdit(vis_box)
        self.models_dir_edit.setPlaceholderText("空欄の場合はデフォルトデータディレクトリを使用")
        self.chk_lazy_caption = QCheckBox("OCR 一致時に Florence-2 キャプションをスキップ (高速化)", vis_box)
        self.model_status_label = QLabel("", vis_box)

        dl_row = QHBoxLayout()
        self.btn_import_local = QPushButton("オフライン ONNX モデルを取込 (Zip/フォルダ)", vis_box)
        self.btn_download = QPushButton("ONNX モデルをダウンロード", vis_box)
        self.btn_refresh_models = QPushButton("状態確認", vis_box)
        bind_button_icon(self.btn_import_local, "btn_import.svg")
        bind_button_icon(self.btn_download, "btn_download.svg")
        bind_button_icon(self.btn_refresh_models, "btn_refresh.svg")
        self.btn_import_local.clicked.connect(self.import_local_models_dialog)
        self.btn_download.clicked.connect(self.download_models)
        self.btn_refresh_models.clicked.connect(self.refresh_model_status)
        dl_row.addWidget(self.btn_import_local)
        dl_row.addWidget(self.btn_download)
        dl_row.addWidget(self.btn_refresh_models)
        dl_row.addStretch(1)

        vis_form.addRow("Execution Provider:", self.ep_combo)
        vis_form.addRow("モデル保存先:", self.models_dir_edit)
        vis_form.addRow(self.chk_lazy_caption)
        vis_form.addRow("モデル状態:", self.model_status_label)
        vis_form.addRow(dl_row)
        layout.addWidget(vis_box)

        # General / Tray / Privacy group
        gen_box = QGroupBox("常駐・セキュリティ・全般設定", self)
        gen_form = QFormLayout(gen_box)
        self.chk_offline = QCheckBox(
            "完全オフラインモード（アプリ本体からの外部ネット通信を完全に遮断）", gen_box
        )
        self.chk_offline.toggled.connect(self._on_offline_toggled)
        self.chk_tray_close = QCheckBox("ウィンドウを閉じる (×) 時にタスクトレイへ格納する", gen_box)
        self.chk_startup = QCheckBox("Windows ログイン時にトレイ最小化で自動起動する", gen_box)
        gen_form.addRow(self.chk_offline)
        gen_form.addRow(self.chk_tray_close)
        gen_form.addRow(self.chk_startup)
        self.btn_theme_dialog = QPushButton("テーマ＆カラー設定ダイアログを開く...", gen_box)
        bind_button_icon(self.btn_theme_dialog, "btn_palette.svg")
        self.btn_theme_dialog.clicked.connect(self.theme_dialog_requested.emit)
        gen_form.addRow("外観・テーマ:", self.btn_theme_dialog)
        layout.addWidget(gen_box)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self.status_label = QLabel("", self)
        btn_row.addWidget(self.status_label)
        self.btn_save = QPushButton("設定を保存", self)
        bind_button_icon(self.btn_save, "btn_save.svg")
        self.btn_save.clicked.connect(self.save_settings)
        btn_row.addWidget(self.btn_save)
        layout.addLayout(btn_row)
        layout.addStretch(1)

    def _on_offline_toggled(self, offline: bool) -> None:
        self.btn_download.setEnabled(not offline)

    def load_from_settings(self, s: AppSettings) -> None:
        self.settings = s
        self.ep_combo.setCurrentText(s.vision.execution_provider)
        self.models_dir_edit.setText(s.vision.models_dir)
        self.chk_lazy_caption.setChecked(s.vision.lazy_captioning)
        self.chk_offline.setChecked(s.offline_mode)
        self.chk_tray_close.setChecked(s.minimize_to_tray_on_close)
        self.chk_startup.setChecked(is_startup_enabled())
        self._on_offline_toggled(s.offline_mode)
        self.refresh_model_status()

    def refresh_model_status(self) -> None:
        mgr = OnnxModelManager(
            vision_settings=self.settings.vision, offline_mode=self.settings.offline_mode
        )
        st = mgr.status()
        d_txt = "配置済" if st.icon_detect_ready else "未配置"
        c_txt = "配置済" if st.icon_caption_ready else "未配置"
        self.model_status_label.setText(
            f"icon_detect: {d_txt} / icon_caption: {c_txt} | EPs: {', '.join(st.available_providers)}"
        )

    def save_settings(self) -> AppSettings:
        self.settings.vision.execution_provider = self.ep_combo.currentText()
        self.settings.vision.models_dir = self.models_dir_edit.text().strip()
        self.settings.vision.lazy_captioning = self.chk_lazy_caption.isChecked()
        self.settings.offline_mode = self.chk_offline.isChecked()
        self.settings.minimize_to_tray_on_close = self.chk_tray_close.isChecked()
        try:
            set_startup_enabled(self.chk_startup.isChecked(), minimized=True)
        except Exception:
            pass

        self.settings_manager.save(self.settings)
        self.status_label.setText("設定を保存しました")
        self.refresh_model_status()
        self.settings_saved.emit(self.settings)
        return self.settings

    def import_local_models_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "ONNX モデル (.zip / .onnx) を選択", "", "ONNX/Zip (*.zip *.onnx);;All Files (*)"
        )
        if not path:
            return
        mgr = OnnxModelManager(
            vision_settings=self.settings.vision, offline_mode=self.settings.offline_mode
        )
        try:
            imported = mgr.import_local_models(Path(path))
            self.status_label.setText(f"{len(imported)} 件のモデルファイルをオフライン取込しました")
            self.refresh_model_status()
        except Exception as exc:
            self.status_label.setText(f"取込エラー: {exc}")

    def download_models(self) -> None:
        self.btn_download.setEnabled(False)
        mgr = OnnxModelManager(
            vision_settings=self.settings.vision, offline_mode=self.settings.offline_mode
        )
        self._dl_worker = ModelDownloadWorker(mgr, self)
        self._dl_worker.progress.connect(self.status_label.setText)
        self._dl_worker.finished_ok.connect(self._on_download_done)
        self._dl_worker.failed.connect(self._on_download_failed)
        self._dl_worker.start()

    def _on_download_done(self, msg: str) -> None:
        self.btn_download.setEnabled(True)
        self.status_label.setText(msg)
        self.refresh_model_status()

    def _on_download_failed(self, err: str) -> None:
        self.btn_download.setEnabled(True)
        self.status_label.setText(f"ダウンロード失敗: {err}")
