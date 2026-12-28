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


def create_fourier_synthesis_project() -> Project:
    """14s multi-act example building a square wave from odd Fourier harmonics."""
    settings = ProjectSettings(
        name="Fourier Harmonic Synthesis",
        width=1920,
        height=1080,
        fps=30,
        duration=14.0,
        background_color="#0b1020",
        preview_height=360,
        quality_preset="720p30 (Medium)",
    )

    title = SceneObject.create_default(
        "text",
        id="fr_title",
        name="Title",
        index=1,
        x=0.0,
        y=3.15,
        z_index=10,
        color="#f8fafc",
        track_color="#f472b6",
        params={"text": "Fourier Harmonic Synthesis", "font_size": 44, "font": ""},
    )
    subtitle = SceneObject.create_default(
        "text",
        id="fr_sub",
        name="Subtitle",
        index=2,
        x=0.0,
        y=2.55,
        z_index=9,
        color="#94a3b8",
        track_color="#a78bfa",
        params={"text": "Approximating a Square Wave with Odd Sine Harmonics", "font_size": 21, "font": ""},
    )
    axes = SceneObject.create_default(
        "axes",
        id="fr_axes",
        name="Axes",
        index=3,
        x=-0.5,
        y=-0.35,
        z_index=1,
        color="#475569",
        stroke_width=2.4,
        track_color="#64748b",
        params={
            "x_min": -3.14,
            "x_max": 3.14,
            "x_step": 1.57,
            "y_min": -1.6,
            "y_max": 1.6,
            "y_step": 0.5,
            "x_length": 8.4,
            "y_length": 3.9,
        },
    )

    h1 = SceneObject.create_default(
        "function_graph",
        id="fr_h1",
        name="Harmonic 1 sin(x)",
        index=4,
        x=-0.5,
        y=-0.35,
        z_index=2,
        color="#38bdf8",
        stroke_width=3.6,
        track_color="#38bdf8",
        params={"expression": "sin(x)", "x_min": -3.14, "x_max": 3.14, "x_scale": 1.337, "y_scale": 1.22},
    )
    h3 = SceneObject.create_default(
        "function_graph",
        id="fr_h3",
        name="Harmonic 3 sin(3x)/3",
        index=5,
        x=-0.5,
        y=-0.35,
        z_index=3,
        color="#34d399",
        stroke_width=3.2,
        track_color="#34d399",
        params={"expression": "sin(3*x)/3", "x_min": -3.14, "x_max": 3.14, "x_scale": 1.337, "y_scale": 1.22},
    )
    h5 = SceneObject.create_default(
        "function_graph",
        id="fr_h5",
        name="Harmonic 5 sin(5x)/5",
        index=6,
        x=-0.5,
        y=-0.35,
        z_index=4,
        color="#fbbf24",
        stroke_width=2.8,
        track_color="#fbbf24",
        params={"expression": "sin(5*x)/5", "x_min": -3.14, "x_max": 3.14, "x_scale": 1.337, "y_scale": 1.22},
    )
    hsum = SceneObject.create_default(
        "function_graph",
        id="fr_sum",
        name="Partial Sum S3",
        index=7,
        x=-0.5,
        y=-0.35,
        z_index=6,
        color="#f472b6",
        stroke_width=5.2,
        track_color="#f472b6",
        params={
            "expression": "sin(x) + sin(3*x)/3 + sin(5*x)/5",
            "x_min": -3.14,
            "x_max": 3.14,
            "x_scale": 1.337,
            "y_scale": 1.22,
        },
    )

    # Legend items on right column
    leg_d1 = SceneObject.create_default(
        "dot", id="fr_ld1", name="Legend Dot 1", index=8, x=4.35, y=0.65, z_index=8,
        color="#38bdf8", track_color="#38bdf8", params={"radius": 0.11},
    )
    leg_t1 = SceneObject.create_default(
        "text", id="fr_lt1", name="Legend sin(x)", index=9, x=5.35, y=0.65, z_index=8,
        color="#38bdf8", track_color="#38bdf8", params={"text": "sin(x)", "font_size": 19, "font": ""},
    )
    leg_d3 = SceneObject.create_default(
        "dot", id="fr_ld3", name="Legend Dot 3", index=10, x=4.35, y=0.05, z_index=8,
        color="#34d399", track_color="#34d399", params={"radius": 0.11},
    )
    leg_t3 = SceneObject.create_default(
        "text", id="fr_lt3", name="Legend sin(3x)/3", index=11, x=5.55, y=0.05, z_index=8,
        color="#34d399", track_color="#34d399", params={"text": "sin(3x)/3", "font_size": 19, "font": ""},
    )
    leg_d5 = SceneObject.create_default(
        "dot", id="fr_ld5", name="Legend Dot 5", index=12, x=4.35, y=-0.55, z_index=8,
        color="#fbbf24", track_color="#fbbf24", params={"radius": 0.11},
    )
    leg_t5 = SceneObject.create_default(
        "text", id="fr_lt5", name="Legend sin(5x)/5", index=13, x=5.55, y=-0.55, z_index=8,
        color="#fbbf24", track_color="#fbbf24", params={"text": "sin(5x)/5", "font_size": 19, "font": ""},
    )
    leg_sum = SceneObject.create_default(
        "text", id="fr_lts", name="Legend Sum", index=14, x=5.25, y=-1.3, z_index=8,
        color="#f472b6", track_color="#f472b6", params={"text": "Sum: 1 + 3 + 5", "font_size": 21, "font": ""},
    )

    gibbs_ring = SceneObject.create_default(
        "circle",
        id="fr_gibbs",
        name="Gibbs Focus",
        index=15,
        x=-0.5,
        y=-0.35,
        z_index=7,
        scale=0.52,
        color="#fde047",
        fill_color="#eab308",
        fill_opacity=0.14,
        stroke_width=3.2,
        track_color="#fde047",
        params={"radius": 0.9},
    )
    gibbs_arrow = SceneObject.create_default(
        "arrow",
        id="fr_arrow",
        name="Gibbs Arrow",
        index=16,
        x=0.85,
        y=1.65,
        z_index=8,
        color="#fde047",
        stroke_width=3.6,
        track_color="#fde047",
        params={"start_x": 0.9, "start_y": 0.55, "end_x": -0.35, "end_y": -0.35, "buff": 0.0},
    )
    badge = SceneObject.create_default(
        "rounded_rectangle",
        id="fr_badge",
        name="Finale Badge",
        index=17,
        x=0.0,
        y=-3.05,
        z_index=5,
        color="#f472b6",
        fill_color="#4a1d4a",
        fill_opacity=0.55,
        stroke_width=2.8,
        track_color="#f472b6",
        params={"width": 6.4, "height": 0.72, "corner_radius": 0.18},
    )
    badge_txt = SceneObject.create_default(
        "text",
        id="fr_btxt",
        name="Badge Label",
        index=18,
        x=0.0,
        y=-3.05,
        z_index=9,
        color="#fdf2f8",
        track_color="#f472b6",
        params={"text": "Gibbs Phenomenon Near Discontinuities", "font_size": 21, "font": ""},
    )

    clips = [
        # Act 1: Intro & Axes
        AnimationClip.create_default("fr_title", "Write", start_time=0.2, duration=1.1),
        AnimationClip.create_default("fr_sub", "FadeIn", start_time=0.8, duration=0.8),
        AnimationClip.create_default("fr_axes", "Create", start_time=1.0, duration=1.2),
        # Act 2: Odd Harmonics staggered with legend
        AnimationClip.create_default("fr_h1", "Create", start_time=2.2, duration=1.3),
        AnimationClip.create_default("fr_ld1", "GrowFromCenter", start_time=2.4, duration=0.5),
        AnimationClip.create_default("fr_lt1", "FadeIn", start_time=2.6, duration=0.5),
        AnimationClip.create_default("fr_h3", "Create", start_time=3.6, duration=1.3),
        AnimationClip.create_default("fr_ld3", "GrowFromCenter", start_time=3.8, duration=0.5),
        AnimationClip.create_default("fr_lt3", "FadeIn", start_time=4.0, duration=0.5),
        AnimationClip.create_default("fr_h5", "Create", start_time=5.0, duration=1.3),
        AnimationClip.create_default("fr_ld5", "GrowFromCenter", start_time=5.2, duration=0.5),
        AnimationClip.create_default("fr_lt5", "FadeIn", start_time=5.4, duration=0.5),
        AnimationClip.create_default("fr_h1", "Indicate", start_time=6.4, duration=0.7, color="#7dd3fc", scale_factor=1.05),
        AnimationClip.create_default("fr_h3", "Indicate", start_time=6.8, duration=0.7, color="#6ee7b7", scale_factor=1.05),
        AnimationClip.create_default("fr_h5", "Indicate", start_time=7.2, duration=0.7, color="#fde68a", scale_factor=1.05),
        # Act 3: Synthesize Square Wave Sum
        AnimationClip.create_default("fr_sum", "Create", start_time=7.8, duration=1.8),
        AnimationClip.create_default("fr_lts", "Write", start_time=8.2, duration=0.9),
        AnimationClip.create_default("fr_sum", "Flash", start_time=9.7, duration=0.7, color="#f472b6"),
        # Act 4: Highlight Gibbs overshoot near edge
        AnimationClip.create_default("fr_gibbs", "GrowFromCenter", start_time=10.1, duration=0.6),
        AnimationClip.create_default(
            "fr_gibbs",
            "MoveTo",
            start_time=10.8,
            duration=1.1,
            rate_func="ease_in_out_cubic",
            target_x=-0.02,
            target_y=0.75,
        ),
        AnimationClip.create_default("fr_arrow", "Create", start_time=11.0, duration=0.7),
        AnimationClip.create_default("fr_arrow", "Wiggle", start_time=11.9, duration=0.8, scale_value=1.15),
        AnimationClip.create_default("fr_badge", "DrawBorderThenFill", start_time=11.4, duration=0.9),
        AnimationClip.create_default("fr_btxt", "Write", start_time=11.8, duration=0.9),
        AnimationClip.create_default("fr_gibbs", "Circumscribe", start_time=12.6, duration=0.9, color="#fde047"),
        AnimationClip.create_default("fr_lts", "Indicate", start_time=12.9, duration=0.8, color="#f472b6", scale_factor=1.15),
    ]

    objects = [
        axes, h1, h3, h5, badge, hsum, gibbs_ring,
        leg_d1, leg_t1, leg_d3, leg_t3, leg_d5, leg_t5, leg_sum,
        gibbs_arrow, subtitle, badge_txt, title,
    ]
    return Project(settings=settings, objects=objects, clips=clips)


def create_orbital_mechanics_project() -> Project:
    """14s stylized Hohmann orbital transfer mission sequence."""
    settings = ProjectSettings(
        name="Solar Orbital Mechanics",
        width=1920,
        height=1080,
        fps=30,
        duration=14.0,
        background_color="#070a14",
        preview_height=360,
        quality_preset="720p30 (Medium)",
    )

    title = SceneObject.create_default(
        "text", id="orb_title", name="Mission Title", index=1,
        x=-3.55, y=3.15, z_index=12, color="#f8fafc", track_color="#38bdf8",
        params={"text": "Hohmann Transfer Orbit", "font_size": 36, "font": ""},
    )
    subtitle = SceneObject.create_default(
        "text", id="orb_sub", name="Mission Sub", index=2,
        x=-3.55, y=2.62, z_index=11, color="#94a3b8", track_color="#94a3b8",
        params={"text": "Earth → Mars Fuel-Optimal Window", "font_size": 19, "font": ""},
    )

    corona = SceneObject.create_default(
        "annulus", id="orb_corona", name="Sun Corona", index=3,
        x=0.0, y=-0.1, z_index=1, color="#f59e0b", fill_color="#f59e0b", fill_opacity=0.22,
        stroke_width=2.0, track_color="#fbbf24",
        params={"inner_radius": 0.56, "outer_radius": 0.92},
    )
    flare = SceneObject.create_default(
        "star", id="orb_flare", name="Solar Flare", index=4,
        x=0.0, y=-0.1, z_index=2, color="#fde047", fill_color="#f59e0b", fill_opacity=0.35,
        stroke_width=1.8, track_color="#fde047",
        params={"n": 10, "outer_radius": 0.96, "inner_radius": 0.62},
    )
    sun = SceneObject.create_default(
        "circle", id="orb_sun", name="Sun Core", index=5,
        x=0.0, y=-0.1, z_index=3, color="#fde047", fill_color="#f97316", fill_opacity=0.92,
        stroke_width=3.0, track_color="#fb923c",
        params={"radius": 0.55},
    )

    inner_orbit = SceneObject.create_default(
        "circle", id="orb_in", name="Earth Orbit", index=6,
        x=0.0, y=-0.1, z_index=1, color="#38bdf8", fill_color="#000000", fill_opacity=0.0,
        stroke_width=2.4, track_color="#38bdf8",
        params={"radius": 1.85},
    )
    outer_orbit = SceneObject.create_default(
        "circle", id="orb_out", name="Mars Orbit", index=7,
        x=0.0, y=-0.1, z_index=1, color="#f43f5e", fill_color="#000000", fill_opacity=0.0,
        stroke_width=2.4, track_color="#f43f5e",
        params={"radius": 3.05},
    )
    transfer_line = SceneObject.create_default(
        "line", id="orb_ref", name="Transfer Axis", index=8,
        x=0.0, y=-0.1, z_index=0, color="#334155", stroke_width=2.0, track_color="#64748b",
        params={"start_x": -3.15, "start_y": 0.0, "end_x": 3.15, "end_y": 0.0},
    )

    earth = SceneObject.create_default(
        "dot", id="orb_earth", name="Earth", index=9,
        x=1.85, y=-0.1, z_index=6, color="#38bdf8", track_color="#38bdf8",
        params={"radius": 0.19},
    )
    mars = SceneObject.create_default(
        "dot", id="orb_mars", name="Mars", index=10,
        x=-0.35, y=2.93, z_index=6, color="#f43f5e", track_color="#f43f5e",
        params={"radius": 0.17},
    )
    craft = SceneObject.create_default(
        "triangle", id="orb_craft", name="Spacecraft", index=11,
        x=2.12, y=-0.1, z_index=8, scale=0.28, rotation=0.0,
        color="#e2e8f0", fill_color="#34d399", fill_opacity=0.95, stroke_width=2.5,
        track_color="#34d399",
    )

    vel_vec = SceneObject.create_default(
        "arrow", id="orb_vel", name="Delta-V Vector", index=12,
        x=2.15, y=0.58, z_index=9, color="#34d399", stroke_width=3.8, track_color="#34d399",
        params={"start_x": 0.0, "start_y": -0.55, "end_x": 0.0, "end_y": 0.65, "buff": 0.0},
    )
    grav_vec = SceneObject.create_default(
        "arrow", id="orb_grav", name="Gravity Vector", index=13,
        x=1.22, y=-0.1, z_index=9, color="#fbbf24", stroke_width=3.2, track_color="#fbbf24",
        params={"start_x": 0.45, "start_y": 0.0, "end_x": -0.45, "end_y": 0.0, "buff": 0.0},
    )

    status_box = SceneObject.create_default(
        "rounded_rectangle", id="orb_card", name="Phase Card", index=14,
        x=4.75, y=2.55, z_index=7, color="#38bdf8", fill_color="#0f172a", fill_opacity=0.82,
        stroke_width=2.2, track_color="#38bdf8",
        params={"width": 3.45, "height": 1.15, "corner_radius": 0.16},
    )
    status_txt = SceneObject.create_default(
        "text", id="orb_ctxt", name="Phase Text", index=15,
        x=4.75, y=2.55, z_index=10, color="#7dd3fc", track_color="#38bdf8",
        params={"text": "Status: Orbit Injection", "font_size": 19, "font": ""},
    )

    clips = [
        # Act 1: Title & Solar Ignition
        AnimationClip.create_default("orb_title", "Write", start_time=0.2, duration=1.0),
        AnimationClip.create_default("orb_sub", "FadeIn", start_time=0.7, duration=0.7),
        AnimationClip.create_default("orb_sun", "GrowFromCenter", start_time=0.4, duration=0.9),
        AnimationClip.create_default("orb_corona", "FadeIn", start_time=0.9, duration=0.8),
        AnimationClip.create_default("orb_flare", "SpinInFromNothing", start_time=1.0, duration=0.9),
        AnimationClip.create_default("orb_flare", "RotateBy", start_time=2.0, duration=10.5, rate_func="linear", angle=300.0),
        # Act 2: Orbits & Planets
        AnimationClip.create_default("orb_ref", "Create", start_time=1.6, duration=0.8),
        AnimationClip.create_default("orb_in", "Create", start_time=1.8, duration=1.2),
        AnimationClip.create_default("orb_out", "Create", start_time=2.2, duration=1.3),
        AnimationClip.create_default("orb_earth", "GrowFromCenter", start_time=2.8, duration=0.6),
        AnimationClip.create_default("orb_mars", "GrowFromCenter", start_time=3.1, duration=0.6),
        # Act 3: Vectors & Transfer Burn
        AnimationClip.create_default("orb_craft", "GrowFromCenter", start_time=3.7, duration=0.6),
        AnimationClip.create_default("orb_grav", "Create", start_time=4.1, duration=0.6),
        AnimationClip.create_default("orb_vel", "Create", start_time=4.4, duration=0.6),
        AnimationClip.create_default("orb_card", "DrawBorderThenFill", start_time=4.2, duration=0.8),
        AnimationClip.create_default("orb_ctxt", "Write", start_time=4.6, duration=0.8),
        AnimationClip.create_default("orb_vel", "Indicate", start_time=5.2, duration=0.7, color="#34d399", scale_factor=1.2),
        AnimationClip.create_default("orb_craft", "Flash", start_time=5.7, duration=0.6, color="#fde047"),
        AnimationClip.create_default("orb_grav", "FadeOut", start_time=5.8, duration=0.5),
        AnimationClip.create_default("orb_vel", "FadeOut", start_time=5.8, duration=0.5),
        # Act 4: Cruise along Transfer Ellipse (3 waypoints) + Mars Orbit Motion
        AnimationClip.create_default(
            "orb_craft", "MoveTo", start_time=6.2, duration=1.8, rate_func="smooth", target_x=1.45, target_y=1.78,
        ),
        AnimationClip.create_default(
            "orb_craft", "RotateBy", start_time=6.2, duration=1.8, rate_func="smooth", angle=52.0,
        ),
        AnimationClip.create_default(
            "orb_earth", "MoveTo", start_time=6.3, duration=2.8, rate_func="linear", target_x=0.42, target_y=1.70,
        ),
        AnimationClip.create_default(
            "orb_mars", "MoveTo", start_time=6.3, duration=5.1, rate_func="linear", target_x=-3.05, target_y=-0.1,
        ),
        AnimationClip.create_default(
            "orb_craft", "MoveTo", start_time=8.0, duration=1.8, rate_func="smooth", target_x=-1.15, target_y=2.12,
        ),
        AnimationClip.create_default(
            "orb_craft", "RotateBy", start_time=8.0, duration=1.8, rate_func="smooth", angle=48.0,
        ),
        AnimationClip.create_default(
            "orb_craft", "MoveTo", start_time=9.8, duration=1.7, rate_func="ease_in_out_cubic", target_x=-2.78, target_y=0.22,
        ),
        AnimationClip.create_default(
            "orb_craft", "RotateBy", start_time=9.8, duration=1.7, rate_func="ease_in_out_cubic", angle=35.0,
        ),
        # Act 5: Mars Capture
        AnimationClip.create_default("orb_mars", "Circumscribe", start_time=11.6, duration=1.0, color="#34d399"),
        AnimationClip.create_default("orb_craft", "SetColor", start_time=11.6, duration=0.8, color="#fbbf24"),
        AnimationClip.create_default("orb_card", "SetColor", start_time=11.8, duration=0.8, color="#34d399"),
        AnimationClip.create_default("orb_ctxt", "Indicate", start_time=12.1, duration=0.9, color="#34d399", scale_factor=1.12),
        AnimationClip.create_default("orb_sun", "Indicate", start_time=12.4, duration=1.0, color="#fde047", scale_factor=1.12),
    ]

    objects = [
        transfer_line, inner_orbit, outer_orbit, corona, flare, sun,
        earth, mars, status_box, craft, vel_vec, grav_vec,
        status_txt, subtitle, title,
    ]
    return Project(settings=settings, objects=objects, clips=clips)


def create_neural_network_project() -> Project:
    """15s forward pass through a 3 -> 4 -> 2 neural network with signal pulses."""
    settings = ProjectSettings(
        name="Neural Network Forward Pass",
        width=1920,
        height=1080,
        fps=30,
        duration=15.0,
        background_color="#0f111a",
        preview_height=360,
        quality_preset="720p30 (Medium)",
    )

    title = SceneObject.create_default(
        "text", id="nn_title", name="Title", index=1,
        x=0.0, y=3.25, z_index=12, color="#f8fafc", track_color="#a78bfa",
        params={"text": "Neural Network — Forward Pass", "font_size": 40, "font": ""},
    )
    h_in = SceneObject.create_default(
        "text", id="nn_hin", name="Header Input", index=2,
        x=-3.8, y=2.35, z_index=10, color="#38bdf8", track_color="#38bdf8",
        params={"text": "INPUT (3)", "font_size": 20, "font": ""},
    )
    h_hid = SceneObject.create_default(
        "text", id="nn_hhid", name="Header Hidden", index=3,
        x=-0.35, y=2.35, z_index=10, color="#a78bfa", track_color="#a78bfa",
        params={"text": "HIDDEN (4)", "font_size": 20, "font": ""},
    )
    h_out = SceneObject.create_default(
        "text", id="nn_hout", name="Header Output", index=4,
        x=2.95, y=2.35, z_index=10, color="#34d399", track_color="#34d399",
        params={"text": "OUTPUT (2)", "font_size": 20, "font": ""},
    )

    # Nodes
    def node(nid: str, name: str, x: float, y: float, col: str, fill: str, idx: int) -> SceneObject:
        return SceneObject.create_default(
            "circle", id=nid, name=name, index=idx,
            x=x, y=y, z_index=5, scale=0.45,
            color=col, fill_color=fill, fill_opacity=0.35, stroke_width=4.0,
            track_color=col, params={"radius": 0.9},
        )

    i1 = node("nn_i1", "Input x1", -3.8, 1.35, "#38bdf8", "#0284c7", 5)
    i2 = node("nn_i2", "Input x2", -3.8, 0.0, "#38bdf8", "#0284c7", 6)
    i3 = node("nn_i3", "Input x3", -3.8, -1.35, "#38bdf8", "#0284c7", 7)

    hd1 = node("nn_h1", "Hidden h1", -0.35, 1.65, "#818cf8", "#4338ca", 8)
    hd2 = node("nn_h2", "Hidden h2", -0.35, 0.55, "#818cf8", "#4338ca", 9)
    hd3 = node("nn_h3", "Hidden h3", -0.35, -0.55, "#818cf8", "#4338ca", 10)
    hd4 = node("nn_h4", "Hidden h4", -0.35, -1.65, "#818cf8", "#4338ca", 11)

    o1 = node("nn_o1", "Output Cat", 2.95, 0.85, "#94a3b8", "#334155", 12)
    o2 = node("nn_o2", "Output Dog", 2.95, -0.85, "#94a3b8", "#334155", 13)

    # Representative synapses (Line objects centered at origin using explicit start/end)
    def syn(sid: str, name: str, sx: float, sy: float, ex: float, ey: float, idx: int) -> SceneObject:
        return SceneObject.create_default(
            "line", id=sid, name=name, index=idx,
            x=(sx + ex) * 0.5, y=(sy + ey) * 0.5, z_index=1,
            color="#334155", stroke_width=2.6, track_color="#64748b",
            params={"start_x": sx, "start_y": sy, "end_x": ex, "end_y": ey},
        )

    s1 = syn("nn_s1", "Syn i1→h1", -3.38, 1.35, -0.77, 1.65, 14)
    s2 = syn("nn_s2", "Syn i1→h2", -3.38, 1.35, -0.77, 0.55, 15)
    s3 = syn("nn_s3", "Syn i2→h2", -3.38, 0.0, -0.77, 0.55, 16)
    s4 = syn("nn_s4", "Syn i2→h3", -3.38, 0.0, -0.77, -0.55, 17)
    s5 = syn("nn_s5", "Syn i3→h4", -3.38, -1.35, -0.77, -1.65, 18)
    s6 = syn("nn_s6", "Syn h1→o1", 0.07, 1.65, 2.53, 0.85, 19)
    s7 = syn("nn_s7", "Syn h2→o1", 0.07, 0.55, 2.53, 0.85, 20)
    s8 = syn("nn_s8", "Syn h3→o2", 0.07, -0.55, 2.53, -0.85, 21)

    # Signal pulse dots
    p1 = SceneObject.create_default(
        "dot", id="nn_p1", name="Pulse A", index=22, x=-3.8, y=1.35, z_index=9,
        color="#fde047", track_color="#fde047", params={"radius": 0.13},
    )
    p2 = SceneObject.create_default(
        "dot", id="nn_p2", name="Pulse B", index=23, x=-3.8, y=0.0, z_index=9,
        color="#38bdf8", track_color="#38bdf8", params={"radius": 0.13},
    )
    p3 = SceneObject.create_default(
        "dot", id="nn_p3", name="Pulse C", index=24, x=-3.8, y=-1.35, z_index=9,
        color="#f472b6", track_color="#f472b6", params={"radius": 0.13},
    )

    # Output prediction card
    pred_card = SceneObject.create_default(
        "rounded_rectangle", id="nn_card", name="Prediction Card", index=25,
        x=5.15, y=0.85, z_index=6, color="#34d399", fill_color="#064e3b", fill_opacity=0.65,
        stroke_width=2.8, track_color="#34d399",
        params={"width": 2.65, "height": 1.05, "corner_radius": 0.16},
    )
    pred_txt = SceneObject.create_default(
        "text", id="nn_ptxt", name="Prediction Label", index=26,
        x=5.15, y=0.85, z_index=11, color="#ecfdf5", track_color="#34d399",
        params={"text": "Class A: 94%", "font_size": 21, "font": ""},
    )

    clips = [
        # Act 1: Title & headers
        AnimationClip.create_default("nn_title", "Write", start_time=0.2, duration=1.0),
        AnimationClip.create_default("nn_hin", "FadeIn", start_time=0.8, duration=0.5),
        AnimationClip.create_default("nn_hhid", "FadeIn", start_time=1.0, duration=0.5),
        AnimationClip.create_default("nn_hout", "FadeIn", start_time=1.2, duration=0.5),
        # Act 2: Build layers staggered
        AnimationClip.create_default("nn_i1", "GrowFromCenter", start_time=1.3, duration=0.5),
        AnimationClip.create_default("nn_i2", "GrowFromCenter", start_time=1.5, duration=0.5),
        AnimationClip.create_default("nn_i3", "GrowFromCenter", start_time=1.7, duration=0.5),
        AnimationClip.create_default("nn_s1", "Create", start_time=2.0, duration=0.7),
        AnimationClip.create_default("nn_s2", "Create", start_time=2.1, duration=0.7),
        AnimationClip.create_default("nn_s3", "Create", start_time=2.2, duration=0.7),
        AnimationClip.create_default("nn_s4", "Create", start_time=2.3, duration=0.7),
        AnimationClip.create_default("nn_s5", "Create", start_time=2.4, duration=0.7),
        AnimationClip.create_default("nn_h1", "GrowFromCenter", start_time=2.5, duration=0.5),
        AnimationClip.create_default("nn_h2", "GrowFromCenter", start_time=2.65, duration=0.5),
        AnimationClip.create_default("nn_h3", "GrowFromCenter", start_time=2.8, duration=0.5),
        AnimationClip.create_default("nn_h4", "GrowFromCenter", start_time=2.95, duration=0.5),
        AnimationClip.create_default("nn_s6", "Create", start_time=3.3, duration=0.7),
        AnimationClip.create_default("nn_s7", "Create", start_time=3.4, duration=0.7),
        AnimationClip.create_default("nn_s8", "Create", start_time=3.5, duration=0.7),
        AnimationClip.create_default("nn_o1", "GrowFromCenter", start_time=3.9, duration=0.5),
        AnimationClip.create_default("nn_o2", "GrowFromCenter", start_time=4.1, duration=0.5),
        # Act 3: Signal Pulses Input -> Hidden
        AnimationClip.create_default("nn_p1", "GrowFromCenter", start_time=4.7, duration=0.4),
        AnimationClip.create_default("nn_p2", "GrowFromCenter", start_time=4.85, duration=0.4),
        AnimationClip.create_default("nn_p3", "GrowFromCenter", start_time=5.0, duration=0.4),
        AnimationClip.create_default("nn_p1", "MoveTo", start_time=5.2, duration=1.5, rate_func="ease_in_out_cubic", target_x=-0.35, target_y=1.65),
        AnimationClip.create_default("nn_p2", "MoveTo", start_time=5.35, duration=1.5, rate_func="ease_in_out_cubic", target_x=-0.35, target_y=0.55),
        AnimationClip.create_default("nn_p3", "MoveTo", start_time=5.5, duration=1.5, rate_func="ease_in_out_cubic", target_x=-0.35, target_y=-1.65),
        # Act 4: Hidden Layer Activation
        AnimationClip.create_default("nn_h1", "SetColor", start_time=6.8, duration=0.6, color="#fde047"),
        AnimationClip.create_default("nn_h2", "SetColor", start_time=6.95, duration=0.6, color="#38bdf8"),
        AnimationClip.create_default("nn_h1", "Indicate", start_time=7.4, duration=0.7, color="#fde047", scale_factor=1.22),
        AnimationClip.create_default("nn_h2", "ScaleTo", start_time=7.55, duration=0.6, factor=1.18),
        # Act 5: Signal Pulses Hidden -> Output
        AnimationClip.create_default("nn_p1", "MoveTo", start_time=8.2, duration=1.5, rate_func="ease_in_out_cubic", target_x=2.95, target_y=0.85),
        AnimationClip.create_default("nn_p2", "MoveTo", start_time=8.4, duration=1.5, rate_func="ease_in_out_cubic", target_x=2.95, target_y=0.85),
        AnimationClip.create_default("nn_p3", "MoveTo", start_time=8.6, duration=1.5, rate_func="ease_in_out_cubic", target_x=2.95, target_y=-0.85),
        # Act 6: Winning Output & Prediction Card
        AnimationClip.create_default("nn_p1", "ShrinkToCenter", start_time=10.1, duration=0.45),
        AnimationClip.create_default("nn_p2", "ShrinkToCenter", start_time=10.2, duration=0.45),
        AnimationClip.create_default("nn_p3", "ShrinkToCenter", start_time=10.3, duration=0.45),
        AnimationClip.create_default("nn_o1", "SetColor", start_time=10.4, duration=0.7, color="#34d399"),
        AnimationClip.create_default("nn_o1", "Flash", start_time=11.0, duration=0.75, color="#34d399"),
        AnimationClip.create_default("nn_o1", "Circumscribe", start_time=11.7, duration=0.95, color="#34d399"),
        AnimationClip.create_default("nn_card", "DrawBorderThenFill", start_time=11.8, duration=0.9),
        AnimationClip.create_default("nn_ptxt", "Write", start_time=12.2, duration=0.9),
        AnimationClip.create_default("nn_card", "Wiggle", start_time=13.2, duration=0.8, scale_value=1.08),
    ]

    objects = [
        s1, s2, s3, s4, s5, s6, s7, s8,
        i1, i2, i3, hd1, hd2, hd3, hd4, o1, o2,
        pred_card, p1, p2, p3,
        h_in, h_hid, h_out, pred_txt, title,
    ]
    return Project(settings=settings, objects=objects, clips=clips)


def create_bubble_sort_project() -> Project:
    """14s visual Bubble Sort of [4, 2, 5, 1, 3] with sliding comparison window and swaps."""
    settings = ProjectSettings(
        name="Sorting Algorithm Visualizer",
        width=1920,
        height=1080,
        fps=30,
        duration=14.0,
        background_color="#0f111a",
        preview_height=360,
        quality_preset="720p30 (Medium)",
    )

    title = SceneObject.create_default(
        "text", id="bs_title", name="Title", index=1,
        x=0.0, y=3.15, z_index=10, color="#f8fafc", track_color="#38bdf8",
        params={"text": "Bubble Sort Visualizer", "font_size": 44, "font": ""},
    )
    subtitle = SceneObject.create_default(
        "text", id="bs_sub", name="Subtitle", index=2,
        x=0.0, y=2.5, z_index=9, color="#94a3b8", track_color="#94a3b8",
        params={"text": "Comparing & Swapping Adjacent Bars: [4, 2, 5, 1, 3]", "font_size": 21, "font": ""},
    )
    baseline = SceneObject.create_default(
        "line", id="bs_base", name="Baseline", index=3,
        x=0.0, y=-2.1, z_index=1, color="#475569", stroke_width=3.5, track_color="#64748b",
        params={"start_x": -5.0, "start_y": 0.0, "end_x": 5.0, "end_y": 0.0},
    )

    # Bar centers aligned so bottoms sit at y = -2.05
    xs = [-3.4, -1.7, 0.0, 1.7, 3.4]
    base_y = -2.05

    def bar(bid: str, name: str, x: float, h: float, col: str, fill: str, idx: int) -> SceneObject:
        return SceneObject.create_default(
            "rectangle", id=bid, name=name, index=idx,
            x=x, y=round(base_y + h * 0.5, 3), z_index=4,
            color=col, fill_color=fill, fill_opacity=0.68, stroke_width=3.2,
            track_color=col, params={"width": 1.15, "height": h},
        )

    b4 = bar("bs_b4", "Bar 4", xs[0], 2.7, "#38bdf8", "#0284c7", 4)
    b2 = bar("bs_b2", "Bar 2", xs[1], 1.45, "#818cf8", "#4f46e5", 5)
    b5 = bar("bs_b5", "Bar 5", xs[2], 3.35, "#f472b6", "#be185d", 6)
    b1 = bar("bs_b1", "Bar 1", xs[3], 0.85, "#fbbf24", "#b45309", 7)
    b3 = bar("bs_b3", "Bar 3", xs[4], 2.05, "#2dd4bf", "#0f766e", 8)

    window = SceneObject.create_default(
        "rounded_rectangle", id="bs_win", name="Compare Window", index=9,
        x=-2.55, y=-0.35, z_index=6,
        color="#fde047", fill_color="#fde047", fill_opacity=0.08, stroke_width=3.0,
        track_color="#fde047", params={"width": 3.25, "height": 3.85, "corner_radius": 0.2},
    )
    swap_arrow = SceneObject.create_default(
        "arrow", id="bs_arr", name="Swap Indicator", index=10,
        x=-2.55, y=1.82, z_index=8, color="#fde047", stroke_width=3.6, track_color="#fde047",
        params={"start_x": -0.7, "start_y": 0.0, "end_x": 0.7, "end_y": 0.0, "buff": 0.0},
    )
    done_badge = SceneObject.create_default(
        "text", id="bs_done", name="Sorted Finale", index=11,
        x=0.0, y=-2.85, z_index=10, color="#34d399", track_color="#34d399",
        params={"text": "Sorted!  [1, 2, 3, 4, 5]", "font_size": 30, "font": ""},
    )

    clips = [
        # Act 1: Setup & Staggered Bars
        AnimationClip.create_default("bs_title", "Write", start_time=0.2, duration=1.0),
        AnimationClip.create_default("bs_sub", "FadeIn", start_time=0.7, duration=0.7),
        AnimationClip.create_default("bs_base", "Create", start_time=0.9, duration=0.8),
        AnimationClip.create_default("bs_b4", "DrawBorderThenFill", start_time=1.3, duration=0.7),
        AnimationClip.create_default("bs_b2", "DrawBorderThenFill", start_time=1.55, duration=0.7),
        AnimationClip.create_default("bs_b5", "DrawBorderThenFill", start_time=1.8, duration=0.7),
        AnimationClip.create_default("bs_b1", "DrawBorderThenFill", start_time=2.05, duration=0.7),
        AnimationClip.create_default("bs_b3", "DrawBorderThenFill", start_time=2.3, duration=0.7),
        # Act 2: Pass 1 swaps
        AnimationClip.create_default("bs_win", "Create", start_time=3.1, duration=0.6),
        AnimationClip.create_default("bs_arr", "FadeIn", start_time=3.4, duration=0.4),
        # Swap 4 <-> 2 -> [2, 4, 5, 1, 3]
        AnimationClip.create_default("bs_b4", "MoveTo", start_time=3.8, duration=0.9, rate_func="ease_in_out_cubic", target_x=xs[1], target_y=b4.y),
        AnimationClip.create_default("bs_b2", "MoveTo", start_time=3.8, duration=0.9, rate_func="ease_in_out_cubic", target_x=xs[0], target_y=b2.y),
        # Slide window right to (5, 1) -> swap 5 <-> 1 -> [2, 4, 1, 5, 3]
        AnimationClip.create_default("bs_win", "MoveTo", start_time=4.85, duration=0.6, target_x=0.85, target_y=-0.35),
        AnimationClip.create_default("bs_arr", "MoveTo", start_time=4.85, duration=0.6, target_x=0.85, target_y=1.82),
        AnimationClip.create_default("bs_b5", "MoveTo", start_time=5.55, duration=0.9, rate_func="ease_in_out_cubic", target_x=xs[3], target_y=b5.y),
        AnimationClip.create_default("bs_b1", "MoveTo", start_time=5.55, duration=0.9, rate_func="ease_in_out_cubic", target_x=xs[2], target_y=b1.y),
        # Slide window right to (5, 3) -> swap 5 <-> 3 -> [2, 4, 1, 3, 5]
        AnimationClip.create_default("bs_win", "MoveTo", start_time=6.6, duration=0.55, target_x=2.55, target_y=-0.35),
        AnimationClip.create_default("bs_arr", "MoveTo", start_time=6.6, duration=0.55, target_x=2.55, target_y=1.82),
        AnimationClip.create_default("bs_b5", "MoveTo", start_time=7.25, duration=0.9, rate_func="ease_in_out_cubic", target_x=xs[4], target_y=b5.y),
        AnimationClip.create_default("bs_b3", "MoveTo", start_time=7.25, duration=0.9, rate_func="ease_in_out_cubic", target_x=xs[3], target_y=b3.y),
        AnimationClip.create_default("bs_b5", "SetColor", start_time=8.2, duration=0.5, color="#34d399"),
        # Act 3: Final cleanup swaps -> [1, 2, 3, 4, 5]
        AnimationClip.create_default("bs_win", "MoveTo", start_time=8.5, duration=0.65, target_x=-0.85, target_y=-0.35),
        AnimationClip.create_default("bs_arr", "MoveTo", start_time=8.5, duration=0.65, target_x=-0.85, target_y=1.82),
        # Swap 4 <-> 1 -> [2, 1, 4, 3, 5]
        AnimationClip.create_default("bs_b4", "MoveTo", start_time=9.2, duration=0.75, rate_func="ease_in_out_cubic", target_x=xs[2], target_y=b4.y),
        AnimationClip.create_default("bs_b1", "MoveTo", start_time=9.2, duration=0.75, rate_func="ease_in_out_cubic", target_x=xs[1], target_y=b1.y),
        # Swap 4 <-> 3 and 2 <-> 1 simultaneously -> [1, 2, 3, 4, 5]
        AnimationClip.create_default("bs_b4", "MoveTo", start_time=10.1, duration=0.85, rate_func="ease_in_out_cubic", target_x=xs[3], target_y=b4.y),
        AnimationClip.create_default("bs_b3", "MoveTo", start_time=10.1, duration=0.85, rate_func="ease_in_out_cubic", target_x=xs[2], target_y=b3.y),
        AnimationClip.create_default("bs_b2", "MoveTo", start_time=10.1, duration=0.85, rate_func="ease_in_out_cubic", target_x=xs[1], target_y=b2.y),
        AnimationClip.create_default("bs_b1", "MoveTo", start_time=10.1, duration=0.85, rate_func="ease_in_out_cubic", target_x=xs[0], target_y=b1.y),
        AnimationClip.create_default("bs_win", "FadeOut", start_time=11.0, duration=0.5),
        AnimationClip.create_default("bs_arr", "FadeOut", start_time=11.0, duration=0.5),
        # Act 4: Sorted cascade finale
        AnimationClip.create_default("bs_b1", "SetColor", start_time=11.2, duration=0.45, color="#34d399"),
        AnimationClip.create_default("bs_b2", "SetColor", start_time=11.4, duration=0.45, color="#34d399"),
        AnimationClip.create_default("bs_b3", "SetColor", start_time=11.6, duration=0.45, color="#34d399"),
        AnimationClip.create_default("bs_b4", "SetColor", start_time=11.8, duration=0.45, color="#34d399"),
        AnimationClip.create_default("bs_done", "Write", start_time=11.9, duration=0.9),
        AnimationClip.create_default("bs_b5", "Flash", start_time=12.6, duration=0.75, color="#34d399"),
        AnimationClip.create_default("bs_done", "Indicate", start_time=12.8, duration=0.8, color="#34d399", scale_factor=1.12),
    ]

    objects = [baseline, b4, b2, b5, b1, b3, window, swap_arrow, subtitle, done_badge, title]
    return Project(settings=settings, objects=objects, clips=clips)


TEMPLATES: dict[str, tuple[str, object]] = {
    "empty": ("Empty Scene", create_empty_project),
    "fourier": ("Fourier Harmonic Synthesis", create_fourier_synthesis_project),
    "orbital": ("Solar Orbital Mechanics", create_orbital_mechanics_project),
    "neural": ("Neural Network Forward Pass", create_neural_network_project),
    "sorting": ("Sorting Algorithm Visualizer", create_bubble_sort_project),
    "demo": ("ManimStudio Demo", create_demo_project),
    "axes_wave": ("Axes & Cosine Wave", create_axes_wave_template),
    "geometry": ("Geometry Showcase", create_geometry_showcase_template),
}

SHOWCASE_EXAMPLES: dict[str, tuple[str, str]] = {
    "fourier_epicycles": ("Fourier Epicycles (Heart DFT)", "fourier_epicycles_heart.mstudio.json"),
    "unit_circle": ("Unit Circle → Sine Wave (3B1B)", "unit_circle_sine_wave.mstudio.json"),
    "linear_transform": ("Linear Transformation Grid", "linear_transformation_grid.mstudio.json"),
    "riemann_sum": ("Riemann Sum Convergence", "riemann_integral_convergence.mstudio.json"),
    "lorenz": ("Lorenz Strange Attractor", "lorenz_butterfly.mstudio.json"),
}
