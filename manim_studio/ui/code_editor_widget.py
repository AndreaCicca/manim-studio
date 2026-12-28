"""Python + Manim syntax-highlighted code editor with dual Visual-Sync / Custom IDE modes."""

from __future__ import annotations

import re

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextFormat,
)
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


from manim_studio.ui.theme import mono_font


class _PythonManimHighlighter(QSyntaxHighlighter):
    def __init__(self, document) -> None:
        super().__init__(document)
        self._rules: list[tuple[re.Pattern[str], QTextCharFormat]] = []

        def fmt(color: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
            f = QTextCharFormat()
            f.setForeground(QColor(color))
            if bold:
                f.setFontWeight(QFont.Weight.Bold)
            if italic:
                f.setFontItalic(True)
            return f

        kw = fmt("#c084fc", bold=True)
        keywords = [
            "and", "as", "assert", "async", "await", "break", "class", "continue",
            "def", "del", "elif", "else", "except", "False", "finally", "for",
            "from", "global", "if", "import", "in", "is", "lambda", "None",
            "nonlocal", "not", "or", "pass", "raise", "return", "True", "try",
            "while", "with", "yield",
        ]
        for w in keywords:
            self._rules.append((re.compile(rf"\b{w}\b"), kw))

        self_fmt = fmt("#f472b6", italic=True)
        self._rules.append((re.compile(r"\bself\b"), self_fmt))

        manim_fmt = fmt("#38bdf8", bold=True)
        manim_syms = [
            "Scene", "ThreeDScene", "MovingCameraScene", "Circle", "Square",
            "Rectangle", "RoundedRectangle", "Triangle", "RegularPolygon", "Star",
            "Annulus", "Dot", "Line", "Arrow", "Axes", "NumberPlane", "FunctionGraph",
            "Text", "MathTex", "Tex", "VGroup", "Group", "Create", "Uncreate",
            "FadeIn", "FadeOut", "Write", "GrowFromCenter", "DrawBorderThenFill",
            "SpinInFromNothing", "ShrinkToCenter", "Transform", "ReplacementTransform",
            "Rotate", "Indicate", "Circumscribe", "Flash", "Wiggle",
            "AnimationGroup", "Succession", "Wait", "LaggedStart",
            "rate_functions", "DEGREES", "PI", "UP", "DOWN", "LEFT", "RIGHT", "ORIGIN",
        ]
        for w in manim_syms:
            self._rules.append((re.compile(rf"\b{w}\b"), manim_fmt))

        self._rules.append((re.compile(r"\b[0-9]+(\.[0-9]+)?\b"), fmt("#fbbf24")))
        self._rules.append((re.compile(r"@[A-Za-z_][A-Za-z0-9_]*"), fmt("#fb923c")))
        self._rules.append((re.compile(r'r?"[^"\\]*(\\.[^"\\]*)*"'), fmt("#34d399")))
        self._rules.append((re.compile(r"r?'[^'\\]*(\\.[^'\\]*)*'"), fmt("#34d399")))
        self._rules.append((re.compile(r"#[^\n]*"), fmt("#64748b", italic=True)))

    def highlightBlock(self, text: str) -> None:
        for pat, f in self._rules:
            for m in pat.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), f)


class _LineNumberArea(QWidget):
    def __init__(self, editor: "_CodeTextEdit") -> None:
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event) -> None:
        self._editor.paint_line_numbers(event)


class _CodeTextEdit(QPlainTextEdit):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        font = mono_font(12)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(font)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self._line_area = _LineNumberArea(self)
        self._highlighter = _PythonManimHighlighter(self.document())

        self.blockCountChanged.connect(self._update_line_area_width)
        self.updateRequest.connect(self._update_line_area)
        self.cursorPositionChanged.connect(self._highlight_current_line)
        self._update_line_area_width(0)
        self._highlight_current_line()

    def line_number_area_width(self) -> int:
        digits = max(2, len(str(max(1, self.blockCount()))))
        return 14 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_line_area_width(self, _count: int) -> None:
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_line_area(self, rect: QRect, dy: int) -> None:
        if dy:
            self._line_area.scroll(0, dy)
        else:
            self._line_area.update(0, rect.y(), self._line_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_line_area_width(0)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._line_area.setGeometry(QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height()))

    def _highlight_current_line(self) -> None:
        extras = []
        if not self.isReadOnly():
            sel = QTextEdit.ExtraSelection()
            sel.format.setBackground(QColor("#201c19"))
            sel.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            sel.cursor = self.textCursor()
            sel.cursor.clearSelection()
            extras.append(sel)
        self.setExtraSelections(extras)

    def paint_line_numbers(self, event) -> None:
        p = QPainter(self._line_area)
        p.fillRect(event.rect(), QColor("#0d0c0b"))
        block = self.firstVisibleBlock()
        block_num = block.blockNumber()
        top = int(round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top()))
        bottom = top + int(round(self.blockBoundingRect(block).height()))
        p.setFont(self.font())
        p.setPen(QColor("#5b554c"))
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                p.drawText(
                    0,
                    top,
                    self._line_area.width() - 6,
                    self.fontMetrics().height(),
                    Qt.AlignmentFlag.AlignRight,
                    str(block_num + 1),
                )
            block = block.next()
            top = bottom
            bottom = top + int(round(self.blockBoundingRect(block).height()))
            block_num += 1

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Tab:
            self.insertPlainText("    ")
            return
        super().keyPressEvent(event)


SNIPPETS: list[tuple[str, str]] = [
    ("Snippets…", ""),
    (
        "Transform Shape",
        "\n        # Morph one shape into another\n        c = Circle(color=BLUE)\n        s = Square(color=GREEN)\n        self.play(Create(c))\n        self.play(Transform(c, s))\n        self.wait(0.5)\n",
    ),
    (
        "ValueTracker Dot",
        "\n        t = ValueTracker(-2)\n        dot = always_redraw(lambda: Dot([t.get_value(), np.sin(t.get_value()), 0], color=YELLOW))\n        self.add(dot)\n        self.play(t.animate.set_value(2), run_time=2)\n",
    ),
    (
        "Axes + Plot",
        "\n        ax = Axes(x_range=[-3, 3, 1], y_range=[-2, 2, 1])\n        graph = ax.plot(lambda x: np.sin(x), color=BLUE)\n        self.play(Create(ax), Create(graph))\n",
    ),
]


class CodeEditorWidget(QWidget):
    """Dual-mode code editor: Sync Visual -> Code or editable Custom Code IDE."""

    mode_changed = Signal(str)  # "visual" | "custom"
    run_custom_code = Signal(str)
    compile_to_editor = Signal(str)
    reset_from_visual = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._mode = "visual"
        self._last_visual_code = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Toolbar
        bar = QWidget()
        bar.setObjectName("codeTopBar")
        bar.setFixedHeight(36)
        bar.setStyleSheet("#codeTopBar { background-color: #141311; border-bottom: 1px solid #292622; }")
        hl = QHBoxLayout(bar)
        hl.setContentsMargins(6, 3, 6, 3)
        hl.setSpacing(5)

        self.btn_sync = QToolButton()
        self.btn_sync.setText("Visual Sync")
        self.btn_sync.setCheckable(True)
        self.btn_sync.setChecked(True)
        self.btn_sync.clicked.connect(lambda: self.set_mode("visual", emit=True))
        hl.addWidget(self.btn_sync)

        self.btn_custom = QToolButton()
        self.btn_custom.setText("Custom IDE")
        self.btn_custom.setCheckable(True)
        self.btn_custom.clicked.connect(lambda: self.set_mode("custom", emit=True))
        hl.addWidget(self.btn_custom)

        self.cb_snippets = QComboBox()
        for label, _ in SNIPPETS:
            self.cb_snippets.addItem(label)
        self.cb_snippets.currentIndexChanged.connect(self._insert_snippet)
        self.cb_snippets.setEnabled(False)
        hl.addWidget(self.cb_snippets)

        hl.addStretch()

        self.btn_reset = QToolButton()
        self.btn_reset.setText("Sync Reset")
        self.btn_reset.setToolTip("Overwrite custom code with generated visual code")
        self.btn_reset.clicked.connect(self.reset_from_visual.emit)
        self.btn_reset.setVisible(False)
        hl.addWidget(self.btn_reset)

        self.btn_compile = QToolButton()
        self.btn_compile.setText("⇄ To Editor")
        self.btn_compile.setToolTip("Compile 2D Manim script into editable visual timeline (Ctrl+Shift+I)")
        self.btn_compile.clicked.connect(lambda: self.compile_to_editor.emit(self.code()))
        self.btn_compile.setVisible(False)
        hl.addWidget(self.btn_compile)

        self.btn_run = QPushButton("▶ Run Preview")
        self.btn_run.setObjectName("accentButton")
        self.btn_run.setToolTip("Render custom code with Manim & preview in Canvas (F5)")
        self.btn_run.clicked.connect(lambda: self.run_custom_code.emit(self.code()))
        self.btn_run.setVisible(False)
        hl.addWidget(self.btn_run)

        layout.addWidget(bar)

        self.editor = _CodeTextEdit()
        self.editor.setReadOnly(True)
        layout.addWidget(self.editor, 1)

    def mode(self) -> str:
        return self._mode

    def code(self) -> str:
        return self.editor.toPlainText()

    def set_mode(self, mode: str, emit: bool = False) -> None:
        self._mode = mode
        is_custom = mode == "custom"
        self.btn_sync.setChecked(not is_custom)
        self.btn_custom.setChecked(is_custom)
        self.editor.setReadOnly(not is_custom)
        self.cb_snippets.setEnabled(is_custom)
        self.btn_run.setVisible(is_custom)
        self.btn_compile.setVisible(is_custom)
        self.btn_reset.setVisible(is_custom)
        if not is_custom and self._last_visual_code:
            self.editor.setPlainText(self._last_visual_code)
        if emit:
            self.mode_changed.emit(mode)

    def set_visual_code(self, code: str) -> None:
        self._last_visual_code = code
        if self._mode == "visual":
            sb = self.editor.verticalScrollBar()
            pos = sb.value()
            self.editor.setPlainText(code)
            sb.setValue(pos)

    def load_visual_into_custom(self) -> None:
        self.editor.setPlainText(self._last_visual_code)

    def set_custom_code(self, code: str, emit: bool = False) -> None:
        self.set_mode("custom", emit=emit)
        self.editor.setPlainText(code)

    def _insert_snippet(self, idx: int) -> None:
        if idx <= 0 or self._mode != "custom":
            return
        snippet = SNIPPETS[idx][1]
        cursor: QTextCursor = self.editor.textCursor()
        cursor.insertText(snippet)
        self.cb_snippets.setCurrentIndex(0)
