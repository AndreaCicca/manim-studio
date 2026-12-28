"""Integration tests for the persistent Manim worker and headless PySide6 UI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from manim_studio.models.project import Project
from manim_studio.models.templates import create_demo_project
from manim_studio.ui.main_window import MainWindow
from manim_studio.ui.theme import DARK_STYLESHEET, FONT_MONO, FONT_SANS, load_app_fonts

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    load_app_fonts(app)
    app.setStyleSheet(DARK_STYLESHEET)
    yield app


def test_bundled_google_fonts_loaded(qapp) -> None:
    loaded = load_app_fonts()
    assert FONT_SANS in loaded
    assert FONT_MONO in loaded
    families = set(QFontDatabase.families())
    assert FONT_SANS in families
    assert FONT_MONO in families


def _read_exact(stream, n: int) -> bytes:
    chunks = []
    remaining = n
    while remaining > 0:
        data = stream.read(remaining)
        if not data:
            raise EOFError(f"Expected {n} bytes, got {n - remaining}")
        chunks.append(data)
        remaining -= len(data)
    return b"".join(chunks)


def _request_frame(proc, req_id: int, proj_dict: dict, t: float) -> tuple[dict, np.ndarray]:
    assert proc.stdin is not None and proc.stdout is not None
    req = {
        "request_id": req_id,
        "project": proj_dict,
        "time": t,
        "pixel_width": 320,
        "pixel_height": 180,
    }
    proc.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
    proc.stdin.flush()

    header_line = proc.stdout.readline().decode("utf-8")
    header = json.loads(header_line)
    assert header["request_id"] == req_id
    assert header["ok"] is True, header.get("error")
    w, h, byte_len = header["width"], header["height"], header["byte_len"]
    assert w == 320 and h == 180
    assert byte_len == w * h * 4

    rgba = _read_exact(proc.stdout, byte_len)
    arr = np.frombuffer(rgba, dtype=np.uint8).reshape((h, w, 4))
    return header, arr


def test_manim_worker_stateful_protocol_and_all_examples() -> None:
    import time

    proc = subprocess.Popen(
        [sys.executable, "-u", "-m", "manim_studio.engine.manim_worker"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        assert proc.stdin is not None and proc.stdout is not None
        req_id = 1
        # One-shot backward-compatible demo checks
        demo = create_demo_project().to_dict()
        for t in (0.0, 1.8, 4.2, 6.1):
            header, arr = _request_frame(proc, req_id, demo, t)
            req_id += 1
            if t > 1.0:
                unique_colors = np.unique(arr.reshape(-1, 4), axis=0)
                assert len(unique_colors) > 20, f"Demo frame at t={t} appears blank"
            bboxes = header["bboxes"]
            assert "obj_title" in bboxes and "obj_circle" in bboxes
            if t == 4.2:
                assert bboxes["obj_circle"]["visible"] is True
                assert bboxes["obj_title"]["visible"] is True

        # Stateful set_project + lightweight render protocol for every curated example
        example_files = sorted(EXAMPLES_DIR.glob("*.mstudio.json"))
        assert len(example_files) == 4
        for rev, ef in enumerate(example_files, start=1):
            proj = Project.load(ef)
            sync_req = {"cmd": "set_project", "request_id": req_id, "rev": rev, "project": proj.to_dict()}
            req_id += 1
            proc.stdin.write((json.dumps(sync_req) + "\n").encode("utf-8"))
            proc.stdin.flush()
            sync_hdr = json.loads(proc.stdout.readline().decode("utf-8"))
            assert sync_hdr["ok"] is True, sync_hdr.get("error")

            mid_t = round(proj.settings.duration * 0.55, 2)
            t0 = time.perf_counter()
            rreq = {"cmd": "render", "request_id": req_id, "rev": rev, "time": mid_t, "pixel_width": 640, "pixel_height": 360}
            req_id += 1
            proc.stdin.write((json.dumps(rreq) + "\n").encode("utf-8"))
            proc.stdin.flush()
            hdr = json.loads(proc.stdout.readline().decode("utf-8"))
            assert hdr["ok"] is True, hdr.get("error")
            rgba = _read_exact(proc.stdout, int(hdr["byte_len"]))
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            arr = np.frombuffer(rgba, dtype=np.uint8).reshape((360, 640, 4))
            unique_colors = np.unique(arr.reshape(-1, 4), axis=0)
            assert len(unique_colors) > 25, f"{ef.name} frame at t={mid_t} appears blank"
            assert any(b["visible"] for b in hdr["bboxes"].values())
            assert elapsed_ms < 450.0, f"{ef.name} warm render too slow: {elapsed_ms:.1f}ms"

        proc.stdin.close()
        proc.wait(timeout=10)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)


def test_mainwindow_starts_empty_by_default(qapp) -> None:
    win = MainWindow(start_worker=False)
    try:
        assert len(win.project.objects) == 0
        assert len(win.project.clips) == 0
        assert win.current_time == 0.0
        assert win.selected_obj_id is None
        assert win.project_path is None
    finally:
        win.close()


def test_mainwindow_loads_showcase_py_script(qapp, tmp_path: Path) -> None:
    sc_path = tmp_path / "custom_scene.py"
    sc_path.write_text(
        "from manim import *\nclass CustomSample(Scene):\n    def construct(self):\n        self.play(Create(Circle()))\n",
        encoding="utf-8",
    )
    win = MainWindow(start_worker=False, project_path=sc_path)
    try:
        assert win.code_editor.mode() == "custom"
        assert "CustomSample" in win.code_editor.code()
        assert win.project.mode == "custom"
        assert win.right_tabs.currentWidget() is win.code_editor
    finally:
        win.close()


def test_fourier_epicycles_animates_and_exports_mp4(qapp, tmp_path: Path) -> None:
    from PySide6.QtCore import QEventLoop, QTimer
    from manim_studio.codegen.generator import generate_manim_code
    from manim_studio.engine.manim_worker import _prepare_project_state, _render_from_state
    from manim_studio.engine.video_exporter import VideoExporter

    proj = Project.load(EXAMPLES_DIR / "fourier_epicycles_heart.mstudio.json")
    st = _prepare_project_state(1, proj.to_dict())
    b1, w, h, _, _ = _render_from_state(st, 2.5, 320, 180)
    b2, _, _, _, _ = _render_from_state(st, 5.5, 320, 180)
    a1 = np.frombuffer(b1, dtype=np.uint8).reshape((h, w, 4))
    a2 = np.frombuffer(b2, dtype=np.uint8).reshape((h, w, 4))
    assert float(np.mean(np.abs(a1.astype(float) - a2.astype(float)))) > 0.3

    code = generate_manim_code(proj)
    assert "np.fft.fft" in code and "TracedPath" in code and "always_redraw" in code

    # Ensure switching to Custom IDE from Inspector tab never produces empty code
    win = MainWindow(start_worker=False, project_path=EXAMPLES_DIR / "fourier_epicycles_heart.mstudio.json")
    try:
        assert win.right_tabs.currentWidget() is win.inspector
        win._on_editor_mode_changed("custom")
        assert "class MainScene(Scene):" in win.code_editor.code()
    finally:
        win.close()

    # Export real MP4 via VideoExporter QProcess
    exp = VideoExporter()
    loop = QEventLoop()
    result: dict = {}
    exp.export_finished.connect(lambda ok, path, err: (result.update(ok=ok, path=path, err=err), loop.quit()))
    out_mp4 = tmp_path / "fourier_heart.mp4"
    exp.export_code(code, str(out_mp4), quality_flag="-ql", fps=15, is_gif=False)
    QTimer.singleShot(60000, loop.quit)
    loop.exec()
    assert result.get("ok") is True, result.get("err")
    assert out_mp4.exists() and out_mp4.stat().st_size > 10000


def test_mainwindow_loads_example_and_undo_redo(qapp) -> None:
    ex_path = EXAMPLES_DIR / "linear_transformation_grid.mstudio.json"
    win = MainWindow(start_worker=False, project_path=ex_path)
    try:
        initial_objs = len(win.project.objects)
        initial_clips = len(win.project.clips)
        assert initial_objs >= 10
        assert initial_clips >= 20
        assert win.project_path == ex_path
        # Code IDE sync is lazy: switch tab to trigger code generation
        win.right_tabs.setCurrentWidget(win.code_editor)
        assert "class MainScene(Scene):" in win.code_editor.code()

        # Add object + auto clip
        win.add_object("star", auto_animate=True)
        assert len(win.project.objects) == initial_objs + 1
        assert len(win.project.clips) == initial_clips + 1
        assert "Star(" in win.code_editor.code()

        # Undo add
        win.undo_stack.undo()
        assert len(win.project.objects) == initial_objs
        assert len(win.project.clips) == initial_clips

        # Redo add
        win.undo_stack.redo()
        assert len(win.project.objects) == initial_objs + 1
        assert len(win.project.clips) == initial_clips + 1

        # Move object via canvas commit callback
        star_id = win.selected_obj_id
        assert star_id is not None
        win._on_canvas_transform_committed(
            star_id,
            {"x": 0.0, "y": 0.0, "scale": 1.0, "rotation": 0.0},
            {"x": 2.5, "y": -1.0, "scale": 1.4, "rotation": 30.0},
            "Move Object",
        )
        obj = win.project.get_object(star_id)
        assert obj is not None
        assert obj.x == 2.5 and obj.y == -1.0 and obj.scale == 1.4

        # Undo move
        win.undo_stack.undo()
        obj = win.project.get_object(star_id)
        assert obj is not None and obj.x == 0.0 and obj.y == 0.0

        # Add clip & delete clip
        win.add_clip(star_id, "Indicate", start_time=1.0)
        assert len(win.project.clips) == initial_clips + 2
        win.delete_clip(win.selected_clip_id or "")
        assert len(win.project.clips) == initial_clips + 1

        # Switch code editor mode
        win.code_editor.set_mode("custom", emit=True)
        assert win.code_editor.mode() == "custom"
        win.code_editor.set_mode("visual", emit=True)
        assert win.code_editor.mode() == "visual"
    finally:
        win.close()
