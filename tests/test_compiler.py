"""Comprehensive tests for the trace-driven 2D Manim -> ManimStudio compiler."""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from manim import (
    Annulus,
    Arc,
    Arrow,
    Axes,
    Circle,
    DashedLine,
    Dot,
    Line,
    NumberPlane,
    ParametricFunction,
    Polygon,
    Rectangle,
    RegularPolygon,
    RoundedRectangle,
    Square,
    Star,
    Text,
    Triangle,
    Vector,
)
from PySide6.QtWidgets import QApplication

from manim_studio.codegen.generator import generate_manim_code
from manim_studio.compiler import (
    compile_manim_code,
    compile_manim_file,
    decompile_mobject,
    list_scenes_in_source,
)
from manim_studio.models.project import Project
from manim_studio.models.templates import SHOWCASE_EXAMPLES, create_demo_project
from manim_studio.ui.main_window import MainWindow
from manim_studio.ui.theme import DARK_STYLESHEET, load_app_fonts

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    load_app_fonts(app)
    app.setStyleSheet(DARK_STYLESHEET)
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


def _render_via_worker(projects_and_times: list[tuple[str, Project, float]]) -> None:
    proc = subprocess.Popen(
        [sys.executable, "-u", "-m", "manim_studio.engine.manim_worker"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        assert proc.stdin is not None and proc.stdout is not None
        for req_id, (label, proj, t) in enumerate(projects_and_times, start=1):
            req = {
                "request_id": req_id,
                "project": proj.to_dict(),
                "time": t,
                "pixel_width": 320,
                "pixel_height": 180,
            }
            proc.stdin.write((json.dumps(req) + "\n").encode("utf-8"))
            proc.stdin.flush()
            header = json.loads(proc.stdout.readline().decode("utf-8"))
            assert header["ok"] is True, f"{label} failed: {header.get('error')}"
            rgba = _read_exact(proc.stdout, int(header["byte_len"]))
            arr = np.frombuffer(rgba, dtype=np.uint8).reshape((180, 320, 4))
            unique = np.unique(arr.reshape(-1, 4), axis=0)
            assert len(unique) > 10, f"Compiled {label} rendered blank frame at t={t}"
        proc.stdin.close()
        proc.wait(timeout=10)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)


def test_decompile_all_2d_primitives() -> None:
    cases = [
        (Circle(radius=1.2), "circle"),
        (Square(side_length=1.5), "square"),
        (Rectangle(width=2.5, height=1.2), "rectangle"),
        (RoundedRectangle(width=2.8, height=1.4, corner_radius=0.2), "rounded_rectangle"),
        (Triangle(), "regular_polygon"),
        (RegularPolygon(n=6, radius=1.0), "regular_polygon"),
        (Star(n=5, outer_radius=1.1, inner_radius=0.5), "polygon"),
        (Annulus(inner_radius=0.5, outer_radius=1.0), "annulus"),
        (Dot(radius=0.12), "dot"),
        (Line([-1, 0, 0], [1, 1, 0]), "line"),
        (DashedLine([-1, 0, 0], [1, 0, 0]), "dashed_line"),
        (Arrow([0, 0, 0], [2, 1, 0]), "arrow"),
        (Vector([1, 2]), "arrow"),
        (Arc(radius=1.2, start_angle=0, angle=1.5), "arc"),
        (Polygon([0, 0, 0], [2, 0, 0], [1, 1.5, 0]), "polygon"),
        (Axes(x_range=[-3, 3, 1], y_range=[-2, 2, 1]), "axes"),
        (NumberPlane(x_range=[-4, 4, 1], y_range=[-3, 3, 1]), "number_plane"),
        (Text("Hello Manim", font_size=36), "text"),
        (ParametricFunction(lambda t: [np.cos(t), np.sin(2 * t), 0], t_range=[0, 2 * np.pi]), "bezier_path"),
    ]
    for idx, (mob, expected_kind) in enumerate(cases, start=1):
        obj = decompile_mobject(mob, name=f"Prim {idx}", z_index=idx)
        assert obj.kind == expected_kind, f"{type(mob).__name__} -> {obj.kind} (expected {expected_kind})"


def test_compile_loops_vgroups_animate_and_transforms(tmp_path: Path) -> None:
    script = """
from manim import *

class Complex2D(Scene):
    def construct(self):
        self.camera.background_color = "#111827"
        title = Text("Compiled 2D", font_size=40).to_edge(UP)
        bars = VGroup(*[
            Rectangle(width=0.6, height=0.5 + i * 0.4, fill_opacity=0.8, color=BLUE)
            for i in range(4)
        ]).arrange(RIGHT, buff=0.3)
        sq = Square(side_length=1.2, color=GREEN).shift(LEFT * 3)
        circ = Circle(radius=0.8, color=YELLOW).shift(RIGHT * 3)
        plane = NumberPlane(x_range=[-4, 4, 1], y_range=[-2, 2, 1])

        self.add(plane)
        self.play(Write(title), LaggedStart(*[FadeIn(b, shift=UP * 0.3) for b in bars], lag_ratio=0.2), run_time=1.5)
        self.play(
            sq.animate.shift(RIGHT * 1.5).scale(1.25).set_color("#f472b6"),
            plane.animate.apply_matrix([[1, 0.5], [0, 1]]),
            run_time=1.2,
        )
        self.play(ReplacementTransform(sq, circ), run_time=1.0)
        self.play(bars[0].animate.set_opacity(0.25), run_time=0.5)
        self.wait(0.8)
"""
    res = compile_manim_code(script)
    assert res.ok and res.project is not None, res.diagnostics
    kinds = {o.kind for o in res.project.objects}
    assert {"text", "rectangle", "square", "circle", "number_plane"}.issubset(kinds)
    anim_types = {c.anim_type for c in res.project.clips}
    assert {"Write", "FadeIn", "Shift", "ScaleTo", "SetColor", "ApplyMatrix", "ReplacementTransform", "SetOpacity"}.issubset(anim_types)

    # Round-trip save/load and codegen
    out_path = tmp_path / "compiled.mstudio.json"
    res.project.save(out_path)
    loaded = Project.load(out_path)
    regen = generate_manim_code(loaded)
    ast.parse(regen)

    # Verify compiled project renders cleanly via worker
    _render_via_worker([("complex_2d", loaded, 2.5), ("complex_2d_end", loaded, 4.2)])


def test_compile_rejects_threed_scene() -> None:
    src_3d = """
from manim import *

class LorenzButterfly3D(ThreeDScene):
    def construct(self):
        self.add(ThreeDAxes())
"""
    scenes = list_scenes_in_source(src_3d)
    assert ("LorenzButterfly3D", True) in scenes
    res = compile_manim_code(src_3d)
    assert not res.ok
    assert any("ThreeDScene" in d.message for d in res.diagnostics)


def test_compiled_showcase_jsons_render_in_worker() -> None:
    render_jobs: list[tuple[str, Project, float]] = []
    for _key, (_label, fname) in SHOWCASE_EXAMPLES.items():
        proj = Project.load(EXAMPLES_DIR / fname)
        assert len(proj.objects) >= 3, f"{fname} has too few objects"
        assert len(proj.clips) >= 4, f"{fname} has too few clips"
        ast.parse(generate_manim_code(proj))
        mid_t = round(proj.settings.duration * 0.55, 2)
        render_jobs.append((fname, proj, mid_t))

    _render_via_worker(render_jobs)


def test_roundtrip_demo_codegen_compile() -> None:
    demo = create_demo_project()
    code = generate_manim_code(demo)
    res = compile_manim_code(code)
    assert res.ok and res.project is not None, res.diagnostics
    assert len(res.project.objects) == len(demo.objects)
    assert len(res.project.clips) >= len(demo.clips) - 1
    _render_via_worker([("demo_roundtrip", res.project, 4.0)])


def test_mainwindow_compile_code_to_editor(qapp) -> None:
    win = MainWindow(start_worker=False)
    try:
        src = """
from manim import *

class GridScene(Scene):
    def construct(self):
        plane = NumberPlane(x_range=[-4, 4, 1], y_range=[-2, 2, 1])
        sq = Square(side_length=1.0, color=YELLOW)
        self.play(Create(plane), FadeIn(sq))
        self.play(plane.animate.apply_matrix([[1, 1], [0, 1]]), sq.animate.shift(RIGHT))
"""
        ok = win.compile_code_to_editor(src, project_name="Linear Grid Compiled")
        assert ok is True
        assert win.code_editor.mode() == "visual"
        assert len(win.project.objects) >= 2
        assert len(win.project.clips) >= 4
        win.right_tabs.setCurrentWidget(win.code_editor)
        assert "NumberPlane(" in win.code_editor.code()

        # 3D scene should return False gracefully without wiping current project
        prev_objs = len(win.project.objects)
        src_3d = "from manim import *\nclass Demo3D(ThreeDScene):\n    def construct(self):\n        self.add(ThreeDAxes())\n"
        assert win.compile_code_to_editor(src_3d) is False
        assert len(win.project.objects) == prev_objs
    finally:
        win.close()
