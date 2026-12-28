"""Editorial warm-obsidian theme and bundled Google Fonts loader for ManimStudio.

Visual direction inspired by AndreaCicca/boxoffice: expressive Bricolage Grotesque
display/UI typography paired with JetBrains Mono data/code numerals, warm obsidian
surfaces, hairline rules, and a single crisp vermilion accent.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

FONTS_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
FONT_SANS = "Bricolage Grotesque"
FONT_MONO = "JetBrains Mono"

_FONTS_LOADED = False
_LOADED_FAMILIES: list[str] = []


def ui_font(point_size: int = 10, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    return QFont(FONT_SANS, point_size, weight)


def display_font(point_size: int = 17, weight: QFont.Weight = QFont.Weight.ExtraBold) -> QFont:
    f = QFont(FONT_SANS, point_size, weight)
    f.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 97.5)
    return f


def mono_font(point_size: int = 10, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    return QFont(FONT_MONO, point_size, weight)


def load_app_fonts(app: QApplication | None = None) -> list[str]:
    """Register bundled Bricolage Grotesque & JetBrains Mono TTFs (zero OS font fallbacks)."""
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


# Warm Editorial Obsidian Palette (matching boxoffice dark mode)
ACCENT = "#f06449"          # Vermilion primary accent
ACCENT_HOVER = "#f47f67"
CYAN = "#5cc3e0"            # Selection / transform accent
FOREST = "#52c97e"          # Entrance / ready status
VIOLET = "#a992f8"          # Emphasis
BRONZE = "#e2ae48"          # Secondary highlight
PLAYHEAD = "#f06449"

BG_ROOT = "#0e0d0c"
BG_PANEL = "#141311"
BG_ELEVATED = "#1c1a18"
BG_INPUT = "#100f0e"
BORDER = "#292622"
BORDER_STRONG = "#3f3a34"
TEXT_PRIMARY = "#f3efe6"
TEXT_SECONDARY = "#b6b0a4"
TEXT_MUTED = "#847e73"

DARK_STYLESHEET = f"""
QWidget {{
    background-color: {BG_PANEL};
    color: {TEXT_PRIMARY};
    font-family: "{FONT_SANS}";
    font-size: 12px;
    selection-background-color: #3d241f;
    selection-color: {TEXT_PRIMARY};
}}

QMainWindow {{
    background-color: {BG_ROOT};
}}

QMainWindow::separator {{
    background-color: {BORDER};
    width: 1px;
    height: 1px;
}}
QMainWindow::separator:hover {{
    background-color: {ACCENT};
}}

QMenuBar {{
    background-color: {BG_ROOT};
    color: {TEXT_SECONDARY};
    border-bottom: 1px solid {BORDER};
    padding: 2px 10px;
    font-size: 11px;
}}
QMenuBar::item {{
    padding: 4px 10px;
    border-radius: 5px;
    background: transparent;
}}
QMenuBar::item:selected {{
    background-color: {BG_ELEVATED};
    color: {TEXT_PRIMARY};
}}

QMenu {{
    background-color: {BG_ELEVATED};
    border: 1px solid {BORDER_STRONG};
    border-radius: 8px;
    padding: 5px;
}}
QMenu::item {{
    padding: 6px 22px 6px 12px;
    border-radius: 5px;
    color: {TEXT_PRIMARY};
}}
QMenu::item:selected {{
    background-color: {ACCENT};
    color: #0e0d0c;
    font-weight: 600;
}}
QMenu::separator {{
    height: 1px;
    background-color: {BORDER};
    margin: 4px 8px;
}}

QWidget#masthead {{
    background-color: {BG_ROOT};
    border-bottom: 1px solid {BORDER};
}}

QWidget#segmentedBar {{
    background-color: {BG_ELEVATED};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}

QPushButton#segBtn {{
    background-color: transparent;
    color: {TEXT_SECONDARY};
    border: none;
    border-radius: 6px;
    padding: 5px 14px;
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#segBtn:hover {{
    color: {TEXT_PRIMARY};
}}
QPushButton#segBtn:checked {{
    background-color: {TEXT_PRIMARY};
    color: {BG_ROOT};
}}

QDockWidget {{
    color: {TEXT_PRIMARY};
    border: none;
}}

QTabWidget::pane {{
    border: none;
    border-top: 1px solid {BORDER};
    background-color: {BG_PANEL};
}}
QTabBar {{
    background-color: {BG_PANEL};
}}
QTabBar::tab {{
    background-color: transparent;
    color: {TEXT_MUTED};
    padding: 8px 14px 7px 14px;
    border: none;
    border-bottom: 2px solid transparent;
    margin-right: 4px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.3px;
}}
QTabBar::tab:selected {{
    color: {TEXT_PRIMARY};
    border-bottom: 2px solid {ACCENT};
}}
QTabBar::tab:hover:!selected {{
    color: {TEXT_SECONDARY};
}}

QPushButton, QToolButton {{
    background-color: {BG_ELEVATED};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 5px 11px;
    font-weight: 500;
    font-size: 11px;
}}
QPushButton:hover, QToolButton:hover {{
    background-color: #25221f;
    border-color: {BORDER_STRONG};
}}
QPushButton:pressed, QToolButton:pressed {{
    background-color: {ACCENT};
    border-color: {ACCENT};
    color: #0e0d0c;
}}
QPushButton:checked, QToolButton:checked {{
    background-color: #2f1f1b;
    border-color: {ACCENT};
    color: #ffd6cc;
}}
QPushButton:disabled, QToolButton:disabled {{
    color: #524d46;
    background-color: {BG_INPUT};
    border-color: #1f1d1a;
}}
QPushButton#accentButton {{
    background-color: {ACCENT};
    border: 1px solid {ACCENT};
    color: #0e0d0c;
    font-weight: 700;
    padding: 5px 14px;
}}
QPushButton#accentButton:hover {{
    background-color: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}
QPushButton#ghostBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    color: {TEXT_SECONDARY};
    padding: 5px 9px;
    font-weight: 500;
}}
QPushButton#ghostBtn:hover {{
    background-color: {BG_ELEVATED};
    border-color: {BORDER};
    color: {TEXT_PRIMARY};
}}
QPushButton#dangerButton {{
    background-color: #3a1d19;
    border-color: #c44736;
    color: #ffd6cf;
}}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit {{
    background-color: {BG_INPUT};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 5px 8px;
    font-size: 11px;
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
    border: 1px solid {BORDER_STRONG};
    selection-background-color: {ACCENT};
    selection-color: #0e0d0c;
}}

QListWidget, QTreeWidget {{
    background-color: transparent;
    border: none;
    outline: none;
}}
QListWidget::item {{
    padding: 7px 10px;
    border-radius: 6px;
    margin: 1px 0;
    color: {TEXT_SECONDARY};
}}
QListWidget::item:selected {{
    background-color: #261b18;
    color: {TEXT_PRIMARY};
    border-left: 2px solid {ACCENT};
}}
QListWidget::item:hover:!selected {{
    background-color: {BG_ELEVATED};
    color: {TEXT_PRIMARY};
}}

/* Editorial hairline section dividers instead of boxed QGroupBox frames */
QGroupBox {{
    border: none;
    border-top: 1px solid {BORDER};
    border-radius: 0;
    margin-top: 14px;
    padding-top: 12px;
    font-weight: 700;
    color: {TEXT_MUTED};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 0px;
    padding: 0 8px 0 0;
    background-color: {BG_PANEL};
    color: {ACCENT};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.9px;
    text-transform: uppercase;
}}

QScrollArea {{
    border: none;
    background-color: {BG_PANEL};
}}

QScrollBar:vertical {{
    background: transparent;
    width: 7px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: #332f2a;
    border-radius: 3px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: #4e4840;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 7px;
    margin: 0;
}}
QScrollBar::handle:horizontal {{
    background: #332f2a;
    border-radius: 3px;
    min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{
    background: #4e4840;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

QSlider::groove:horizontal {{
    height: 3px;
    background: {BORDER_STRONG};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {ACCENT};
    width: 11px;
    height: 11px;
    margin: -4px 0;
    border-radius: 5px;
}}

QProgressBar {{
    background-color: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: 4px;
    height: 10px;
    text-align: center;
    font-size: 9px;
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
    padding: 0 8px;
}}

QCheckBox {{
    color: {TEXT_SECONDARY};
    font-size: 11px;
    spacing: 7px;
}}
QCheckBox::indicator {{
    width: 14px;
    height: 14px;
    border-radius: 4px;
    border: 1px solid {BORDER_STRONG};
    background-color: {BG_INPUT};
}}
QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT};
}}
"""
