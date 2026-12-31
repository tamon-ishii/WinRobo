# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'main_window.ui'
##
## Created by: Qt User Interface Compiler version 6.12.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QAction, QBrush, QColor, QConicalGradient,
    QCursor, QFont, QFontDatabase, QGradient,
    QIcon, QImage, QKeySequence, QLinearGradient,
    QPainter, QPalette, QPixmap, QRadialGradient,
    QTransform)
from PySide6.QtWidgets import (QApplication, QMainWindow, QMenu, QMenuBar,
    QSizePolicy, QTabWidget, QVBoxLayout, QWidget)

class Ui_WinRoboMainWindow(object):
    def setupUi(self, WinRoboMainWindow):
        if not WinRoboMainWindow.objectName():
            WinRoboMainWindow.setObjectName(u"WinRoboMainWindow")
        WinRoboMainWindow.resize(1040, 700)
        WinRoboMainWindow.setAcceptDrops(True)
        self.act_hide = QAction(WinRoboMainWindow)
        self.act_hide.setObjectName(u"act_hide")
        self.act_quit = QAction(WinRoboMainWindow)
        self.act_quit.setObjectName(u"act_quit")
        self.act_theme_dialog = QAction(WinRoboMainWindow)
        self.act_theme_dialog.setObjectName(u"act_theme_dialog")
        self.act_inspector = QAction(WinRoboMainWindow)
        self.act_inspector.setObjectName(u"act_inspector")
        self.act_copy_manual = QAction(WinRoboMainWindow)
        self.act_copy_manual.setObjectName(u"act_copy_manual")
        self.act_licenses = QAction(WinRoboMainWindow)
        self.act_licenses.setObjectName(u"act_licenses")
        self.central_widget = QWidget(WinRoboMainWindow)
        self.central_widget.setObjectName(u"central_widget")
        self.central_layout = QVBoxLayout(self.central_widget)
        self.central_layout.setObjectName(u"central_layout")
        self.central_layout.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget(self.central_widget)
        self.tabs.setObjectName(u"tabs")
        self.tabs.setIconSize(QSize(18, 18))

        self.central_layout.addWidget(self.tabs)

        WinRoboMainWindow.setCentralWidget(self.central_widget)
        self.menubar = QMenuBar(WinRoboMainWindow)
        self.menubar.setObjectName(u"menubar")
        self.menubar.setGeometry(QRect(0, 0, 1040, 22))
        self.file_menu = QMenu(self.menubar)
        self.file_menu.setObjectName(u"file_menu")
        self.view_menu = QMenu(self.menubar)
        self.view_menu.setObjectName(u"view_menu")
        self.tools_menu = QMenu(self.menubar)
        self.tools_menu.setObjectName(u"tools_menu")
        self.help_menu = QMenu(self.menubar)
        self.help_menu.setObjectName(u"help_menu")
        WinRoboMainWindow.setMenuBar(self.menubar)

        self.menubar.addAction(self.file_menu.menuAction())
        self.menubar.addAction(self.view_menu.menuAction())
        self.menubar.addAction(self.tools_menu.menuAction())
        self.menubar.addAction(self.help_menu.menuAction())
        self.file_menu.addAction(self.act_hide)
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.act_quit)
        self.view_menu.addAction(self.act_theme_dialog)
        self.tools_menu.addAction(self.act_inspector)
        self.help_menu.addAction(self.act_copy_manual)
        self.help_menu.addAction(self.act_licenses)

        self.retranslateUi(WinRoboMainWindow)

        QMetaObject.connectSlotsByName(WinRoboMainWindow)
    # setupUi

    def retranslateUi(self, WinRoboMainWindow):
        WinRoboMainWindow.setWindowTitle(QCoreApplication.translate("WinRoboMainWindow", u"WinRobo - Windows \u81ea\u52d5\u64cd\u4f5c", None))
        self.act_hide.setText(QCoreApplication.translate("WinRoboMainWindow", u"\u30c8\u30ec\u30a4\u306b\u683c\u7d0d", None))
        self.act_quit.setText(QCoreApplication.translate("WinRoboMainWindow", u"\u7d42\u4e86(&Q)", None))
        self.act_theme_dialog.setText(QCoreApplication.translate("WinRoboMainWindow", u"\u30c6\u30fc\u30de\uff06\u30ab\u30e9\u30fc\u8a2d\u5b9a...", None))
        self.act_inspector.setText(QCoreApplication.translate("WinRoboMainWindow", u"UIMap / \u753b\u9762\u30a4\u30f3\u30b9\u30da\u30af\u30bf...", None))
        self.act_copy_manual.setText(QCoreApplication.translate("WinRoboMainWindow", u"AI \u7528\u30b9\u30af\u30ea\u30d7\u30c8\u30de\u30cb\u30e5\u30a2\u30eb\u3092\u30b3\u30d4\u30fc", None))
        self.act_licenses.setText(QCoreApplication.translate("WinRoboMainWindow", u"\u30e9\u30a4\u30bb\u30f3\u30b9\u60c5\u5831 (OSS)...", None))
        self.file_menu.setTitle(QCoreApplication.translate("WinRoboMainWindow", u"\u30d5\u30a1\u30a4\u30eb(&F)", None))
        self.view_menu.setTitle(QCoreApplication.translate("WinRoboMainWindow", u"\u8868\u793a(&V)", None))
        self.tools_menu.setTitle(QCoreApplication.translate("WinRoboMainWindow", u"\u30c4\u30fc\u30eb(&T)", None))
        self.help_menu.setTitle(QCoreApplication.translate("WinRoboMainWindow", u"\u30d8\u30eb\u30d7(&H)", None))
    # retranslateUi

