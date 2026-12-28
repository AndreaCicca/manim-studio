"""Render console and progress panel."""

from __future__ import annotations

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


from manim_studio.ui.theme import mono_font


class ConsoleWidget(QWidget):
    cancel_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._last_output_path = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        bar = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        bar.addWidget(self.progress, 1)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("dangerButton")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self.cancel_requested.emit)
        bar.addWidget(self.btn_cancel)

        self.btn_open = QPushButton("Open Video")
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(self._open_last)
        bar.addWidget(self.btn_open)

        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(self.clear)
        bar.addWidget(btn_clear)

        layout.addLayout(bar)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        font = mono_font(11)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.log_view.setFont(font)
        self.log_view.setMaximumBlockCount(1000)
        layout.addWidget(self.log_view, 1)

    def append_line(self, text: str, is_error: bool = False) -> None:
        prefix = "[ERR] " if is_error else ""
        self.log_view.appendPlainText(f"{prefix}{text}")
        sb = self.log_view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def set_busy(self, busy: bool) -> None:
        self.btn_cancel.setEnabled(busy)

    def set_progress(self, val: int) -> None:
        self.progress.setValue(max(0, min(100, val)))

    def set_output_path(self, path: str) -> None:
        self._last_output_path = path
        self.btn_open.setEnabled(bool(path))

    def _open_last(self) -> None:
        if self._last_output_path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._last_output_path))

    def clear(self) -> None:
        self.log_view.clear()
