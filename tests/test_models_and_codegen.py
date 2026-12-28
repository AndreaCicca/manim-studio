"""Tests for project data models, serialization, code generation, and real Manim CLI rendering."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import orjson
import pytest

from manim_studio.codegen.generator import generate_manim_code
from manim_studio.engine.video_exporter import detect_scene_class
from manim_studio.models.project import AnimationClip, Project, SceneObject
from manim_studio.models.templates import (
    SHOWCASE_EXAMPLES,
    TEMPLATES,
    create_demo_project,
    create_empty_project,
    create_fourier_synthesis_project,
)

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"


def test_examples_dir_contains_only_json() -> None:
    entries = list(EXAMPLES_DIR.rglob("*"))
    assert len(entries) == 4
    for entry in entries:
        assert entry.is_file(), f"Unexpected subdirectory in examples/: {entry}"
        assert entry.name.endswith(".mstudio.json"), f"Non-JSON file in examples/: {entry}"
        raw = entry.read_bytes()
        assert b"\n" not in raw, f"Expected compact zero-padding JSON: {entry.name}"
        assert raw == orjson.dumps(orjson.loads(raw)), f"File not serialized with compact orjson: {entry.name}"
        assert len(raw) < 250 * 1024, f"Example too large: {entry.name}"


def test_project_roundtrip_serialization(tmp_path: Path) -> None:
    proj = create_demo_project()
    path = tmp_path / "demo.mstudio.json"
    proj.save(path)

    raw = path.read_bytes()
    assert b"\n" not in raw
    assert raw == orjson.dumps(proj.to_dict())

    loaded = Project.load(path)
    assert loaded.settings.name == proj.settings.name
    assert len(loaded.objects) == len(proj.objects)
    assert len(loaded.clips) == len(proj.clips)
    assert loaded.content_hash() == proj.content_hash()


def test_project_custom_mode_roundtrip(tmp_path: Path) -> None:
    proj = create_empty_project()
    proj.mode = "custom"
    proj.custom_code = "from manim import *\nclass Demo(Scene):\n    def construct(self):\n        pass\n"
    path = tmp_path / "custom.mstudio.json"
    proj.save(path)

    loaded = Project.load(path)
    assert loaded.mode == "custom"
    assert loaded.custom_code == proj.custom_code


def test_codegen_syntax_for_all_templates_and_examples() -> None:
    for key, (_label, factory) in TEMPLATES.items():
        proj = factory()  # type: ignore[operator]
        code = generate_manim_code(proj)
        tree = ast.parse(code)
        assert detect_scene_class(code) == "MainScene", f"Template {key} missing MainScene"
        assert any(isinstance(n, ast.ClassDef) and n.name == "MainScene" for n in tree.body)

    example_files = sorted(EXAMPLES_DIR.glob("*.mstudio.json"))
    assert len(example_files) == 4
    for ef in example_files:
        proj = Project.load(ef)
        assert len(proj.objects) >= 3, f"{ef.name} should have multiple objects"
        assert len(proj.clips) >= 4, f"{ef.name} should have multiple clips"
        assert proj.settings.credits.strip() != "", f"{ef.name} missing credits metadata"
        code = generate_manim_code(proj)
        ast.parse(code)


def test_codegen_simultaneous_and_staggered_clips() -> None:
    proj = create_empty_project()
    c1 = SceneObject.create_default("circle", id="c1", name="Circle One", index=1)
    c2 = SceneObject.create_default("square", id="c2", name="Square Two", index=2)
    proj.objects = [c1, c2]
    proj.clips = [
        # Simultaneous identical window
        AnimationClip.create_default("c1", "Create", start_time=0.0, duration=1.0),
        AnimationClip.create_default("c2", "Create", start_time=0.0, duration=1.0),
        # Staggered overlapping cluster with 2 sequential clips on c1
        AnimationClip.create_default("c1", "MoveTo", start_time=2.0, duration=1.2, target_x=2.0, target_y=0.0),
        AnimationClip.create_default("c2", "RotateBy", start_time=2.4, duration=1.6, angle=90.0),
        AnimationClip.create_default("c1", "Indicate", start_time=3.3, duration=0.8),
    ]
    code = generate_manim_code(proj)
    ast.parse(code)
    assert "AnimationGroup(" in code
    assert "Succession(" in code
    # Ensure c1's MoveTo and Indicate share a single Succession inside AnimationGroup
    assert "Succession(circle_one.animate" in code
    assert "Indicate(circle_one" in code


def _render_manim_cli(proj: Project, tmp_path: Path, name: str) -> None:
    code = generate_manim_code(proj)
    script = tmp_path / f"{name}.py"
    script.write_text(code, encoding="utf-8")
    media_dir = tmp_path / f"media_{name}"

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
            "8",
            "--progress_bar",
            "none",
            "--media_dir",
            str(media_dir),
            str(script),
            "MainScene",
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert res.returncode == 0, f"Manim failed ({name}):\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    mp4s = [p for p in media_dir.rglob("*.mp4") if "partial_movie_files" not in p.parts]
    assert len(mp4s) >= 1
    assert mp4s[0].stat().st_size > 1024


def test_manim_cli_renders_generated_demo(tmp_path: Path) -> None:
    _render_manim_cli(create_demo_project(), tmp_path, "demo")


def test_manim_cli_renders_complex_fourier_example(tmp_path: Path) -> None:
    _render_manim_cli(create_fourier_synthesis_project(), tmp_path, "fourier")


@pytest.mark.parametrize("key,entry", list(SHOWCASE_EXAMPLES.items()))
def test_showcase_json_examples_load_and_codegen(key: str, entry: tuple[str, str]) -> None:
    _label, filename = entry
    path = EXAMPLES_DIR / filename
    assert path.exists(), f"Missing showcase JSON: {path}"
    proj = Project.load(path)
    assert len(proj.objects) >= 3
    assert len(proj.clips) >= 4
    code = generate_manim_code(proj)
    ast.parse(code)
    assert detect_scene_class(code) == "MainScene"


def test_manim_cli_renders_compiled_linear_showcase_json(tmp_path: Path) -> None:
    proj = Project.load(EXAMPLES_DIR / "linear_transformation_grid.mstudio.json")
    _render_manim_cli(proj, tmp_path, "linear_compiled")
