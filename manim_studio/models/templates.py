"""Built-in starter templates for ManimStudio."""

from __future__ import annotations

from manim_studio.models.project import (
    AnimationClip,
    Project,
    ProjectSettings,
    SceneObject,
)


def create_empty_project() -> Project:
    return Project(
        settings=ProjectSettings(
            name="New Project",
            width=1920,
            height=1080,
            fps=30,
            duration=6.0,
            background_color="#0f111a",
            preview_height=360,
        ),
        objects=[],
        clips=[],
    )


def create_demo_project() -> Project:
    """Rich default project that renders cleanly with Manim without requiring LaTeX."""
    settings = ProjectSettings(
        name="ManimStudio Demo",
        width=1920,
        height=1080,
        fps=30,
        duration=8.0,
        background_color="#0f111a",
        preview_height=360,
        quality_preset="720p30 (Medium)",
    )

    title = SceneObject.create_default(
        "text",
        id="obj_title",
        name="Title",
        index=1,
        x=0.0,
        y=2.85,
        z_index=5,
        color="#f8fafc",
        fill_color="#f8fafc",
        fill_opacity=1.0,
        track_color="#f472b6",
        params={"text": "Manim Studio IDE", "font_size": 52, "font": ""},
    )

    subtitle = SceneObject.create_default(
        "text",
        id="obj_sub",
        name="Subtitle",
        index=2,
        x=0.0,
        y=2.15,
        z_index=4,
        color="#94a3b8",
        fill_color="#94a3b8",
        fill_opacity=1.0,
        track_color="#a78bfa",
        params={"text": "Visual NLE Timeline + Live Manim Canvas", "font_size": 24, "font": ""},
    )

    axes = SceneObject.create_default(
        "axes",
        id="obj_axes",
        name="Axes",
        index=3,
        x=0.0,
        y=-0.65,
        z_index=1,
        color="#475569",
        stroke_width=2.5,
        track_color="#64748b",
        params={
            "x_min": -3.5,
            "x_max": 3.5,
            "x_step": 1.0,
            "y_min": -1.5,
            "y_max": 1.5,
            "y_step": 0.5,
            "x_length": 9.2,
            "y_length": 3.8,
        },
    )

    wave = SceneObject.create_default(
        "function_graph",
        id="obj_wave",
        name="Sine Wave",
        index=4,
        x=0.0,
        y=-0.65,
        z_index=2,
        color="#38bdf8",
        stroke_width=5.0,
        track_color="#38bdf8",
        params={
            "expression": "sin(x)",
            "x_min": -3.5,
            "x_max": 3.5,
            "x_scale": 1.314,
            "y_scale": 1.25,
        },
    )

    circle = SceneObject.create_default(
        "circle",
        id="obj_circle",
        name="Focus Circle",
        index=5,
        x=-3.2,
        y=-0.65,
        z_index=3,
        scale=0.65,
        color="#34d399",
        fill_color="#059669",
        fill_opacity=0.28,
        stroke_width=4.0,
        track_color="#34d399",
        params={"radius": 0.9},
    )

    arrow = SceneObject.create_default(
        "arrow",
        id="obj_arrow",
        name="Pointer Arrow",
        index=6,
        x=3.15,
        y=0.95,
        z_index=6,
        color="#fbbf24",
        fill_color="#fbbf24",
        fill_opacity=1.0,
        stroke_width=4.0,
        track_color="#fbbf24",
        params={"start_x": 0.8, "start_y": 0.6, "end_x": -0.6, "end_y": -0.45, "buff": 0.0},
    )

    clips = [
        AnimationClip.create_default("obj_title", "Write", start_time=0.2, duration=1.2),
        AnimationClip.create_default("obj_sub", "FadeIn", start_time=0.9, duration=0.8),
        AnimationClip.create_default("obj_axes", "Create", start_time=1.0, duration=1.3),
        AnimationClip.create_default("obj_wave", "Create", start_time=1.9, duration=1.6),
        AnimationClip.create_default("obj_circle", "GrowFromCenter", start_time=2.5, duration=0.8),
        AnimationClip.create_default(
            "obj_circle",
            "MoveTo",
            start_time=3.5,
            duration=1.6,
            rate_func="ease_in_out_cubic",
            target_x=2.05,
            target_y=0.42,
        ),
        AnimationClip.create_default(
            "obj_circle",
            "Indicate",
            start_time=5.3,
            duration=0.9,
            color="#fde047",
            scale_factor=1.25,
        ),
        AnimationClip.create_default("obj_arrow", "Create", start_time=4.8, duration=0.8),
        AnimationClip.create_default(
            "obj_arrow",
            "Wiggle",
            start_time=5.9,
            duration=0.9,
            scale_value=1.18,
        ),
    ]

    return Project(
        settings=settings,
        objects=[title, subtitle, axes, wave, circle, arrow],
        clips=clips,
    )


def create_axes_wave_template() -> Project:
    settings = ProjectSettings(
        name="Axes & Cosine Wave",
        duration=6.5,
        background_color="#0b1020",
    )
    axes = SceneObject.create_default(
        "axes",
        id="tpl_axes",
        name="Coordinate Axes",
        index=1,
        x=0.0,
        y=-0.3,
        z_index=1,
        color="#64748b",
        params={
            "x_min": -4.0,
            "x_max": 4.0,
            "x_step": 1.0,
            "y_min": -2.0,
            "y_max": 2.0,
            "y_step": 1.0,
            "x_length": 10.0,
            "y_length": 4.5,
        },
    )
    cos_wave = SceneObject.create_default(
        "function_graph",
        id="tpl_cos",
        name="cos(x)",
        index=2,
        x=0.0,
        y=-0.3,
        z_index=2,
        color="#38bdf8",
        stroke_width=5.0,
        params={"expression": "cos(x)", "x_min": -4.0, "x_max": 4.0, "x_scale": 1.25, "y_scale": 1.12},
    )
    sin_wave = SceneObject.create_default(
        "function_graph",
        id="tpl_sin",
        name="sin(x)",
        index=3,
        x=0.0,
        y=-0.3,
        z_index=3,
        color="#f472b6",
        stroke_width=5.0,
        params={"expression": "sin(x)", "x_min": -4.0, "x_max": 4.0, "x_scale": 1.25, "y_scale": 1.12},
    )
    label = SceneObject.create_default(
        "text",
        id="tpl_lbl",
        name="Label",
        index=4,
        x=0.0,
        y=3.0,
        z_index=4,
        color="#e2e8f0",
        params={"text": "sin(x) & cos(x)", "font_size": 40, "font": ""},
    )
    clips = [
        AnimationClip.create_default("tpl_lbl", "Write", start_time=0.0, duration=0.9),
        AnimationClip.create_default("tpl_axes", "Create", start_time=0.5, duration=1.2),
        AnimationClip.create_default("tpl_cos", "Create", start_time=1.5, duration=1.6),
        AnimationClip.create_default("tpl_sin", "Create", start_time=2.5, duration=1.6),
        AnimationClip.create_default("tpl_cos", "Indicate", start_time=4.4, duration=0.9, color="#38bdf8"),
    ]
    return Project(settings=settings, objects=[axes, cos_wave, sin_wave, label], clips=clips)


def create_geometry_showcase_template() -> Project:
    settings = ProjectSettings(
        name="Geometry Showcase",
        duration=7.0,
        background_color="#0f111a",
    )
    sq = SceneObject.create_default(
        "square",
        id="geo_sq",
        name="Square",
        index=1,
        x=-3.2,
        y=0.0,
        z_index=1,
        color="#34d399",
        fill_color="#059669",
        fill_opacity=0.35,
    )
    star = SceneObject.create_default(
        "star",
        id="geo_star",
        name="Star",
        index=2,
        x=0.0,
        y=0.0,
        z_index=2,
        color="#facc15",
        fill_color="#eab308",
        fill_opacity=0.35,
    )
    poly = SceneObject.create_default(
        "regular_polygon",
        id="geo_poly",
        name="Hexagon",
        index=3,
        x=3.2,
        y=0.0,
        z_index=3,
        color="#f472b6",
        fill_color="#db2777",
        fill_opacity=0.35,
        params={"n": 6, "radius": 1.05},
    )
    clips = [
        AnimationClip.create_default("geo_sq", "Create", start_time=0.2, duration=1.0),
        AnimationClip.create_default("geo_star", "SpinInFromNothing", start_time=0.6, duration=1.1),
        AnimationClip.create_default("geo_poly", "DrawBorderThenFill", start_time=1.0, duration=1.2),
        AnimationClip.create_default("geo_sq", "RotateBy", start_time=2.4, duration=1.2, angle=180.0),
        AnimationClip.create_default("geo_star", "ScaleTo", start_time=2.4, duration=1.2, factor=1.35),
        AnimationClip.create_default("geo_poly", "SetColor", start_time=2.4, duration=1.2, color="#38bdf8"),
        AnimationClip.create_default("geo_star", "Circumscribe", start_time=4.0, duration=1.1, color="#facc15"),
        AnimationClip.create_default("geo_sq", "FadeOut", start_time=5.4, duration=0.8),
        AnimationClip.create_default("geo_poly", "ShrinkToCenter", start_time=5.5, duration=0.8),
    ]
    return Project(settings=settings, objects=[sq, star, poly], clips=clips)


TEMPLATES: dict[str, tuple[str, object]] = {
    "demo": ("ManimStudio Demo", create_demo_project),
    "empty": ("Empty Scene", create_empty_project),
    "axes_wave": ("Axes & Cosine Wave", create_axes_wave_template),
    "geometry": ("Geometry Showcase", create_geometry_showcase_template),
}
