"""Application entrypoint for ManimStudio."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from manim_studio.ui.main_window import MainWindow
from manim_studio.ui.theme import DARK_STYLESHEET, load_app_fonts


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("ManimStudio")
    app.setOrganizationName("ManimStudio")
    app.setStyle("Fusion")
    load_app_fonts(app)
    app.setStyleSheet(DARK_STYLESHEET)

    project_arg = next((a for a in sys.argv[1:] if not a.startswith("-")), None)
    window = MainWindow(project_path=project_arg)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
