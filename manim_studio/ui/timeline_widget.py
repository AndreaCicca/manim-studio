"""Custom QPainter multi-track NLE timeline widget for Manim animations."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QMouseEvent,
    QPainter,
    QPen,
    QPolygonF,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from manim_studio.models.project import ANIMATION_CATALOG, OBJECT_CATALOG, AnimationClip, Project
from manim_studio.ui.theme import mono_font, ui_font

RULER_H = 28
TRACK_H = 38
HEADER_W = 210
TRIM_EDGE_PX = 8


class _TrackHeaderPanel(QWidget):
    """Left track header column aligned row-by-row with the timeline tracks."""

    object_selected = Signal(str)
    toggle_visibility = Signal(str)
    toggle_lock = Signal(str)
    quick_add_clip = Signal(str, str)  # obj_id, anim_type

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedWidth(HEADER_W)
        self._project: Project | None = None
        self._selected_obj_id: str | None = None
        self.setMouseTracking(True)

    def set_state(self, project: Project, selected_obj_id: str | None) -> None:
        self._project = project
        self._selected_obj_id = selected_obj_id
        total_h = RULER_H + max(1, len(project.objects)) * TRACK_H + 16
        self.setMinimumHeight(total_h)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#141311"))

        # Sticky ruler corner header
        p.fillRect(0, 0, self.width(), RULER_H, QColor("#181614"))
        p.setPen(QColor("#847e73"))
        f = ui_font(9, QFont.Weight.Bold)
        p.setFont(f)
        p.drawText(QRectF(12, 0, self.width() - 20, RULER_H), Qt.AlignmentFlag.AlignVCenter, "TRACKS")
        p.setPen(QPen(QColor("#292622"), 1))
        p.drawLine(0, RULER_H - 1, self.width(), RULER_H - 1)

        if not self._project:
            return

        for idx, obj in enumerate(self._project.objects):
            y = RULER_H + idx * TRACK_H
            is_sel = obj.id == self._selected_obj_id
            bg = QColor("#241a17") if is_sel else (QColor("#141311") if idx % 2 else QColor("#171614"))
            p.fillRect(0, y, self.width(), TRACK_H, bg)

            # Left color stripe
            p.fillRect(0, y + 6, 3, TRACK_H - 12, QColor("#f06449" if is_sel else obj.track_color))

            # Type icon badge
            icon = OBJECT_CATALOG.get(obj.kind, {}).get("icon", "◆")
            p.setPen(QColor(obj.track_color))
            p.setFont(ui_font(12))
            p.drawText(QRectF(10, y, 20, TRACK_H), Qt.AlignmentFlag.AlignCenter, icon)

            # Name
            p.setPen(QColor("#f1f5f9") if obj.visible else QColor("#64748b"))
            p.setFont(ui_font(11, QFont.Weight.DemiBold if is_sel else QFont.Weight.Normal))
            name_rect = QRectF(32, y, self.width() - 102, TRACK_H)
            elided = p.fontMetrics().elidedText(obj.name, Qt.TextElideMode.ElideRight, int(name_rect.width()))
            p.drawText(name_rect, Qt.AlignmentFlag.AlignVCenter, elided)

            # Action buttons: Eye, Lock, +
            btn_y = y + 9
            eye_rect = QRectF(self.width() - 68, btn_y, 20, 20)
            lock_rect = QRectF(self.width() - 46, btn_y, 20, 20)
            add_rect = QRectF(self.width() - 24, btn_y, 20, 20)

            p.setFont(ui_font(10))
            p.setPen(QColor("#38bdf8") if obj.visible else QColor("#475569"))
            p.drawText(eye_rect, Qt.AlignmentFlag.AlignCenter, "◉" if obj.visible else "○")

            p.setPen(QColor("#fbbf24") if obj.locked else QColor("#64748b"))
            p.drawText(lock_rect, Qt.AlignmentFlag.AlignCenter, "🔒" if obj.locked else "·")

            p.setBrush(QColor("#1e293b"))
            p.setPen(QPen(QColor("#38bdf8"), 1))
            p.drawRoundedRect(add_rect, 4, 4)
            p.setPen(QColor("#7dd3fc"))
            p.drawText(add_rect, Qt.AlignmentFlag.AlignCenter, "+")

            # Row divider
            p.setPen(QPen(QColor("#221f1c"), 1))
            p.drawLine(0, y + TRACK_H - 1, self.width(), y + TRACK_H - 1)

        # Right border
        p.setPen(QPen(QColor("#292622"), 1))
        p.drawLine(self.width() - 1, 0, self.width() - 1, self.height())

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._project:
            return
        pos = event.position()
        if pos.y() < RULER_H:
            return
        idx = int((pos.y() - RULER_H) // TRACK_H)
        if not (0 <= idx < len(self._project.objects)):
            return
        obj = self._project.objects[idx]
        x = pos.x()
        if self.width() - 68 <= x <= self.width() - 48:
            self.toggle_visibility.emit(obj.id)
        elif self.width() - 46 <= x <= self.width() - 26:
            self.toggle_lock.emit(obj.id)
        elif self.width() - 24 <= x <= self.width() - 4:
            self._show_add_menu(obj.id, event.globalPosition().toPoint())
        else:
            self.object_selected.emit(obj.id)

    def _show_add_menu(self, obj_id: str, global_pos) -> None:
        menu = QMenu(self)
        for cat in ("entrance", "transform", "emphasis", "exit"):
            sub = menu.addMenu(cat.capitalize())
            for name, meta in ANIMATION_CATALOG.items():
                if meta["category"] == cat:
                    act = sub.addAction(name)
                    act.triggered.connect(
                        lambda _c=False, oid=obj_id, a=name: self.quick_add_clip.emit(oid, a)
                    )
        menu.exec(global_pos)


class _TimelineTracksCanvas(QWidget):
    """Right QPainter surface drawing ruler, track lanes, draggable/trimmable clips & playhead."""

    seek_requested = Signal(float)
    object_selected = Signal(str)
    clip_selected = Signal(str)  # clip_id or ""
    clip_update_committed = Signal(str, dict, dict, str)  # id, old, new, desc
    clip_delete_requested = Signal(str)
    clip_duplicate_requested = Signal(str)
    add_clip_at_time = Signal(str, str, float)  # obj_id, anim_type, time

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._project: Project | None = None
        self._current_time: float = 0.0
        self._selected_obj_id: str | None = None
        self._selected_clip_id: str | None = None
        self._px_per_sec: float = 120.0
        self.snap_enabled: bool = True

        # Drag state
        self._drag_mode: str | None = None  # "scrub"|"move"|"trim_l"|"trim_r"
        self._drag_clip_id: str | None = None
        self._drag_start_x: float = 0.0
        self._drag_orig_start: float = 0.0
        self._drag_orig_dur: float = 0.0
        self._drag_preview_start: float = 0.0
        self._drag_preview_dur: float = 0.0
        self._snap_x: float | None = None

    def set_state(
        self,
        project: Project,
        current_time: float,
        selected_obj_id: str | None,
        selected_clip_id: str | None,
    ) -> None:
        self._project = project
        self._current_time = current_time
        self._selected_obj_id = selected_obj_id
        self._selected_clip_id = selected_clip_id
        self._update_size()
        self.update()

    def set_px_per_sec(self, pps: float) -> None:
        self._px_per_sec = max(35.0, min(420.0, pps))
        self._update_size()
        self.update()

    def px_per_sec(self) -> float:
        return self._px_per_sec

    def _update_size(self) -> None:
        if not self._project:
            self.setMinimumSize(800, 180)
            return
        dur = max(self._project.settings.duration + 1.0, 4.0)
        w = int(dur * self._px_per_sec) + 80
        h = RULER_H + max(1, len(self._project.objects)) * TRACK_H + 16
        self.setMinimumSize(w, h)

    def _t_to_x(self, t: float) -> float:
        return 12.0 + t * self._px_per_sec

    def _x_to_t(self, x: float) -> float:
        return max(0.0, (x - 12.0) / max(self._px_per_sec, 1e-4))

    def _clip_rect(self, row: int, start: float, duration: float) -> QRectF:
        x = self._t_to_x(start)
        w = max(14.0, duration * self._px_per_sec)
        y = RULER_H + row * TRACK_H + 5
        return QRectF(x, y, w, TRACK_H - 10)

    def _row_for_object(self, obj_id: str) -> int:
        if not self._project:
            return -1
        for i, obj in enumerate(self._project.objects):
            if obj.id == obj_id:
                return i
        return -1

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#100f0e"))

        if not self._project:
            return

        dur = self._project.settings.duration
        n_rows = len(self._project.objects)

        # Ruler background
        p.fillRect(0, 0, self.width(), RULER_H, QColor("#171614"))

        # Track lanes
        for idx, obj in enumerate(self._project.objects):
            y = RULER_H + idx * TRACK_H
            is_sel = obj.id == self._selected_obj_id
            lane_bg = QColor("#1d1614") if is_sel else (QColor("#11100f") if idx % 2 else QColor("#141311"))
            p.fillRect(0, y, self.width(), TRACK_H, lane_bg)
            p.setPen(QPen(QColor("#211e1b"), 1))
            p.drawLine(0, y + TRACK_H - 1, self.width(), y + TRACK_H - 1)

        if n_rows == 0:
            p.setPen(QColor("#847e73"))
            p.drawText(
                QRectF(0, RULER_H, self.width(), 80),
                Qt.AlignmentFlag.AlignCenter,
                "Add an element on the left to start animating",
            )

        # Ruler ticks & vertical grid lines
        if self._px_per_sec >= 180:
            major, minor = 0.5, 0.1
        elif self._px_per_sec >= 90:
            major, minor = 1.0, 0.25
        else:
            major, minor = 2.0, 0.5

        t = 0.0
        max_t = dur + 1.0
        font_tick = mono_font(9)
        p.setFont(font_tick)
        while t <= max_t + 1e-6:
            x = self._t_to_x(t)
            is_major = abs((t / major) - round(t / major)) < 1e-3
            if is_major:
                p.setPen(QPen(QColor("#475569"), 1))
                p.drawLine(QPointF(x, RULER_H - 11), QPointF(x, RULER_H))
                p.setPen(QPen(QColor(148, 163, 184, 24), 1))
                p.drawLine(QPointF(x, RULER_H), QPointF(x, self.height()))
                p.setPen(QColor("#94a3b8"))
                p.drawText(QPointF(x + 3, 13), f"{t:.1f}s" if major < 1 else f"{int(round(t))}s")
            else:
                p.setPen(QPen(QColor("#334155"), 1))
                p.drawLine(QPointF(x, RULER_H - 5), QPointF(x, RULER_H))
            t += minor

        # Duration end marker line
        end_x = self._t_to_x(dur)
        p.fillRect(QRectF(end_x, RULER_H, self.width() - end_x, self.height()), QColor(0, 0, 0, 75))
        p.setPen(QPen(QColor("#ef4444"), 1.2, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(end_x, 0), QPointF(end_x, self.height()))

        # Ruler bottom separator
        p.setPen(QPen(QColor("#2a3048"), 1))
        p.drawLine(0, RULER_H - 1, self.width(), RULER_H - 1)

        # Animation Clips
        clip_font = ui_font(10, QFont.Weight.DemiBold)
        meta_font = mono_font(8)
        for clip in self._project.clips:
            row = self._row_for_object(clip.object_id)
            if row < 0:
                continue
            start = clip.start_time
            cdur = clip.duration
            if clip.id == self._drag_clip_id and self._drag_mode in ("move", "trim_l", "trim_r"):
                start = self._drag_preview_start
                cdur = self._drag_preview_dur

            r = self._clip_rect(row, start, cdur)
            is_sel = clip.id == self._selected_clip_id
            base_col = QColor(clip.color)
            fill_col = QColor(base_col)
            fill_col.setAlpha(205 if is_sel else 160)

            p.setBrush(fill_col)
            border_col = QColor("#ffffff") if is_sel else base_col.lighter(130)
            p.setPen(QPen(border_col, 1.8 if is_sel else 1.0))
            p.drawRoundedRect(r, 5, 5)

            # Trim grip bars on edges
            grip_col = QColor(255, 255, 255, 130 if is_sel else 65)
            p.fillRect(QRectF(r.left() + 2, r.top() + 5, 2.5, r.height() - 10), grip_col)
            p.fillRect(QRectF(r.right() - 4.5, r.top() + 5, 2.5, r.height() - 10), grip_col)

            # Clip label + duration (elide title cleanly to prevent overlap!)
            p.save()
            p.setClipRect(r.adjusted(6, 0, -6, 0))
            show_dur = r.width() > 118
            dur_reserve = 46 if show_dur else 0
            label_rect = r.adjusted(8, 0, -8 - dur_reserve, 0)
            p.setFont(clip_font)
            p.setPen(QColor("#faf9f6"))
            elided = p.fontMetrics().elidedText(clip.anim_type, Qt.TextElideMode.ElideRight, max(12, int(label_rect.width())))
            p.drawText(label_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)
            if show_dur:
                p.setFont(meta_font)
                p.setPen(QColor(250, 249, 246, 200))
                p.drawText(r.adjusted(8, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, f"{cdur:.2f}s")
            p.restore()

        # Magnetic snap guide
        if self._snap_x is not None:
            p.setPen(QPen(QColor("#5cc3e0"), 1.2, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(self._snap_x, RULER_H), QPointF(self._snap_x, self.height()))

        # Playhead (editorial vermilion)
        px = self._t_to_x(self._current_time)
        p.setPen(QPen(QColor(240, 100, 73, 55), 6.0))
        p.drawLine(QPointF(px, RULER_H), QPointF(px, self.height()))
        p.setPen(QPen(QColor("#f06449"), 2.0))
        p.drawLine(QPointF(px, RULER_H - 6), QPointF(px, self.height()))
        cap = QPolygonF([
            QPointF(px - 6, 3),
            QPointF(px + 6, 3),
            QPointF(px + 6, 13),
            QPointF(px, 21),
            QPointF(px - 6, 13),
        ])
        p.setBrush(QColor("#f06449"))
        p.setPen(QPen(QColor("#f3efe6"), 1.0))
        p.drawPolygon(cap)

    def _hit_test_clip(self, pos: QPointF) -> tuple[AnimationClip | None, str]:
        if not self._project or pos.y() < RULER_H:
            return None, ""
        row = int((pos.y() - RULER_H) // TRACK_H)
        if not (0 <= row < len(self._project.objects)):
            return None, ""
        obj_id = self._project.objects[row].id
        for clip in reversed(self._project.clips_for_object(obj_id)):
            r = self._clip_rect(row, clip.start_time, clip.duration)
            if r.contains(pos):
                if pos.x() <= r.left() + TRIM_EDGE_PX:
                    return clip, "trim_l"
                if pos.x() >= r.right() - TRIM_EDGE_PX:
                    return clip, "trim_r"
                return clip, "move"
        return None, ""

    def _snap_time(self, t: float, exclude_clip_id: str | None = None) -> tuple[float, float | None]:
        t = max(0.0, t)
        if not self.snap_enabled or not self._project:
            return t, None
        thresh_s = 8.0 / max(self._px_per_sec, 1e-4)
        targets: list[float] = [self._current_time, 0.0, self._project.settings.duration]
        for c in self._project.clips:
            if c.id == exclude_clip_id:
                continue
            targets.append(c.start_time)
            targets.append(c.end_time)
        for tgt in targets:
            if abs(t - tgt) <= thresh_s:
                return max(0.0, tgt), self._t_to_x(tgt)
        # Mild grid snap to 0.25s
        grid = round(t * 4.0) / 4.0
        if abs(t - grid) <= min(0.07, thresh_s):
            return max(0.0, grid), None
        return t, None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._project:
            return
        pos = event.position()

        if event.button() == Qt.MouseButton.RightButton:
            clip, _ = self._hit_test_clip(pos)
            if clip:
                self._selected_clip_id = clip.id
                self._selected_obj_id = clip.object_id
                self.clip_selected.emit(clip.id)
                self.update()
                self._show_clip_menu(clip, event.globalPosition().toPoint())
            elif pos.y() >= RULER_H:
                row = int((pos.y() - RULER_H) // TRACK_H)
                if 0 <= row < len(self._project.objects):
                    obj = self._project.objects[row]
                    t_at = round(self._x_to_t(pos.x()), 2)
                    self._show_empty_track_menu(obj.id, t_at, event.globalPosition().toPoint())
            return

        if event.button() != Qt.MouseButton.LeftButton:
            return

        # Scrub on ruler
        if pos.y() <= RULER_H:
            self._drag_mode = "scrub"
            self.seek_requested.emit(min(self._project.settings.duration, self._x_to_t(pos.x())))
            return

        clip, mode = self._hit_test_clip(pos)
        if clip:
            self._selected_clip_id = clip.id
            self._selected_obj_id = clip.object_id
            self.object_selected.emit(clip.object_id)
            self.clip_selected.emit(clip.id)
            self._drag_mode = mode
            self._drag_clip_id = clip.id
            self._drag_start_x = pos.x()
            self._drag_orig_start = clip.start_time
            self._drag_orig_dur = clip.duration
            self._drag_preview_start = clip.start_time
            self._drag_preview_dur = clip.duration
            self.update()
            return

        # Click empty area in track row -> select track & seek
        row = int((pos.y() - RULER_H) // TRACK_H)
        self._selected_clip_id = None
        self.clip_selected.emit("")
        if 0 <= row < len(self._project.objects):
            self._selected_obj_id = self._project.objects[row].id
            self.object_selected.emit(self._selected_obj_id)
        self.seek_requested.emit(min(self._project.settings.duration, self._x_to_t(pos.x())))
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self._project:
            return
        pos = event.position()

        if self._drag_mode == "scrub":
            t = min(self._project.settings.duration, self._x_to_t(pos.x()))
            self.seek_requested.emit(t)
            return

        if self._drag_mode == "move" and self._drag_clip_id:
            dt = (pos.x() - self._drag_start_x) / self._px_per_sec
            raw_start = max(0.0, self._drag_orig_start + dt)
            snapped, snap_x = self._snap_time(raw_start, self._drag_clip_id)
            if snap_x is None:
                snapped_end, snap_x_end = self._snap_time(raw_start + self._drag_orig_dur, self._drag_clip_id)
                if snap_x_end is not None:
                    snapped = max(0.0, snapped_end - self._drag_orig_dur)
                    snap_x = snap_x_end
            self._snap_x = snap_x
            self._drag_preview_start = round(snapped, 3)
            self._drag_preview_dur = self._drag_orig_dur
            self.update()
            return

        if self._drag_mode == "trim_l" and self._drag_clip_id:
            orig_end = self._drag_orig_start + self._drag_orig_dur
            dt = (pos.x() - self._drag_start_x) / self._px_per_sec
            raw_start = max(0.0, min(orig_end - 0.1, self._drag_orig_start + dt))
            snapped, snap_x = self._snap_time(raw_start, self._drag_clip_id)
            snapped = min(orig_end - 0.1, max(0.0, snapped))
            self._snap_x = snap_x
            self._drag_preview_start = round(snapped, 3)
            self._drag_preview_dur = round(orig_end - self._drag_preview_start, 3)
            self.update()
            return

        if self._drag_mode == "trim_r" and self._drag_clip_id:
            dt = (pos.x() - self._drag_start_x) / self._px_per_sec
            raw_end = max(self._drag_orig_start + 0.1, self._drag_orig_start + self._drag_orig_dur + dt)
            snapped_end, snap_x = self._snap_time(raw_end, self._drag_clip_id)
            snapped_end = max(self._drag_orig_start + 0.1, snapped_end)
            self._snap_x = snap_x
            self._drag_preview_start = self._drag_orig_start
            self._drag_preview_dur = round(snapped_end - self._drag_orig_start, 3)
            self.update()
            return

        # Hover cursor
        clip, mode = self._hit_test_clip(pos)
        if mode in ("trim_l", "trim_r"):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif mode == "move":
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:
        if self._drag_mode in ("move", "trim_l", "trim_r") and self._drag_clip_id:
            changed = (
                abs(self._drag_preview_start - self._drag_orig_start) > 1e-4
                or abs(self._drag_preview_dur - self._drag_orig_dur) > 1e-4
            )
            if changed:
                label = "Move Clip" if self._drag_mode == "move" else "Trim Clip"
                self.clip_update_committed.emit(
                    self._drag_clip_id,
                    {"start_time": self._drag_orig_start, "duration": self._drag_orig_dur},
                    {"start_time": self._drag_preview_start, "duration": self._drag_preview_dur},
                    label,
                )
        self._drag_mode = None
        self._drag_clip_id = None
        self._snap_x = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier):
            delta = event.angleDelta().y()
            factor = 1.15 if delta > 0 else 1.0 / 1.15
            self.set_px_per_sec(self._px_per_sec * factor)
            event.accept()
            return
        super().wheelEvent(event)

    def _show_clip_menu(self, clip: AnimationClip, global_pos) -> None:
        menu = QMenu(self)
        menu.addAction("Jump to Start", lambda: self.seek_requested.emit(clip.start_time))
        menu.addAction("Duplicate Clip", lambda: self.clip_duplicate_requested.emit(clip.id))
        menu.addSeparator()
        menu.addAction("Delete Clip", lambda: self.clip_delete_requested.emit(clip.id))
        menu.exec(global_pos)

    def _show_empty_track_menu(self, obj_id: str, t_at: float, global_pos) -> None:
        menu = QMenu(self)
        menu.addSection(f"Add at {t_at:.2f}s")
        for cat in ("entrance", "transform", "emphasis", "exit"):
            sub = menu.addMenu(cat.capitalize())
            for name, meta in ANIMATION_CATALOG.items():
                if meta["category"] == cat:
                    act = sub.addAction(name)
                    act.triggered.connect(
                        lambda _c=False, oid=obj_id, a=name, t=t_at: self.add_clip_at_time.emit(oid, a, t)
                    )
        menu.exec(global_pos)


class TimelineWidget(QWidget):
    """Complete multi-track timeline panel with toolbar, headers, and scrollable QPainter tracks."""

    seek_requested = Signal(float)
    object_selected = Signal(str)
    clip_selected = Signal(str)
    toggle_visibility = Signal(str)
    toggle_lock = Signal(str)
    add_clip_requested = Signal(str, str, float)  # obj_id, anim_type, start_time
    clip_update_committed = Signal(str, dict, dict, str)
    clip_delete_requested = Signal(str)
    clip_duplicate_requested = Signal(str)
    duration_changed = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project: Project | None = None
        self._current_time: float = 0.0
        self._selected_obj_id: str | None = None
        self._selected_clip_id: str | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Toolbar
        tb_widget = QWidget()
        tb_widget.setObjectName("timelineTopBar")
        tb_widget.setFixedHeight(34)
        tb_widget.setStyleSheet("#timelineTopBar { background-color: #141311; border-bottom: 1px solid #292622; }")
        tb = QHBoxLayout(tb_widget)
        tb.setContentsMargins(8, 2, 8, 2)
        tb.setSpacing(6)

        self.btn_add_clip = QPushButton("+ Add Clip")
        self.btn_add_clip.clicked.connect(self._on_add_clip_btn)
        tb.addWidget(self.btn_add_clip)

        self.btn_del_clip = QPushButton("Delete Clip")
        self.btn_del_clip.clicked.connect(self._on_del_clip_btn)
        tb.addWidget(self.btn_del_clip)

        tb.addSpacing(8)

        self.btn_snap = QToolButton()
        self.btn_snap.setText("Snap")
        self.btn_snap.setCheckable(True)
        self.btn_snap.setChecked(True)
        self.btn_snap.toggled.connect(self._on_snap_toggled)
        tb.addWidget(self.btn_snap)

        tb.addStretch()

        tb.addWidget(QLabel("Duration (s):"))
        self.spin_duration = QDoubleSpinBox()
        self.spin_duration.setRange(1.0, 120.0)
        self.spin_duration.setSingleStep(0.5)
        self.spin_duration.setValue(8.0)
        self.spin_duration.setFixedWidth(72)
        self.spin_duration.editingFinished.connect(
            lambda: self.duration_changed.emit(self.spin_duration.value())
        )
        tb.addWidget(self.spin_duration)

        tb.addSpacing(8)
        tb.addWidget(QLabel("Zoom:"))
        self.slider_zoom = QSlider(Qt.Orientation.Horizontal)
        self.slider_zoom.setRange(40, 320)
        self.slider_zoom.setValue(120)
        self.slider_zoom.setFixedWidth(100)
        self.slider_zoom.valueChanged.connect(lambda v: self.tracks.set_px_per_sec(float(v)))
        tb.addWidget(self.slider_zoom)

        btn_fit = QToolButton()
        btn_fit.setText("Fit")
        btn_fit.clicked.connect(self.fit_timeline)
        tb.addWidget(btn_fit)

        layout.addWidget(tb_widget)

        # Synchronized Header + Tracks body
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.header_panel = _TrackHeaderPanel()
        self.header_scroll = QScrollArea()
        self.header_scroll.setWidgetResizable(True)
        self.header_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.header_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.header_scroll.setFixedWidth(HEADER_W)
        self.header_scroll.setWidget(self.header_panel)

        self.tracks = _TimelineTracksCanvas()
        self.tracks_scroll = QScrollArea()
        self.tracks_scroll.setWidgetResizable(True)
        self.tracks_scroll.setWidget(self.tracks)

        # Sync vertical scrolling
        self.tracks_scroll.verticalScrollBar().valueChanged.connect(
            self.header_scroll.verticalScrollBar().setValue
        )
        self.header_scroll.verticalScrollBar().valueChanged.connect(
            self.tracks_scroll.verticalScrollBar().setValue
        )

        body.addWidget(self.header_scroll)
        body.addWidget(self.tracks_scroll, 1)
        layout.addLayout(body, 1)

        # Connect signals
        self.header_panel.object_selected.connect(self.object_selected.emit)
        self.header_panel.toggle_visibility.connect(self.toggle_visibility.emit)
        self.header_panel.toggle_lock.connect(self.toggle_lock.emit)
        self.header_panel.quick_add_clip.connect(
            lambda oid, a: self.add_clip_requested.emit(oid, a, self._current_time)
        )

        self.tracks.seek_requested.connect(self.seek_requested.emit)
        self.tracks.object_selected.connect(self.object_selected.emit)
        self.tracks.clip_selected.connect(self.clip_selected.emit)
        self.tracks.clip_update_committed.connect(self.clip_update_committed.emit)
        self.tracks.clip_delete_requested.connect(self.clip_delete_requested.emit)
        self.tracks.clip_duplicate_requested.connect(self.clip_duplicate_requested.emit)
        self.tracks.add_clip_at_time.connect(self.add_clip_requested.emit)

    def set_playhead(self, current_time: float) -> None:
        """Lightweight playhead update for smooth scrubbing/playback without full layout refresh."""
        self._current_time = current_time
        self.tracks._current_time = current_time
        self.tracks.update()

    def refresh(
        self,
        project: Project,
        current_time: float,
        selected_obj_id: str | None,
        selected_clip_id: str | None,
    ) -> None:
        self._project = project
        self._current_time = current_time
        self._selected_obj_id = selected_obj_id
        self._selected_clip_id = selected_clip_id
        self.spin_duration.blockSignals(True)
        self.spin_duration.setValue(project.settings.duration)
        self.spin_duration.blockSignals(False)
        self.btn_del_clip.setEnabled(bool(selected_clip_id))
        self.header_panel.set_state(project, selected_obj_id)
        self.tracks.set_state(project, current_time, selected_obj_id, selected_clip_id)

    def fit_timeline(self) -> None:
        if not self._project:
            return
        avail = max(300, self.tracks_scroll.viewport().width() - 40)
        pps = avail / max(self._project.settings.duration, 1.0)
        pps = max(40.0, min(320.0, pps))
        self.slider_zoom.setValue(int(pps))
        self.tracks.set_px_per_sec(pps)

    def _on_snap_toggled(self, checked: bool) -> None:
        self.tracks.snap_enabled = checked

    def _on_add_clip_btn(self) -> None:
        if not self._project or not self._project.objects:
            return
        target_id = self._selected_obj_id or self._project.objects[0].id
        menu = QMenu(self)
        for cat in ("entrance", "transform", "emphasis", "exit"):
            sub = menu.addMenu(cat.capitalize())
            for name, meta in ANIMATION_CATALOG.items():
                if meta["category"] == cat:
                    act = sub.addAction(name)
                    act.triggered.connect(
                        lambda _c=False, oid=target_id, a=name: self.add_clip_requested.emit(
                            oid, a, self._current_time
                        )
                    )
        menu.exec(self.btn_add_clip.mapToGlobal(self.btn_add_clip.rect().bottomLeft()))

    def _on_del_clip_btn(self) -> None:
        if self._selected_clip_id:
            self.clip_delete_requested.emit(self._selected_clip_id)
