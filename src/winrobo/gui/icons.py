"""Shared theme-adaptive SVG pictogram icon loader for WinRobo buttons and tabs."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QAbstractButton
from pyside6_dark_theme import SvgPictogramIcon

_ICONS_DIR = Path(__file__).resolve().parent.parent / "assets" / "icons"
_ICON_CACHE: dict[str, QIcon] = {}


def load_svg_icon(filename: str) -> QIcon:
    """Load and cache a theme-adaptive SvgPictogramIcon from assets/icons/."""
    if filename in _ICON_CACHE:
        return _ICON_CACHE[filename]
    path = _ICONS_DIR / filename
    icon: QIcon = SvgPictogramIcon(str(path)) if path.is_file() else QIcon()
    _ICON_CACHE[filename] = icon
    return icon


def bind_button_icon(button: QAbstractButton, filename: str, *, size: int = 16) -> QIcon:
    """Bind a theme-adaptive SVG icon to a button so it recolors automatically on theme switches."""
    icon = load_svg_icon(filename)
    button.setIconSize(QSize(size, size))
    if isinstance(icon, SvgPictogramIcon):
        icon.bind(button)
    else:
        button.setIcon(icon)
    return icon


def bind_action_icon(action: QAction, filename: str) -> QIcon:
    """Bind a theme-adaptive SVG icon to a QAction (menu / tray item)."""
    icon = load_svg_icon(filename)
    if isinstance(icon, SvgPictogramIcon):
        icon.bind(action)
    else:
        action.setIcon(icon)
    return icon
