# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'licenses_dialog.ui'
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
from PySide6.QtWidgets import (QApplication, QDialog, QPlainTextEdit, QPushButton,
    QSizePolicy, QVBoxLayout, QWidget)

class Ui_LicensesDialog(object):
    def setupUi(self, LicensesDialog):
        if not LicensesDialog.objectName():
            LicensesDialog.setObjectName(u"LicensesDialog")
        LicensesDialog.resize(760, 560)
        self.root_layout = QVBoxLayout(LicensesDialog)
        self.root_layout.setObjectName(u"root_layout")
        self.viewer = QPlainTextEdit(LicensesDialog)
        self.viewer.setObjectName(u"viewer")
        font = QFont()
        font.setFamilies([u"Consolas"])
        font.setPointSize(9)
        self.viewer.setFont(font)
        self.viewer.setReadOnly(True)

        self.root_layout.addWidget(self.viewer)

        self.btn_close = QPushButton(LicensesDialog)
        self.btn_close.setObjectName(u"btn_close")

        self.root_layout.addWidget(self.btn_close)


        self.retranslateUi(LicensesDialog)

        QMetaObject.connectSlotsByName(LicensesDialog)
    # setupUi

    def retranslateUi(self, LicensesDialog):
        LicensesDialog.setWindowTitle(QCoreApplication.translate("LicensesDialog", u"WinRobo - \u30e9\u30a4\u30bb\u30f3\u30b9\u60c5\u5831 (Third-Party OSS)", None))
        self.btn_close.setText(QCoreApplication.translate("LicensesDialog", u"\u9589\u3058\u308b", None))
    # retranslateUi

