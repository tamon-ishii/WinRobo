# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'logs_view.ui'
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
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QHBoxLayout, QHeaderView,
    QLabel, QListWidget, QListWidgetItem, QPlainTextEdit,
    QPushButton, QSizePolicy, QSpacerItem, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget)

class Ui_LogsView(object):
    def setupUi(self, LogsView):
        if not LogsView.objectName():
            LogsView.setObjectName(u"LogsView")
        self.root_layout = QVBoxLayout(LogsView)
        self.root_layout.setObjectName(u"root_layout")
        self.top_layout = QHBoxLayout()
        self.top_layout.setObjectName(u"top_layout")
        self.lbl_realtime = QLabel(LogsView)
        self.lbl_realtime.setObjectName(u"lbl_realtime")

        self.top_layout.addWidget(self.lbl_realtime)

        self.top_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.top_layout.addItem(self.top_spacer)

        self.btn_clear = QPushButton(LogsView)
        self.btn_clear.setObjectName(u"btn_clear")

        self.top_layout.addWidget(self.btn_clear)


        self.root_layout.addLayout(self.top_layout)

        self.log_console = QPlainTextEdit(LogsView)
        self.log_console.setObjectName(u"log_console")
        font = QFont()
        font.setFamilies([u"Consolas"])
        font.setPointSize(9)
        self.log_console.setFont(font)
        self.log_console.setReadOnly(True)

        self.root_layout.addWidget(self.log_console)

        self.hist_top = QHBoxLayout()
        self.hist_top.setObjectName(u"hist_top")
        self.lbl_history = QLabel(LogsView)
        self.lbl_history.setObjectName(u"lbl_history")

        self.hist_top.addWidget(self.lbl_history)

        self.hist_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.hist_top.addItem(self.hist_spacer)

        self.btn_refresh = QPushButton(LogsView)
        self.btn_refresh.setObjectName(u"btn_refresh")

        self.hist_top.addWidget(self.btn_refresh)


        self.root_layout.addLayout(self.hist_top)

        self.history_table = QTableWidget(LogsView)
        if (self.history_table.columnCount() < 5):
            self.history_table.setColumnCount(5)
        __qtablewidgetitem = QTableWidgetItem()
        self.history_table.setHorizontalHeaderItem(0, __qtablewidgetitem)
        __qtablewidgetitem1 = QTableWidgetItem()
        self.history_table.setHorizontalHeaderItem(1, __qtablewidgetitem1)
        __qtablewidgetitem2 = QTableWidgetItem()
        self.history_table.setHorizontalHeaderItem(2, __qtablewidgetitem2)
        __qtablewidgetitem3 = QTableWidgetItem()
        self.history_table.setHorizontalHeaderItem(3, __qtablewidgetitem3)
        __qtablewidgetitem4 = QTableWidgetItem()
        self.history_table.setHorizontalHeaderItem(4, __qtablewidgetitem4)
        self.history_table.setObjectName(u"history_table")
        self.history_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.history_table.setColumnCount(5)

        self.root_layout.addWidget(self.history_table)

        self.lbl_detail = QLabel(LogsView)
        self.lbl_detail.setObjectName(u"lbl_detail")

        self.root_layout.addWidget(self.lbl_detail)

        self.history_detail = QPlainTextEdit(LogsView)
        self.history_detail.setObjectName(u"history_detail")
        self.history_detail.setMaximumSize(QSize(16777215, 110))
        self.history_detail.setFont(font)
        self.history_detail.setReadOnly(True)

        self.root_layout.addWidget(self.history_detail)

        self.dbg_top = QHBoxLayout()
        self.dbg_top.setObjectName(u"dbg_top")
        self.lbl_debug = QLabel(LogsView)
        self.lbl_debug.setObjectName(u"lbl_debug")

        self.dbg_top.addWidget(self.lbl_debug)

        self.dbg_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.dbg_top.addItem(self.dbg_spacer)

        self.btn_open_debug = QPushButton(LogsView)
        self.btn_open_debug.setObjectName(u"btn_open_debug")

        self.dbg_top.addWidget(self.btn_open_debug)


        self.root_layout.addLayout(self.dbg_top)

        self.debug_list = QListWidget(LogsView)
        self.debug_list.setObjectName(u"debug_list")
        self.debug_list.setMaximumSize(QSize(16777215, 95))

        self.root_layout.addWidget(self.debug_list)


        self.retranslateUi(LogsView)

        QMetaObject.connectSlotsByName(LogsView)
    # setupUi

    def retranslateUi(self, LogsView):
        self.lbl_realtime.setText(QCoreApplication.translate("LogsView", u"\u30ea\u30a2\u30eb\u30bf\u30a4\u30e0\u30ed\u30b0", None))
        self.btn_clear.setText(QCoreApplication.translate("LogsView", u"\u30ed\u30b0\u30af\u30ea\u30a2", None))
        self.lbl_history.setText(QCoreApplication.translate("LogsView", u"\u5b9f\u884c\u5c65\u6b74", None))
        self.btn_refresh.setText(QCoreApplication.translate("LogsView", u"\u5c65\u6b74\u66f4\u65b0", None))
        ___qtablewidgetitem = self.history_table.horizontalHeaderItem(0)
        ___qtablewidgetitem.setText(QCoreApplication.translate("LogsView", u"\u958b\u59cb\u6642\u523b", None))
        ___qtablewidgetitem1 = self.history_table.horizontalHeaderItem(1)
        ___qtablewidgetitem1.setText(QCoreApplication.translate("LogsView", u"\u30b9\u30af\u30ea\u30d7\u30c8", None))
        ___qtablewidgetitem2 = self.history_table.horizontalHeaderItem(2)
        ___qtablewidgetitem2.setText(QCoreApplication.translate("LogsView", u"\u30c8\u30ea\u30ac\u30fc", None))
        ___qtablewidgetitem3 = self.history_table.horizontalHeaderItem(3)
        ___qtablewidgetitem3.setText(QCoreApplication.translate("LogsView", u"\u7d50\u679c", None))
        ___qtablewidgetitem4 = self.history_table.horizontalHeaderItem(4)
        ___qtablewidgetitem4.setText(QCoreApplication.translate("LogsView", u"\u8a73\u7d30/\u30a8\u30e9\u30fc", None))
        self.lbl_detail.setText(QCoreApplication.translate("LogsView", u"\u9078\u629e\u5c65\u6b74\u306e\u8a73\u7d30 (stdout / stderr / error)", None))
        self.history_detail.setPlaceholderText(QCoreApplication.translate("LogsView", u"\u4e0a\u306e\u5b9f\u884c\u5c65\u6b74\u30c6\u30fc\u30d6\u30eb\u304b\u3089\u884c\u3092\u9078\u629e\u3059\u308b\u3068 stdout / stderr \u304c\u8868\u793a\u3055\u308c\u307e\u3059", None))
        self.lbl_debug.setText(QCoreApplication.translate("LogsView", u"\u8996\u899a\u8a8d\u8b58\u30c7\u30d0\u30c3\u30b0\u30ad\u30e3\u30d7\u30c1\u30e3 (\u691c\u51fa\u67a0\u30aa\u30fc\u30d0\u30fc\u30ec\u30a4 PNG)", None))
        self.btn_open_debug.setText(QCoreApplication.translate("LogsView", u"\u9078\u629e\u753b\u50cf\u3092\u958b\u304f", None))
        pass
    # retranslateUi

