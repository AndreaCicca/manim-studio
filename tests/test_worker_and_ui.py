"""Integration tests for the persistent Manim worker and headless PySide6 UI."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from manim_studio.models.templates import create_demo_project
from manim_studio.ui.main_window import MainWindow


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    yield app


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


def test_manim_worker_renders_frames_and_bboxes() -> None:
    proj = create_demo_project().to_dict()
    proc = subprocess.Popen(
        [sys.executable, "-u", "-m", "manim_studio.engine.manim_worker"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        assert proc.stdin is not None and proc.stdout is not None
        for req_id, t in enumerate((0.0, 1.8, 4.2, 6.1), start=1):
            req = {
                "request_id": req_id,
                "project": proj,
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

            if t > 1.0:
                # Non-blank frame: verify multiple distinct RGB values rendered
                unique_colors = np.unique(arr.reshape(-1, 4), axis=0)
                assert len(unique_colors) > 20, f"Frame at t={t} appears blank"

            bboxes = header["bboxes"]
            assert "obj_title" in bboxes
            assert "obj_circle" in bboxes
            if t == 4.2:
                assert bboxes["obj_circle"]["visible"] is True
                assert bboxes["obj_title"]["visible"] is True

        proc.stdin.close()
        proc.wait(timeout=10)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)


def test_mainwindow_headless_ui_and_undo_redo(qapp) -> None:
    win = MainWindow(start_worker=False)
    try:
        initial_objs = len(win.project.objects)
        initial_clips = len(win.project.clips)
        assert initial_objs >= 5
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
