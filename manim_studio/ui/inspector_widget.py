"""Right dock: Object, Animation Clip, and Scene Settings Inspector."""

from __future__ import annotations

import copy
from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from manim_studio.models.project import (
    ANIMATION_CATALOG,
    RATE_FUNCTIONS,
    RESOLUTION_PRESETS,
    AnimationClip,
    Project,
    SceneObject,
)


from manim_studio.ui.theme import FONT_MONO


class _ColorButton(QPushButton):
    color_changed = Signal(str)

    def __init__(self, color_hex: str = "#38bdf8", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = color_hex
        self.setFixedHeight(26)
        self.clicked.connect(self._pick)
        self._update_style()

    def color(self) -> str:
        return self._color

    def set_color(self, color_hex: str) -> None:
        self._color = color_hex
        self._update_style()

    def _update_style(self) -> None:
        c = QColor(self._color)
        lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
        txt = "#0f172a" if lum > 155 else "#f8fafc"
        self.setText(self._color.upper())
        self.setStyleSheet(
            f"background-color: {self._color}; color: {txt}; "
            "border: 1px solid #475569; border-radius: 4px; "
            f"font-family: '{FONT_MONO}'; font-size: 11px; font-weight: 600;"
        )

    def _pick(self) -> None:
        chosen = QColorDialog.getColor(QColor(self._color), self, "Select Color")
        if chosen.isValid():
            self._color = chosen.name()
            self._update_style()
            self.color_changed.emit(self._color)


class InspectorWidget(QWidget):
    """Tabbed inspector for selected Object, Animation Clip, and Scene Settings."""

    object_edited = Signal(str, dict, dict, str, str)  # id, old, new, desc, merge_key
    clip_edited = Signal(str, dict, dict, str, str)  # id, old, new, desc, merge_key
    settings_edited = Signal(dict, dict, str)  # old, new, desc

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project: Project | None = None
        self._obj: SceneObject | None = None
        self._clip: AnimationClip | None = None
        self._updating = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_object_tab(), "Object")
        self.tabs.addTab(self._build_clip_tab(), "Clip")
        self.tabs.addTab(self._build_scene_tab(), "Scene")
        layout.addWidget(self.tabs)

    # ---- Object Tab ----
    def _build_object_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setContentsMargins(6, 6, 6, 6)
        vl.setSpacing(8)

        self.lbl_obj_empty = QLabel("Select an object on the canvas or in the Outliner.")
        self.lbl_obj_empty.setWordWrap(True)
        self.lbl_obj_empty.setStyleSheet("color: #64748b; padding: 12px;")
        vl.addWidget(self.lbl_obj_empty)

        self.obj_container = QWidget()
        ol = QVBoxLayout(self.obj_container)
        ol.setContentsMargins(0, 0, 0, 0)
        ol.setSpacing(8)

        # Identity
        id_box = QGroupBox("Identity")
        id_form = QFormLayout(id_box)
        self.ed_obj_name = QLineEdit()
        self.ed_obj_name.editingFinished.connect(lambda: self._commit_obj("name", self.ed_obj_name.text(), "Rename Object"))
        id_form.addRow("Name", self.ed_obj_name)

        self.lbl_obj_kind = QLabel("-")
        self.lbl_obj_kind.setStyleSheet("color: #38bdf8; font-weight: 600;")
        id_form.addRow("Type", self.lbl_obj_kind)

        self.chk_init_vis = QCheckBox("Visible at t = 0s")
        self.chk_init_vis.toggled.connect(lambda v: self._commit_obj("initially_visible", v, "Toggle Initial Visibility"))
        id_form.addRow("", self.chk_init_vis)
        ol.addWidget(id_box)

        # Transform
        tr_box = QGroupBox("Transform")
        tr_form = QFormLayout(tr_box)

        self.sp_x = self._mk_dspin(-12.0, 12.0, 0.1, 2)
        self.sp_x.valueChanged.connect(lambda v: self._commit_obj("x", v, "Move X", "obj_x"))
        tr_form.addRow("X", self.sp_x)

        self.sp_y = self._mk_dspin(-8.0, 8.0, 0.1, 2)
        self.sp_y.valueChanged.connect(lambda v: self._commit_obj("y", v, "Move Y", "obj_y"))
        tr_form.addRow("Y", self.sp_y)

        self.sp_scale = self._mk_dspin(0.05, 10.0, 0.05, 2)
        self.sp_scale.valueChanged.connect(lambda v: self._commit_obj("scale", v, "Scale", "obj_scale"))
        tr_form.addRow("Scale", self.sp_scale)

        self.sp_rot = self._mk_dspin(-720.0, 720.0, 5.0, 1)
        self.sp_rot.setSuffix("°")
        self.sp_rot.valueChanged.connect(lambda v: self._commit_obj("rotation", v, "Rotate", "obj_rot"))
        tr_form.addRow("Rotation", self.sp_rot)

        self.sp_z = QSpinBox()
        self.sp_z.setRange(-100, 100)
        self.sp_z.valueChanged.connect(lambda v: self._commit_obj("z_index", v, "Z-Index", "obj_z"))
        tr_form.addRow("Z-Index", self.sp_z)
        ol.addWidget(tr_box)

        # Style
        st_box = QGroupBox("Appearance")
        st_form = QFormLayout(st_box)

        self.btn_stroke_col = _ColorButton()
        self.btn_stroke_col.color_changed.connect(lambda c: self._commit_obj("color", c, "Stroke Color"))
        st_form.addRow("Color", self.btn_stroke_col)

        self.btn_fill_col = _ColorButton()
        self.btn_fill_col.color_changed.connect(lambda c: self._commit_obj("fill_color", c, "Fill Color"))
        st_form.addRow("Fill Color", self.btn_fill_col)

        self.sp_fill_op = self._mk_dspin(0.0, 1.0, 0.05, 2)
        self.sp_fill_op.valueChanged.connect(lambda v: self._commit_obj("fill_opacity", v, "Fill Opacity", "obj_fop"))
        st_form.addRow("Fill Opacity", self.sp_fill_op)

        self.sp_stroke_w = self._mk_dspin(0.0, 20.0, 0.5, 1)
        self.sp_stroke_w.valueChanged.connect(lambda v: self._commit_obj("stroke_width", v, "Stroke Width", "obj_sw"))
        st_form.addRow("Stroke Width", self.sp_stroke_w)

        self.sp_op = self._mk_dspin(0.0, 1.0, 0.05, 2)
        self.sp_op.valueChanged.connect(lambda v: self._commit_obj("opacity", v, "Opacity", "obj_op"))
        st_form.addRow("Opacity", self.sp_op)
        ol.addWidget(st_box)

        # Dynamic Kind Params
        self.params_box = QGroupBox("Object Parameters")
        self.params_form = QFormLayout(self.params_box)
        ol.addWidget(self.params_box)

        ol.addStretch()
        vl.addWidget(self.obj_container)
        vl.addStretch()
        scroll.setWidget(w)
        return scroll

    # ---- Clip Tab ----
    def _build_clip_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setContentsMargins(6, 6, 6, 6)
        vl.setSpacing(8)

        self.lbl_clip_empty = QLabel("Select an animation clip in the timeline to inspect its timing & parameters.")
        self.lbl_clip_empty.setWordWrap(True)
        self.lbl_clip_empty.setStyleSheet("color: #64748b; padding: 12px;")
        vl.addWidget(self.lbl_clip_empty)

        self.clip_container = QWidget()
        cl = QVBoxLayout(self.clip_container)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(8)

        box = QGroupBox("Animation Timing")
        form = QFormLayout(box)

        self.cb_anim_type = QComboBox()
        for name in ANIMATION_CATALOG:
            self.cb_anim_type.addItem(name)
        self.cb_anim_type.currentTextChanged.connect(self._on_clip_type_changed)
        form.addRow("Type", self.cb_anim_type)

        self.sp_clip_start = self._mk_dspin(0.0, 120.0, 0.1, 2)
        self.sp_clip_start.setSuffix(" s")
        self.sp_clip_start.valueChanged.connect(lambda v: self._commit_clip("start_time", v, "Clip Start", "clip_start"))
        form.addRow("Start", self.sp_clip_start)

        self.sp_clip_dur = self._mk_dspin(0.1, 60.0, 0.1, 2)
        self.sp_clip_dur.setSuffix(" s")
        self.sp_clip_dur.valueChanged.connect(lambda v: self._commit_clip("duration", v, "Clip Duration", "clip_dur"))
        form.addRow("Duration", self.sp_clip_dur)

        self.cb_rate = QComboBox()
        for rf in RATE_FUNCTIONS:
            self.cb_rate.addItem(rf)
        self.cb_rate.currentTextChanged.connect(lambda v: self._commit_clip("rate_func", v, "Easing"))
        form.addRow("Rate Func", self.cb_rate)
        cl.addWidget(box)

        self.clip_params_box = QGroupBox("Animation Parameters")
        self.clip_params_form = QFormLayout(self.clip_params_box)
        cl.addWidget(self.clip_params_box)

        cl.addStretch()
        vl.addWidget(self.clip_container)
        vl.addStretch()
        scroll.setWidget(w)
        return scroll

    # ---- Scene Tab ----
    def _build_scene_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setContentsMargins(6, 6, 6, 6)

        box = QGroupBox("Scene Settings")
        form = QFormLayout(box)

        self.ed_proj_name = QLineEdit()
        self.ed_proj_name.editingFinished.connect(lambda: self._commit_settings({"name": self.ed_proj_name.text()}, "Rename Project"))
        form.addRow("Project Name", self.ed_proj_name)

        self.cb_res = QComboBox()
        for label, rw, rh in RESOLUTION_PRESETS:
            self.cb_res.addItem(label, (rw, rh))
        self.cb_res.currentIndexChanged.connect(self._on_res_preset_changed)
        form.addRow("Resolution", self.cb_res)

        self.sp_fps = QSpinBox()
        self.sp_fps.setRange(10, 60)
        self.sp_fps.valueChanged.connect(lambda v: self._commit_settings({"fps": v}, "Change FPS"))
        form.addRow("FPS", self.sp_fps)

        self.sp_scene_dur = self._mk_dspin(1.0, 120.0, 0.5, 2)
        self.sp_scene_dur.setSuffix(" s")
        self.sp_scene_dur.valueChanged.connect(lambda v: self._commit_settings({"duration": v}, "Change Duration"))
        form.addRow("Duration", self.sp_scene_dur)

        self.btn_bg = _ColorButton("#0f111a")
        self.btn_bg.color_changed.connect(lambda c: self._commit_settings({"background_color": c}, "Background Color"))
        form.addRow("Background", self.btn_bg)

        self.ed_credits = QLineEdit()
        self.ed_credits.setPlaceholderText("Author / inspiration credits")
        self.ed_credits.editingFinished.connect(
            lambda: self._commit_settings({"credits": self.ed_credits.text()}, "Edit Credits")
        )
        form.addRow("Credits", self.ed_credits)

        vl.addWidget(box)
        vl.addStretch()
        scroll.setWidget(w)
        return scroll

    @staticmethod
    def _mk_dspin(mn: float, mx: float, step: float, decimals: int) -> QDoubleSpinBox:
        sp = QDoubleSpinBox()
        sp.setRange(mn, mx)
        sp.setSingleStep(step)
        sp.setDecimals(decimals)
        return sp

    def _clear_form(self, form: QFormLayout) -> None:
        while form.rowCount() > 0:
            form.removeRow(0)

    def refresh(
        self,
        project: Project,
        selected_obj_id: str | None,
        selected_clip_id: str | None,
        focus_tab: str | None = None,
    ) -> None:
        self._updating = True
        self._project = project
        self._obj = project.get_object(selected_obj_id)
        self._clip = project.get_clip(selected_clip_id)

        # Scene tab
        s = project.settings
        self.ed_proj_name.setText(s.name)
        for i in range(self.cb_res.count()):
            if self.cb_res.itemData(i) == (s.width, s.height):
                self.cb_res.setCurrentIndex(i)
                break
        self.sp_fps.setValue(s.fps)
        self.sp_scene_dur.setValue(s.duration)
        self.btn_bg.set_color(s.background_color)
        self.ed_credits.setText(s.credits)

        # Object tab
        if self._obj:
            o = self._obj
            self.lbl_obj_empty.setVisible(False)
            self.obj_container.setVisible(True)
            self.ed_obj_name.setText(o.name)
            self.lbl_obj_kind.setText(o.kind)
            self.chk_init_vis.setChecked(o.initially_visible)
            self.sp_x.setValue(o.x)
            self.sp_y.setValue(o.y)
            self.sp_scale.setValue(o.scale)
            self.sp_rot.setValue(o.rotation)
            self.sp_z.setValue(o.z_index)
            self.btn_stroke_col.set_color(o.color)
            self.btn_fill_col.set_color(o.fill_color)
            self.sp_fill_op.setValue(o.fill_opacity)
            self.sp_stroke_w.setValue(o.stroke_width)
            self.sp_op.setValue(o.opacity)
            self._rebuild_obj_params(o)
        else:
            self.lbl_obj_empty.setVisible(True)
            self.obj_container.setVisible(False)

        # Clip tab
        if self._clip:
            c = self._clip
            self.lbl_clip_empty.setVisible(False)
            self.clip_container.setVisible(True)
            self.cb_anim_type.setCurrentText(c.anim_type)
            self.sp_clip_start.setValue(c.start_time)
            self.sp_clip_dur.setValue(c.duration)
            self.cb_rate.setCurrentText(c.rate_func)
            self._rebuild_clip_params(c)
        else:
            self.lbl_clip_empty.setVisible(True)
            self.clip_container.setVisible(False)

        if focus_tab == "object":
            self.tabs.setCurrentIndex(0)
        elif focus_tab == "clip":
            self.tabs.setCurrentIndex(1)
        elif focus_tab == "scene":
            self.tabs.setCurrentIndex(2)

        self._updating = False

    def _rebuild_obj_params(self, obj: SceneObject) -> None:
        self._clear_form(self.params_form)
        p = obj.params
        if not p:
            self.params_box.setVisible(False)
            return
        self.params_box.setVisible(True)

        if obj.kind == "mathtex":
            row = QWidget()
            hl = QHBoxLayout(row)
            hl.setContentsMargins(0, 0, 0, 0)
            snippets = [
                ("Euler", r"e^{i\pi} + 1 = 0"),
                ("Quad", r"x = \frac{-b \pm \sqrt{b^2-4ac}}{2a}"),
                ("Integral", r"\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}"),
                ("Sum", r"\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}"),
            ]
            for label, tex in snippets:
                b = QPushButton(label)
                b.setStyleSheet("padding: 2px 5px; font-size: 10px;")
                b.clicked.connect(lambda _c=False, t=tex: self._commit_obj_param("latex", t))
                hl.addWidget(b)
            self.params_form.addRow("Snippets", row)

        for key, val in p.items():
            label = key.replace("_", " ").capitalize()
            if isinstance(val, int) and not isinstance(val, bool):
                sp = QSpinBox()
                sp.setRange(3 if key == "n" else -100, 100)
                sp.setValue(val)
                sp.valueChanged.connect(lambda v, k=key: self._commit_obj_param(k, int(v), f"objp_{k}"))
                self.params_form.addRow(label, sp)
            elif isinstance(val, float):
                sp = self._mk_dspin(-50.0, 200.0, 0.1, 2)
                sp.setValue(val)
                sp.valueChanged.connect(lambda v, k=key: self._commit_obj_param(k, float(v), f"objp_{k}"))
                self.params_form.addRow(label, sp)
            elif isinstance(val, list):
                if key == "vertices":
                    summary = f"{len(val)} vertices (polygon)"
                elif key == "subpaths":
                    n_pts = sum(len(sp) for sp in val if isinstance(sp, list))
                    summary = f"{len(val)} subpath(s), {n_pts} pts"
                elif key == "substyles":
                    summary = f"{len(val)} style entries"
                else:
                    summary = f"{len(val)} items"
                lbl_sum = QLabel(summary)
                lbl_sum.setStyleSheet("color: #94a3b8; font-style: italic;")
                self.params_form.addRow(label, lbl_sum)
            elif isinstance(val, dict):
                lbl_sum = QLabel(f"{len(val)} entries")
                lbl_sum.setStyleSheet("color: #94a3b8; font-style: italic;")
                self.params_form.addRow(label, lbl_sum)
            else:
                ed = QLineEdit(str(val))
                ed.editingFinished.connect(lambda e=ed, k=key: self._commit_obj_param(k, e.text()))
                self.params_form.addRow(label, ed)

    def _rebuild_clip_params(self, clip: AnimationClip) -> None:
        self._clear_form(self.clip_params_form)
        p = clip.params
        if not p:
            self.clip_params_box.setVisible(False)
            return
        self.clip_params_box.setVisible(True)

        for key, val in p.items():
            label = key.replace("_", " ").capitalize()
            if key == "color":
                cb = _ColorButton(str(val))
                cb.color_changed.connect(lambda c, k=key: self._commit_clip_param(k, c))
                self.clip_params_form.addRow(label, cb)
            elif isinstance(val, (int, float)) and not isinstance(val, bool):
                sp = self._mk_dspin(-720.0, 720.0, 0.1, 2)
                sp.setValue(float(val))
                sp.valueChanged.connect(lambda v, k=key: self._commit_clip_param(k, float(v), f"clipp_{k}"))
                self.clip_params_form.addRow(label, sp)
            else:
                ed = QLineEdit(str(val))
                ed.editingFinished.connect(lambda e=ed, k=key: self._commit_clip_param(k, e.text()))
                self.clip_params_form.addRow(label, ed)

        if clip.anim_type == "MoveTo" and self._project:
            obj = self._project.get_object(clip.object_id)
            if obj:
                btn_pick = QPushButton("Set Target = Current Obj Pos")
                btn_pick.clicked.connect(
                    lambda: self._commit_clip_params_bulk(
                        {"target_x": round(obj.x, 2), "target_y": round(obj.y, 2)}
                    )
                )
                self.clip_params_form.addRow("", btn_pick)

    def _commit_obj(self, field: str, value: Any, desc: str, merge_key: str = "") -> None:
        if self._updating or not self._obj:
            return
        old_val = getattr(self._obj, field)
        if old_val == value:
            return
        self.object_edited.emit(
            self._obj.id,
            {field: copy.deepcopy(old_val)},
            {field: copy.deepcopy(value)},
            desc,
            merge_key,
        )

    def _commit_obj_param(self, key: str, value: Any, merge_key: str = "") -> None:
        if self._updating or not self._obj:
            return
        old_params = copy.deepcopy(self._obj.params)
        if old_params.get(key) == value:
            return
        new_params = copy.deepcopy(old_params)
        new_params[key] = value
        self.object_edited.emit(
            self._obj.id,
            {"params": old_params},
            {"params": new_params},
            f"Edit {key}",
            merge_key,
        )

    def _commit_clip(self, field: str, value: Any, desc: str, merge_key: str = "") -> None:
        if self._updating or not self._clip:
            return
        old_val = getattr(self._clip, field)
        if old_val == value:
            return
        self.clip_edited.emit(
            self._clip.id,
            {field: copy.deepcopy(old_val)},
            {field: copy.deepcopy(value)},
            desc,
            merge_key,
        )

    def _on_clip_type_changed(self, new_type: str) -> None:
        if self._updating or not self._clip or new_type == self._clip.anim_type:
            return
        meta = ANIMATION_CATALOG.get(new_type, {})
        old_state = {"anim_type": self._clip.anim_type, "params": copy.deepcopy(self._clip.params)}
        new_state = {"anim_type": new_type, "params": copy.deepcopy(meta.get("params", {}))}
        self.clip_edited.emit(self._clip.id, old_state, new_state, "Change Animation Type", "")

    def _commit_clip_param(self, key: str, value: Any, merge_key: str = "") -> None:
        if self._updating or not self._clip:
            return
        old_params = copy.deepcopy(self._clip.params)
        if old_params.get(key) == value:
            return
        new_params = copy.deepcopy(old_params)
        new_params[key] = value
        self.clip_edited.emit(
            self._clip.id,
            {"params": old_params},
            {"params": new_params},
            f"Edit Clip {key}",
            merge_key,
        )

    def _commit_clip_params_bulk(self, updates: dict[str, Any]) -> None:
        if self._updating or not self._clip:
            return
        old_params = copy.deepcopy(self._clip.params)
        new_params = copy.deepcopy(old_params)
        new_params.update(updates)
        self.clip_edited.emit(
            self._clip.id,
            {"params": old_params},
            {"params": new_params},
            "Update Target Position",
            "",
        )

    def _on_res_preset_changed(self) -> None:
        if self._updating or not self._project:
            return
        data = self.cb_res.currentData()
        if not data:
            return
        rw, rh = data
        self._commit_settings({"width": rw, "height": rh}, "Change Resolution")

    def _commit_settings(self, updates: dict[str, Any], desc: str) -> None:
        if self._updating or not self._project:
            return
        old = self._project.settings.to_dict()
        new = dict(old)
        new.update(updates)
        if old == new:
            return
        self.settings_edited.emit(old, new, desc)
