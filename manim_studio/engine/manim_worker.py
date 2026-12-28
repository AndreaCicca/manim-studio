"""Persistent headless Manim rendering worker process.

Protocol (framed over isolated stdout fd, with Manim/Rich logs routed to stderr):
  Request (one JSON line on stdin):
    {"request_id": int, "project": dict, "time": float, "pixel_width": int, "pixel_height": int}
  Response (one JSON line on proto_out followed by exact `byte_len` raw RGBA uint8 bytes):
    {"request_id": int, "ok": bool, "width": int, "height": int, "byte_len": int,
     "bboxes": {obj_id: {left, right, top, bottom, cx, cy, visible}},
     "warnings": [str], "error": str|null}\n<RGBA bytes>
"""

from __future__ import annotations

import math
import os
import sys
import traceback
from typing import Any

# --- CRITICAL: isolate binary protocol stdout BEFORE importing manim/rich ---
_PROTO_FD = os.dup(1)
_PROTO_OUT = os.fdopen(_PROTO_FD, "wb", buffering=0)
os.dup2(2, 1)
sys.stdout = sys.stderr

import numpy as np  # noqa: E402
import orjson  # noqa: E402
from manim import (  # noqa: E402
    DEGREES,
    Annulus,
    Arc,
    Arrow,
    Axes,
    Camera,
    Circle,
    Circumscribe,
    Create,
    DashedLine,
    Dot,
    DrawBorderThenFill,
    FadeIn,
    FadeOut,
    Flash,
    FunctionGraph,
    GrowFromCenter,
    Indicate,
    Line,
    MathTex,
    NumberPlane,
    Polygon,
    Rectangle,
    RegularPolygon,
    ReplacementTransform,
    Rotate,
    RoundedRectangle,
    ShrinkToCenter,
    SpinInFromNothing,
    Square,
    Star,
    Text,
    Transform,
    Triangle,
    Uncreate,
    VGroup,
    VMobject,
    Wiggle,
    Write,
    config as manim_config,
    rate_functions,
)
from manim.animation.animation import prepare_animation  # noqa: E402

from manim_studio.models.fourier_math import (  # noqa: E402
    compute_fourier_components,
    eval_epicycle_curve,
)
from manim_studio.models.project import AnimationClip, Project, SceneObject  # noqa: E402

# Avoid polluting cwd with preview logs or media unless MathTex compiles tex.
manim_config.verbosity = "ERROR"
manim_config.progress_bar = "none"

# Cache expensive template mobjects (Text / MathTex / Axes) keyed by params signature.
_TEMPLATE_CACHE: dict[str, tuple[Any, str | None]] = {}
_FOURIER_CACHE: dict[tuple[str, int, float], tuple[list[tuple[int, complex, float]], np.ndarray]] = {}


def _get_fourier_data(obj: SceneObject) -> tuple[list[tuple[int, complex, float]], np.ndarray]:
    p = obj.params
    shape = str(p.get("shape", "heart"))
    harmonics = max(1, int(p.get("harmonics", 15)))
    radius_scale = float(p.get("radius_scale", 0.145))
    key = (shape, harmonics, round(radius_scale, 4))
    if key not in _FOURIER_CACHE:
        _FOURIER_CACHE[key] = compute_fourier_components(shape, harmonics, radius_scale)
    return _FOURIER_CACHE[key]


def _build_fourier_epicycles_mob(
    obj: SceneObject,
    phase_rad: float,
    show_epicycles: bool = True,
    override_color: str | None = None,
) -> Any:
    """Build exact live Fourier epicycles group (nested circles + vectors + tip + traced curve)."""
    components, dense_pts = _get_fourier_data(obj)
    p = obj.params
    origin = np.array([obj.x, obj.y, 0.0], dtype=float)
    sc = max(0.05, float(obj.scale))
    curve_color = override_color or obj.color
    c1 = str(p.get("circle_color", "#38bdf8"))
    c2 = str(p.get("alt_circle_color", "#818cf8"))
    vec_col = str(p.get("vector_color", "#e2e8f0"))
    tip_col = str(p.get("tip_color", "#fb7185"))
    ref_col = str(p.get("ref_color", "#1e293b"))
    show_ref = bool(p.get("show_ref", True))

    group = VGroup()

    if show_ref:
        ref = VMobject(stroke_color=ref_col, stroke_width=2.0)
        ref.set_points_smoothly(dense_pts * sc + origin)
        group.add(ref)

    # Traced curve from 0 to phase_rad ending EXACTLY at tip of final phasor
    clamped = max(0.0, min(2.0 * np.pi, float(phase_rad)))
    if clamped >= 2.0 * np.pi - 1e-4:
        traced = VMobject(stroke_color=curve_color, stroke_width=obj.stroke_width)
        traced.set_points_smoothly(dense_pts * sc + origin)
        group.add(traced)
    elif clamped > 0.02:
        n_pts = max(8, int(round(150 * clamped / (2.0 * np.pi))))
        ts = np.linspace(0.0, clamped, n_pts, endpoint=True)
        pts = eval_epicycle_curve(components, ts) * sc + origin
        traced = VMobject(stroke_color=curve_color, stroke_width=obj.stroke_width)
        traced.set_points_smoothly(pts)
        group.add(traced)

    if show_epicycles:
        pos = origin.copy()
        for idx, (freq, coeff, amp) in enumerate(components):
            val = coeff * np.exp(1j * freq * clamped)
            nxt = pos + np.array([val.real, val.imag, 0.0], dtype=float) * sc
            circ_col = c1 if idx % 2 == 0 else c2
            circ = Circle(radius=max(0.005, amp * sc), stroke_color=circ_col, stroke_width=1.4, stroke_opacity=0.52)
            circ.move_to(pos)
            vec = Line(pos, nxt, color=vec_col, stroke_width=1.8, stroke_opacity=0.9)
            group.add(circ, vec)
            pos = nxt
        glow = Dot(pos, radius=0.18 * sc, color=tip_col, fill_opacity=0.28)
        dot = Dot(pos, radius=0.075 * sc, color=tip_col)
        group.add(glow, dot)

    group.set_z_index(obj.z_index)
    if abs(obj.opacity - 1.0) > 1e-4:
        group.set_opacity(max(0.0, min(1.0, obj.opacity)))
    return group

_SAFE_MATH_ENV: dict[str, Any] = {
    "__builtins__": {},
    "np": np,
    "math": math,
    "sin": np.sin,
    "cos": np.cos,
    "tan": np.tan,
    "exp": np.exp,
    "log": np.log,
    "sqrt": np.sqrt,
    "abs": np.abs,
    "pi": np.pi,
    "e": np.e,
}


def _safe_func(expr: str, y_scale: float):
    expr = (expr or "sin(x)").strip()
    try:
        code = compile(expr, "<graph>", "eval")
    except SyntaxError:
        return lambda x: np.sin(x) * y_scale

    def fn(x: float) -> float:
        try:
            env = dict(_SAFE_MATH_ENV)
            env["x"] = x
            val = eval(code, env)  # noqa: S307
            f = float(val) * y_scale
            if not math.isfinite(f):
                return 0.0
            return max(-20.0, min(20.0, f))
        except Exception:
            return 0.0

    return fn


def _build_base_mobject(obj: SceneObject) -> tuple[Any, str | None]:
    """Construct or clone a mobject for SceneObject, returning (mobject, warning_or_none)."""
    p = obj.params
    kind = obj.kind
    warning: str | None = None

    if kind == "text":
        txt = str(p.get("text", "Text")) or " "
        fs = float(p.get("font_size", 48))
        font = str(p.get("font", "")).strip()
        key = f"text:{orjson.dumps([txt, fs, font]).decode('utf-8')}"
        if key not in _TEMPLATE_CACHE:
            kwargs: dict[str, Any] = {"font_size": fs}
            if font:
                kwargs["font"] = font
            try:
                _TEMPLATE_CACHE[key] = (Text(txt, **kwargs), None)
            except Exception as exc:
                _TEMPLATE_CACHE[key] = (Text(txt, font_size=fs), f"Font fallback: {exc}")
        tmpl, warning = _TEMPLATE_CACHE[key]
        mob = tmpl.copy()
        mob.set_color(obj.color)

    elif kind == "mathtex":
        tex = str(p.get("latex", r"e^{i\pi} + 1 = 0")).strip() or "x"
        fs = float(p.get("font_size", 52))
        key = f"mathtex:{orjson.dumps([tex, fs]).decode('utf-8')}"
        if key not in _TEMPLATE_CACHE:
            try:
                _TEMPLATE_CACHE[key] = (MathTex(tex, font_size=fs), None)
            except Exception as exc:
                # Graceful fallback so missing LaTeX packages (e.g. standalone.cls) never break the canvas.
                short_err = str(exc).splitlines()[0][:120]
                fallback = Text(tex, font_size=max(20.0, fs * 0.72), slant="ITALIC")
                _TEMPLATE_CACHE[key] = (
                    fallback,
                    f"MathTex fallback to Text (LaTeX error: {short_err})",
                )
        tmpl, warning = _TEMPLATE_CACHE[key]
        mob = tmpl.copy()
        mob.set_color(obj.color)

    elif kind == "circle":
        mob = Circle(radius=max(0.05, float(p.get("radius", 1.0))))
        mob.set_stroke(color=obj.color, width=obj.stroke_width)
        mob.set_fill(color=obj.fill_color, opacity=obj.fill_opacity)

    elif kind == "square":
        mob = Square(side_length=max(0.05, float(p.get("side_length", 1.8))))
        mob.set_stroke(color=obj.color, width=obj.stroke_width)
        mob.set_fill(color=obj.fill_color, opacity=obj.fill_opacity)

    elif kind == "rectangle":
        mob = Rectangle(
            width=max(0.05, float(p.get("width", 2.6))),
            height=max(0.05, float(p.get("height", 1.5))),
        )
        mob.set_stroke(color=obj.color, width=obj.stroke_width)
        mob.set_fill(color=obj.fill_color, opacity=obj.fill_opacity)

    elif kind == "rounded_rectangle":
        mob = RoundedRectangle(
            width=max(0.05, float(p.get("width", 2.8))),
            height=max(0.05, float(p.get("height", 1.4))),
            corner_radius=max(0.0, float(p.get("corner_radius", 0.25))),
        )
        mob.set_stroke(color=obj.color, width=obj.stroke_width)
        mob.set_fill(color=obj.fill_color, opacity=obj.fill_opacity)

    elif kind == "triangle":
        mob = Triangle()
        mob.set_stroke(color=obj.color, width=obj.stroke_width)
        mob.set_fill(color=obj.fill_color, opacity=obj.fill_opacity)

    elif kind == "regular_polygon":
        mob = RegularPolygon(
            n=max(3, int(p.get("n", 6))),
            radius=max(0.05, float(p.get("radius", 1.1))),
        )
        mob.set_stroke(color=obj.color, width=obj.stroke_width)
        mob.set_fill(color=obj.fill_color, opacity=obj.fill_opacity)

    elif kind == "star":
        outer_r = max(0.1, float(p.get("outer_radius", 1.1)))
        inner_r = max(0.05, min(outer_r * 0.95, float(p.get("inner_radius", 0.5))))
        mob = Star(
            n=max(3, int(p.get("n", 5))),
            outer_radius=outer_r,
            inner_radius=inner_r,
        )
        mob.set_stroke(color=obj.color, width=obj.stroke_width)
        mob.set_fill(color=obj.fill_color, opacity=obj.fill_opacity)

    elif kind == "annulus":
        outer_r = max(0.1, float(p.get("outer_radius", 1.1)))
        inner_r = max(0.02, min(outer_r * 0.95, float(p.get("inner_radius", 0.6))))
        mob = Annulus(inner_radius=inner_r, outer_radius=outer_r)
        mob.set_stroke(color=obj.color, width=obj.stroke_width)
        mob.set_fill(color=obj.fill_color, opacity=obj.fill_opacity)

    elif kind == "dot":
        mob = Dot(radius=max(0.02, float(p.get("radius", 0.14))), color=obj.color)

    elif kind == "line":
        sx = float(p.get("start_x", -1.5))
        sy = float(p.get("start_y", -0.5))
        ex = float(p.get("end_x", 1.5))
        ey = float(p.get("end_y", 0.5))
        mob = Line([sx, sy, 0.0], [ex, ey, 0.0])
        mob.set_stroke(color=obj.color, width=obj.stroke_width)

    elif kind == "arrow":
        sx = float(p.get("start_x", -1.4))
        sy = float(p.get("start_y", 0.0))
        ex = float(p.get("end_x", 1.4))
        ey = float(p.get("end_y", 0.0))
        buff = float(p.get("buff", 0.0))
        mob = Arrow([sx, sy, 0.0], [ex, ey, 0.0], buff=buff)
        mob.set_stroke(color=obj.color, width=obj.stroke_width)
        mob.set_color(obj.color)

    elif kind == "axes":
        x_min = float(p.get("x_min", -3.0))
        x_max = float(p.get("x_max", 3.0))
        if x_max <= x_min:
            x_max = x_min + 1.0
        x_step = max(0.1, float(p.get("x_step", 1.0)))
        y_min = float(p.get("y_min", -2.0))
        y_max = float(p.get("y_max", 2.0))
        if y_max <= y_min:
            y_max = y_min + 1.0
        y_step = max(0.1, float(p.get("y_step", 1.0)))
        x_len = max(1.0, float(p.get("x_length", 7.0)))
        y_len = max(1.0, float(p.get("y_length", 4.0)))
        mob = Axes(
            x_range=[x_min, x_max, x_step],
            y_range=[y_min, y_max, y_step],
            x_length=x_len,
            y_length=y_len,
            tips=True,
        )
        mob.set_stroke(color=obj.color, width=obj.stroke_width)

    elif kind == "function_graph":
        expr = str(p.get("expression", "sin(x)"))
        x_min = float(p.get("x_min", -3.14))
        x_max = float(p.get("x_max", 3.14))
        if x_max <= x_min:
            x_max = x_min + 1.0
        x_scale = max(0.05, float(p.get("x_scale", 1.0)))
        y_scale = float(p.get("y_scale", 1.0))
        fn = _safe_func(expr, y_scale)
        step = max(0.02, (x_max - x_min) / 140.0)
        mob = FunctionGraph(fn, x_range=[x_min, x_max, step])
        mob.stretch(x_scale, 0)
        mob.set_stroke(color=obj.color, width=obj.stroke_width)

    elif kind == "polygon":
        raw_verts = p.get("vertices") or [[-1.0, -0.7], [1.0, -0.7], [0.6, 0.9], [-0.8, 0.7]]
        pts3 = [[float(v[0]), float(v[1]), 0.0] for v in raw_verts]
        if len(pts3) < 3:
            pts3 = [[-1.0, -0.7, 0.0], [1.0, -0.7, 0.0], [0.0, 0.9, 0.0]]
        mob = Polygon(*pts3)
        mob.set_stroke(color=obj.color, width=obj.stroke_width)
        mob.set_fill(color=obj.fill_color, opacity=obj.fill_opacity)

    elif kind == "arc":
        mob = Arc(
            radius=max(0.05, float(p.get("radius", 1.0))),
            start_angle=float(p.get("start_angle", 0.0)) * DEGREES,
            angle=float(p.get("angle", 120.0)) * DEGREES,
        )
        mob.set_stroke(color=obj.color, width=obj.stroke_width)

    elif kind == "dashed_line":
        sx = float(p.get("start_x", -1.5))
        sy = float(p.get("start_y", 0.0))
        ex = float(p.get("end_x", 1.5))
        ey = float(p.get("end_y", 0.0))
        dl = max(0.02, float(p.get("dash_length", 0.14)))
        mob = DashedLine([sx, sy, 0.0], [ex, ey, 0.0], dash_length=dl)
        mob.set_stroke(color=obj.color, width=obj.stroke_width)

    elif kind == "number_plane":
        x_min = float(p.get("x_min", -7.0))
        x_max = float(p.get("x_max", 7.0))
        if x_max <= x_min:
            x_max = x_min + 2.0
        x_step = max(0.1, float(p.get("x_step", 1.0)))
        y_min = float(p.get("y_min", -4.0))
        y_max = float(p.get("y_max", 4.0))
        if y_max <= y_min:
            y_max = y_min + 2.0
        y_step = max(0.1, float(p.get("y_step", 1.0)))
        x_len = max(1.0, float(p.get("x_length", x_max - x_min)))
        y_len = max(1.0, float(p.get("y_length", y_max - y_min)))
        faded_ratio = max(0, int(p.get("faded_line_ratio", 2)))
        mob = NumberPlane(
            x_range=[x_min, x_max, x_step],
            y_range=[y_min, y_max, y_step],
            x_length=x_len,
            y_length=y_len,
            faded_line_ratio=faded_ratio,
            background_line_style={
                "stroke_color": obj.color,
                "stroke_width": obj.stroke_width,
                "stroke_opacity": 0.65,
            },
            faded_line_style={
                "stroke_color": obj.color,
                "stroke_width": max(0.6, obj.stroke_width * 0.5),
                "stroke_opacity": 0.22,
            },
            axis_config={
                "stroke_color": "#94a3b8",
                "stroke_width": max(1.5, obj.stroke_width),
            },
        )

    elif kind == "bezier_path":
        subpaths = p.get("subpaths") or [[[-1.5, 0.0], [-0.5, 1.2], [0.5, -1.2], [1.5, 0.0]]]
        substyles = p.get("substyles") or []
        vms: list[VMobject] = []
        for idx, sp in enumerate(subpaths):
            if not sp or len(sp) < 2:
                continue
            pts = np.array([[float(pt[0]), float(pt[1]), 0.0] for pt in sp], dtype=float)
            # Ensure point count fits cubic Bezier (4k) when possible, otherwise smooth
            vm = VMobject()
            if len(pts) >= 4 and len(pts) % 4 == 0:
                vm.set_points(pts)
            else:
                vm.set_points_smoothly(pts)
            st = substyles[idx] if idx < len(substyles) and isinstance(substyles[idx], dict) else {}
            sc = str(st.get("stroke_color", obj.color))
            sw = float(st.get("stroke_width", obj.stroke_width))
            so = float(st.get("stroke_opacity", 1.0))
            fc = str(st.get("fill_color", obj.fill_color))
            fo = float(st.get("fill_opacity", obj.fill_opacity))
            vm.set_stroke(color=sc, width=sw, opacity=so)
            vm.set_fill(color=fc, opacity=fo)
            vms.append(vm)
        if not vms:
            mob = VMobject()
        elif len(vms) == 1:
            mob = vms[0]
        else:
            mob = VGroup(*vms)

    elif kind == "fourier_epicycles":
        # Base static template = completed curve (for bbox & post-Create state)
        return _build_fourier_epicycles_mob(obj, phase_rad=2.0 * np.pi, show_epicycles=False), warning

    else:
        mob = Circle(radius=1.0)
        mob.set_stroke(color=obj.color, width=obj.stroke_width)
        mob.set_fill(color=obj.fill_color, opacity=obj.fill_opacity)

    # Apply base transforms
    if abs(obj.scale - 1.0) > 1e-5:
        mob.scale(max(0.02, obj.scale))
    if abs(obj.rotation) > 1e-5:
        mob.rotate(obj.rotation * DEGREES)
    mob.move_to([obj.x, obj.y, 0.0])
    mob.set_z_index(obj.z_index)
    if abs(obj.opacity - 1.0) > 1e-4:
        mob.set_opacity(max(0.0, min(1.0, obj.opacity)))

    # Keep cache bounded
    if len(_TEMPLATE_CACHE) > 128:
        first_key = next(iter(_TEMPLATE_CACHE))
        _TEMPLATE_CACHE.pop(first_key, None)

    return mob, warning


def _get_rate_func(name: str):
    return getattr(rate_functions, name, rate_functions.smooth)


def _build_animation(clip: AnimationClip, mob: Any, target_mob: Any = None):
    t = clip.anim_type
    p = clip.params
    rf = _get_rate_func(clip.rate_func)
    rt = max(0.05, float(clip.duration))

    if t == "Create":
        raw = Create(mob, run_time=rt, rate_func=rf)
    elif t == "FadeIn":
        sx = float(p.get("shift_x", 0.0))
        sy = float(p.get("shift_y", 0.0))
        if abs(sx) > 1e-4 or abs(sy) > 1e-4:
            raw = FadeIn(mob, shift=np.array([sx, sy, 0.0], dtype=float), run_time=rt, rate_func=rf)
        else:
            raw = FadeIn(mob, run_time=rt, rate_func=rf)
    elif t == "Write":
        raw = Write(mob, run_time=rt, rate_func=rf)
    elif t == "GrowFromCenter":
        raw = GrowFromCenter(mob, run_time=rt, rate_func=rf)
    elif t == "DrawBorderThenFill":
        raw = DrawBorderThenFill(mob, run_time=rt, rate_func=rf)
    elif t == "SpinInFromNothing":
        raw = SpinInFromNothing(mob, run_time=rt, rate_func=rf)
    elif t == "Uncreate":
        raw = Uncreate(mob, run_time=rt, rate_func=rf)
    elif t == "FadeOut":
        sx = float(p.get("shift_x", 0.0))
        sy = float(p.get("shift_y", 0.0))
        if abs(sx) > 1e-4 or abs(sy) > 1e-4:
            raw = FadeOut(mob, shift=np.array([sx, sy, 0.0], dtype=float), run_time=rt, rate_func=rf)
        else:
            raw = FadeOut(mob, run_time=rt, rate_func=rf)
    elif t == "ShrinkToCenter":
        raw = ShrinkToCenter(mob, run_time=rt, rate_func=rf)
    elif t == "MoveTo":
        tx = float(p.get("target_x", 0.0))
        ty = float(p.get("target_y", 0.0))
        raw = mob.animate(run_time=rt, rate_func=rf).move_to([tx, ty, 0.0])
    elif t == "Shift":
        dx = float(p.get("dx", 1.0))
        dy = float(p.get("dy", 0.0))
        raw = mob.animate(run_time=rt, rate_func=rf).shift([dx, dy, 0.0])
    elif t == "ScaleTo":
        factor = max(0.05, float(p.get("factor", 1.5)))
        raw = mob.animate(run_time=rt, rate_func=rf).scale(factor)
    elif t == "RotateBy":
        angle = float(p.get("angle", 90.0))
        raw = Rotate(mob, angle=angle * DEGREES, run_time=rt, rate_func=rf)
    elif t == "SetColor":
        col = str(p.get("color", "#f43f5e"))
        raw = mob.animate(run_time=rt, rate_func=rf).set_color(col)
    elif t == "SetOpacity":
        op = max(0.0, min(1.0, float(p.get("opacity", 0.3))))
        raw = mob.animate(run_time=rt, rate_func=rf).set_opacity(op)
    elif t == "ApplyMatrix":
        mat = [
            [float(p.get("a", 1.0)), float(p.get("b", 1.0))],
            [float(p.get("c", 0.0)), float(p.get("d", 1.0))],
        ]
        raw = mob.animate(run_time=rt, rate_func=rf).apply_matrix(mat)
    elif t == "TransformTo":
        if target_mob is not None:
            raw = Transform(mob, target_mob.copy(), run_time=rt, rate_func=rf)
        else:
            raw = Indicate(mob, run_time=rt, rate_func=rf)
    elif t == "ReplacementTransform":
        if target_mob is not None:
            raw = ReplacementTransform(mob, target_mob.copy(), run_time=rt, rate_func=rf)
        else:
            raw = FadeOut(mob, run_time=rt, rate_func=rf)
    elif t == "Indicate":
        col = str(p.get("color", "#fde047"))
        sf = float(p.get("scale_factor", 1.2))
        raw = Indicate(mob, color=col, scale_factor=sf, run_time=rt, rate_func=rf)
    elif t == "Circumscribe":
        col = str(p.get("color", "#fde047"))
        raw = Circumscribe(mob, color=col, run_time=rt, rate_func=rf)
    elif t == "Flash":
        col = str(p.get("color", "#fde047"))
        raw = Flash(mob, color=col, run_time=rt, rate_func=rf)
    elif t == "Wiggle":
        sv = float(p.get("scale_value", 1.15))
        raw = Wiggle(mob, scale_value=sv, run_time=rt, rate_func=rf)
    else:
        raw = FadeIn(mob, run_time=rt, rate_func=rf)

    return prepare_animation(raw)


def _extract_bbox(mob: Any, visible: bool) -> dict[str, Any]:
    try:
        left = float(mob.get_left()[0])
        right = float(mob.get_right()[0])
        bottom = float(mob.get_bottom()[1])
        top = float(mob.get_top()[1])
        center = mob.get_center()
        cx = float(center[0])
        cy = float(center[1])
        if not all(math.isfinite(v) for v in (left, right, bottom, top, cx, cy)):
            raise ValueError("non-finite bbox")
        return {
            "left": left,
            "right": right,
            "bottom": bottom,
            "top": top,
            "cx": cx,
            "cy": cy,
            "visible": bool(visible),
        }
    except Exception:
        return {
            "left": -0.5,
            "right": 0.5,
            "bottom": -0.5,
            "top": 0.5,
            "cx": 0.0,
            "cy": 0.0,
            "visible": bool(visible),
        }


# Cache Camera instances keyed by (w, h, bg) so Cairo surfaces are reused across frames.
_CAMERA_CACHE: dict[tuple[int, int, str], Camera] = {}

# Stateful active project cache populated via cmd="set_project" so per-frame render
# requests are tiny ~80-byte JSON packets with zero re-parsing or template rebuilding.
_ACTIVE_STATE: dict[str, Any] | None = None

_IN_PLACE_TRANSFORMS = frozenset({"MoveTo", "Shift", "ScaleTo", "RotateBy", "SetColor", "SetOpacity", "ApplyMatrix"})
_INTRODUCERS = frozenset({"Create", "FadeIn", "Write", "GrowFromCenter", "DrawBorderThenFill", "SpinInFromNothing"})
_REMOVERS = frozenset({"FadeOut", "Uncreate", "ShrinkToCenter"})
_EMPHASIS = frozenset({"Indicate", "Circumscribe", "Flash", "Wiggle"})


def _get_camera(w: int, h: int, frame_h: float, bg: str) -> Camera:
    key = (w, h, bg)
    cam = _CAMERA_CACHE.get(key)
    if cam is None:
        frame_w = frame_h * (w / h)
        cam = Camera(
            pixel_width=w,
            pixel_height=h,
            frame_height=frame_h,
            frame_width=frame_w,
            background_color=bg,
        )
        if len(_CAMERA_CACHE) >= 8:
            _CAMERA_CACHE.pop(next(iter(_CAMERA_CACHE)), None)
        _CAMERA_CACHE[key] = cam
    cam.reset()
    return cam


def _prepare_project_state(rev: int, project_dict: dict[str, Any]) -> dict[str, Any]:
    """Parse project once, pre-build base mobjects & static bboxes, and sort clips."""
    project = Project.from_dict(project_dict)
    warnings: list[str] = []
    base_mobs: dict[str, Any] = {}
    base_bboxes: dict[str, dict[str, Any]] = {}
    z_map: dict[str, int] = {}
    init_visible: set[str] = set()

    for obj in sorted(project.objects, key=lambda o: o.z_index):
        if not obj.visible:
            continue
        mob, warn = _build_base_mobject(obj)
        if warn and warn not in warnings:
            warnings.append(warn)
        base_mobs[obj.id] = mob
        base_bboxes[obj.id] = _extract_bbox(mob, obj.initially_visible)
        z_map[obj.id] = obj.z_index
        if obj.initially_visible:
            init_visible.add(obj.id)

    sorted_clips = sorted(
        [c for c in project.clips if c.object_id in base_mobs],
        key=lambda c: (c.start_time, c.end_time),
    )
    return {
        "rev": rev,
        "project": project,
        "base_mobs": base_mobs,
        "base_bboxes": base_bboxes,
        "z_map": z_map,
        "init_visible": init_visible,
        "sorted_clips": sorted_clips,
        "warnings": warnings,
    }


def _apply_completed_transform(clip: AnimationClip, mob: Any) -> None:
    """Fast-forward a completed transform clip in-place without building an Animation."""
    t = clip.anim_type
    p = clip.params
    if t == "MoveTo":
        mob.move_to([float(p.get("target_x", 0.0)), float(p.get("target_y", 0.0)), 0.0])
    elif t == "Shift":
        mob.shift([float(p.get("dx", 1.0)), float(p.get("dy", 0.0)), 0.0])
    elif t == "ScaleTo":
        mob.scale(max(0.05, float(p.get("factor", 1.5))))
    elif t == "RotateBy":
        mob.rotate(float(p.get("angle", 90.0)) * DEGREES)
    elif t == "SetColor":
        mob.set_color(str(p.get("color", "#f43f5e")))
    elif t == "SetOpacity":
        mob.set_opacity(max(0.0, min(1.0, float(p.get("opacity", 0.3)))))
    elif t == "ApplyMatrix":
        mat = [
            [float(p.get("a", 1.0)), float(p.get("b", 1.0))],
            [float(p.get("c", 0.0)), float(p.get("d", 1.0))],
        ]
        mob.apply_matrix(mat)


def _render_from_state(
    state: dict[str, Any],
    time_s: float,
    pixel_width: int,
    pixel_height: int,
) -> tuple[bytes, int, int, dict[str, dict[str, Any]], list[str]]:
    project: Project = state["project"]
    base_mobs: dict[str, Any] = state["base_mobs"]
    base_bboxes: dict[str, dict[str, Any]] = state["base_bboxes"]
    z_map: dict[str, int] = state["z_map"]
    sorted_clips: list[AnimationClip] = state["sorted_clips"]
    warnings: list[str] = state["warnings"]

    w = max(64, int(pixel_width))
    h = max(64, int(pixel_height))
    frame_h = project.settings.frame_height
    bg = project.settings.background_color

    visible_ids: set[str] = set(state["init_visible"])
    cloned_mobs: dict[str, Any] = {}
    mutated_ids: set[str] = set()
    extra_mobjects: list[Any] = []
    t = max(0.0, float(time_s))

    def get_mob(oid: str) -> Any:
        m = cloned_mobs.get(oid)
        if m is None:
            m = base_mobs[oid].copy()
            cloned_mobs[oid] = m
        return m

    for clip in sorted_clips:
        if clip.start_time > t + 1e-6:
            break  # sorted by start_time -> nothing later can apply

        oid = clip.object_id
        ct = clip.anim_type
        finished = clip.end_time <= t + 1e-6
        src_obj = project.get_object(oid)

        # Procedural live Fourier Epicycles sweep during active Create clip
        if (
            not finished
            and ct == "Create"
            and src_obj is not None
            and src_obj.kind == "fourier_epicycles"
        ):
            raw_alpha = max(0.0, min(1.0, (t - clip.start_time) / max(clip.duration, 1e-6)))
            rf = _get_rate_func(clip.rate_func)
            phase = float(rf(raw_alpha)) * 2.0 * np.pi
            live_mob = _build_fourier_epicycles_mob(src_obj, phase_rad=phase, show_epicycles=True)
            cloned_mobs[oid] = live_mob
            visible_ids.add(oid)
            mutated_ids.add(oid)
            continue

        if finished:
            if ct in _INTRODUCERS:
                visible_ids.add(oid)
            elif ct in _REMOVERS:
                visible_ids.discard(oid)
            elif ct in _EMPHASIS:
                continue
            elif ct == "ReplacementTransform":
                tid = str(clip.params.get("target_id", ""))
                if tid in base_mobs:
                    visible_ids.discard(oid)
                    visible_ids.add(tid)
                else:
                    visible_ids.discard(oid)
            elif ct in _IN_PLACE_TRANSFORMS:
                mob = get_mob(oid)
                _apply_completed_transform(clip, mob)
                mob.set_z_index(z_map[oid])
                mutated_ids.add(oid)
            else:
                # TransformTo fallback
                mob = get_mob(oid)
                tid = str(clip.params.get("target_id", ""))
                target_mob = get_mob(tid) if tid in base_mobs else None
                anim = _build_animation(clip, mob, target_mob=target_mob)
                anim.begin()
                anim.interpolate(1.0)
                anim.finish()
                mob.set_z_index(z_map[oid])
                mutated_ids.add(oid)
        else:
            mob = get_mob(oid)
            tid = str(clip.params.get("target_id", "")) if ct in ("TransformTo", "ReplacementTransform") else ""
            target_mob = get_mob(tid) if tid in base_mobs else None
            anim = _build_animation(clip, mob, target_mob=target_mob)
            anim_obj_id = id(anim.mobject)
            base_obj_id = id(mob)
            raw_alpha = max(0.0, min(1.0, (t - clip.start_time) / max(clip.duration, 1e-6)))
            anim.begin()
            anim.interpolate(raw_alpha)
            mutated_ids.add(oid)
            if ct in ("ReplacementTransform", "TransformTo") or anim.is_introducer() or anim.is_remover():
                visible_ids.add(oid)
            if anim_obj_id != base_obj_id:
                anim.mobject.set_z_index(z_map[oid] + 100)
                extra_mobjects.append(anim.mobject)
                if ct in ("Flash", "Circumscribe"):
                    visible_ids.add(oid)

    render_list: list[Any] = [get_mob(oid) for oid in visible_ids if oid in base_mobs]
    render_list.extend(extra_mobjects)
    render_list.sort(key=lambda m: getattr(m, "z_index", 0))

    camera = _get_camera(w, h, frame_h, bg)
    if render_list:
        camera.capture_mobjects(render_list)

    arr = camera.pixel_array
    if arr.dtype != np.uint8:
        arr = arr.astype(np.uint8)
    arr = np.ascontiguousarray(arr)
    rgba_bytes = arr.tobytes()

    bboxes: dict[str, dict[str, Any]] = {}
    for oid in base_mobs:
        is_vis = oid in visible_ids
        if oid in mutated_ids:
            bboxes[oid] = _extract_bbox(cloned_mobs[oid], is_vis)
        else:
            b = base_bboxes[oid]
            if b["visible"] == is_vis:
                bboxes[oid] = b
            else:
                bboxes[oid] = {**b, "visible": is_vis}

    return rgba_bytes, arr.shape[1], arr.shape[0], bboxes, warnings


def render_frame(
    project_dict: dict[str, Any],
    time_s: float,
    pixel_width: int,
    pixel_height: int,
) -> tuple[bytes, int, int, dict[str, dict[str, Any]], list[str]]:
    state = _prepare_project_state(-1, project_dict)
    return _render_from_state(state, time_s, pixel_width, pixel_height)


def _send_response(header: dict[str, Any], payload: bytes = b"") -> None:
    line = orjson.dumps(header) + b"\n"
    _PROTO_OUT.write(line)
    if payload:
        _PROTO_OUT.write(payload)


def main() -> None:
    global _ACTIVE_STATE
    for raw_line in sys.stdin.buffer:
        line = raw_line.strip()
        if not line:
            continue
        req_id = -1
        try:
            req = orjson.loads(line)
            req_id = int(req.get("request_id", -1))
            cmd = req.get("cmd")
            if cmd == "ping":
                _send_response({"request_id": req_id, "ok": True, "width": 0, "height": 0, "byte_len": 0, "bboxes": {}, "warnings": [], "error": None})
                continue
            if cmd == "set_project":
                rev = int(req.get("rev", 0))
                _ACTIVE_STATE = _prepare_project_state(rev, req["project"])
                _send_response({"request_id": req_id, "ok": True, "rev": rev, "width": 0, "height": 0, "byte_len": 0, "bboxes": {}, "warnings": _ACTIVE_STATE["warnings"], "error": None})
                continue
            if cmd == "render":
                if _ACTIVE_STATE is None:
                    raise RuntimeError("No active project loaded in worker (send set_project first).")
                rgba, w, h, bboxes, warnings = _render_from_state(
                    _ACTIVE_STATE,
                    float(req.get("time", 0.0)),
                    int(req.get("pixel_width", 640)),
                    int(req.get("pixel_height", 360)),
                )
            else:
                # Backward-compatible one-shot request with embedded project dict
                rgba, w, h, bboxes, warnings = render_frame(
                    req["project"],
                    float(req.get("time", 0.0)),
                    int(req.get("pixel_width", 640)),
                    int(req.get("pixel_height", 360)),
                )
            _send_response(
                {
                    "request_id": req_id,
                    "ok": True,
                    "width": w,
                    "height": h,
                    "byte_len": len(rgba),
                    "bboxes": bboxes,
                    "warnings": warnings,
                    "error": None,
                },
                rgba,
            )
        except Exception as exc:
            err = f"{type(exc).__name__}: {exc}"
            sys.stderr.write(traceback.format_exc() + "\n")
            sys.stderr.flush()
            _send_response(
                {
                    "request_id": req_id,
                    "ok": False,
                    "width": 0,
                    "height": 0,
                    "byte_len": 0,
                    "bboxes": {},
                    "warnings": [],
                    "error": err,
                }
            )


if __name__ == "__main__":
    main()
