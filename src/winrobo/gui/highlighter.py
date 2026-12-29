"""Dark-theme friendly Python syntax highlighter for the WinRobo script editor."""

from __future__ import annotations

import re

from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextDocument


class PythonSyntaxHighlighter(QSyntaxHighlighter):
    """Lightweight Python syntax highlighter tuned for dark backgrounds."""

    KEYWORDS = (
        "and", "as", "assert", "async", "await", "break", "class", "continue",
        "def", "del", "elif", "else", "except", "False", "finally", "for",
        "from", "global", "if", "import", "in", "is", "lambda", "None",
        "nonlocal", "not", "or", "pass", "raise", "return", "True", "try",
        "while", "with", "yield",
    )

    def __init__(self, document: QTextDocument) -> None:
        super().__init__(document)
        self._rules: list[tuple[re.Pattern[str], QTextCharFormat]] = []

        kw_fmt = QTextCharFormat()
        kw_fmt.setForeground(QColor("#60a5fa"))
        kw_fmt.setFontWeight(QFont.Weight.Bold)
        kw_pattern = r"\b(" + "|".join(self.KEYWORDS) + r")\b"
        self._rules.append((re.compile(kw_pattern), kw_fmt))

        api_fmt = QTextCharFormat()
        api_fmt.setForeground(QColor("#38bdf8"))
        self._rules.append((re.compile(r"\b(winrobo|wr|win)\b"), api_fmt))

        num_fmt = QTextCharFormat()
        num_fmt.setForeground(QColor("#fbbf24"))
        self._rules.append((re.compile(r"\b\d+(?:\.\d+)?\b"), num_fmt))

        str_fmt = QTextCharFormat()
        str_fmt.setForeground(QColor("#86efac"))
        self._rules.append((re.compile(r"('(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\")"), str_fmt))

        cmt_fmt = QTextCharFormat()
        cmt_fmt.setForeground(QColor("#94a3b8"))
        cmt_fmt.setFontItalic(True)
        self._rules.append((re.compile(r"#[^\n]*"), cmt_fmt))

    def highlightBlock(self, text: str) -> None:
        for pattern, fmt in self._rules:
            for m in pattern.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), fmt)
