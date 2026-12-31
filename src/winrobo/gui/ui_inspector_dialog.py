# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'inspector_dialog.ui'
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
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QDialog,
    QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QSizePolicy, QSpacerItem, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget)

class Ui_UiInspectorDialog(object):
    def setupUi(self, UiInspectorDialog):
        if not UiInspectorDialog.objectName():
            UiInspectorDialog.setObjectName(u"UiInspectorDialog")
        UiInspectorDialog.resize(860, 560)
        self.root_layout = QVBoxLayout(UiInspectorDialog)
        self.root_layout.setObjectName(u"root_layout")
        self.top_layout = QHBoxLayout()
        self.top_layout.setObjectName(u"top_layout")
        self.lbl_target_window = QLabel(UiInspectorDialog)
        self.lbl_target_window.setObjectName(u"lbl_target_window")

        self.top_layout.addWidget(self.lbl_target_window)

        self.window_combo = QComboBox(UiInspectorDialog)
        self.window_combo.setObjectName(u"window_combo")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.window_combo.sizePolicy().hasHeightForWidth())
        self.window_combo.setSizePolicy(sizePolicy)

        self.top_layout.addWidget(self.window_combo)

        self.btn_refresh_win = QPushButton(UiInspectorDialog)
        self.btn_refresh_win.setObjectName(u"btn_refresh_win")

        self.top_layout.addWidget(self.btn_refresh_win)


        self.root_layout.addLayout(self.top_layout)

        self.filter_row = QHBoxLayout()
        self.filter_row.setObjectName(u"filter_row")
        self.lbl_control_type = QLabel(UiInspectorDialog)
        self.lbl_control_type.setObjectName(u"lbl_control_type")

        self.filter_row.addWidget(self.lbl_control_type)

        self.control_combo = QComboBox(UiInspectorDialog)
        self.control_combo.setObjectName(u"control_combo")

        self.filter_row.addWidget(self.control_combo)

        self.btn_scan_ui = QPushButton(UiInspectorDialog)
        self.btn_scan_ui.setObjectName(u"btn_scan_ui")

        self.filter_row.addWidget(self.btn_scan_ui)

        self.btn_scan_vision = QPushButton(UiInspectorDialog)
        self.btn_scan_vision.setObjectName(u"btn_scan_vision")

        self.filter_row.addWidget(self.btn_scan_vision)

        self.btn_scan_both = QPushButton(UiInspectorDialog)
        self.btn_scan_both.setObjectName(u"btn_scan_both")

        self.filter_row.addWidget(self.btn_scan_both)

        self.filter_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.filter_row.addItem(self.filter_spacer)


        self.root_layout.addLayout(self.filter_row)

        self.table = QTableWidget(UiInspectorDialog)
        if (self.table.columnCount() < 6):
            self.table.setColumnCount(6)
        __qtablewidgetitem = QTableWidgetItem()
        self.table.setHorizontalHeaderItem(0, __qtablewidgetitem)
        __qtablewidgetitem1 = QTableWidgetItem()
        self.table.setHorizontalHeaderItem(1, __qtablewidgetitem1)
        __qtablewidgetitem2 = QTableWidgetItem()
        self.table.setHorizontalHeaderItem(2, __qtablewidgetitem2)
        __qtablewidgetitem3 = QTableWidgetItem()
        self.table.setHorizontalHeaderItem(3, __qtablewidgetitem3)
        __qtablewidgetitem4 = QTableWidgetItem()
        self.table.setHorizontalHeaderItem(4, __qtablewidgetitem4)
        __qtablewidgetitem5 = QTableWidgetItem()
        self.table.setHorizontalHeaderItem(5, __qtablewidgetitem5)
        self.table.setObjectName(u"table")
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setColumnCount(6)

        self.root_layout.addWidget(self.table)

        self.bottom_layout = QHBoxLayout()
        self.bottom_layout.setObjectName(u"bottom_layout")
        self.status_label = QLabel(UiInspectorDialog)
        self.status_label.setObjectName(u"status_label")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sizePolicy1.setHorizontalStretch(1)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.status_label.sizePolicy().hasHeightForWidth())
        self.status_label.setSizePolicy(sizePolicy1)

        self.bottom_layout.addWidget(self.status_label)

        self.btn_copy_code = QPushButton(UiInspectorDialog)
        self.btn_copy_code.setObjectName(u"btn_copy_code")

        self.bottom_layout.addWidget(self.btn_copy_code)

        self.btn_insert_code = QPushButton(UiInspectorDialog)
        self.btn_insert_code.setObjectName(u"btn_insert_code")

        self.bottom_layout.addWidget(self.btn_insert_code)

        self.btn_close = QPushButton(UiInspectorDialog)
        self.btn_close.setObjectName(u"btn_close")

        self.bottom_layout.addWidget(self.btn_close)


        self.root_layout.addLayout(self.bottom_layout)


        self.retranslateUi(UiInspectorDialog)

        QMetaObject.connectSlotsByName(UiInspectorDialog)
    # setupUi

    def retranslateUi(self, UiInspectorDialog):
        UiInspectorDialog.setWindowTitle(QCoreApplication.translate("UiInspectorDialog", u"WinRobo - UIMap / \u753b\u9762\u30a4\u30f3\u30b9\u30da\u30af\u30bf", None))
        self.lbl_target_window.setText(QCoreApplication.translate("UiInspectorDialog", u"\u5bfe\u8c61\u30a6\u30a3\u30f3\u30c9\u30a6:", None))
        self.btn_refresh_win.setText(QCoreApplication.translate("UiInspectorDialog", u"\u30a6\u30a3\u30f3\u30c9\u30a6\u518d\u8aad\u8fbc", None))
        self.lbl_control_type.setText(QCoreApplication.translate("UiInspectorDialog", u"ControlType:", None))
        self.btn_scan_ui.setText(QCoreApplication.translate("UiInspectorDialog", u"UIMap \u53d6\u5f97 (UIA)", None))
        self.btn_scan_vision.setText(QCoreApplication.translate("UiInspectorDialog", u"\u8996\u899a\u8a8d\u8b58 (ONNX)", None))
        self.btn_scan_both.setText(QCoreApplication.translate("UiInspectorDialog", u"\u7d71\u5408\u30b9\u30ad\u30e3\u30f3", None))
        ___qtablewidgetitem = self.table.horizontalHeaderItem(0)
        ___qtablewidgetitem.setText(QCoreApplication.translate("UiInspectorDialog", u"\u30bd\u30fc\u30b9", None))
        ___qtablewidgetitem1 = self.table.horizontalHeaderItem(1)
        ___qtablewidgetitem1.setText(QCoreApplication.translate("UiInspectorDialog", u"ControlType", None))
        ___qtablewidgetitem2 = self.table.horizontalHeaderItem(2)
        ___qtablewidgetitem2.setText(QCoreApplication.translate("UiInspectorDialog", u"\u30e9\u30d9\u30eb", None))
        ___qtablewidgetitem3 = self.table.horizontalHeaderItem(3)
        ___qtablewidgetitem3.setText(QCoreApplication.translate("UiInspectorDialog", u"AutomationId", None))
        ___qtablewidgetitem4 = self.table.horizontalHeaderItem(4)
        ___qtablewidgetitem4.setText(QCoreApplication.translate("UiInspectorDialog", u"\u4e2d\u5fc3\u5ea7\u6a19", None))
        ___qtablewidgetitem5 = self.table.horizontalHeaderItem(5)
        ___qtablewidgetitem5.setText(QCoreApplication.translate("UiInspectorDialog", u"\u72b6\u614b", None))
        self.status_label.setText(QCoreApplication.translate("UiInspectorDialog", u"\u30a6\u30a3\u30f3\u30c9\u30a6\u3092\u9078\u629e\u3057\u3066\u30b9\u30ad\u30e3\u30f3\u3057\u3066\u304f\u3060\u3055\u3044", None))
        self.btn_copy_code.setText(QCoreApplication.translate("UiInspectorDialog", u"\u30b3\u30fc\u30c9\u3092\u30b3\u30d4\u30fc", None))
        self.btn_insert_code.setText(QCoreApplication.translate("UiInspectorDialog", u"\u30a8\u30c7\u30a3\u30bf\u306b\u633f\u5165", None))
        self.btn_close.setText(QCoreApplication.translate("UiInspectorDialog", u"\u9589\u3058\u308b", None))
    # retranslateUi

