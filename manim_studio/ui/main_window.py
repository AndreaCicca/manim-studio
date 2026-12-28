"""Main IDE Window assembling Library, Canvas, Inspector, Code Editor, Timeline & Console."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QImage, QKeySequence, QUndoStack
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from manim_studio.codegen.generator import generate_manim_code
from manim_studio.compiler.manim_compiler import compile_manim_code, list_scenes_in_source
from manim_studio.engine.render_client import ManimRenderClient
from manim_studio.engine.video_exporter import VideoExporter
from manim_studio.models.commands import (
    AddClipCommand,
    AddObjectCommand,
    RemoveClipCommand,
    RemoveObjectCommand,
    ReorderObjectsCommand,
    UpdateClipCommand,
    UpdateObjectCommand,
    UpdateSettingsCommand,
)
from manim_studio.models.project import (
    OBJECT_CATALOG,
    QUALITY_PRESETS,
    AnimationClip,
    Project,
    SceneObject,
    new_id,
)
from manim_studio.models.templates import SHOWCASE_EXAMPLES, TEMPLATES, create_empty_project
from manim_studio.ui.canvas_widget import CanvasWidget
from manim_studio.ui.code_editor_widget import CodeEditorWidget
from manim_studio.ui.console_widget import ConsoleWidget
from manim_studio.ui.inspector_widget import InspectorWidget
from manim_studio.ui.library_widget import LibraryWidget
from manim_studio.ui.theme import ACCENT, display_font, ui_font
from manim_studio.ui.timeline_widget import TimelineWidget


class _ExportDialog(QDialog):
    def __init__(self, default_name: str, default_dir: Path | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Export Manim Animation")
        self.setMinimumWidth(460)
        vl = QVBoxLayout(self)
        form = QFormLayout()

        base_dir = default_dir if (default_dir and default_dir.exists()) else (Path.home() / "Movies")
        if not base_dir.exists():
            base_dir = Path.home()
        path_row = QHBoxLayout()
        self.ed_path = QLineEdit(str(base_dir / f"{default_name}.mp4"))
        btn_browse = QPushButton("Browse…")
        btn_browse.clicked.connect(self._browse)
        path_row.addWidget(self.ed_path, 1)
        path_row.addWidget(btn_browse)
        form.addRow("Output File", path_row)

        self.cb_format = QComboBox()
        self.cb_format.addItem("MP4 Video", "mp4")
        self.cb_format.addItem("Animated GIF", "gif")
        self.cb_format.currentIndexChanged.connect(self._sync_ext)
        form.addRow("Format", self.cb_format)

        self.cb_quality = QComboBox()
        for label, flag in QUALITY_PRESETS:
            self.cb_quality.addItem(label, flag)
        self.cb_quality.setCurrentIndex(1)
        form.addRow("Quality", self.cb_quality)

        vl.addLayout(form)
        vl.addWidget(QLabel("Note: Export renders the current Code Editor script (Visual Sync or Custom IDE)."))

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Export")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        vl.addWidget(buttons)

    def _sync_ext(self) -> None:
        ext = self.cb_format.currentData()
        p = Path(self.ed_path.text())
        self.ed_path.setText(str(p.with_suffix(f".{ext}")))

    def _browse(self) -> None:
        ext = self.cb_format.currentData()
        filt = "MP4 Video (*.mp4)" if ext == "mp4" else "GIF Animation (*.gif)"
        path, _ = QFileDialog.getSaveFileName(self, "Save Output", self.ed_path.text(), filt)
        if path:
            self.ed_path.setText(path)

    def values(self) -> tuple[str, str, bool]:
        return (
            self.ed_path.text().strip(),
            str(self.cb_quality.currentData()),
            self.cb_format.currentData() == "gif",
        )


class MainWindow(QMainWindow):
    def __init__(self, start_worker: bool = True, project_path: str | Path | None = None) -> None:
        super().__init__()
        self.setWindowTitle("ManimStudio — Manim Video-Editor IDE")
        self.resize(1480, 900)

        self.project: Project = create_empty_project()
        self.project_path: Path | None = None
        _initial_showcase: Path | None = None
        if project_path is not None:
            p = Path(project_path)
            if p.exists() and p.suffix == ".py":
                _initial_showcase = p
            elif p.exists():
                self.project = Project.load(p)
                self.project_path = p

        self.undo_stack = QUndoStack(self)
        self.current_time: float = 0.0
        self.selected_obj_id: str | None = self.project.objects[0].id if self.project.objects else None
        self.selected_clip_id: str | None = None
        self._playing: bool = False
        self._loop: bool = True
        self._preview_height: int = 360
        self._custom_mode: bool = False
        self._custom_frames: list[str] = []
        self._custom_fps: float = 15.0
        self._last_warnings: set[str] = set()
        self._project_rev: int = 1
        self._code_dirty: bool = True

        # Render engine
        self.render_client: ManimRenderClient | None = None
        if start_worker:
            self.render_client = ManimRenderClient(self)
            self.render_client.frame_ready.connect(self._on_frame_ready)
            self.render_client.render_error.connect(self._on_render_error)
            self.render_client.worker_status.connect(self._on_worker_status)
            self.render_client.log_message.connect(lambda m: self.console.append_line(m, False))

        self.exporter = VideoExporter(self)
        self.exporter.log_output.connect(self._on_export_log)
        self.exporter.progress_changed.connect(self._on_export_progress)
        self.exporter.export_finished.connect(self._on_export_finished)
        self.exporter.preview_ready.connect(self._on_custom_preview_ready)

        # Throttled live-drag render timer
        self._drag_render_timer = QTimer(self)
        self._drag_render_timer.setSingleShot(True)
        self._drag_render_timer.setInterval(65)
        self._drag_render_timer.timeout.connect(self._request_current_frame)

        # Playback timer
        self._play_timer = QTimer(self)
        self._play_timer.timeout.connect(self._on_play_tick)

        self._build_ui()
        self._build_menus_and_toolbar()
        self._connect_signals()

        self._refresh_all(rerender=_initial_showcase is None)
        if _initial_showcase is not None:
            self.load_showcase(_initial_showcase, auto_render=start_worker)
        elif self.project.mode == "custom" and self.project.custom_code:
            self.right_tabs.setCurrentWidget(self.code_editor)
            self.code_editor.set_custom_code(self.project.custom_code, emit=True)
            if start_worker:
                self.run_custom_code(self.project.custom_code)
        self.statusBar().showMessage("Ready — ManimStudio initialized")

    def _build_ui(self) -> None:
        # Center: Manim Canvas
        self.canvas = CanvasWidget(self)
        self.setCentralWidget(self.canvas)

        def _hide_titlebar(dock: QDockWidget) -> None:
            empty = QWidget()
            empty.setFixedHeight(0)
            dock.setTitleBarWidget(empty)

        # Left Dock: Element Drawer & Layers
        self.library = LibraryWidget(self)
        dock_left = QDockWidget("Library", self)
        dock_left.setObjectName("DockLibrary")
        dock_left.setWidget(self.library)
        dock_left.setMinimumWidth(220)
        dock_left.setMaximumWidth(300)
        _hide_titlebar(dock_left)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock_left)

        # Right Dock: Tabbed Inspector & Code Editor
        self.inspector = InspectorWidget(self)
        self.code_editor = CodeEditorWidget(self)
        self.right_tabs = QTabWidget()
        self.right_tabs.addTab(self.inspector, "Inspector")
        self.right_tabs.addTab(self.code_editor, "Code IDE")
        dock_right = QDockWidget("Inspector", self)
        dock_right.setObjectName("DockInspector")
        dock_right.setWidget(self.right_tabs)
        dock_right.setMinimumWidth(290)
        _hide_titlebar(dock_right)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock_right)

        # Bottom Dock: Timeline & Render Console
        self.timeline = TimelineWidget(self)
        self.console = ConsoleWidget(self)
        self.bottom_tabs = QTabWidget()
        self.bottom_tabs.addTab(self.timeline, "Timeline")
        self.bottom_tabs.addTab(self.console, "Console")
        dock_bottom = QDockWidget("Timeline", self)
        dock_bottom.setObjectName("DockTimeline")
        dock_bottom.setWidget(self.bottom_tabs)
        dock_bottom.setMinimumHeight(205)
        _hide_titlebar(dock_bottom)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock_bottom)

        # Editorial Masthead Header (replaces generic Qt QToolBar)
        self._masthead = QWidget()
        self._masthead.setObjectName("masthead")
        self._masthead.setFixedHeight(52)
        mh = QHBoxLayout(self._masthead)
        mh.setContentsMargins(16, 0, 16, 0)
        mh.setSpacing(10)

        # Brand mark: vermilion dot + bold Bricolage Grotesque wordmark
        dot = QLabel()
        dot.setFixedSize(10, 10)
        dot.setStyleSheet(f"background-color: {ACCENT}; border-radius: 5px;")
        mh.addWidget(dot)

        brand_col = QVBoxLayout()
        brand_col.setContentsMargins(0, 0, 0, 0)
        brand_col.setSpacing(0)
        wordmark = QLabel("ManimStudio")
        wordmark.setFont(display_font(16))
        wordmark.setStyleSheet("color: #f3efe6; background: transparent;")
        self.lbl_project_name = QLabel("New Project")
        self.lbl_project_name.setFont(ui_font(9))
        self.lbl_project_name.setStyleSheet("color: #847e73; background: transparent;")
        brand_col.addWidget(wordmark)
        brand_col.addWidget(self.lbl_project_name)
        mh.addLayout(brand_col)

        mh.addStretch(1)

        # Centered segmented pill toggle: Studio | Code
        seg = QWidget()
        seg.setObjectName("segmentedBar")
        seg_l = QHBoxLayout(seg)
        seg_l.setContentsMargins(3, 3, 3, 3)
        seg_l.setSpacing(2)
        self._mode_seg_group = QButtonGroup(self)
        self._mode_seg_group.setExclusive(True)
        self.btn_seg_studio = QPushButton("Studio")
        self.btn_seg_studio.setObjectName("segBtn")
        self.btn_seg_studio.setCheckable(True)
        self.btn_seg_studio.setChecked(True)
        self.btn_seg_studio.clicked.connect(lambda: self.right_tabs.setCurrentWidget(self.inspector))
        self.btn_seg_code = QPushButton("Code")
        self.btn_seg_code.setObjectName("segBtn")
        self.btn_seg_code.setCheckable(True)
        self.btn_seg_code.clicked.connect(lambda: self.right_tabs.setCurrentWidget(self.code_editor))
        self._mode_seg_group.addButton(self.btn_seg_studio)
        self._mode_seg_group.addButton(self.btn_seg_code)
        seg_l.addWidget(self.btn_seg_studio)
        seg_l.addWidget(self.btn_seg_code)
        mh.addWidget(seg)

        mh.addStretch(1)

        # Minimal primary actions
        self.btn_undo_top = QPushButton("↶")
        self.btn_undo_top.setObjectName("ghostBtn")
        self.btn_undo_top.setToolTip("Undo (Cmd+Z)")
        self.btn_undo_top.clicked.connect(self.undo_stack.undo)
        mh.addWidget(self.btn_undo_top)

        self.btn_redo_top = QPushButton("↷")
        self.btn_redo_top.setObjectName("ghostBtn")
        self.btn_redo_top.setToolTip("Redo (Cmd+Shift+Z)")
        self.btn_redo_top.clicked.connect(self.undo_stack.redo)
        mh.addWidget(self.btn_redo_top)

        btn_open_top = QPushButton("Open")
        btn_open_top.setObjectName("ghostBtn")
        btn_open_top.clicked.connect(self.open_project)
        mh.addWidget(btn_open_top)

        btn_save_top = QPushButton("Save")
        btn_save_top.setObjectName("ghostBtn")
        btn_save_top.clicked.connect(self.save_project)
        mh.addWidget(btn_save_top)

        btn_export_top = QPushButton("Export")
        btn_export_top.setObjectName("accentButton")
        btn_export_top.setToolTip("Export MP4 / GIF (Cmd+E)")
        btn_export_top.clicked.connect(self.export_video_dialog)
        mh.addWidget(btn_export_top)

        from PySide6.QtWidgets import QSizePolicy

        masthead_bar = QToolBar("Masthead", self)
        masthead_bar.setMovable(False)
        masthead_bar.setFloatable(False)
        masthead_bar.setStyleSheet("QToolBar { background: #0e0d0c; border: none; border-bottom: 1px solid #292622; padding: 0; margin: 0; }")
        self._masthead.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        masthead_bar.addWidget(self._masthead)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, masthead_bar)

    def _build_menus_and_toolbar(self) -> None:
        mb = self.menuBar()

        # File Menu
        m_file = mb.addMenu("&File")
        act_new_empty = QAction("New Empty Project", self)
        act_new_empty.setShortcut(QKeySequence.StandardKey.New)
        act_new_empty.triggered.connect(lambda: self.load_template("empty"))
        m_file.addAction(act_new_empty)

        m_showcase = m_file.addMenu("Showcase Examples (3B1B / Gallery)")
        examples_dir = Path(__file__).resolve().parents[2] / "examples"
        for key, (label, filename) in SHOWCASE_EXAMPLES.items():
            act = m_showcase.addAction(label)
            ep = examples_dir / filename
            act.triggered.connect(lambda _c=False, path=ep: self.open_project_file(path))

        m_new = m_file.addMenu("New from Template")
        for key, (label, _fn) in TEMPLATES.items():
            act = m_new.addAction(label)
            act.triggered.connect(lambda _c=False, k=key: self.load_template(k))

        act_open_example = QAction("Open Example Project…", self)
        act_open_example.triggered.connect(self.open_example_project)
        m_file.addAction(act_open_example)

        act_open = QAction("Open Project…", self)
        act_open.setShortcut(QKeySequence.StandardKey.Open)
        act_open.triggered.connect(self.open_project)
        m_file.addAction(act_open)

        act_compile = QAction("Compile Manim 2D Script (.py) to Editor…", self)
        act_compile.setShortcut(QKeySequence("Ctrl+Shift+I"))
        act_compile.triggered.connect(self.compile_file_to_editor)
        m_file.addAction(act_compile)

        act_save = QAction("Save Project", self)
        act_save.setShortcut(QKeySequence.StandardKey.Save)
        act_save.triggered.connect(self.save_project)
        m_file.addAction(act_save)

        act_save_as = QAction("Save Project As…", self)
        act_save_as.setShortcut(QKeySequence("Ctrl+Shift+S"))
        act_save_as.triggered.connect(self.save_project_as)
        m_file.addAction(act_save_as)

        m_file.addSeparator()
        act_export_py = QAction("Export Manim Script (.py)…", self)
        act_export_py.triggered.connect(self.export_python_script)
        m_file.addAction(act_export_py)

        act_export_vid = QAction("Export Video (MP4/GIF)…", self)
        act_export_vid.setShortcut(QKeySequence("Ctrl+E"))
        act_export_vid.triggered.connect(self.export_video_dialog)
        m_file.addAction(act_export_vid)

        # Edit Menu
        m_edit = mb.addMenu("&Edit")
        act_undo = self.undo_stack.createUndoAction(self, "Undo")
        act_undo.setShortcut(QKeySequence.StandardKey.Undo)
        m_edit.addAction(act_undo)

        act_redo = self.undo_stack.createRedoAction(self, "Redo")
        act_redo.setShortcut(QKeySequence.StandardKey.Redo)
        m_edit.addAction(act_redo)

        m_edit.addSeparator()
        act_dup = QAction("Duplicate Selected Object", self)
        act_dup.setShortcut(QKeySequence("Ctrl+D"))
        act_dup.triggered.connect(lambda: self.selected_obj_id and self.duplicate_object(self.selected_obj_id))
        m_edit.addAction(act_dup)

        act_del = QAction("Delete Selected", self)
        act_del.setShortcut(QKeySequence.StandardKey.Delete)
        act_del.triggered.connect(self.delete_selected)
        m_edit.addAction(act_del)

        # Render Menu
        m_render = mb.addMenu("&Render")
        act_run = QAction("Run Custom Code Preview", self)
        act_run.setShortcut(QKeySequence("F5"))
        act_run.triggered.connect(self._on_f5_run)
        m_render.addAction(act_run)

        act_play = QAction("Play / Pause", self)
        act_play.setShortcut(QKeySequence(Qt.Key.Key_Space))
        act_play.triggered.connect(self._toggle_play_shortcut)
        m_render.addAction(act_play)

        act_left = QAction("Previous Frame", self)
        act_left.setShortcut(QKeySequence(Qt.Key.Key_Left))
        act_left.triggered.connect(lambda: self.step_frame(-1))
        m_render.addAction(act_left)

        act_right = QAction("Next Frame", self)
        act_right.setShortcut(QKeySequence(Qt.Key.Key_Right))
        act_right.triggered.connect(lambda: self.step_frame(1))
        m_render.addAction(act_right)

        # Help Menu
        m_help = mb.addMenu("&Help")
        act_about = QAction("About & Credits…", self)
        act_about.triggered.connect(self.show_about_credits)
        m_help.addAction(act_about)

        # Put compact Menu button right inside masthead (keeps macOS native menu bar too)
        self.btn_undo_top.setEnabled(False)
        self.btn_redo_top.setEnabled(False)
        self.undo_stack.canUndoChanged.connect(self.btn_undo_top.setEnabled)
        self.undo_stack.canRedoChanged.connect(self.btn_redo_top.setEnabled)

    def _connect_signals(self) -> None:
        # Library
        self.library.add_object_requested.connect(self.add_object)
        self.library.object_selected.connect(self.select_object)
        self.library.delete_object_requested.connect(self.delete_object)
        self.library.duplicate_object_requested.connect(self.duplicate_object)
        self.library.move_layer_requested.connect(self.move_layer)

        # Canvas Surface
        s = self.canvas.surface
        s.object_selected.connect(self.select_object)
        s.object_transform_preview.connect(self._on_canvas_transform_preview)
        s.object_transform_committed.connect(self._on_canvas_transform_committed)
        s.object_text_edited.connect(self._on_canvas_text_edited)
        s.request_add_animation.connect(lambda oid, a: self.add_clip(oid, a, self.current_time))
        s.request_duplicate.connect(self.duplicate_object)
        s.request_delete.connect(self.delete_object)
        s.request_z_change.connect(self.move_layer)
        s.request_reset_transform.connect(self.reset_object_transform)

        # Canvas Transport
        self.canvas.play_toggled.connect(self.toggle_play)
        self.canvas.seek_requested.connect(self.seek)
        self.canvas.step_frame.connect(self.step_frame)
        self.canvas.loop_toggled.connect(self._set_loop)
        self.canvas.preview_quality_changed.connect(self._set_preview_height)
        self.canvas.back_to_visual_requested.connect(lambda: self.code_editor.set_mode("visual", emit=True))

        # Timeline
        self.timeline.seek_requested.connect(self.seek)
        self.timeline.object_selected.connect(self.select_object)
        self.timeline.clip_selected.connect(self.select_clip)
        self.timeline.toggle_visibility.connect(self.toggle_object_visibility)
        self.timeline.toggle_lock.connect(self.toggle_object_lock)
        self.timeline.add_clip_requested.connect(self.add_clip)
        self.timeline.clip_update_committed.connect(self._on_clip_update_committed)
        self.timeline.clip_delete_requested.connect(self.delete_clip)
        self.timeline.clip_duplicate_requested.connect(self.duplicate_clip)
        self.timeline.duration_changed.connect(self._on_duration_changed)

        # Inspector
        self.inspector.object_edited.connect(self._on_inspector_obj_edited)
        self.inspector.clip_edited.connect(self._on_inspector_clip_edited)
        self.inspector.settings_edited.connect(self._on_inspector_settings_edited)

        # Code Editor
        self.code_editor.mode_changed.connect(self._on_editor_mode_changed)
        self.code_editor.run_custom_code.connect(self.run_custom_code)
        self.code_editor.compile_to_editor.connect(lambda code: self.compile_code_to_editor(code))
        self.code_editor.reset_from_visual.connect(self.code_editor.load_visual_into_custom)
        self.right_tabs.currentChanged.connect(self._on_right_tab_changed)

        # Console
        self.console.cancel_requested.connect(self.exporter.cancel)

    # ---- Notifications & Refresh ----
    def _bump_project_rev(self) -> None:
        self._project_rev += 1
        self._code_dirty = True

    def _on_right_tab_changed(self, _idx: int) -> None:
        is_code = self.right_tabs.currentWidget() is self.code_editor
        self.btn_seg_code.setChecked(is_code)
        self.btn_seg_studio.setChecked(not is_code)
        self._sync_code_if_needed()

    def _sync_code_if_needed(self, force: bool = False) -> None:
        if not force and not self._code_dirty:
            return
        if self.code_editor.mode() != "visual":
            return
        if not force and self.right_tabs.currentWidget() is not self.code_editor:
            return
        self._code_dirty = False
        self.code_editor.set_visual_code(generate_manim_code(self.project))

    def _on_project_mutated(self, reason: str) -> None:
        if reason.startswith("object_added:"):
            oid = reason.split(":", 1)[1]
            if self.project.get_object(oid) is not None:
                self.selected_obj_id = oid
        elif reason.startswith("clip_added:"):
            cid = reason.split(":", 1)[1]
            clip = self.project.get_clip(cid)
            if clip is not None:
                self.selected_clip_id = cid
                self.selected_obj_id = clip.object_id
        self._bump_project_rev()
        self._refresh_all(rerender=True)

    def _refresh_all(self, rerender: bool = False, focus_tab: str | None = None) -> None:
        if self.selected_obj_id and self.project.get_object(self.selected_obj_id) is None:
            self.selected_obj_id = None
        if self.selected_clip_id and self.project.get_clip(self.selected_clip_id) is None:
            self.selected_clip_id = None

        self.canvas.surface.set_project(self.project)
        self.canvas.surface.set_selected_object(self.selected_obj_id)
        self.canvas.set_time_info(self.current_time, self.project.settings.duration, self.project.settings.fps)
        self.lbl_project_name.setText(self.project.settings.name)
        self.library.refresh(self.project, self.selected_obj_id)
        self.timeline.refresh(self.project, self.current_time, self.selected_obj_id, self.selected_clip_id)
        self.inspector.refresh(self.project, self.selected_obj_id, self.selected_clip_id, focus_tab=focus_tab)

        self._code_dirty = True
        self._sync_code_if_needed()

        if rerender:
            self._request_current_frame()

    def _request_current_frame(self) -> None:
        if self._custom_mode:
            self._show_custom_frame(self.current_time)
            return
        if self.render_client is None:
            return
        self.project.settings.preview_height = self._preview_height
        pw = self.project.settings.preview_width
        ph = self.project.settings.preview_height
        self.render_client.sync_project(self._project_rev, self.project)
        self.render_client.request_frame(self._project_rev, self.current_time, pw, ph)

    def _on_frame_ready(self, _req_id: int, _t: float, img: QImage, bboxes: dict, warnings: list) -> None:
        if not self._custom_mode:
            self.canvas.surface.set_frame(img, bboxes)
            for w in warnings:
                if w not in self._last_warnings:
                    self._last_warnings.add(w)
                    self.console.append_line(f"[WARN] {w}", False)
                    self.statusBar().showMessage(w, 6000)

    def _on_render_error(self, msg: str) -> None:
        self.console.append_line(msg, True)
        self.statusBar().showMessage(f"Render error: {msg}", 5000)

    def _on_worker_status(self, status: str) -> None:
        self.canvas.set_render_status(status)

    # ---- Selection ----
    def select_object(self, object_id: str) -> None:
        self.selected_obj_id = object_id or None
        if self.selected_clip_id:
            clip = self.project.get_clip(self.selected_clip_id)
            if clip and clip.object_id != self.selected_obj_id:
                self.selected_clip_id = None
        self.canvas.surface.set_selected_object(self.selected_obj_id)
        self.library.refresh(self.project, self.selected_obj_id)
        self.timeline.refresh(self.project, self.current_time, self.selected_obj_id, self.selected_clip_id)
        self.inspector.refresh(
            self.project,
            self.selected_obj_id,
            self.selected_clip_id,
            focus_tab="object" if self.selected_obj_id else None,
        )

    def select_clip(self, clip_id: str) -> None:
        self.selected_clip_id = clip_id or None
        clip = self.project.get_clip(self.selected_clip_id)
        if clip:
            self.selected_obj_id = clip.object_id
        self.canvas.surface.set_selected_object(self.selected_obj_id)
        self.library.refresh(self.project, self.selected_obj_id)
        self.timeline.refresh(self.project, self.current_time, self.selected_obj_id, self.selected_clip_id)
        self.inspector.refresh(
            self.project,
            self.selected_obj_id,
            self.selected_clip_id,
            focus_tab="clip" if clip else None,
        )

    # ---- Object Operations ----
    def add_object(self, kind: str, auto_animate: bool = True) -> None:
        count = sum(1 for o in self.project.objects if o.kind == kind) + 1
        obj = SceneObject.create_default(kind, index=count, z_index=self.project.next_z_index())
        clip: AnimationClip | None = None
        if auto_animate:
            default_anim = OBJECT_CATALOG.get(kind, {}).get("default_entrance", "Create")
            clip = AnimationClip.create_default(obj.id, default_anim, start_time=round(self.current_time, 2))
        else:
            obj.initially_visible = True
        self.selected_obj_id = obj.id
        self.selected_clip_id = clip.id if clip else None
        self.undo_stack.push(AddObjectCommand(self.project, obj, clip, self._on_project_mutated))

    def duplicate_object(self, object_id: str) -> None:
        orig = self.project.get_object(object_id)
        if not orig:
            return
        data = orig.to_dict()
        data["id"] = new_id(orig.kind)
        data["name"] = f"{orig.name} Copy"
        data["x"] = round(orig.x + 0.5, 2)
        data["y"] = round(orig.y - 0.35, 2)
        data["z_index"] = self.project.next_z_index()
        dup = SceneObject.from_dict(data)
        first_clip: AnimationClip | None = None
        orig_clips = self.project.clips_for_object(orig.id)
        if orig_clips:
            cd = orig_clips[0].to_dict()
            cd["id"] = new_id("clip")
            cd["object_id"] = dup.id
            first_clip = AnimationClip.from_dict(cd)
        self.selected_obj_id = dup.id
        self.undo_stack.push(AddObjectCommand(self.project, dup, first_clip, self._on_project_mutated, f"Duplicate {orig.name}"))

    def delete_object(self, object_id: str) -> None:
        if self.project.get_object(object_id) is None:
            return
        self.undo_stack.push(RemoveObjectCommand(self.project, object_id, self._on_project_mutated))

    def delete_selected(self) -> None:
        if self.selected_clip_id:
            self.delete_clip(self.selected_clip_id)
        elif self.selected_obj_id:
            self.delete_object(self.selected_obj_id)

    def toggle_object_visibility(self, object_id: str) -> None:
        obj = self.project.get_object(object_id)
        if not obj:
            return
        self.undo_stack.push(
            UpdateObjectCommand(
                self.project,
                object_id,
                {"visible": obj.visible},
                {"visible": not obj.visible},
                self._on_project_mutated,
                "Toggle Visibility",
            )
        )

    def toggle_object_lock(self, object_id: str) -> None:
        obj = self.project.get_object(object_id)
        if not obj:
            return
        self.undo_stack.push(
            UpdateObjectCommand(
                self.project,
                object_id,
                {"locked": obj.locked},
                {"locked": not obj.locked},
                self._on_project_mutated,
                "Toggle Lock",
            )
        )

    def move_layer(self, object_id: str, delta: int) -> None:
        objs = self.project.objects
        idx = next((i for i, o in enumerate(objs) if o.id == object_id), -1)
        if idx < 0:
            return
        new_idx = max(0, min(len(objs) - 1, idx + delta))
        if new_idx == idx:
            return
        old_order = [(o.id, o.z_index) for o in objs]
        reordered = list(objs)
        item = reordered.pop(idx)
        reordered.insert(new_idx, item)
        new_order = [(o.id, i + 1) for i, o in enumerate(reordered)]
        self.undo_stack.push(ReorderObjectsCommand(self.project, old_order, new_order, self._on_project_mutated))

    def reset_object_transform(self, object_id: str) -> None:
        obj = self.project.get_object(object_id)
        if not obj:
            return
        old_s = {"x": obj.x, "y": obj.y, "scale": obj.scale, "rotation": obj.rotation}
        new_s = {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0}
        self.undo_stack.push(UpdateObjectCommand(self.project, object_id, old_s, new_s, self._on_project_mutated, "Reset Transform"))

    # ---- Canvas Interaction Callbacks ----
    def _on_canvas_transform_preview(self, obj_id: str, partial: dict[str, Any]) -> None:
        obj = self.project.get_object(obj_id)
        if not obj:
            return
        for k, v in partial.items():
            if hasattr(obj, k):
                setattr(obj, k, v)
        self._bump_project_rev()
        if not self._drag_render_timer.isActive():
            self._drag_render_timer.start()

    def _on_canvas_transform_committed(
        self, obj_id: str, old_state: dict[str, Any], new_state: dict[str, Any], label: str
    ) -> None:
        self.undo_stack.push(
            UpdateObjectCommand(self.project, obj_id, old_state, new_state, self._on_project_mutated, label)
        )

    def _on_canvas_text_edited(self, obj_id: str, new_text: str) -> None:
        obj = self.project.get_object(obj_id)
        if not obj:
            return
        key = "text" if obj.kind == "text" else "latex"
        old_p = copy.deepcopy(obj.params)
        new_p = copy.deepcopy(old_p)
        new_p[key] = new_text
        self.undo_stack.push(
            UpdateObjectCommand(
                self.project,
                obj_id,
                {"params": old_p},
                {"params": new_p},
                self._on_project_mutated,
                "Edit Text",
            )
        )

    # ---- Clip Operations ----
    def add_clip(self, object_id: str, anim_type: str, start_time: float) -> None:
        if self.project.get_object(object_id) is None:
            return
        clip = AnimationClip.create_default(object_id, anim_type, start_time=round(start_time, 2))
        self.selected_obj_id = object_id
        self.selected_clip_id = clip.id
        self.undo_stack.push(AddClipCommand(self.project, clip, self._on_project_mutated))

    def duplicate_clip(self, clip_id: str) -> None:
        orig = self.project.get_clip(clip_id)
        if not orig:
            return
        d = orig.to_dict()
        d["id"] = new_id("clip")
        d["start_time"] = round(orig.end_time + 0.1, 2)
        dup = AnimationClip.from_dict(d)
        self.selected_clip_id = dup.id
        self.undo_stack.push(AddClipCommand(self.project, dup, self._on_project_mutated))

    def delete_clip(self, clip_id: str) -> None:
        if self.project.get_clip(clip_id) is None:
            return
        self.undo_stack.push(RemoveClipCommand(self.project, clip_id, self._on_project_mutated))

    def _on_clip_update_committed(
        self, clip_id: str, old_s: dict[str, Any], new_s: dict[str, Any], label: str
    ) -> None:
        self.undo_stack.push(UpdateClipCommand(self.project, clip_id, old_s, new_s, self._on_project_mutated, label))

    def _on_inspector_obj_edited(
        self, obj_id: str, old_s: dict[str, Any], new_s: dict[str, Any], desc: str, merge_key: str
    ) -> None:
        self.undo_stack.push(
            UpdateObjectCommand(self.project, obj_id, old_s, new_s, self._on_project_mutated, desc, merge_key or None)
        )

    def _on_inspector_clip_edited(
        self, clip_id: str, old_s: dict[str, Any], new_s: dict[str, Any], desc: str, merge_key: str
    ) -> None:
        self.undo_stack.push(
            UpdateClipCommand(self.project, clip_id, old_s, new_s, self._on_project_mutated, desc, merge_key or None)
        )

    def _on_inspector_settings_edited(self, old_s: dict[str, Any], new_s: dict[str, Any], desc: str) -> None:
        self.undo_stack.push(UpdateSettingsCommand(self.project, old_s, new_s, self._on_project_mutated, desc))

    def _on_duration_changed(self, dur: float) -> None:
        old_s = self.project.settings.to_dict()
        new_s = dict(old_s)
        new_s["duration"] = max(1.0, float(dur))
        if old_s != new_s:
            self.undo_stack.push(UpdateSettingsCommand(self.project, old_s, new_s, self._on_project_mutated, "Change Duration"))

    # ---- Playback & Scrubbing ----
    def _effective_duration(self) -> float:
        if self._custom_mode and self._custom_frames:
            return len(self._custom_frames) / max(self._custom_fps, 1.0)
        return self.project.settings.duration

    def _effective_fps(self) -> int:
        if self._custom_mode and self._custom_frames:
            return int(round(self._custom_fps))
        return self.project.settings.fps

    def seek(self, time_s: float) -> None:
        dur = self._effective_duration()
        self.current_time = max(0.0, min(dur, float(time_s)))
        self.canvas.set_time_info(self.current_time, dur, self._effective_fps())
        self.timeline.set_playhead(self.current_time)
        self._request_current_frame()

    def step_frame(self, delta: int) -> None:
        if self._playing:
            self.toggle_play()
        dt = 1.0 / max(self._effective_fps(), 1)
        self.seek(self.current_time + delta * dt)

    def _toggle_play_shortcut(self) -> None:
        # Don't steal Space when user is typing in code editor or text field
        fw = self.focusWidget()
        if isinstance(fw, (QLineEdit,)) or fw is self.code_editor.editor:
            return
        self.toggle_play()

    def toggle_play(self) -> None:
        self._playing = not self._playing
        self.canvas.set_playing(self._playing)
        if self._playing:
            fps = max(10, self._effective_fps())
            self._play_timer.start(int(1000 / fps))
        else:
            self._play_timer.stop()

    def _on_play_tick(self) -> None:
        dur = self._effective_duration()
        fps = max(10, self._effective_fps())
        nxt = self.current_time + (1.0 / fps)
        if nxt > dur:
            if self._loop:
                nxt = 0.0
            else:
                self.toggle_play()
                return
        # Non-blocking throttle: if worker is still rendering an uncached frame, skip this tick
        # so the Qt event loop stays completely responsive while LRU cache warms up.
        if not self._custom_mode and self.render_client is not None:
            self.project.settings.preview_height = self._preview_height
            pw = self.project.settings.preview_width
            ph = self.project.settings.preview_height
            if self.render_client.is_busy() and not self.render_client.has_cached_frame(
                self._project_rev, nxt, pw, ph
            ):
                return
        self.seek(nxt)

    def _set_loop(self, enabled: bool) -> None:
        self._loop = enabled

    def _set_preview_height(self, height: int) -> None:
        self._preview_height = int(height)
        self._request_current_frame()

    # ---- Dual Mode / Custom Code IDE ----
    def _on_editor_mode_changed(self, mode: str) -> None:
        if mode == "custom" and not self.code_editor.code().strip():
            self._sync_code_if_needed(force=True)
            self.code_editor.load_visual_into_custom()
        self._custom_mode = mode == "custom"
        self.canvas.set_mode(mode)
        if self._custom_mode:
            self.statusBar().showMessage("Custom IDE mode — edit Python and click Run Preview (F5)")
            if self._custom_frames:
                self._show_custom_frame(self.current_time)
        else:
            self.statusBar().showMessage("Visual Sync mode")
            self._sync_code_if_needed(force=True)
            self._request_current_frame()

    def _on_f5_run(self) -> None:
        if not self._custom_mode:
            self._sync_code_if_needed(force=True)
            self.code_editor.set_mode("custom", emit=True)
            self.right_tabs.setCurrentWidget(self.code_editor)
        code = self.code_editor.code()
        if not code.strip():
            code = generate_manim_code(self.project)
            self.code_editor.set_custom_code(code, emit=False)
        self.run_custom_code(code)

    def run_custom_code(self, code: str) -> None:
        self.bottom_tabs.setCurrentWidget(self.console)
        self.console.set_busy(True)
        self.canvas.set_render_status("Rendering custom…")
        self.exporter.render_custom_preview(code, fps=15.0, resolution=(640, 360))

    def _on_custom_preview_ready(self, ok: bool, frames: list, fps: float, error: str) -> None:
        self.console.set_busy(False)
        if not ok:
            self.console.append_line(f"Custom preview failed: {error}", True)
            self.canvas.set_render_status("Error")
            QMessageBox.warning(self, "Custom Render Error", f"Failed to render scene:\n{error}\n\nCheck the Render Console tab for details.")
            return
        self._custom_frames = frames
        self._custom_fps = fps
        self.current_time = 0.0
        eff_dur = round(len(frames) / max(fps, 1.0), 2)
        self.project.settings.duration = max(1.0, eff_dur)
        self.canvas.set_render_status("Ready")
        self._show_custom_frame(0.0)
        self.canvas.set_time_info(0.0, self._effective_duration(), int(round(fps)))
        self.timeline.refresh(self.project, 0.0, self.selected_obj_id, self.selected_clip_id)
        self.bottom_tabs.setCurrentWidget(self.timeline)
        self.statusBar().showMessage(f"Custom preview loaded: {len(frames)} frames @ {fps:.0f} fps")
        if not self._playing and frames:
            self.toggle_play()

    def _show_custom_frame(self, time_s: float) -> None:
        if not self._custom_frames:
            return
        idx = int(round(time_s * self._custom_fps))
        idx = max(0, min(len(self._custom_frames) - 1, idx))
        img = QImage(self._custom_frames[idx])
        if not img.isNull():
            self.canvas.surface.set_frame(img, {})

    # ---- Export & File IO ----
    def _on_export_log(self, text: str, is_err: bool) -> None:
        self.console.append_line(text, is_err)

    def _on_export_progress(self, pct: int) -> None:
        self.console.set_progress(pct)

    def _on_export_finished(self, ok: bool, path: str, err: str) -> None:
        self.console.set_busy(False)
        if ok:
            self.console.set_output_path(path)
            self.statusBar().showMessage(f"Exported successfully: {path}", 8000)
            QMessageBox.information(self, "Export Complete", f"Video saved to:\n{path}")
        else:
            self.statusBar().showMessage(f"Export failed: {err}", 8000)
            QMessageBox.warning(self, "Export Failed", f"Manim export failed:\n{err}")

    def export_video_dialog(self) -> None:
        safe_name = self.project.settings.name.lower().replace(" ", "_") or "manim_animation"
        default_dir = self.project_path.parent if self.project_path else None
        dlg = _ExportDialog(safe_name, default_dir=default_dir, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        out_path, qflag, is_gif = dlg.values()
        if not out_path:
            return
        self.bottom_tabs.setCurrentWidget(self.console)
        self.console.set_busy(True)
        code = self.code_editor.code() if (self._custom_mode and self.code_editor.code().strip()) else generate_manim_code(self.project)
        self.exporter.export_code(
            code,
            out_path,
            quality_flag=qflag,
            fps=self.project.settings.fps if qflag != "-ql" else None,
            is_gif=is_gif,
        )

    def export_python_script(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export Manim Script", "scene.py", "Python (*.py)")
        if not path:
            return
        code = self.code_editor.code() if (self._custom_mode and self.code_editor.code().strip()) else generate_manim_code(self.project)
        Path(path).write_text(code, encoding="utf-8")
        self.statusBar().showMessage(f"Script exported to {path}", 5000)

    def load_template(self, key: str) -> None:
        entry = TEMPLATES.get(key)
        if not entry:
            return
        _, factory = entry
        self.project = factory()  # type: ignore[operator]
        self.project_path = None
        self.undo_stack.clear()
        self.current_time = 0.0
        self.selected_obj_id = self.project.objects[0].id if self.project.objects else None
        self.selected_clip_id = None
        self.code_editor.set_mode("visual", emit=True)
        if self.render_client:
            self.render_client.clear_cache()
        self._bump_project_rev()
        self._refresh_all(rerender=True)
        self.statusBar().showMessage(f"Loaded template: {entry[0]}", 4000)

    def open_example_project(self) -> None:
        examples_dir = Path(__file__).resolve().parents[2] / "examples"
        start_dir = str(examples_dir) if examples_dir.exists() else ""
        self._open_project_dialog(start_dir)

    def open_project(self) -> None:
        self._open_project_dialog("")

    def compile_file_to_editor(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Compile Manim 2D Script to Editor",
            "",
            "Python Manim Script (*.py)",
        )
        if not path:
            return
        p = Path(path)
        code = p.read_text(encoding="utf-8")
        self.compile_code_to_editor(code, project_name=p.stem.replace("_", " ").title(), interactive=True)

    def compile_code_to_editor(
        self,
        code: str,
        scene_name: str | None = None,
        project_name: str | None = None,
        interactive: bool = False,
    ) -> bool:
        """Compile a 2D Manim script into an editable visual ManimStudio project."""
        if scene_name is None and interactive:
            scenes_2d = [name for name, is_3d in list_scenes_in_source(code) if not is_3d]
            if len(scenes_2d) > 1:
                chosen, ok = QInputDialog.getItem(
                    self, "Select Scene to Compile", "Scene class:", scenes_2d, 0, False
                )
                if not ok:
                    return False
                scene_name = chosen

        result = compile_manim_code(code, scene_name=scene_name, project_name=project_name)
        self.console.append_line(f"=== Compiler Report ({result.scene_name or 'unknown'}) ===", False)
        for d in result.diagnostics:
            self.console.append_line(f"[{d.level.upper()}] {d.message}", d.level == "error")

        if not result.ok or result.project is None:
            msg = "\n".join(d.message for d in result.diagnostics if d.level == "error") or "Compilation failed."
            self.statusBar().showMessage("Compile failed — see Render Console", 6000)
            if interactive:
                self.bottom_tabs.setCurrentWidget(self.console)
                QMessageBox.warning(self, "Manim 2D Compiler Error", msg)
            return False

        if self._playing:
            self.toggle_play()

        self.project = result.project
        self.project_path = None
        self.undo_stack.clear()
        self._custom_frames = []
        self._custom_mode = False
        self.current_time = 0.0
        self.selected_obj_id = self.project.objects[0].id if self.project.objects else None
        self.selected_clip_id = None
        if self.render_client:
            self.render_client.clear_cache()

        self.code_editor.set_mode("visual", emit=True)
        self._bump_project_rev()
        self._refresh_all(rerender=True)
        self.timeline.fit_timeline()

        st = result.stats
        summary = (
            f"Compiled '{result.scene_name}': {st.get('objects', 0)} objects, "
            f"{st.get('clips', 0)} clips, {st.get('duration', 0)}s "
            f"({st.get('warnings', 0)} warning(s))"
        )
        self.console.append_line(summary, False)
        self.statusBar().showMessage(summary, 7000)
        if interactive and st.get("warnings", 0) > 0:
            self.bottom_tabs.setCurrentWidget(self.console)
        return True

    def load_showcase(self, path: str | Path, auto_render: bool = True) -> None:
        p = Path(path)
        if not p.exists():
            QMessageBox.warning(self, "Showcase Not Found", f"File not found:\n{p}")
            return
        if self._playing:
            self.toggle_play()
        code = p.read_text(encoding="utf-8")
        self.project = create_empty_project()
        self.project.settings.name = p.stem.replace("_", " ").title()
        self.project.mode = "custom"
        self.project.custom_code = code
        self.project_path = None
        self._custom_frames = []
        self.current_time = 0.0
        self.selected_obj_id = None
        self.selected_clip_id = None
        self.undo_stack.clear()
        self.right_tabs.setCurrentWidget(self.code_editor)
        self.code_editor.set_custom_code(code, emit=True)
        self._refresh_all(rerender=False)
        self.statusBar().showMessage(f"Loaded showcase: {p.name}", 5000)
        if auto_render:
            self.run_custom_code(code)

    def show_about_credits(self) -> None:
        QMessageBox.about(
            self,
            "About & Credits — ManimStudio",
            "<h3>ManimStudio</h3>"
            "<p>IDE & video editor in stile NLE basato su Python + PySide6 (Qt Widgets & QPainter).</p>"
            "<hr>"
            "<p><b>Motore Manim</b><br>"
            "Creato originariamente da <b>Grant Sanderson (3Blue1Brown)</b> — "
            "<a href='https://www.3blue1brown.com/'>3blue1brown.com</a><br>"
            "Mantenuto dai <b>Manim Community Developers</b> — "
            "<a href='https://www.manim.community/'>manim.community</a></p>"
            "<p><b>Ispirazione degli esempi inclusi</b><br>"
            "• <i>Linear Transformation Grid</i>: Grant Sanderson (3Blue1Brown, <i>Essence of Linear Algebra</i>) &amp; Manim Community Gallery<br>"
            "• <i>Fourier Epicycles (Heart DFT)</i>: Grant Sanderson (3Blue1Brown, <i>Fourier Series</i>) &amp; community Manim<br>"
            "• <i>Riemann Sum Convergence</i>: Grant Sanderson (3Blue1Brown, <i>Essence of Calculus</i>) &amp; Manim Community Docs<br>"
            "• <i>Lorenz Strange Attractor</i>: sistema di <b>Edward N. Lorenz</b> (1963, <i>Deterministic Nonperiodic Flow</i>)</p>"
            "<p><b>Font inclusi (OFL 1.1)</b><br>"
            "• <b>Bricolage Grotesque</b> — Mathieu Triay / Ateliê (Google Fonts)<br>"
            "• <b>JetBrains Mono</b> — JetBrains (Google Fonts)</p>",
        )

    def open_project_file(self, path: str | Path) -> None:
        p = Path(path)
        if not p.exists():
            QMessageBox.warning(self, "Project Not Found", f"File not found:\n{p}")
            return
        if p.suffix == ".py":
            self.load_showcase(p, auto_render=True)
            return
        try:
            self.project = Project.load(p)
            self.project_path = p
            self.undo_stack.clear()
            self._custom_frames = []
            self._custom_mode = False
            self.current_time = 0.0
            self.selected_obj_id = self.project.objects[0].id if self.project.objects else None
            self.selected_clip_id = None
            if self.render_client:
                self.render_client.clear_cache()
            self._bump_project_rev()
            if self.project.mode == "custom" and self.project.custom_code:
                self.right_tabs.setCurrentWidget(self.code_editor)
                self.code_editor.set_custom_code(self.project.custom_code, emit=True)
                self._refresh_all(rerender=False)
                if self.render_client is not None:
                    self.run_custom_code(self.project.custom_code)
            else:
                self.code_editor.set_mode("visual", emit=True)
                self._refresh_all(rerender=True)
                self.timeline.fit_timeline()
            msg = f"Opened {p.name}"
            if self.project.settings.credits:
                msg += f" — {self.project.settings.credits}"
            self.statusBar().showMessage(msg, 7000)
        except Exception as exc:
            QMessageBox.critical(self, "Open Error", f"Could not load project:\n{exc}")

    def _open_project_dialog(self, start_dir: str) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open ManimStudio Project or Script",
            start_dir,
            "ManimStudio / Python (*.mstudio.json *.json *.py)",
        )
        if not path:
            return
        self.open_project_file(path)

    def save_project(self) -> None:
        if self.project_path is None:
            self.save_project_as()
            return
        self.project.mode = self.code_editor.mode()
        self.project.custom_code = self.code_editor.code() if self.project.mode == "custom" else ""
        self.project.save(self.project_path)
        self.statusBar().showMessage(f"Saved {self.project_path}", 4000)

    def save_project_as(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save ManimStudio Project", "project.mstudio.json", "ManimStudio Project (*.mstudio.json *.json)"
        )
        if not path:
            return
        if not path.endswith(".json"):
            path += ".mstudio.json"
        self.project_path = Path(path)
        self.project.mode = self.code_editor.mode()
        self.project.custom_code = self.code_editor.code() if self.project.mode == "custom" else ""
        self.project.save(self.project_path)
        self.statusBar().showMessage(f"Saved {self.project_path}", 4000)

    def closeEvent(self, event) -> None:
        self._play_timer.stop()
        if self.render_client:
            self.render_client.shutdown()
        self.exporter.cleanup()
        super().closeEvent(event)
