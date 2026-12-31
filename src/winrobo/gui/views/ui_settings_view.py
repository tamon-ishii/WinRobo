# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'settings_view.ui'
##
## Created by: Qt User Interface Compiler version 6.12.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFormLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSizePolicy, QSpacerItem, QVBoxLayout,
    QWidget)

class Ui_SettingsView(object):
    def setupUi(self, SettingsView):
        if not SettingsView.objectName():
            SettingsView.setObjectName(u"SettingsView")
        self.root_layout = QVBoxLayout(SettingsView)
        self.root_layout.setObjectName(u"root_layout")
        self.vis_box = QGroupBox(SettingsView)
        self.vis_box.setObjectName(u"vis_box")
        self.vis_form = QFormLayout(self.vis_box)
        self.vis_form.setObjectName(u"vis_form")
        self.lbl_ep = QLabel(self.vis_box)
        self.lbl_ep.setObjectName(u"lbl_ep")

        self.vis_form.setWidget(0, QFormLayout.ItemRole.LabelRole, self.lbl_ep)

        self.ep_combo = QComboBox(self.vis_box)
        self.ep_combo.addItem("")
        self.ep_combo.addItem("")
        self.ep_combo.addItem("")
        self.ep_combo.addItem("")
        self.ep_combo.setObjectName(u"ep_combo")

        self.vis_form.setWidget(0, QFormLayout.ItemRole.FieldRole, self.ep_combo)

        self.lbl_models_dir = QLabel(self.vis_box)
        self.lbl_models_dir.setObjectName(u"lbl_models_dir")

        self.vis_form.setWidget(1, QFormLayout.ItemRole.LabelRole, self.lbl_models_dir)

        self.models_dir_edit = QLineEdit(self.vis_box)
        self.models_dir_edit.setObjectName(u"models_dir_edit")

        self.vis_form.setWidget(1, QFormLayout.ItemRole.FieldRole, self.models_dir_edit)

        self.chk_lazy_caption = QCheckBox(self.vis_box)
        self.chk_lazy_caption.setObjectName(u"chk_lazy_caption")

        self.vis_form.setWidget(2, QFormLayout.ItemRole.SpanningRole, self.chk_lazy_caption)

        self.lbl_model_status = QLabel(self.vis_box)
        self.lbl_model_status.setObjectName(u"lbl_model_status")

        self.vis_form.setWidget(3, QFormLayout.ItemRole.LabelRole, self.lbl_model_status)

        self.model_status_label = QLabel(self.vis_box)
        self.model_status_label.setObjectName(u"model_status_label")

        self.vis_form.setWidget(3, QFormLayout.ItemRole.FieldRole, self.model_status_label)

        self.dl_row = QHBoxLayout()
        self.dl_row.setObjectName(u"dl_row")
        self.btn_import_local = QPushButton(self.vis_box)
        self.btn_import_local.setObjectName(u"btn_import_local")

        self.dl_row.addWidget(self.btn_import_local)

        self.btn_download = QPushButton(self.vis_box)
        self.btn_download.setObjectName(u"btn_download")

        self.dl_row.addWidget(self.btn_download)

        self.btn_refresh_models = QPushButton(self.vis_box)
        self.btn_refresh_models.setObjectName(u"btn_refresh_models")

        self.dl_row.addWidget(self.btn_refresh_models)

        self.dl_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.dl_row.addItem(self.dl_spacer)


        self.vis_form.setLayout(4, QFormLayout.ItemRole.SpanningRole, self.dl_row)


        self.root_layout.addWidget(self.vis_box)

        self.gen_box = QGroupBox(SettingsView)
        self.gen_box.setObjectName(u"gen_box")
        self.gen_form = QFormLayout(self.gen_box)
        self.gen_form.setObjectName(u"gen_form")
        self.chk_offline = QCheckBox(self.gen_box)
        self.chk_offline.setObjectName(u"chk_offline")

        self.gen_form.setWidget(0, QFormLayout.ItemRole.SpanningRole, self.chk_offline)

        self.chk_tray_close = QCheckBox(self.gen_box)
        self.chk_tray_close.setObjectName(u"chk_tray_close")

        self.gen_form.setWidget(1, QFormLayout.ItemRole.SpanningRole, self.chk_tray_close)

        self.chk_startup = QCheckBox(self.gen_box)
        self.chk_startup.setObjectName(u"chk_startup")

        self.gen_form.setWidget(2, QFormLayout.ItemRole.SpanningRole, self.chk_startup)

        self.lbl_theme = QLabel(self.gen_box)
        self.lbl_theme.setObjectName(u"lbl_theme")

        self.gen_form.setWidget(3, QFormLayout.ItemRole.LabelRole, self.lbl_theme)

        self.btn_theme_dialog = QPushButton(self.gen_box)
        self.btn_theme_dialog.setObjectName(u"btn_theme_dialog")

        self.gen_form.setWidget(3, QFormLayout.ItemRole.FieldRole, self.btn_theme_dialog)


        self.root_layout.addWidget(self.gen_box)

        self.btn_row = QHBoxLayout()
        self.btn_row.setObjectName(u"btn_row")
        self.btn_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.btn_row.addItem(self.btn_spacer)

        self.status_label = QLabel(SettingsView)
        self.status_label.setObjectName(u"status_label")

        self.btn_row.addWidget(self.status_label)

        self.btn_save = QPushButton(SettingsView)
        self.btn_save.setObjectName(u"btn_save")

        self.btn_row.addWidget(self.btn_save)


        self.root_layout.addLayout(self.btn_row)

        self.bottom_spacer = QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.root_layout.addItem(self.bottom_spacer)


        self.retranslateUi(SettingsView)

        QMetaObject.connectSlotsByName(SettingsView)
    # setupUi

    def retranslateUi(self, SettingsView):
        self.vis_box.setTitle(QCoreApplication.translate("SettingsView", u"\u30ed\u30fc\u30ab\u30eb ONNX OmniParser \u8a2d\u5b9a", None))
        self.lbl_ep.setText(QCoreApplication.translate("SettingsView", u"Execution Provider:", None))
        self.ep_combo.setItemText(0, QCoreApplication.translate("SettingsView", u"auto", None))
        self.ep_combo.setItemText(1, QCoreApplication.translate("SettingsView", u"dml", None))
        self.ep_combo.setItemText(2, QCoreApplication.translate("SettingsView", u"cuda", None))
        self.ep_combo.setItemText(3, QCoreApplication.translate("SettingsView", u"cpu", None))

        self.lbl_models_dir.setText(QCoreApplication.translate("SettingsView", u"\u30e2\u30c7\u30eb\u4fdd\u5b58\u5148:", None))
        self.models_dir_edit.setPlaceholderText(QCoreApplication.translate("SettingsView", u"\u7a7a\u6b04\u306e\u5834\u5408\u306f\u30c7\u30d5\u30a9\u30eb\u30c8\u30c7\u30fc\u30bf\u30c7\u30a3\u30ec\u30af\u30c8\u30ea\u3092\u4f7f\u7528", None))
        self.chk_lazy_caption.setText(QCoreApplication.translate("SettingsView", u"OCR \u4e00\u81f4\u6642\u306b Florence-2 \u30ad\u30e3\u30d7\u30b7\u30e7\u30f3\u3092\u30b9\u30ad\u30c3\u30d7 (\u9ad8\u901f\u5316)", None))
        self.lbl_model_status.setText(QCoreApplication.translate("SettingsView", u"\u30e2\u30c7\u30eb\u72b6\u614b:", None))
        self.model_status_label.setText("")
        self.btn_import_local.setText(QCoreApplication.translate("SettingsView", u"\u30aa\u30d5\u30e9\u30a4\u30f3 ONNX \u30e2\u30c7\u30eb\u3092\u53d6\u8fbc (Zip/\u30d5\u30a9\u30eb\u30c0)", None))
        self.btn_download.setText(QCoreApplication.translate("SettingsView", u"ONNX \u30e2\u30c7\u30eb\u3092\u30c0\u30a6\u30f3\u30ed\u30fc\u30c9", None))
        self.btn_refresh_models.setText(QCoreApplication.translate("SettingsView", u"\u72b6\u614b\u78ba\u8a8d", None))
        self.gen_box.setTitle(QCoreApplication.translate("SettingsView", u"\u5e38\u99d0\u30fb\u30bb\u30ad\u30e5\u30ea\u30c6\u30a3\u30fb\u5168\u822c\u8a2d\u5b9a", None))
        self.chk_offline.setText(QCoreApplication.translate("SettingsView", u"\u5b8c\u5168\u30aa\u30d5\u30e9\u30a4\u30f3\u30e2\u30fc\u30c9\uff08\u30a2\u30d7\u30ea\u672c\u4f53\u304b\u3089\u306e\u5916\u90e8\u30cd\u30c3\u30c8\u901a\u4fe1\u3092\u5b8c\u5168\u306b\u906e\u65ad\uff09", None))
        self.chk_tray_close.setText(QCoreApplication.translate("SettingsView", u"\u30a6\u30a3\u30f3\u30c9\u30a6\u3092\u9589\u3058\u308b (\u00d7) \u6642\u306b\u30bf\u30b9\u30af\u30c8\u30ec\u30a4\u3078\u683c\u7d0d\u3059\u308b", None))
        self.chk_startup.setText(QCoreApplication.translate("SettingsView", u"Windows \u30ed\u30b0\u30a4\u30f3\u6642\u306b\u30c8\u30ec\u30a4\u6700\u5c0f\u5316\u3067\u81ea\u52d5\u8d77\u52d5\u3059\u308b", None))
        self.lbl_theme.setText(QCoreApplication.translate("SettingsView", u"\u5916\u89b3\u30fb\u30c6\u30fc\u30de:", None))
        self.btn_theme_dialog.setText(QCoreApplication.translate("SettingsView", u"\u30c6\u30fc\u30de\uff06\u30ab\u30e9\u30fc\u8a2d\u5b9a\u30c0\u30a4\u30a2\u30ed\u30b0\u3092\u958b\u304f...", None))
        self.status_label.setText("")
        self.btn_save.setText(QCoreApplication.translate("SettingsView", u"\u8a2d\u5b9a\u3092\u4fdd\u5b58", None))
        pass
    # retranslateUi

