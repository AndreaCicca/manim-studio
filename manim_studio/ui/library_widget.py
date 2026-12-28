"""Left dock: Mobject palette + Scene Outliner / layer stack."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from manim_studio.models.project import OBJECT_CATALOG, Project


class LibraryWidget(QWidget):
    """Categorized Mobject palette and Scene Outliner list."""

    add_object_requested = Signal(str, bool)  # kind, auto_animate
    object_selected = Signal(str)  # object_id
    delete_object_requested = Signal(str)
    duplicate_object_requested = Signal(str)
    move_layer_requested = Signal(str, int)  # object_id, delta (+1 up / -1 down)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._selected_id: str | None = None
        self._updating = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        # Palette inside scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        palette_container = QWidget()
        pal_layout = QVBoxLayout(palette_container)
        pal_layout.setContentsMargins(0, 0, 0, 0)
        pal_layout.setSpacing(6)

        self.chk_auto_anim = QCheckBox("Auto-add entrance clip at playhead")
        self.chk_auto_anim.setChecked(True)
        pal_layout.addWidget(self.chk_auto_anim)

        categories = ["Shapes", "Text & Math", "Lines & Graphs"]
        for cat in categories:
            box = QGroupBox(cat)
            grid = QGridLayout(box)
            grid.setContentsMargins(6, 10, 6, 6)
            grid.setSpacing(4)
            col_idx = 0
            row_idx = 0
            for kind, meta in OBJECT_CATALOG.items():
                if meta["category"] != cat:
                    continue
                btn = QPushButton(f"{meta['icon']}  {meta['label']}")
                btn.setStyleSheet("text-align: left; padding: 5px 7px; font-size: 11px;")
                btn.clicked.connect(
                    lambda _c=False, k=kind: self.add_object_requested.emit(
                        k, self.chk_auto_anim.isChecked()
                    )
                )
                grid.addWidget(btn, row_idx, col_idx)
                col_idx += 1
                if col_idx >= 2:
                    col_idx = 0
                    row_idx += 1
            pal_layout.addWidget(box)

        pal_layout.addStretch()
        scroll.setWidget(palette_container)
        layout.addWidget(scroll, 5)

        # Scene Outliner
        out_box = QGroupBox("Scene Outliner")
        out_layout = QVBoxLayout(out_box)
        out_layout.setContentsMargins(6, 10, 6, 6)
        out_layout.setSpacing(4)

        self.list_widget = QListWidget()
        self.list_widget.currentItemChanged.connect(self._on_item_changed)
        out_layout.addWidget(self.list_widget, 1)

        btns = QHBoxLayout()
        btns.setSpacing(4)

        self.btn_up = QToolButton()
        self.btn_up.setText("↑")
        self.btn_up.setToolTip("Bring Forward (higher z-index)")
        self.btn_up.clicked.connect(lambda: self._emit_layer(1))
        btns.addWidget(self.btn_up)

        self.btn_down = QToolButton()
        self.btn_down.setText("↓")
        self.btn_down.setToolTip("Send Backward (lower z-index)")
        self.btn_down.clicked.connect(lambda: self._emit_layer(-1))
        btns.addWidget(self.btn_down)

        self.btn_dup = QToolButton()
        self.btn_dup.setText("Dup")
        self.btn_dup.setToolTip("Duplicate Selected (Cmd+D)")
        self.btn_dup.clicked.connect(
            lambda: self._selected_id and self.duplicate_object_requested.emit(self._selected_id)
        )
        btns.addWidget(self.btn_dup)

        btns.addStretch()

        self.btn_del = QToolButton()
        self.btn_del.setText("Delete")
        self.btn_del.setToolTip("Delete Selected Object")
        self.btn_del.clicked.connect(
            lambda: self._selected_id and self.delete_object_requested.emit(self._selected_id)
        )
        btns.addWidget(self.btn_del)

        out_layout.addLayout(btns)
        layout.addWidget(out_box, 4)

    def _emit_layer(self, delta: int) -> None:
        if self._selected_id:
            self.move_layer_requested.emit(self._selected_id, delta)

    def _on_item_changed(self, current: QListWidgetItem | None, _prev) -> None:
        if self._updating:
            return
        oid = current.data(Qt.ItemDataRole.UserRole) if current else ""
        self._selected_id = oid or None
        self.object_selected.emit(oid or "")

    def refresh(self, project: Project, selected_id: str | None) -> None:
        self._updating = True
        self._selected_id = selected_id
        self.list_widget.clear()
        selected_row = -1
        for idx, obj in enumerate(project.objects):
            icon = OBJECT_CATALOG.get(obj.kind, {}).get("icon", "◆")
            vis_mark = "" if obj.visible else "  [hidden]"
            item = QListWidgetItem(f"{icon}  {obj.name}{vis_mark}")
            item.setData(Qt.ItemDataRole.UserRole, obj.id)
            item.setForeground(QColor("#e2e8f0") if obj.visible else QColor("#64748b"))
            self.list_widget.addItem(item)
            if obj.id == selected_id:
                selected_row = idx
        if selected_row >= 0:
            self.list_widget.setCurrentRow(selected_row)
        has_sel = selected_row >= 0
        self.btn_up.setEnabled(has_sel)
        self.btn_down.setEnabled(has_sel)
        self.btn_dup.setEnabled(has_sel)
        self.btn_del.setEnabled(has_sel)
        self._updating = False
