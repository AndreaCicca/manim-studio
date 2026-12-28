"""Custom QPainter interactive Manim viewport canvas with gizmos, grid, motion paths & transport."""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPolygonF,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from manim_studio.models.project import ANIMATION_CATALOG, Project, SceneObject
from manim_studio.ui.theme import FONT_MONO, mono_font

HANDLE_SIZE = 8.0
ROT_HANDLE_OFFSET = 28.0


class _ManimCanvasSurface(QWidget):
    """QPainter surface rendering Manim RGBA frames plus interactive vector overlays."""

    object_selected = Signal(str)  # object_id or ""
    object_transform_preview = Signal(str, dict)  # id, partial dict (live drag)
    object_transform_committed = Signal(str, dict, dict, str)  # id, old, new, label
    object_text_edited = Signal(str, str)  # id, new_text
    request_add_animation = Signal(str, str)  # obj_id, anim_type
    request_duplicate = Signal(str)
    request_delete = Signal(str)
    request_z_change = Signal(str, int)  # id, +1 / -1
    request_reset_transform = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(420, 260)

        self._project: Project | None = None
        self._frame: QImage | None = None
        self._bboxes: dict[str, dict[str, Any]] = {}
        self._selected_id: str | None = None
        self._mode: str = "visual"  # "visual" | "custom"

        # Viewport camera
        self._zoom: float = 1.0
        self._pan: QPointF = QPointF(0.0, 0.0)
        self._fit_mode: bool = True

        # Overlays
        self.show_grid: bool = True
        self.show_guides: bool = False
        self.show_motion_paths: bool = True
        self.snap_enabled: bool = True

        # Interaction state
        self._drag_mode: str | None = None  # "move"|"scale"|"rotate"|"pan"
        self._drag_handle: str = ""
        self._drag_start_pos: QPointF = QPointF()
        self._drag_start_pan: QPointF = QPointF()
        self._drag_old_state: dict[str, Any] = {}
        self._drag_preview_state: dict[str, Any] = {}
        self._drag_start_dist: float = 1.0
        self._drag_start_angle: float = 0.0
        self._drag_center_world: tuple[float, float] = (0.0, 0.0)
        self._snap_lines: list[tuple[str, float]] = []  # ("x"|"y", world_coord)
        self._space_down: bool = False

    def set_project(self, project: Project) -> None:
        self._project = project
        self.update()

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        self.update()

    def set_frame(self, img: QImage, bboxes: dict[str, dict[str, Any]] | None = None) -> None:
        self._frame = img
        if bboxes is not None:
            self._bboxes = bboxes
        self.update()

    def set_selected_object(self, object_id: str | None) -> None:
        self._selected_id = object_id
        self.update()

    def set_zoom(self, zoom: float) -> None:
        self._fit_mode = False
        self._zoom = max(0.25, min(6.0, zoom))
        self.update()

    def fit_view(self) -> None:
        self._fit_mode = True
        self._zoom = 1.0
        self._pan = QPointF(0.0, 0.0)
        self.update()

    def zoom_factor(self) -> float:
        return self._zoom

    def _frame_dimensions(self) -> tuple[float, float]:
        if self._project:
            return self._project.settings.frame_width, self._project.settings.frame_height
        return 14.222, 8.0

    def _compute_canvas_rect(self) -> QRectF:
        fw, fh = self._frame_dimensions()
        aspect = fw / max(fh, 1e-4)
        margin = 24.0
        avail_w = max(80.0, self.width() - margin * 2)
        avail_h = max(80.0, self.height() - margin * 2)

        if avail_w / avail_h > aspect:
            base_h = avail_h
            base_w = base_h * aspect
        else:
            base_w = avail_w
            base_h = base_w / aspect

        w = base_w * self._zoom
        h = base_h * self._zoom
        cx = self.width() * 0.5 + self._pan.x()
        cy = self.height() * 0.5 + self._pan.y()
        return QRectF(cx - w * 0.5, cy - h * 0.5, w, h)

    def world_to_screen(self, x: float, y: float, rect: QRectF | None = None) -> QPointF:
        if rect is None:
            rect = self._compute_canvas_rect()
        fw, fh = self._frame_dimensions()
        u = (x + fw * 0.5) / fw
        v = (fh * 0.5 - y) / fh
        return QPointF(rect.left() + u * rect.width(), rect.top() + v * rect.height())

    def screen_to_world(self, pos: QPointF, rect: QRectF | None = None) -> tuple[float, float]:
        if rect is None:
            rect = self._compute_canvas_rect()
        fw, fh = self._frame_dimensions()
        u = (pos.x() - rect.left()) / max(rect.width(), 1e-5)
        v = (pos.y() - rect.top()) / max(rect.height(), 1e-5)
        return (u * fw - fw * 0.5, fh * 0.5 - v * fh)

    def _effective_bbox_screen(self, obj_id: str, rect: QRectF) -> tuple[QRectF, dict[str, Any]] | None:
        bbox = self._bboxes.get(obj_id)
        if not bbox:
            return None
        left = float(bbox["left"])
        right = float(bbox["right"])
        bottom = float(bbox["bottom"])
        top = float(bbox["top"])
        cx = float(bbox["cx"])
        cy = float(bbox["cy"])

        # Apply live drag delta preview immediately (60fps feedback while worker catches up)
        if self._drag_mode and obj_id == self._selected_id and self._drag_preview_state:
            dx = self._drag_preview_state.get("x", self._drag_old_state.get("x", 0.0)) - self._drag_old_state.get("x", 0.0)
            dy = self._drag_preview_state.get("y", self._drag_old_state.get("y", 0.0)) - self._drag_old_state.get("y", 0.0)
            old_s = max(0.05, float(self._drag_old_state.get("scale", 1.0)))
            new_s = max(0.05, float(self._drag_preview_state.get("scale", old_s)))
            s_ratio = new_s / old_s
            left = cx + (left - cx) * s_ratio + dx
            right = cx + (right - cx) * s_ratio + dx
            bottom = cy + (bottom - cy) * s_ratio + dy
            top = cy + (top - cy) * s_ratio + dy
            cx += dx
            cy += dy

        p1 = self.world_to_screen(left, top, rect)
        p2 = self.world_to_screen(right, bottom, rect)
        sr = QRectF(p1, p2).normalized()
        if sr.width() < 16:
            sr.adjust(-8, 0, 8, 0)
        if sr.height() < 16:
            sr.adjust(0, -8, 0, 8)
        return sr, bbox

    def _gizmo_handles(self, sr: QRectF) -> dict[str, QPointF]:
        return {
            "tl": sr.topLeft(),
            "t": QPointF(sr.center().x(), sr.top()),
            "tr": sr.topRight(),
            "r": QPointF(sr.right(), sr.center().y()),
            "br": sr.bottomRight(),
            "b": QPointF(sr.center().x(), sr.bottom()),
            "bl": sr.bottomLeft(),
            "l": QPointF(sr.left(), sr.center().y()),
            "rot": QPointF(sr.center().x(), sr.top() - ROT_HANDLE_OFFSET),
        }

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        # Dark surround background
        p.fillRect(self.rect(), QColor("#090b10"))

        rect = self._compute_canvas_rect()

        # Subtle drop shadow behind canvas
        p.fillRect(rect.adjusted(-2, -2, 6, 8), QColor(0, 0, 0, 95))

        # Canvas background fill
        bg_hex = self._project.settings.background_color if self._project else "#0f111a"
        p.fillRect(rect, QColor(bg_hex))

        # Blit rendered Manim frame
        if self._frame is not None and not self._frame.isNull():
            p.drawImage(rect, self._frame)
        else:
            p.setPen(QColor("#64748b"))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, "Waiting for Manim renderer…")

        # Visual-mode overlays
        if self._mode == "visual":
            p.save()
            p.setClipRect(rect)
            if self.show_grid:
                self._draw_grid(p, rect)
            if self.show_guides:
                self._draw_guides(p, rect)
            if self.show_motion_paths and self._project and self._selected_id:
                self._draw_motion_paths(p, rect, self._selected_id)
            if self._snap_lines:
                self._draw_snap_lines(p, rect)
            p.restore()

            if self._selected_id and self._project and self._project.get_object(self._selected_id):
                self._draw_selection_gizmo(p, rect, self._selected_id)

        # Canvas border
        border_col = QColor("#38bdf8") if self._mode == "visual" else QColor("#f59e0b")
        border_col.setAlpha(150)
        p.setPen(QPen(border_col, 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(rect)

        # Drag HUD pill
        if self._drag_mode in ("move", "scale", "rotate") and self._drag_preview_state:
            x = self._drag_preview_state.get("x", 0.0)
            y = self._drag_preview_state.get("y", 0.0)
            sc = self._drag_preview_state.get("scale", 1.0)
            rot = self._drag_preview_state.get("rotation", 0.0)
            hud = f"X: {x:+.2f}   Y: {y:+.2f}   Scale: {sc:.2f}×   Rot: {rot:.1f}°"
            self._draw_hud_pill(p, hud, QPointF(rect.left() + 10, rect.top() + 10))

        # Custom preview mode badge
        if self._mode == "custom":
            self._draw_hud_pill(p, "Custom Code Preview (read-only viewport)", QPointF(rect.left() + 10, rect.top() + 10), "#f59e0b")

    def _draw_grid(self, p: QPainter, rect: QRectF) -> None:
        fw, fh = self._frame_dimensions()
        half_w = fw * 0.5
        half_h = fh * 0.5

        minor_pen = QPen(QColor(148, 163, 184, 24), 1.0)
        major_pen = QPen(QColor(148, 163, 184, 48), 1.0)
        axis_pen = QPen(QColor(56, 189, 248, 95), 1.2)

        # Minor grid (0.5 units)
        p.setPen(minor_pen)
        x = math.floor(-half_w * 2) / 2.0
        while x <= half_w:
            sp = self.world_to_screen(x, 0, rect).x()
            p.drawLine(QPointF(sp, rect.top()), QPointF(sp, rect.bottom()))
            x += 0.5
        y = math.floor(-half_h * 2) / 2.0
        while y <= half_h:
            sp = self.world_to_screen(0, y, rect).y()
            p.drawLine(QPointF(rect.left(), sp), QPointF(rect.right(), sp))
            y += 0.5

        # Major grid (1.0 units) + labels
        font = mono_font(8)
        p.setFont(font)
        origin = self.world_to_screen(0, 0, rect)
        for ix in range(int(math.floor(-half_w)), int(math.ceil(half_w)) + 1):
            sp = self.world_to_screen(ix, 0, rect).x()
            p.setPen(axis_pen if ix == 0 else major_pen)
            p.drawLine(QPointF(sp, rect.top()), QPointF(sp, rect.bottom()))
            if ix != 0 and rect.width() > 360:
                p.setPen(QColor(148, 163, 184, 110))
                p.drawText(QPointF(sp + 2, min(rect.bottom() - 4, max(rect.top() + 12, origin.y() + 12))), str(ix))

        for iy in range(int(math.floor(-half_h)), int(math.ceil(half_h)) + 1):
            sp = self.world_to_screen(0, iy, rect).y()
            p.setPen(axis_pen if iy == 0 else major_pen)
            p.drawLine(QPointF(rect.left(), sp), QPointF(rect.right(), sp))
            if iy != 0 and rect.height() > 220:
                p.setPen(QColor(148, 163, 184, 110))
                p.drawText(QPointF(min(rect.right() - 18, max(rect.left() + 4, origin.x() + 4)), sp - 2), str(iy))

    def _draw_guides(self, p: QPainter, rect: QRectF) -> None:
        # Action safe (90%) and Title safe (80%)
        for frac, alpha in ((0.90, 80), (0.80, 120)):
            dw = rect.width() * (1 - frac) * 0.5
            dh = rect.height() * (1 - frac) * 0.5
            pen = QPen(QColor(245, 158, 11, alpha), 1.0, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(rect.adjusted(dw, dh, -dw, -dh))

        # Rule of thirds
        p.setPen(QPen(QColor(226, 232, 240, 45), 1.0, Qt.PenStyle.DotLine))
        for t in (1 / 3, 2 / 3):
            x = rect.left() + rect.width() * t
            y = rect.top() + rect.height() * t
            p.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))

    def _draw_motion_paths(self, p: QPainter, rect: QRectF, obj_id: str) -> None:
        assert self._project is not None
        obj = self._project.get_object(obj_id)
        if not obj:
            return
        cur_x, cur_y = obj.x, obj.y
        clips = self._project.clips_for_object(obj_id)
        pen = QPen(QColor("#38bdf8"), 2.0, Qt.PenStyle.DashLine)
        for clip in clips:
            if clip.anim_type == "MoveTo":
                nx = float(clip.params.get("target_x", cur_x))
                ny = float(clip.params.get("target_y", cur_y))
            elif clip.anim_type == "Shift":
                nx = cur_x + float(clip.params.get("dx", 0.0))
                ny = cur_y + float(clip.params.get("dy", 0.0))
            else:
                continue
            p1 = self.world_to_screen(cur_x, cur_y, rect)
            p2 = self.world_to_screen(nx, ny, rect)
            p.setPen(pen)
            p.drawLine(p1, p2)
            # Arrowhead
            ang = math.atan2(p2.y() - p1.y(), p2.x() - p1.x())
            head = 9.0
            a1 = QPointF(p2.x() - head * math.cos(ang - 0.45), p2.y() - head * math.sin(ang - 0.45))
            a2 = QPointF(p2.x() - head * math.cos(ang + 0.45), p2.y() - head * math.sin(ang + 0.45))
            p.setBrush(QColor("#38bdf8"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPolygon(QPolygonF([p2, a1, a2]))
            p.setBrush(QColor("#f59e0b"))
            p.drawEllipse(p2, 3.5, 3.5)
            cur_x, cur_y = nx, ny

    def _draw_snap_lines(self, p: QPainter, rect: QRectF) -> None:
        pen = QPen(QColor("#f43f5e"), 1.2, Qt.PenStyle.DashLine)
        p.setPen(pen)
        for axis, val in self._snap_lines:
            if axis == "x":
                sx = self.world_to_screen(val, 0, rect).x()
                p.drawLine(QPointF(sx, rect.top()), QPointF(sx, rect.bottom()))
            else:
                sy = self.world_to_screen(0, val, rect).y()
                p.drawLine(QPointF(rect.left(), sy), QPointF(rect.right(), sy))

    def _draw_selection_gizmo(self, p: QPainter, rect: QRectF, obj_id: str) -> None:
        res = self._effective_bbox_screen(obj_id, rect)
        if not res:
            return
        sr, bbox = res
        is_vis = bool(bbox.get("visible", True))
        accent = QColor("#38bdf8") if is_vis else QColor("#94a3b8")

        pen = QPen(accent, 1.5, Qt.PenStyle.SolidLine if is_vis else Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(sr)

        # Anchor crosshair at center
        c = sr.center()
        p.drawLine(QPointF(c.x() - 6, c.y()), QPointF(c.x() + 6, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - 6), QPointF(c.x(), c.y() + 6))

        handles = self._gizmo_handles(sr)
        # Rotation stem & knob
        top_mid = handles["t"]
        rot_pt = handles["rot"]
        p.setPen(QPen(accent, 1.2))
        p.drawLine(top_mid, rot_pt)
        p.setBrush(QColor("#0f172a"))
        p.drawEllipse(rot_pt, 5.5, 5.5)

        # 8 resize handles
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(accent, 1.4))
        hs = HANDLE_SIZE
        for key, pt in handles.items():
            if key == "rot":
                continue
            p.drawRect(QRectF(pt.x() - hs * 0.5, pt.y() - hs * 0.5, hs, hs))

        # Object name tag
        obj = self._project.get_object(obj_id) if self._project else None
        if obj:
            tag = obj.name + ("" if is_vis else " (hidden at playhead)")
            self._draw_hud_pill(p, tag, QPointF(sr.left(), sr.bottom() + 6), "#38bdf8" if is_vis else "#64748b")

    def _draw_hud_pill(self, p: QPainter, text: str, pos: QPointF, border_hex: str = "#38bdf8") -> None:
        font = mono_font(9)
        p.setFont(font)
        fm = p.fontMetrics()
        tw = fm.horizontalAdvance(text)
        th = fm.height()
        pill = QRectF(pos.x(), pos.y(), tw + 14, th + 6)
        p.setBrush(QColor(15, 23, 42, 220))
        p.setPen(QPen(QColor(border_hex), 1.0))
        p.drawRoundedRect(pill, 4, 4)
        p.setPen(QColor("#f8fafc"))
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)

    def _hit_test_handle(self, pos: QPointF, rect: QRectF) -> str | None:
        if not self._selected_id:
            return None
        res = self._effective_bbox_screen(self._selected_id, rect)
        if not res:
            return None
        sr, _ = res
        for key, pt in self._gizmo_handles(sr).items():
            if (pos - pt).manhattanLength() <= 11.0:
                return key
        return None

    def _hit_test_object(self, pos: QPointF, rect: QRectF) -> str | None:
        if not self._project:
            return None
        # Prefer highest z_index and visible at playhead
        candidates = sorted(self._project.objects, key=lambda o: o.z_index, reverse=True)
        wx, wy = self.screen_to_world(pos, rect)
        for obj in candidates:
            if not obj.visible:
                continue
            bbox = self._bboxes.get(obj.id)
            if not bbox or not bbox.get("visible", False):
                continue
            pad = 0.18
            if (
                bbox["left"] - pad <= wx <= bbox["right"] + pad
                and bbox["bottom"] - pad <= wy <= bbox["top"] + pad
            ):
                return obj.id
        return None

    def _apply_snap(self, x: float, y: float) -> tuple[float, float, list[tuple[str, float]]]:
        if not self.snap_enabled:
            return x, y, []
        lines: list[tuple[str, float]] = []
        thresh = 0.14
        sx, sy = x, y
        # Strong snap to world origin axes
        if abs(x) < thresh:
            sx = 0.0
            lines.append(("x", 0.0))
        else:
            gx = round(x * 2.0) / 2.0
            if abs(x - gx) < 0.06:
                sx = gx
        if abs(y) < thresh:
            sy = 0.0
            lines.append(("y", 0.0))
        else:
            gy = round(y * 2.0) / 2.0
            if abs(y - gy) < 0.06:
                sy = gy
        return sx, sy, lines

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        rect = self._compute_canvas_rect()

        if event.button() == Qt.MouseButton.MiddleButton or (
            event.button() == Qt.MouseButton.LeftButton and self._space_down
        ):
            self._drag_mode = "pan"
            self._drag_start_pos = pos
            self._drag_start_pan = QPointF(self._pan)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        if self._mode != "visual" or not self._project:
            return

        if event.button() == Qt.MouseButton.RightButton:
            hit = self._hit_test_object(pos, rect)
            if hit:
                self._selected_id = hit
                self.object_selected.emit(hit)
                self.update()
            self._show_context_menu(event.globalPosition().toPoint())
            return

        if event.button() == Qt.MouseButton.LeftButton:
            handle = self._hit_test_handle(pos, rect)
            sel_obj = self._project.get_object(self._selected_id)
            if handle and sel_obj and not sel_obj.locked:
                self._drag_old_state = {
                    "x": sel_obj.x,
                    "y": sel_obj.y,
                    "scale": sel_obj.scale,
                    "rotation": sel_obj.rotation,
                }
                self._drag_preview_state = dict(self._drag_old_state)
                self._drag_start_pos = pos
                self._drag_handle = handle
                res = self._effective_bbox_screen(sel_obj.id, rect)
                cx_w, cy_w = (sel_obj.x, sel_obj.y)
                if res:
                    cx_w = float(res[1]["cx"])
                    cy_w = float(res[1]["cy"])
                self._drag_center_world = (cx_w, cy_w)
                c_scr = self.world_to_screen(cx_w, cy_w, rect)
                if handle == "rot":
                    self._drag_mode = "rotate"
                    self._drag_start_angle = math.degrees(
                        math.atan2(c_scr.y() - pos.y(), pos.x() - c_scr.x())
                    )
                else:
                    self._drag_mode = "scale"
                    self._drag_start_dist = max(12.0, math.hypot(pos.x() - c_scr.x(), pos.y() - c_scr.y()))
                return

            hit = self._hit_test_object(pos, rect)
            if hit:
                self._selected_id = hit
                self.object_selected.emit(hit)
                obj = self._project.get_object(hit)
                if obj and not obj.locked:
                    self._drag_mode = "move"
                    self._drag_start_pos = pos
                    self._drag_old_state = {
                        "x": obj.x,
                        "y": obj.y,
                        "scale": obj.scale,
                        "rotation": obj.rotation,
                    }
                    self._drag_preview_state = dict(self._drag_old_state)
                self.update()
            else:
                self._selected_id = None
                self.object_selected.emit("")
                self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        rect = self._compute_canvas_rect()

        if self._drag_mode == "pan":
            delta = pos - self._drag_start_pos
            self._pan = self._drag_start_pan + delta
            self.update()
            return

        if self._drag_mode == "move" and self._selected_id:
            w0 = self.screen_to_world(self._drag_start_pos, rect)
            w1 = self.screen_to_world(pos, rect)
            nx = self._drag_old_state["x"] + (w1[0] - w0[0])
            ny = self._drag_old_state["y"] + (w1[1] - w0[1])
            nx, ny, lines = self._apply_snap(nx, ny)
            self._snap_lines = lines
            self._drag_preview_state = {
                "x": round(nx, 3),
                "y": round(ny, 3),
                "scale": self._drag_old_state["scale"],
                "rotation": self._drag_old_state["rotation"],
            }
            self.object_transform_preview.emit(
                self._selected_id,
                {"x": self._drag_preview_state["x"], "y": self._drag_preview_state["y"]},
            )
            self.update()
            return

        if self._drag_mode == "scale" and self._selected_id:
            c_scr = self.world_to_screen(self._drag_center_world[0], self._drag_center_world[1], rect)
            dist = max(8.0, math.hypot(pos.x() - c_scr.x(), pos.y() - c_scr.y()))
            factor = dist / self._drag_start_dist
            new_scale = max(0.08, min(10.0, self._drag_old_state["scale"] * factor))
            self._drag_preview_state = dict(self._drag_old_state)
            self._drag_preview_state["scale"] = round(new_scale, 3)
            self.object_transform_preview.emit(
                self._selected_id,
                {"scale": self._drag_preview_state["scale"]},
            )
            self.update()
            return

        if self._drag_mode == "rotate" and self._selected_id:
            c_scr = self.world_to_screen(self._drag_center_world[0], self._drag_center_world[1], rect)
            cur_angle = math.degrees(math.atan2(c_scr.y() - pos.y(), pos.x() - c_scr.x()))
            delta_ang = cur_angle - self._drag_start_angle
            new_rot = self._drag_old_state["rotation"] + delta_ang
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                new_rot = round(new_rot / 15.0) * 15.0
            self._drag_preview_state = dict(self._drag_old_state)
            self._drag_preview_state["rotation"] = round(new_rot, 1)
            self.object_transform_preview.emit(
                self._selected_id,
                {"rotation": self._drag_preview_state["rotation"]},
            )
            self.update()
            return

        # Hover cursor update
        if self._space_down:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            return
        if self._mode == "visual":
            handle = self._hit_test_handle(pos, rect)
            if handle == "rot":
                self.setCursor(Qt.CursorShape.CrossCursor)
            elif handle in ("tl", "br"):
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)
            elif handle in ("tr", "bl"):
                self.setCursor(Qt.CursorShape.SizeBDiagCursor)
            elif handle in ("l", "r"):
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            elif handle in ("t", "b"):
                self.setCursor(Qt.CursorShape.SizeVerCursor)
            elif self._hit_test_object(pos, rect):
                self.setCursor(Qt.CursorShape.OpenHandCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        if self._drag_mode in ("move", "scale", "rotate") and self._selected_id and self._drag_preview_state:
            changed = any(
                abs(float(self._drag_preview_state[k]) - float(self._drag_old_state[k])) > 1e-4
                for k in ("x", "y", "scale", "rotation")
            )
            if changed:
                labels = {"move": "Move Object", "scale": "Scale Object", "rotate": "Rotate Object"}
                self.object_transform_committed.emit(
                    self._selected_id,
                    dict(self._drag_old_state),
                    dict(self._drag_preview_state),
                    labels[self._drag_mode],
                )
        self._drag_mode = None
        self._drag_handle = ""
        self._snap_lines.clear()
        self._drag_preview_state = {}
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if self._mode != "visual" or not self._project:
            return
        rect = self._compute_canvas_rect()
        hit = self._hit_test_object(event.position(), rect) or self._selected_id
        if not hit:
            return
        obj = self._project.get_object(hit)
        if not obj or obj.kind not in ("text", "mathtex"):
            return
        key = "text" if obj.kind == "text" else "latex"
        label = "Edit Text:" if obj.kind == "text" else "Edit LaTeX:"
        new_val, ok = QInputDialog.getText(self, "Quick Edit", label, text=str(obj.params.get(key, "")))
        if ok and new_val.strip():
            self.object_text_edited.emit(obj.id, new_val)

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta == 0:
            return
        factor = 1.12 if delta > 0 else 1.0 / 1.12
        self._fit_mode = False
        self._zoom = max(0.25, min(6.0, self._zoom * factor))
        self.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space and event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            self._space_down = True
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            self._space_down = False
            if self._drag_mode != "pan":
                self.setCursor(Qt.CursorShape.ArrowCursor)
        super().keyReleaseEvent(event)

    def _show_context_menu(self, global_pos) -> None:
        if not self._selected_id or not self._project:
            return
        menu = QMenu(self)
        anim_menu = menu.addMenu("Add Animation at Playhead")
        for anim_name in ANIMATION_CATALOG:
            act = anim_menu.addAction(anim_name)
            act.triggered.connect(lambda _c=False, a=anim_name, oid=self._selected_id: self.request_add_animation.emit(oid, a))
        menu.addSeparator()
        menu.addAction("Duplicate", lambda: self.request_duplicate.emit(self._selected_id))
        menu.addAction("Bring Forward", lambda: self.request_z_change.emit(self._selected_id, 1))
        menu.addAction("Send Backward", lambda: self.request_z_change.emit(self._selected_id, -1))
        menu.addAction("Reset Transform", lambda: self.request_reset_transform.emit(self._selected_id))
        menu.addSeparator()
        menu.addAction("Delete", lambda: self.request_delete.emit(self._selected_id))
        menu.exec(global_pos)


class CanvasWidget(QWidget):
    """Complete viewport widget: top overlay toolbar + Manim QPainter canvas + bottom transport bar."""

    play_toggled = Signal()
    seek_requested = Signal(float)
    step_frame = Signal(int)  # -1 / +1
    loop_toggled = Signal(bool)
    preview_quality_changed = Signal(int)  # preview height in pixels
    back_to_visual_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.surface = _ManimCanvasSurface(self)
        self._duration: float = 8.0
        self._fps: int = 30
        self._current_time: float = 0.0
        self._playing: bool = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # --- Top Canvas Toolbar ---
        top_bar = QWidget()
        top_bar.setFixedHeight(36)
        top_bar.setStyleSheet("background-color: #161925; border-bottom: 1px solid #2a3048;")
        tb = QHBoxLayout(top_bar)
        tb.setContentsMargins(8, 3, 8, 3)
        tb.setSpacing(5)

        self.btn_zoom_out = QToolButton()
        self.btn_zoom_out.setText("−")
        self.btn_zoom_out.setToolTip("Zoom Out")
        self.btn_zoom_out.clicked.connect(lambda: self.surface.set_zoom(self.surface.zoom_factor() / 1.2))
        tb.addWidget(self.btn_zoom_out)

        self.btn_fit = QToolButton()
        self.btn_fit.setText("Fit")
        self.btn_fit.clicked.connect(self.surface.fit_view)
        tb.addWidget(self.btn_fit)

        self.btn_100 = QToolButton()
        self.btn_100.setText("100%")
        self.btn_100.clicked.connect(lambda: self.surface.set_zoom(1.0))
        tb.addWidget(self.btn_100)

        self.btn_zoom_in = QToolButton()
        self.btn_zoom_in.setText("+")
        self.btn_zoom_in.setToolTip("Zoom In")
        self.btn_zoom_in.clicked.connect(lambda: self.surface.set_zoom(self.surface.zoom_factor() * 1.2))
        tb.addWidget(self.btn_zoom_in)

        tb.addSpacing(8)

        self.btn_grid = QToolButton()
        self.btn_grid.setText("Grid")
        self.btn_grid.setCheckable(True)
        self.btn_grid.setChecked(True)
        self.btn_grid.toggled.connect(self._toggle_grid)
        tb.addWidget(self.btn_grid)

        self.btn_guides = QToolButton()
        self.btn_guides.setText("Guides")
        self.btn_guides.setCheckable(True)
        self.btn_guides.toggled.connect(self._toggle_guides)
        tb.addWidget(self.btn_guides)

        self.btn_paths = QToolButton()
        self.btn_paths.setText("Paths")
        self.btn_paths.setCheckable(True)
        self.btn_paths.setChecked(True)
        self.btn_paths.toggled.connect(self._toggle_paths)
        tb.addWidget(self.btn_paths)

        self.btn_snap = QToolButton()
        self.btn_snap.setText("Snap")
        self.btn_snap.setCheckable(True)
        self.btn_snap.setChecked(True)
        self.btn_snap.toggled.connect(self._toggle_snap)
        tb.addWidget(self.btn_snap)

        tb.addStretch()

        self.mode_badge = QLabel("VISUAL")
        self.mode_badge.setStyleSheet(
            "background-color: #0c4a6e; color: #7dd3fc; border: 1px solid #38bdf8; "
            "border-radius: 4px; padding: 2px 8px; font-weight: 700; font-size: 10px;"
        )
        tb.addWidget(self.mode_badge)

        self.btn_back_visual = QPushButton("Back to Visual")
        self.btn_back_visual.setVisible(False)
        self.btn_back_visual.clicked.connect(self.back_to_visual_requested.emit)
        tb.addWidget(self.btn_back_visual)

        lbl_q = QLabel("Preview:")
        lbl_q.setStyleSheet("color: #94a3b8; margin-left: 6px;")
        tb.addWidget(lbl_q)

        self.combo_preview = QComboBox()
        self.combo_preview.addItem("180p (Ultra Fast)", 180)
        self.combo_preview.addItem("240p (Fast)", 240)
        self.combo_preview.addItem("360p (Balanced)", 360)
        self.combo_preview.addItem("480p (Sharp)", 480)
        self.combo_preview.addItem("720p (Crisp)", 720)
        self.combo_preview.setCurrentIndex(2)
        self.combo_preview.currentIndexChanged.connect(self._on_quality_changed)
        tb.addWidget(self.combo_preview)

        layout.addWidget(top_bar)
        layout.addWidget(self.surface, 1)

        # --- Bottom Transport Bar ---
        bot_bar = QWidget()
        bot_bar.setFixedHeight(42)
        bot_bar.setStyleSheet("background-color: #161925; border-top: 1px solid #2a3048;")
        bb = QHBoxLayout(bot_bar)
        bb.setContentsMargins(10, 4, 10, 4)
        bb.setSpacing(6)

        self.btn_start = QToolButton()
        self.btn_start.setText("⏮")
        self.btn_start.setToolTip("Jump to Start")
        self.btn_start.clicked.connect(lambda: self.seek_requested.emit(0.0))
        bb.addWidget(self.btn_start)

        self.btn_prev = QToolButton()
        self.btn_prev.setText("◀")
        self.btn_prev.setToolTip("Previous Frame (←)")
        self.btn_prev.clicked.connect(lambda: self.step_frame.emit(-1))
        bb.addWidget(self.btn_prev)

        self.btn_play = QPushButton("▶  Play")
        self.btn_play.setObjectName("accentButton")
        self.btn_play.setFixedWidth(88)
        self.btn_play.setToolTip("Play / Pause (Space)")
        self.btn_play.clicked.connect(self.play_toggled.emit)
        bb.addWidget(self.btn_play)

        self.btn_next = QToolButton()
        self.btn_next.setText("▶")
        self.btn_next.setToolTip("Next Frame (→)")
        self.btn_next.clicked.connect(lambda: self.step_frame.emit(1))
        bb.addWidget(self.btn_next)

        self.btn_end = QToolButton()
        self.btn_end.setText("⏭")
        self.btn_end.setToolTip("Jump to End")
        self.btn_end.clicked.connect(lambda: self.seek_requested.emit(self._duration))
        bb.addWidget(self.btn_end)

        self.btn_loop = QToolButton()
        self.btn_loop.setText("↻")
        self.btn_loop.setCheckable(True)
        self.btn_loop.setChecked(True)
        self.btn_loop.setToolTip("Loop Playback")
        self.btn_loop.toggled.connect(self.loop_toggled.emit)
        bb.addWidget(self.btn_loop)

        bb.addSpacing(10)

        self.lbl_timecode = QLabel("00:00.00 / 00:08.00  (f 0)")
        self.lbl_timecode.setStyleSheet(
            f"font-family: '{FONT_MONO}'; color: #f8fafc; font-size: 12px; font-weight: 600;"
        )
        bb.addWidget(self.lbl_timecode)

        bb.addStretch()

        self.lbl_status = QLabel("● Ready")
        self.lbl_status.setStyleSheet("color: #34d399; font-size: 11px; font-weight: 600;")
        bb.addWidget(self.lbl_status)

        layout.addWidget(bot_bar)

    def _toggle_grid(self, checked: bool) -> None:
        self.surface.show_grid = checked
        self.surface.update()

    def _toggle_guides(self, checked: bool) -> None:
        self.surface.show_guides = checked
        self.surface.update()

    def _toggle_paths(self, checked: bool) -> None:
        self.surface.show_motion_paths = checked
        self.surface.update()

    def _toggle_snap(self, checked: bool) -> None:
        self.surface.snap_enabled = checked

    def _on_quality_changed(self) -> None:
        h = int(self.combo_preview.currentData())
        self.preview_quality_changed.emit(h)

    def set_mode(self, mode: str) -> None:
        self.surface.set_mode(mode)
        if mode == "custom":
            self.mode_badge.setText("CUSTOM CODE")
            self.mode_badge.setStyleSheet(
                "background-color: #78350f; color: #fde68a; border: 1px solid #f59e0b; "
                "border-radius: 4px; padding: 2px 8px; font-weight: 700; font-size: 10px;"
            )
            self.btn_back_visual.setVisible(True)
        else:
            self.mode_badge.setText("VISUAL")
            self.mode_badge.setStyleSheet(
                "background-color: #0c4a6e; color: #7dd3fc; border: 1px solid #38bdf8; "
                "border-radius: 4px; padding: 2px 8px; font-weight: 700; font-size: 10px;"
            )
            self.btn_back_visual.setVisible(False)

    def set_playing(self, playing: bool) -> None:
        self._playing = playing
        self.btn_play.setText("⏸  Pause" if playing else "▶  Play")

    def set_time_info(self, current_time: float, duration: float, fps: int) -> None:
        self._current_time = current_time
        self._duration = max(0.1, duration)
        self._fps = max(1, fps)
        frame = int(round(current_time * self._fps))
        self.lbl_timecode.setText(
            f"{self._fmt(current_time)} / {self._fmt(self._duration)}  (f {frame})"
        )

    def set_render_status(self, status: str) -> None:
        color = "#34d399"
        if "Render" in status or "Start" in status:
            color = "#fbbf24"
        elif "Error" in status:
            color = "#f87171"
        self.lbl_status.setText(f"● {status}")
        self.lbl_status.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: 600;")

    @staticmethod
    def _fmt(sec: float) -> str:
        sec = max(0.0, sec)
        m = int(sec // 60)
        s = sec - m * 60
        return f"{m:02d}:{s:05.2f}"
