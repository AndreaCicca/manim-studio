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

import json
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

from manim_studio.models.project import AnimationClip, Project, SceneObject  # noqa: E402

# Avoid polluting cwd with preview logs or media unless MathTex compiles tex.
manim_config.verbosity = "ERROR"
manim_config.progress_bar = "none"

# Cache expensive template mobjects (Text / MathTex / Axes) keyed by params signature.
_TEMPLATE_CACHE: dict[str, tuple[Any, str | None]] = {}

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
        key = f"text:{json.dumps([txt, fs, font])}"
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
        key = f"mathtex:{json.dumps([tex, fs])}"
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


def render_frame(
    project_dict: dict[str, Any],
    time_s: float,
    pixel_width: int,
    pixel_height: int,
) -> tuple[bytes, int, int, dict[str, dict[str, Any]], list[str]]:
    project = Project.from_dict(project_dict)
    w = max(64, int(pixel_width))
    h = max(64, int(pixel_height))
    frame_h = project.settings.frame_height
    frame_w = frame_h * (w / h)
    bg = project.settings.background_color

    warnings: list[str] = []
    mob_map: dict[str, Any] = {}
    z_map: dict[str, int] = {}
    visible_ids: set[str] = set()

    for obj in sorted(project.objects, key=lambda o: o.z_index):
        if not obj.visible:
            continue
        mob, warn = _build_base_mobject(obj)
        if warn and warn not in warnings:
            warnings.append(warn)
        mob_map[obj.id] = mob
        z_map[obj.id] = obj.z_index
        if obj.initially_visible:
            visible_ids.add(obj.id)

    extra_mobjects: list[Any] = []
    t = max(0.0, float(time_s))

    sorted_clips = sorted(
        [c for c in project.clips if c.object_id in mob_map],
        key=lambda c: (c.start_time, c.end_time),
    )

    for clip in sorted_clips:
        if clip.start_time > t + 1e-6:
            continue
        mob = mob_map[clip.object_id]
        target_id = str(clip.params.get("target_id", "")) if clip.anim_type in ("TransformTo", "ReplacementTransform") else ""
        target_mob = mob_map.get(target_id) if target_id else None
        anim = _build_animation(clip, mob, target_mob=target_mob)
        anim_obj_id = id(anim.mobject)
        base_obj_id = id(mob)

        if clip.end_time <= t + 1e-6:
            anim.begin()
            anim.interpolate(1.0)
            anim.finish()
            if clip.anim_type == "ReplacementTransform" and target_id in mob_map:
                visible_ids.discard(clip.object_id)
                visible_ids.add(target_id)
            elif anim.is_remover():
                visible_ids.discard(clip.object_id)
            elif anim.is_introducer():
                visible_ids.add(clip.object_id)
            # Keep transformed target mobject valid
            if anim_obj_id == base_obj_id:
                mob.set_z_index(z_map[clip.object_id])
        else:
            raw_alpha = (t - clip.start_time) / max(clip.duration, 1e-6)
            raw_alpha = max(0.0, min(1.0, raw_alpha))
            anim.begin()
            anim.interpolate(raw_alpha)
            if clip.anim_type in ("ReplacementTransform", "TransformTo"):
                visible_ids.add(clip.object_id)
            elif anim.is_introducer() or anim.is_remover():
                visible_ids.add(clip.object_id)
            if anim_obj_id != base_obj_id:
                # Auxiliary animation mobject (e.g. Flash lines, Circumscribe rect)
                anim.mobject.set_z_index(z_map[clip.object_id] + 100)
                extra_mobjects.append(anim.mobject)
                # Ensure target object stays visible during emphasis
                if clip.anim_type in ("Flash", "Circumscribe"):
                    visible_ids.add(clip.object_id)

    render_list: list[Any] = [mob_map[oid] for oid in visible_ids if oid in mob_map]
    render_list.extend(extra_mobjects)
    render_list.sort(key=lambda m: getattr(m, "z_index", 0))

    camera = Camera(
        pixel_width=w,
        pixel_height=h,
        frame_height=frame_h,
        frame_width=frame_w,
        background_color=bg,
    )
    camera.reset()
    if render_list:
        camera.capture_mobjects(render_list)

    arr = camera.pixel_array
    if arr.dtype != np.uint8:
        arr = arr.astype(np.uint8)
    arr = np.ascontiguousarray(arr)
    rgba_bytes = arr.tobytes()

    bboxes: dict[str, dict[str, Any]] = {}
    for oid, mob in mob_map.items():
        bboxes[oid] = _extract_bbox(mob, oid in visible_ids)

    return rgba_bytes, arr.shape[1], arr.shape[0], bboxes, warnings


def _send_response(header: dict[str, Any], payload: bytes = b"") -> None:
    line = (json.dumps(header) + "\n").encode("utf-8")
    _PROTO_OUT.write(line)
    if payload:
        _PROTO_OUT.write(payload)


def main() -> None:
    for raw_line in sys.stdin.buffer:
        line = raw_line.strip()
        if not line:
            continue
        req_id = -1
        try:
            req = json.loads(line.decode("utf-8"))
            req_id = int(req.get("request_id", -1))
            if req.get("cmd") == "ping":
                _send_response({"request_id": req_id, "ok": True, "width": 0, "height": 0, "byte_len": 0, "bboxes": {}, "warnings": [], "error": None})
                continue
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
