# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'scripts_view.ui'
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
from PySide6.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
    QPushButton, QSizePolicy, QSplitter, QVBoxLayout,
    QWidget)

class Ui_ScriptsView(object):
    def setupUi(self, ScriptsView):
        if not ScriptsView.objectName():
            ScriptsView.setObjectName(u"ScriptsView")
        self.root_layout = QVBoxLayout(ScriptsView)
        self.root_layout.setObjectName(u"root_layout")
        self.splitter = QSplitter(ScriptsView)
        self.splitter.setObjectName(u"splitter")
        self.splitter.setOrientation(Qt.Orientation.Horizontal)
        self.left_pane = QWidget(self.splitter)
        self.left_pane.setObjectName(u"left_pane")
        self.left_layout = QVBoxLayout(self.left_pane)
        self.left_layout.setObjectName(u"left_layout")
        self.left_layout.setContentsMargins(0, 0, 0, 0)
        self.lbl_scripts = QLabel(self.left_pane)
        self.lbl_scripts.setObjectName(u"lbl_scripts")

        self.left_layout.addWidget(self.lbl_scripts)

        self.script_list = QListWidget(self.left_pane)
        self.script_list.setObjectName(u"script_list")

        self.left_layout.addWidget(self.script_list)

        self.list_btns = QHBoxLayout()
        self.list_btns.setObjectName(u"list_btns")
        self.btn_new = QPushButton(self.left_pane)
        self.btn_new.setObjectName(u"btn_new")

        self.list_btns.addWidget(self.btn_new)

        self.btn_delete = QPushButton(self.left_pane)
        self.btn_delete.setObjectName(u"btn_delete")

        self.list_btns.addWidget(self.btn_delete)


        self.left_layout.addLayout(self.list_btns)

        self.splitter.addWidget(self.left_pane)
        self.right_pane = QWidget(self.splitter)
        self.right_pane.setObjectName(u"right_pane")
        self.right_layout = QVBoxLayout(self.right_pane)
        self.right_layout.setObjectName(u"right_layout")
        self.right_layout.setContentsMargins(0, 0, 0, 0)
        self.top_bar = QHBoxLayout()
        self.top_bar.setObjectName(u"top_bar")
        self.lbl_name = QLabel(self.right_pane)
        self.lbl_name.setObjectName(u"lbl_name")

        self.top_bar.addWidget(self.lbl_name)

        self.name_edit = QLineEdit(self.right_pane)
        self.name_edit.setObjectName(u"name_edit")

        self.top_bar.addWidget(self.name_edit)

        self.btn_save = QPushButton(self.right_pane)
        self.btn_save.setObjectName(u"btn_save")

        self.top_bar.addWidget(self.btn_save)

        self.btn_check = QPushButton(self.right_pane)
        self.btn_check.setObjectName(u"btn_check")

        self.top_bar.addWidget(self.btn_check)

        self.btn_run = QPushButton(self.right_pane)
        self.btn_run.setObjectName(u"btn_run")

        self.top_bar.addWidget(self.btn_run)

        self.btn_stop = QPushButton(self.right_pane)
        self.btn_stop.setObjectName(u"btn_stop")
        self.btn_stop.setEnabled(False)

        self.top_bar.addWidget(self.btn_stop)


        self.right_layout.addLayout(self.top_bar)

        self.code_editor = QPlainTextEdit(self.right_pane)
        self.code_editor.setObjectName(u"code_editor")
        font = QFont()
        font.setFamilies([u"Consolas"])
        font.setPointSize(10)
        self.code_editor.setFont(font)

        self.right_layout.addWidget(self.code_editor)

        self.snippet_bar = QHBoxLayout()
        self.snippet_bar.setObjectName(u"snippet_bar")
        self.lbl_snippet = QLabel(self.right_pane)
        self.lbl_snippet.setObjectName(u"lbl_snippet")

        self.snippet_bar.addWidget(self.lbl_snippet)

        self.snippet_combo = QComboBox(self.right_pane)
        self.snippet_combo.setObjectName(u"snippet_combo")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.snippet_combo.sizePolicy().hasHeightForWidth())
        self.snippet_combo.setSizePolicy(sizePolicy)

        self.snippet_bar.addWidget(self.snippet_combo)

        self.btn_insert_snippet = QPushButton(self.right_pane)
        self.btn_insert_snippet.setObjectName(u"btn_insert_snippet")

        self.snippet_bar.addWidget(self.btn_insert_snippet)

        self.btn_inspector = QPushButton(self.right_pane)
        self.btn_inspector.setObjectName(u"btn_inspector")

        self.snippet_bar.addWidget(self.btn_inspector)


        self.right_layout.addLayout(self.snippet_bar)

        self.status_label = QLabel(self.right_pane)
        self.status_label.setObjectName(u"status_label")

        self.right_layout.addWidget(self.status_label)

        self.splitter.addWidget(self.right_pane)

        self.root_layout.addWidget(self.splitter)


        self.retranslateUi(ScriptsView)

        QMetaObject.connectSlotsByName(ScriptsView)
    # setupUi

    def retranslateUi(self, ScriptsView):
        self.lbl_scripts.setText(QCoreApplication.translate("ScriptsView", u"\u30b9\u30af\u30ea\u30d7\u30c8\u4e00\u89a7", None))
        self.btn_new.setText(QCoreApplication.translate("ScriptsView", u"\u65b0\u898f\u4f5c\u6210", None))
        self.btn_delete.setText(QCoreApplication.translate("ScriptsView", u"\u524a\u9664", None))
        self.lbl_name.setText(QCoreApplication.translate("ScriptsView", u"\u540d\u524d:", None))
        self.name_edit.setPlaceholderText(QCoreApplication.translate("ScriptsView", u"\u30b9\u30af\u30ea\u30d7\u30c8\u540d", None))
        self.btn_save.setText(QCoreApplication.translate("ScriptsView", u"\u4fdd\u5b58", None))
        self.btn_check.setText(QCoreApplication.translate("ScriptsView", u"\u69cb\u6587\u30c1\u30a7\u30c3\u30af", None))
        self.btn_run.setText(QCoreApplication.translate("ScriptsView", u"\u5b9f\u884c", None))
        self.btn_stop.setText(QCoreApplication.translate("ScriptsView", u"\u7dca\u6025\u505c\u6b62", None))
        self.lbl_snippet.setText(QCoreApplication.translate("ScriptsView", u"API \u30b9\u30cb\u30da\u30c3\u30c8:", None))
        self.btn_insert_snippet.setText(QCoreApplication.translate("ScriptsView", u"\u633f\u5165", None))
        self.btn_inspector.setText(QCoreApplication.translate("ScriptsView", u"UI \u30a4\u30f3\u30b9\u30da\u30af\u30bf...", None))
        self.status_label.setText(QCoreApplication.translate("ScriptsView", u"\u5f85\u6a5f\u4e2d", None))
        pass
    # retranslateUi

