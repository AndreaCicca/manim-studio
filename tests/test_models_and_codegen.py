"""Tests for project data models, serialization, code generation, and real Manim CLI rendering."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

from manim_studio.codegen.generator import generate_manim_code
from manim_studio.engine.video_exporter import detect_scene_class
from manim_studio.models.project import AnimationClip, Project, SceneObject
from manim_studio.models.templates import (
    create_axes_wave_template,
    create_demo_project,
    create_empty_project,
    create_geometry_showcase_template,
)


def test_project_roundtrip_serialization(tmp_path: Path) -> None:
    proj = create_demo_project()
    path = tmp_path / "demo.mstudio.json"
    proj.save(path)

    loaded = Project.load(path)
    assert loaded.settings.name == proj.settings.name
    assert len(loaded.objects) == len(proj.objects)
    assert len(loaded.clips) == len(proj.clips)
    assert loaded.content_hash() == proj.content_hash()


def test_codegen_syntax_for_all_templates() -> None:
    for factory in (
        create_empty_project,
        create_demo_project,
        create_axes_wave_template,
        create_geometry_showcase_template,
    ):
        proj = factory()
        code = generate_manim_code(proj)
        tree = ast.parse(code)
        assert detect_scene_class(code) == "MainScene"
        assert any(isinstance(n, ast.ClassDef) and n.name == "MainScene" for n in tree.body)


def test_codegen_simultaneous_and_staggered_clips() -> None:
    proj = create_empty_project()
    c1 = SceneObject.create_default("circle", id="c1", name="Circle One", index=1)
    c2 = SceneObject.create_default("square", id="c2", name="Square Two", index=2)
    proj.objects = [c1, c2]
    proj.clips = [
        # Simultaneous identical window
        AnimationClip.create_default("c1", "Create", start_time=0.0, duration=1.0),
        AnimationClip.create_default("c2", "Create", start_time=0.0, duration=1.0),
        # Staggered overlapping cluster
        AnimationClip.create_default("c1", "MoveTo", start_time=2.0, duration=1.5, target_x=2.0, target_y=0.0),
        AnimationClip.create_default("c2", "RotateBy", start_time=2.5, duration=1.0, angle=90.0),
    ]
    code = generate_manim_code(proj)
    ast.parse(code)
    assert "AnimationGroup(" in code
    assert "Succession(Wait(" in code


def test_manim_cli_renders_generated_demo(tmp_path: Path) -> None:
    proj = create_demo_project()
    code = generate_manim_code(proj)
    script = tmp_path / "scene.py"
    script.write_text(code, encoding="utf-8")
    media_dir = tmp_path / "media"

    res = subprocess.run(
        [
            sys.executable,
            "-m",
            "manim",
            "render",
            "-ql",
            "-r",
            "320,180",
            "--fps",
            "10",
            "--progress_bar",
            "none",
            "--media_dir",
            str(media_dir),
            str(script),
            "MainScene",
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert res.returncode == 0, f"Manim failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    mp4s = [p for p in media_dir.rglob("*.mp4") if "partial_movie_files" not in p.parts]
    assert len(mp4s) >= 1
    assert mp4s[0].stat().st_size > 1024
