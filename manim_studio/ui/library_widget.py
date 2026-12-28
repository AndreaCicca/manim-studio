"""Simplified editorial left panel: segmented element drawer + frameless layer stack."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from manim_studio.models.project import OBJECT_CATALOG, Project
from manim_studio.ui.theme import ui_font

_CAT_TABS = [
    ("Shapes", "Shapes"),
    ("Text", "Text & Math"),
    ("Graphs", "Lines & Graphs"),
]


class LibraryWidget(QWidget):
    """Streamlined Element Drawer (segmented category pills) and frameless Layers list."""

    add_object_requested = Signal(str, bool)  # kind, auto_animate
    object_selected = Signal(str)  # object_id
    delete_object_requested = Signal(str)
    duplicate_object_requested = Signal(str)
    move_layer_requested = Signal(str, int)  # object_id, delta (+1 up / -1 down)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._selected_id: str | None = None
        self._updating = False
        self._active_category = "Shapes"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 10)
        layout.setSpacing(10)

        # Header
        lbl_el = QLabel("ELEMENTS")
        lbl_el.setFont(ui_font(9, QFont.Weight.Bold))
        lbl_el.setStyleSheet("color: #f06449; letter-spacing: 1px;")
        layout.addWidget(lbl_el)

        # Segmented category pills
        seg = QWidget()
        seg.setObjectName("segmentedBar")
        seg_l = QHBoxLayout(seg)
        seg_l.setContentsMargins(3, 3, 3, 3)
        seg_l.setSpacing(2)
        self._cat_group = QButtonGroup(self)
        self._cat_group.setExclusive(True)
        for idx, (short_label, cat_key) in enumerate(_CAT_TABS):
            b = QPushButton(short_label)
            b.setObjectName("segBtn")
            b.setCheckable(True)
            b.setChecked(idx == 0)
            b.clicked.connect(lambda _c=False, ck=cat_key: self._select_category(ck))
            self._cat_group.addButton(b)
            seg_l.addWidget(b, 1)
        layout.addWidget(seg)

        # Dynamic 2-column button grid for the active category
        self._grid_wrap = QWidget()
        self._grid = QGridLayout(self._grid_wrap)
        self._grid.setContentsMargins(0, 2, 0, 2)
        self._grid.setSpacing(5)
        layout.addWidget(self._grid_wrap)

        self.chk_auto_anim = QCheckBox("Auto-animate at playhead")
        self.chk_auto_anim.setChecked(True)
        layout.addWidget(self.chk_auto_anim)

        # Hairline divider
        rule = QFrame()
        rule.setFrameShape(QFrame.Shape.HLine)
        rule.setStyleSheet("background-color: #292622; max-height: 1px; border: none; margin-top: 4px;")
        layout.addWidget(rule)

        # Layers header with inline compact actions
        lh = QHBoxLayout()
        lh.setContentsMargins(0, 2, 0, 0)
        lh.setSpacing(4)
        lbl_layers = QLabel("LAYERS")
        lbl_layers.setFont(ui_font(9, QFont.Weight.Bold))
        lbl_layers.setStyleSheet("color: #f06449; letter-spacing: 1px;")
        lh.addWidget(lbl_layers)
        lh.addStretch()

        self.btn_up = QToolButton()
        self.btn_up.setText("↑")
        self.btn_up.setToolTip("Bring Forward")
        self.btn_up.clicked.connect(lambda: self._emit_layer(1))
        lh.addWidget(self.btn_up)

        self.btn_down = QToolButton()
        self.btn_down.setText("↓")
        self.btn_down.setToolTip("Send Backward")
        self.btn_down.clicked.connect(lambda: self._emit_layer(-1))
        lh.addWidget(self.btn_down)

        self.btn_dup = QToolButton()
        self.btn_dup.setText("Dup")
        self.btn_dup.setToolTip("Duplicate (Cmd+D)")
        self.btn_dup.clicked.connect(
            lambda: self._selected_id and self.duplicate_object_requested.emit(self._selected_id)
        )
        lh.addWidget(self.btn_dup)

        self.btn_del = QToolButton()
        self.btn_del.setText("×")
        self.btn_del.setToolTip("Delete Layer")
        self.btn_del.clicked.connect(
            lambda: self._selected_id and self.delete_object_requested.emit(self._selected_id)
        )
        lh.addWidget(self.btn_del)
        layout.addLayout(lh)

        self.list_widget = QListWidget()
        self.list_widget.currentItemChanged.connect(self._on_item_changed)
        layout.addWidget(self.list_widget, 1)

        self._rebuild_grid()

    def _select_category(self, category: str) -> None:
        self._active_category = category
        self._rebuild_grid()

    def _rebuild_grid(self) -> None:
        while self._grid.count():
            item = self._grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        col = 0
        row = 0
        for kind, meta in OBJECT_CATALOG.items():
            if meta["category"] != self._active_category:
                continue
            btn = QPushButton(f"{meta['icon']}  {meta['label']}")
            btn.setStyleSheet(
                "text-align: left; padding: 6px 9px; font-size: 11px; "
                "border-radius: 6px;"
            )
            btn.clicked.connect(
                lambda _c=False, k=kind: self.add_object_requested.emit(
                    k, self.chk_auto_anim.isChecked()
                )
            )
            self._grid.addWidget(btn, row, col)
            col += 1
            if col >= 2:
                col = 0
                row += 1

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
            vis_mark = "" if obj.visible else "  (hidden)"
            item = QListWidgetItem(f"{icon}   {obj.name}{vis_mark}")
            item.setData(Qt.ItemDataRole.UserRole, obj.id)
            item.setForeground(QColor("#f3efe6") if obj.visible else QColor("#6b655c"))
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
