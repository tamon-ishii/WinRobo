# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'mcp_view.ui'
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
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QPlainTextEdit, QPushButton, QSizePolicy, QSpacerItem,
    QSplitter, QVBoxLayout, QWidget)

class Ui_McpView(object):
    def setupUi(self, McpView):
        if not McpView.objectName():
            McpView.setObjectName(u"McpView")
        self.root_layout = QVBoxLayout(McpView)
        self.root_layout.setObjectName(u"root_layout")
        self.conn_group = QGroupBox(McpView)
        self.conn_group.setObjectName(u"conn_group")
        self.conn_grid = QGridLayout(self.conn_group)
        self.conn_grid.setObjectName(u"conn_grid")
        self.lbl_ai = QLabel(self.conn_group)
        self.lbl_ai.setObjectName(u"lbl_ai")

        self.conn_grid.addWidget(self.lbl_ai, 0, 0, 1, 1)

        self.ai_combo = QComboBox(self.conn_group)
        self.ai_combo.setObjectName(u"ai_combo")

        self.conn_grid.addWidget(self.ai_combo, 0, 1, 1, 1)

        self.lbl_cmd = QLabel(self.conn_group)
        self.lbl_cmd.setObjectName(u"lbl_cmd")

        self.conn_grid.addWidget(self.lbl_cmd, 0, 2, 1, 1)

        self.cmd_edit = QLineEdit(self.conn_group)
        self.cmd_edit.setObjectName(u"cmd_edit")

        self.conn_grid.addWidget(self.cmd_edit, 0, 3, 1, 1)

        self.lbl_args = QLabel(self.conn_group)
        self.lbl_args.setObjectName(u"lbl_args")

        self.conn_grid.addWidget(self.lbl_args, 0, 4, 1, 1)

        self.args_edit = QLineEdit(self.conn_group)
        self.args_edit.setObjectName(u"args_edit")

        self.conn_grid.addWidget(self.args_edit, 0, 5, 1, 1)

        self.lbl_workdir = QLabel(self.conn_group)
        self.lbl_workdir.setObjectName(u"lbl_workdir")

        self.conn_grid.addWidget(self.lbl_workdir, 1, 0, 1, 1)

        self.workdir_edit = QLineEdit(self.conn_group)
        self.workdir_edit.setObjectName(u"workdir_edit")

        self.conn_grid.addWidget(self.workdir_edit, 1, 1, 1, 3)

        self.btn_browse_workdir = QPushButton(self.conn_group)
        self.btn_browse_workdir.setObjectName(u"btn_browse_workdir")

        self.conn_grid.addWidget(self.btn_browse_workdir, 1, 4, 1, 1)

        self.btn_copy_mcp_config = QPushButton(self.conn_group)
        self.btn_copy_mcp_config.setObjectName(u"btn_copy_mcp_config")

        self.conn_grid.addWidget(self.btn_copy_mcp_config, 1, 5, 1, 1)

        self.chk_auto_mcp = QCheckBox(self.conn_group)
        self.chk_auto_mcp.setObjectName(u"chk_auto_mcp")
        self.chk_auto_mcp.setChecked(True)

        self.conn_grid.addWidget(self.chk_auto_mcp, 2, 0, 1, 2)

        self.btn_connect = QPushButton(self.conn_group)
        self.btn_connect.setObjectName(u"btn_connect")

        self.conn_grid.addWidget(self.btn_connect, 2, 2, 1, 1)

        self.btn_disconnect = QPushButton(self.conn_group)
        self.btn_disconnect.setObjectName(u"btn_disconnect")
        self.btn_disconnect.setEnabled(False)

        self.conn_grid.addWidget(self.btn_disconnect, 2, 3, 1, 1)

        self.status_label = QLabel(self.conn_group)
        self.status_label.setObjectName(u"status_label")

        self.conn_grid.addWidget(self.status_label, 2, 4, 1, 2)


        self.root_layout.addWidget(self.conn_group)

        self.main_splitter = QSplitter(McpView)
        self.main_splitter.setObjectName(u"main_splitter")
        self.main_splitter.setOrientation(Qt.Orientation.Vertical)
        self.prompt_group = QGroupBox(self.main_splitter)
        self.prompt_group.setObjectName(u"prompt_group")
        self.prompt_layout = QVBoxLayout(self.prompt_group)
        self.prompt_layout.setObjectName(u"prompt_layout")
        self.prompt_opts_layout = QHBoxLayout()
        self.prompt_opts_layout.setObjectName(u"prompt_opts_layout")
        self.lbl_script_name = QLabel(self.prompt_group)
        self.lbl_script_name.setObjectName(u"lbl_script_name")

        self.prompt_opts_layout.addWidget(self.lbl_script_name)

        self.script_name_edit = QLineEdit(self.prompt_group)
        self.script_name_edit.setObjectName(u"script_name_edit")

        self.prompt_opts_layout.addWidget(self.script_name_edit)

        self.chk_include_manual = QCheckBox(self.prompt_group)
        self.chk_include_manual.setObjectName(u"chk_include_manual")
        self.chk_include_manual.setChecked(True)

        self.prompt_opts_layout.addWidget(self.chk_include_manual)

        self.chk_auto_apply = QCheckBox(self.prompt_group)
        self.chk_auto_apply.setObjectName(u"chk_auto_apply")
        self.chk_auto_apply.setChecked(False)

        self.prompt_opts_layout.addWidget(self.chk_auto_apply)


        self.prompt_layout.addLayout(self.prompt_opts_layout)

        self.prompt_edit = QPlainTextEdit(self.prompt_group)
        self.prompt_edit.setObjectName(u"prompt_edit")
        self.prompt_edit.setMaximumSize(QSize(16777215, 150))

        self.prompt_layout.addWidget(self.prompt_edit)

        self.prompt_btn_layout = QHBoxLayout()
        self.prompt_btn_layout.setObjectName(u"prompt_btn_layout")
        self.btn_generate = QPushButton(self.prompt_group)
        self.btn_generate.setObjectName(u"btn_generate")
        self.btn_generate.setEnabled(False)

        self.prompt_btn_layout.addWidget(self.btn_generate)

        self.btn_cancel_generate = QPushButton(self.prompt_group)
        self.btn_cancel_generate.setObjectName(u"btn_cancel_generate")
        self.btn_cancel_generate.setEnabled(False)

        self.prompt_btn_layout.addWidget(self.btn_cancel_generate)

        self.btn_apply_script = QPushButton(self.prompt_group)
        self.btn_apply_script.setObjectName(u"btn_apply_script")
        self.btn_apply_script.setEnabled(False)

        self.prompt_btn_layout.addWidget(self.btn_apply_script)

        self.gen_status_label = QLabel(self.prompt_group)
        self.gen_status_label.setObjectName(u"gen_status_label")

        self.prompt_btn_layout.addWidget(self.gen_status_label)

        self.prompt_spacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.prompt_btn_layout.addItem(self.prompt_spacer)


        self.prompt_layout.addLayout(self.prompt_btn_layout)

        self.main_splitter.addWidget(self.prompt_group)
        self.console_group = QGroupBox(self.main_splitter)
        self.console_group.setObjectName(u"console_group")
        self.console_layout = QVBoxLayout(self.console_group)
        self.console_layout.setObjectName(u"console_layout")
        self.console_output = QPlainTextEdit(self.console_group)
        self.console_output.setObjectName(u"console_output")
        font = QFont()
        font.setFamilies([u"Consolas"])
        font.setPointSize(9)
        self.console_output.setFont(font)
        self.console_output.setReadOnly(True)

        self.console_layout.addWidget(self.console_output)

        self.console_input_layout = QHBoxLayout()
        self.console_input_layout.setObjectName(u"console_input_layout")
        self.console_input = QLineEdit(self.console_group)
        self.console_input.setObjectName(u"console_input")
        self.console_input.setEnabled(False)

        self.console_input_layout.addWidget(self.console_input)

        self.btn_send_console = QPushButton(self.console_group)
        self.btn_send_console.setObjectName(u"btn_send_console")
        self.btn_send_console.setEnabled(False)

        self.console_input_layout.addWidget(self.btn_send_console)

        self.btn_clear_console = QPushButton(self.console_group)
        self.btn_clear_console.setObjectName(u"btn_clear_console")

        self.console_input_layout.addWidget(self.btn_clear_console)


        self.console_layout.addLayout(self.console_input_layout)

        self.main_splitter.addWidget(self.console_group)

        self.root_layout.addWidget(self.main_splitter)


        self.retranslateUi(McpView)

        QMetaObject.connectSlotsByName(McpView)
    # setupUi

    def retranslateUi(self, McpView):
        self.conn_group.setTitle(QCoreApplication.translate("McpView", u"AI / MCP \u63a5\u7d9a\u8a2d\u5b9a", None))
        self.lbl_ai.setText(QCoreApplication.translate("McpView", u"AI \u9078\u629e", None))
        self.lbl_cmd.setText(QCoreApplication.translate("McpView", u"\u30b3\u30de\u30f3\u30c9", None))
        self.cmd_edit.setPlaceholderText(QCoreApplication.translate("McpView", u"agy / codex / claude / gemini / \u5b9f\u884c\u30d5\u30a1\u30a4\u30eb\u30d1\u30b9", None))
        self.lbl_args.setText(QCoreApplication.translate("McpView", u"\u8ffd\u52a0\u5f15\u6570", None))
        self.args_edit.setPlaceholderText(QCoreApplication.translate("McpView", u"\u4efb\u610f (\u4f8b: --model ...)", None))
        self.lbl_workdir.setText(QCoreApplication.translate("McpView", u"\u4f5c\u696d\u30d5\u30a9\u30eb\u30c0", None))
        self.workdir_edit.setPlaceholderText(QCoreApplication.translate("McpView", u"\u7a7a\u6b04\u306e\u5834\u5408\u306f\u73fe\u5728\u306e\u4f5c\u696d\u30c7\u30a3\u30ec\u30af\u30c8\u30ea\u3092\u4f7f\u7528", None))
        self.btn_browse_workdir.setText(QCoreApplication.translate("McpView", u"\u53c2\u7167...", None))
        self.btn_copy_mcp_config.setText(QCoreApplication.translate("McpView", u"MCP\u8a2d\u5b9a\u30b3\u30d4\u30fc", None))
        self.chk_auto_mcp.setText(QCoreApplication.translate("McpView", u"WinRobo MCP \u30b5\u30fc\u30d0\u30fc\u8a2d\u5b9a\u3092\u81ea\u52d5\u9023\u643a", None))
        self.btn_connect.setText(QCoreApplication.translate("McpView", u"\u63a5\u7d9a", None))
        self.btn_disconnect.setText(QCoreApplication.translate("McpView", u"\u5207\u65ad", None))
        self.status_label.setText(QCoreApplication.translate("McpView", u"\u72b6\u614b: \u672a\u63a5\u7d9a", None))
        self.prompt_group.setTitle(QCoreApplication.translate("McpView", u"\u30d7\u30ed\u30f3\u30d7\u30c8\u304b\u3089\u30b9\u30af\u30ea\u30d7\u30c8\u751f\u6210", None))
        self.lbl_script_name.setText(QCoreApplication.translate("McpView", u"\u30b9\u30af\u30ea\u30d7\u30c8\u540d", None))
        self.script_name_edit.setText(QCoreApplication.translate("McpView", u"AI_Generated", None))
        self.script_name_edit.setPlaceholderText(QCoreApplication.translate("McpView", u"\u751f\u6210\u30b9\u30af\u30ea\u30d7\u30c8\u540d", None))
        self.chk_include_manual.setText(QCoreApplication.translate("McpView", u"WinRobo API\u30de\u30cb\u30e5\u30a2\u30eb\u3092\u542b\u3081\u308b", None))
        self.chk_auto_apply.setText(QCoreApplication.translate("McpView", u"\u751f\u6210\u5f8c\u306b\u30a8\u30c7\u30a3\u30bf\u3078\u53cd\u6620", None))
        self.prompt_edit.setPlaceholderText(QCoreApplication.translate("McpView", u"\u81ea\u52d5\u5316\u3057\u305f\u3044\u624b\u9806\u3092\u81ea\u7136\u8a00\u8a9e\u3067\u5165\u529b\u3057\u3066\u304f\u3060\u3055\u3044...\n"
"\u4f8b: \u30e1\u30e2\u5e33\u3092\u8d77\u52d5\u3057\u3066\u300cHello WinRobo\u300d\u3068\u5165\u529b\u3057\u3001\u4fdd\u5b58\u30c0\u30a4\u30a2\u30ed\u30b0\u3067\u30c7\u30b9\u30af\u30c8\u30c3\u30d7\u306b\u4fdd\u5b58\u3059\u308b", None))
        self.btn_generate.setText(QCoreApplication.translate("McpView", u"\u30b9\u30af\u30ea\u30d7\u30c8\u751f\u6210", None))
        self.btn_cancel_generate.setText(QCoreApplication.translate("McpView", u"\u751f\u6210\u4e2d\u65ad", None))
        self.btn_apply_script.setText(QCoreApplication.translate("McpView", u"\u30a8\u30c7\u30a3\u30bf\u3078\u53cd\u6620", None))
        self.gen_status_label.setText("")
        self.console_group.setTitle(QCoreApplication.translate("McpView", u"AI / MCP \u30b3\u30f3\u30bd\u30fc\u30eb", None))
        self.console_output.setPlaceholderText(QCoreApplication.translate("McpView", u"AI \u3092\u9078\u629e\u3057\u3066\u300c\u63a5\u7d9a\u300d\u3092\u62bc\u3059\u3068\u3001\u8d77\u52d5\u30ed\u30b0\u304a\u3088\u3073\u30b3\u30f3\u30bd\u30fc\u30eb\u51fa\u529b\u304c\u3053\u3053\u306b\u8868\u793a\u3055\u308c\u307e\u3059", None))
        self.console_input.setPlaceholderText(QCoreApplication.translate("McpView", u"\u63a5\u7d9a\u4e2d\u306e AI \u30b3\u30f3\u30bd\u30fc\u30eb\u3078\u30b3\u30de\u30f3\u30c9\u307e\u305f\u306f\u30d7\u30ed\u30f3\u30d7\u30c8\u3092\u9001\u4fe1 (Enter)...", None))
        self.btn_send_console.setText(QCoreApplication.translate("McpView", u"\u9001\u4fe1", None))
        self.btn_clear_console.setText(QCoreApplication.translate("McpView", u"\u30af\u30ea\u30a2", None))
        pass
    # retranslateUi

