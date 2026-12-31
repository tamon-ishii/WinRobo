# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'recorder_view.ui'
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
from PySide6.QtWidgets import (QApplication, QCheckBox, QHBoxLayout, QLabel,
    QLineEdit, QPlainTextEdit, QPushButton, QSizePolicy,
    QSpacerItem, QVBoxLayout, QWidget)

class Ui_RecorderView(object):
    def setupUi(self, RecorderView):
        if not RecorderView.objectName():
            RecorderView.setObjectName(u"RecorderView")
        self.root_layout = QVBoxLayout(RecorderView)
        self.root_layout.setObjectName(u"root_layout")
        self.lbl_description = QLabel(RecorderView)
        self.lbl_description.setObjectName(u"lbl_description")

        self.root_layout.addWidget(self.lbl_description)

        self.ctrl_layout = QHBoxLayout()
        self.ctrl_layout.setObjectName(u"ctrl_layout")
        self.btn_start = QPushButton(RecorderView)
        self.btn_start.setObjectName(u"btn_start")

        self.ctrl_layout.addWidget(self.btn_start)

        self.btn_pause = QPushButton(RecorderView)
        self.btn_pause.setObjectName(u"btn_pause")
        self.btn_pause.setEnabled(False)

        self.ctrl_layout.addWidget(self.btn_pause)

        self.btn_stop = QPushButton(RecorderView)
        self.btn_stop.setObjectName(u"btn_stop")
        self.btn_stop.setEnabled(False)

        self.ctrl_layout.addWidget(self.btn_stop)

        self.chk_insert_sleeps = QCheckBox(RecorderView)
        self.chk_insert_sleeps.setObjectName(u"chk_insert_sleeps")

        self.ctrl_layout.addWidget(self.chk_insert_sleeps)

        self.ctrl_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.ctrl_layout.addItem(self.ctrl_spacer)


        self.root_layout.addLayout(self.ctrl_layout)

        self.status_label = QLabel(RecorderView)
        self.status_label.setObjectName(u"status_label")

        self.root_layout.addWidget(self.status_label)

        self.preview_editor = QPlainTextEdit(RecorderView)
        self.preview_editor.setObjectName(u"preview_editor")
        font = QFont()
        font.setFamilies([u"Consolas"])
        font.setPointSize(10)
        self.preview_editor.setFont(font)

        self.root_layout.addWidget(self.preview_editor)

        self.save_row = QHBoxLayout()
        self.save_row.setObjectName(u"save_row")
        self.lbl_save_name = QLabel(RecorderView)
        self.lbl_save_name.setObjectName(u"lbl_save_name")

        self.save_row.addWidget(self.lbl_save_name)

        self.name_edit = QLineEdit(RecorderView)
        self.name_edit.setObjectName(u"name_edit")

        self.save_row.addWidget(self.name_edit)

        self.btn_send = QPushButton(RecorderView)
        self.btn_send.setObjectName(u"btn_send")

        self.save_row.addWidget(self.btn_send)


        self.root_layout.addLayout(self.save_row)


        self.retranslateUi(RecorderView)

        QMetaObject.connectSlotsByName(RecorderView)
    # setupUi

    def retranslateUi(self, RecorderView):
        self.lbl_description.setText(QCoreApplication.translate("RecorderView", u"\u64cd\u4f5c\u9332\u753b\u304b\u3089 WinRobo Python \u30b9\u30af\u30ea\u30d7\u30c8\u3092\u81ea\u52d5\u751f\u6210\u3057\u307e\u3059\u3002", None))
        self.btn_start.setText(QCoreApplication.translate("RecorderView", u"\u9332\u753b\u958b\u59cb", None))
        self.btn_pause.setText(QCoreApplication.translate("RecorderView", u"\u4e00\u6642\u505c\u6b62", None))
        self.btn_stop.setText(QCoreApplication.translate("RecorderView", u"\u9332\u753b\u505c\u6b62\u30fb\u30b3\u30fc\u30c9\u751f\u6210", None))
        self.chk_insert_sleeps.setText(QCoreApplication.translate("RecorderView", u"1\u79d2\u4ee5\u4e0a\u306e\u5f85\u6a5f\u3092 wr.sleep() \u3068\u3057\u3066\u81ea\u52d5\u633f\u5165", None))
        self.status_label.setText(QCoreApplication.translate("RecorderView", u"\u5f85\u6a5f\u4e2d (\u30a4\u30d9\u30f3\u30c8\u6570: 0) | \u9332\u753b\u505c\u6b62\u30db\u30c3\u30c8\u30ad\u30fc: Ctrl+Alt+F9", None))
        self.preview_editor.setPlaceholderText(QCoreApplication.translate("RecorderView", u"\u9332\u753b\u505c\u6b62\u5f8c\u306b\u751f\u6210\u3055\u308c\u305f Python \u30b3\u30fc\u30c9\u304c\u8868\u793a\u3055\u308c\u307e\u3059...", None))
        self.lbl_save_name.setText(QCoreApplication.translate("RecorderView", u"\u4fdd\u5b58\u30b9\u30af\u30ea\u30d7\u30c8\u540d:", None))
        self.name_edit.setText(QCoreApplication.translate("RecorderView", u"RecordedScript", None))
        self.btn_send.setText(QCoreApplication.translate("RecorderView", u"\u30b9\u30af\u30ea\u30d7\u30c8\u3068\u3057\u3066\u4fdd\u5b58\u30fb\u30a8\u30c7\u30a3\u30bf\u3078\u53cd\u6620", None))
        pass
    # retranslateUi

