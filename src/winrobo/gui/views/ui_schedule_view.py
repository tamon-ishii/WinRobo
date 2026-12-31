# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'schedule_view.ui'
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
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QPushButton,
    QSizePolicy, QSpacerItem, QSpinBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget)

class Ui_ScheduleView(object):
    def setupUi(self, ScheduleView):
        if not ScheduleView.objectName():
            ScheduleView.setObjectName(u"ScheduleView")
        self.root_layout = QVBoxLayout(ScheduleView)
        self.root_layout.setObjectName(u"root_layout")
        self.form_layout = QHBoxLayout()
        self.form_layout.setObjectName(u"form_layout")
        self.name_edit = QLineEdit(ScheduleView)
        self.name_edit.setObjectName(u"name_edit")

        self.form_layout.addWidget(self.name_edit)

        self.script_combo = QComboBox(ScheduleView)
        self.script_combo.setObjectName(u"script_combo")

        self.form_layout.addWidget(self.script_combo)

        self.trigger_type_combo = QComboBox(ScheduleView)
        self.trigger_type_combo.setObjectName(u"trigger_type_combo")

        self.form_layout.addWidget(self.trigger_type_combo)

        self.kind_combo = QComboBox(ScheduleView)
        self.kind_combo.addItem("")
        self.kind_combo.addItem("")
        self.kind_combo.addItem("")
        self.kind_combo.setObjectName(u"kind_combo")

        self.form_layout.addWidget(self.kind_combo)

        self.spec_edit = QLineEdit(ScheduleView)
        self.spec_edit.setObjectName(u"spec_edit")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(1)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.spec_edit.sizePolicy().hasHeightForWidth())
        self.spec_edit.setSizePolicy(sizePolicy)

        self.form_layout.addWidget(self.spec_edit)

        self.interval_spin = QSpinBox(ScheduleView)
        self.interval_spin.setObjectName(u"interval_spin")
        self.interval_spin.setMinimum(1)
        self.interval_spin.setMaximum(86400)
        self.interval_spin.setValue(60)

        self.form_layout.addWidget(self.interval_spin)

        self.policy_combo = QComboBox(ScheduleView)
        self.policy_combo.addItem("")
        self.policy_combo.addItem("")
        self.policy_combo.setObjectName(u"policy_combo")

        self.form_layout.addWidget(self.policy_combo)

        self.timeout_spin = QSpinBox(ScheduleView)
        self.timeout_spin.setObjectName(u"timeout_spin")
        self.timeout_spin.setMinimum(0)
        self.timeout_spin.setMaximum(86400)
        self.timeout_spin.setValue(0)

        self.form_layout.addWidget(self.timeout_spin)

        self.btn_add = QPushButton(ScheduleView)
        self.btn_add.setObjectName(u"btn_add")

        self.form_layout.addWidget(self.btn_add)


        self.root_layout.addLayout(self.form_layout)

        self.table = QTableWidget(ScheduleView)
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
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setColumnCount(6)

        self.root_layout.addWidget(self.table)

        self.btns_layout = QHBoxLayout()
        self.btns_layout.setObjectName(u"btns_layout")
        self.btn_update = QPushButton(ScheduleView)
        self.btn_update.setObjectName(u"btn_update")

        self.btns_layout.addWidget(self.btn_update)

        self.btn_run_now = QPushButton(ScheduleView)
        self.btn_run_now.setObjectName(u"btn_run_now")

        self.btns_layout.addWidget(self.btn_run_now)

        self.btn_toggle = QPushButton(ScheduleView)
        self.btn_toggle.setObjectName(u"btn_toggle")

        self.btns_layout.addWidget(self.btn_toggle)

        self.btn_delete = QPushButton(ScheduleView)
        self.btn_delete.setObjectName(u"btn_delete")

        self.btns_layout.addWidget(self.btn_delete)

        self.btn_refresh = QPushButton(ScheduleView)
        self.btn_refresh.setObjectName(u"btn_refresh")

        self.btns_layout.addWidget(self.btn_refresh)

        self.btns_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.btns_layout.addItem(self.btns_spacer)

        self.status_label = QLabel(ScheduleView)
        self.status_label.setObjectName(u"status_label")

        self.btns_layout.addWidget(self.status_label)


        self.root_layout.addLayout(self.btns_layout)


        self.retranslateUi(ScheduleView)

        QMetaObject.connectSlotsByName(ScheduleView)
    # setupUi

    def retranslateUi(self, ScheduleView):
        self.name_edit.setPlaceholderText(QCoreApplication.translate("ScheduleView", u"\u30b8\u30e7\u30d6\u540d", None))
        self.kind_combo.setItemText(0, QCoreApplication.translate("ScheduleView", u"cron", None))
        self.kind_combo.setItemText(1, QCoreApplication.translate("ScheduleView", u"interval", None))
        self.kind_combo.setItemText(2, QCoreApplication.translate("ScheduleView", u"date", None))

        self.spec_edit.setText(QCoreApplication.translate("ScheduleView", u"0 9 * * *", None))
        self.spec_edit.setPlaceholderText(QCoreApplication.translate("ScheduleView", u"cron: '0 9 * * *' / date: ISO\u65e5\u6642", None))
        self.interval_spin.setSuffix(QCoreApplication.translate("ScheduleView", u" \u79d2", None))
        self.policy_combo.setItemText(0, QCoreApplication.translate("ScheduleView", u"queue", None))
        self.policy_combo.setItemText(1, QCoreApplication.translate("ScheduleView", u"skip", None))

#if QT_CONFIG(tooltip)
        self.timeout_spin.setToolTip(QCoreApplication.translate("ScheduleView", u"\u30b8\u30e7\u30d6\u5b9f\u884c\u30bf\u30a4\u30e0\u30a2\u30a6\u30c8 (0 = \u7121\u5236\u9650)", None))
#endif // QT_CONFIG(tooltip)
        self.timeout_spin.setSpecialValueText(QCoreApplication.translate("ScheduleView", u"\u7121\u5236\u9650", None))
        self.timeout_spin.setSuffix(QCoreApplication.translate("ScheduleView", u" \u79d2", None))
        self.btn_add.setText(QCoreApplication.translate("ScheduleView", u"\u8ffd\u52a0", None))
        ___qtablewidgetitem = self.table.horizontalHeaderItem(0)
        ___qtablewidgetitem.setText(QCoreApplication.translate("ScheduleView", u"\u30b8\u30e7\u30d6\u540d", None))
        ___qtablewidgetitem1 = self.table.horizontalHeaderItem(1)
        ___qtablewidgetitem1.setText(QCoreApplication.translate("ScheduleView", u"\u30b9\u30af\u30ea\u30d7\u30c8", None))
        ___qtablewidgetitem2 = self.table.horizontalHeaderItem(2)
        ___qtablewidgetitem2.setText(QCoreApplication.translate("ScheduleView", u"\u30c8\u30ea\u30ac\u30fc", None))
        ___qtablewidgetitem3 = self.table.horizontalHeaderItem(3)
        ___qtablewidgetitem3.setText(QCoreApplication.translate("ScheduleView", u"\u30dd\u30ea\u30b7\u30fc", None))
        ___qtablewidgetitem4 = self.table.horizontalHeaderItem(4)
        ___qtablewidgetitem4.setText(QCoreApplication.translate("ScheduleView", u"\u72b6\u614b", None))
        ___qtablewidgetitem5 = self.table.horizontalHeaderItem(5)
        ___qtablewidgetitem5.setText(QCoreApplication.translate("ScheduleView", u"\u6b21\u56de\u5b9f\u884c\u6642\u523b", None))
        self.btn_update.setText(QCoreApplication.translate("ScheduleView", u"\u9078\u629e\u30b8\u30e7\u30d6\u3092\u4e0a\u66f8\u304d\u4fdd\u5b58", None))
        self.btn_run_now.setText(QCoreApplication.translate("ScheduleView", u"\u4eca\u3059\u3050\u30c6\u30b9\u30c8\u5b9f\u884c", None))
        self.btn_toggle.setText(QCoreApplication.translate("ScheduleView", u"\u6709\u52b9/\u7121\u52b9 \u5207\u66ff", None))
        self.btn_delete.setText(QCoreApplication.translate("ScheduleView", u"\u524a\u9664", None))
        self.btn_refresh.setText(QCoreApplication.translate("ScheduleView", u"\u66f4\u65b0", None))
        self.status_label.setText("")
        pass
    # retranslateUi

