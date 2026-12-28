"""Modern dark NLE-inspired QSS stylesheet and bundled Google Fonts loader for ManimStudio."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

FONTS_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
FONT_SANS = "Inter"
FONT_MONO = "JetBrains Mono"

_FONTS_LOADED = False
_LOADED_FAMILIES: list[str] = []


def ui_font(point_size: int = 10, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont(FONT_SANS, point_size, weight)
    return font


def mono_font(point_size: int = 10, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont(FONT_MONO, point_size, weight)
    return font


def load_app_fonts(app: QApplication | None = None) -> list[str]:
    """Register bundled Inter & JetBrains Mono TTFs so Qt never falls back to OS font aliases."""
    global _FONTS_LOADED, _LOADED_FAMILIES
    if not _FONTS_LOADED:
        families: list[str] = []
        if FONTS_DIR.is_dir():
            for font_path in sorted(FONTS_DIR.glob("*.ttf")):
                font_id = QFontDatabase.addApplicationFont(str(font_path))
                if font_id >= 0:
                    for fam in QFontDatabase.applicationFontFamilies(font_id):
                        if fam not in families:
                            families.append(fam)
        _LOADED_FAMILIES = families
        _FONTS_LOADED = True
    if app is not None:
        app.setFont(ui_font(12))
    return list(_LOADED_FAMILIES)


ACCENT = "#38bdf8"
ACCENT_HOVER = "#7dd3fc"
PLAYHEAD = "#f59e0b"
BG_ROOT = "#0f111a"
BG_PANEL = "#161925"
BG_ELEVATED = "#1e2235"
BG_INPUT = "#121521"
BORDER = "#2a3048"
TEXT_PRIMARY = "#e2e8f0"
TEXT_MUTED = "#94a3b8"

DARK_STYLESHEET = f"""
QWidget {{
    background-color: {BG_PANEL};
    color: {TEXT_PRIMARY};
    font-family: "{FONT_SANS}";
    font-size: 12px;
    selection-background-color: #1d4ed8;
    selection-color: #ffffff;
}}

QMainWindow {{
    background-color: {BG_ROOT};
}}

QMainWindow::separator {{
    background-color: {BORDER};
    width: 3px;
    height: 3px;
}}
QMainWindow::separator:hover {{
    background-color: {ACCENT};
}}

QMenuBar {{
    background-color: {BG_ROOT};
    color: {TEXT_PRIMARY};
    border-bottom: 1px solid {BORDER};
    padding: 2px 6px;
}}
QMenuBar::item {{
    padding: 4px 10px;
    border-radius: 4px;
    background: transparent;
}}
QMenuBar::item:selected {{
    background-color: {BG_ELEVATED};
}}

QMenu {{
    background-color: {BG_ELEVATED};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 22px 6px 12px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background-color: #0284c7;
    color: #ffffff;
}}
QMenu::separator {{
    height: 1px;
    background-color: {BORDER};
    margin: 4px 8px;
}}

QToolBar {{
    background-color: {BG_PANEL};
    border-bottom: 1px solid {BORDER};
    spacing: 6px;
    padding: 4px 8px;
}}
QToolBar::separator {{
    width: 1px;
    background-color: {BORDER};
    margin: 4px 6px;
}}

QDockWidget {{
    titlebar-close-icon: none;
    titlebar-normal-icon: none;
    color: {TEXT_PRIMARY};
}}
QDockWidget::title {{
    background-color: {BG_ELEVATED};
    border-bottom: 1px solid {BORDER};
    padding: 6px 10px;
    font-weight: 600;
    font-size: 11px;
    letter-spacing: 0.4px;
    text-transform: uppercase;
    color: {TEXT_MUTED};
}}

QTabWidget::pane {{
    border: 1px solid {BORDER};
    background-color: {BG_PANEL};
}}
QTabBar::tab {{
    background-color: {BG_ROOT};
    color: {TEXT_MUTED};
    padding: 6px 14px;
    border-top-left-radius: 5px;
    border-top-right-radius: 5px;
    border: 1px solid {BORDER};
    border-bottom: none;
    margin-right: 2px;
    font-weight: 500;
}}
QTabBar::tab:selected {{
    background-color: {BG_PANEL};
    color: {TEXT_PRIMARY};
    border-top: 2px solid {ACCENT};
}}
QTabBar::tab:hover:!selected {{
    color: {TEXT_PRIMARY};
    background-color: {BG_ELEVATED};
}}

QPushButton, QToolButton {{
    background-color: {BG_ELEVATED};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 5px;
    padding: 5px 10px;
    font-weight: 500;
}}
QPushButton:hover, QToolButton:hover {{
    background-color: #262c44;
    border-color: #3f486b;
}}
QPushButton:pressed, QToolButton:pressed {{
    background-color: #0284c7;
    border-color: {ACCENT};
}}
QPushButton:checked, QToolButton:checked {{
    background-color: #0c4a6e;
    border-color: {ACCENT};
    color: #e0f2fe;
}}
QPushButton:disabled, QToolButton:disabled {{
    color: #475569;
    background-color: {BG_INPUT};
    border-color: #1f2438;
}}
QPushButton#accentButton {{
    background-color: #0284c7;
    border-color: {ACCENT};
    color: #ffffff;
    font-weight: 600;
}}
QPushButton#accentButton:hover {{
    background-color: #0369a1;
}}
QPushButton#dangerButton {{
    background-color: #7f1d1d;
    border-color: #ef4444;
    color: #fee2e2;
}}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit {{
    background-color: {BG_INPUT};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 5px;
    padding: 4px 7px;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {{
    border-color: {ACCENT};
}}
QComboBox::drop-down {{
    border: none;
    width: 18px;
}}
QComboBox QAbstractItemView {{
    background-color: {BG_ELEVATED};
    border: 1px solid {BORDER};
    selection-background-color: #0284c7;
}}

QListWidget, QTreeWidget {{
    background-color: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: 5px;
    outline: none;
}}
QListWidget::item {{
    padding: 5px 8px;
    border-radius: 4px;
    margin: 1px 2px;
}}
QListWidget::item:selected {{
    background-color: #0c4a6e;
    color: #e0f2fe;
    border: 1px solid {ACCENT};
}}
QListWidget::item:hover:!selected {{
    background-color: {BG_ELEVATED};
}}

QGroupBox {{
    border: 1px solid {BORDER};
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 10px;
    font-weight: 600;
    color: {TEXT_MUTED};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
    color: {ACCENT};
    font-size: 11px;
}}

QScrollArea {{
    border: none;
    background-color: {BG_PANEL};
}}

QScrollBar:vertical {{
    background: {BG_ROOT};
    width: 9px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: #333b56;
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: #4b557a;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: {BG_ROOT};
    height: 9px;
    margin: 0;
}}
QScrollBar::handle:horizontal {{
    background: #333b56;
    border-radius: 4px;
    min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{
    background: #4b557a;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

QSlider::groove:horizontal {{
    height: 4px;
    background: {BORDER};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {ACCENT};
    width: 12px;
    height: 12px;
    margin: -4px 0;
    border-radius: 6px;
}}

QProgressBar {{
    background-color: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: 4px;
    height: 12px;
    text-align: center;
    font-size: 10px;
}}
QProgressBar::chunk {{
    background-color: {ACCENT};
    border-radius: 3px;
}}

QStatusBar {{
    background-color: {BG_ROOT};
    color: {TEXT_MUTED};
    border-top: 1px solid {BORDER};
    font-size: 11px;
}}
QCheckBox::indicator {{
    width: 14px;
    height: 14px;
    border-radius: 3px;
    border: 1px solid {BORDER};
    background-color: {BG_INPUT};
}}
QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT};
}}
"""
