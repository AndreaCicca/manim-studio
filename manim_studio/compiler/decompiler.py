"""Manim CE 2D mobject decompiler: converts live Manim Mobjects into ManimStudio SceneObjects."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from manim import (
    DEGREES,
    Annulus,
    Arc,
    Arrow,
    Axes,
    Circle,
    DashedLine,
    Dot,
    FunctionGraph,
    Group,
    Line,
    MathTex,
    Mobject,
    NumberPlane,
    ParametricFunction,
    Polygon,
    Rectangle,
    RegularPolygon,
    RoundedRectangle,
    Square,
    Star,
    Tex,
    Text,
    TracedPath,
    Triangle,
    Vector,
    VGroup,
    VMobject,
)

from manim_studio.models.project import SceneObject, TRACK_PALETTE, new_id

_ATOMIC_TYPES = (
    Text,
    MathTex,
    Tex,
    NumberPlane,
    Axes,
    Dot,
    Annulus,
    Circle,
    Arc,
    Square,
    RoundedRectangle,
    Rectangle,
    RegularPolygon,
    Star,
    Triangle,
    Polygon,
    Arrow,
    Vector,
    DashedLine,
    Line,
    FunctionGraph,
    ParametricFunction,
    TracedPath,
)


def extract_color_hex(color_val: Any, fallback: str = "#38bdf8") -> str:
    """Safely extract a normalized lowercase #rrggbb hex string from Manim colors."""
    if color_val is None:
        return fallback
    if isinstance(color_val, (list, tuple)):
        return extract_color_hex(color_val[0], fallback) if color_val else fallback
    if isinstance(color_val, str):
        s = color_val.strip()
        if s.startswith("#") and len(s) in (4, 7, 9):
            return s[:7].lower()
        return fallback
    if hasattr(color_val, "to_hex"):
        try:
            hx = str(color_val.to_hex()).strip()
            if hx.startswith("#"):
                return hx[:7].lower()
        except Exception:
            pass
    return fallback


def is_atomic_mobject(mob: Mobject) -> bool:
    """Return True if mob should compile as a single SceneObject rather than unpacking children."""
    if isinstance(mob, (Line, Arrow, Vector)) and not isinstance(mob, DashedLine):
        pts = getattr(mob, "points", None)
        if (pts is None or len(pts) < 2) and len(getattr(mob, "submobjects", [])) > 0:
            return False
    return isinstance(mob, _ATOMIC_TYPES)


def flatten_mobjects(mob: Mobject, name_hint: str = "Object") -> list[tuple[Mobject, str]]:
    """Recursively unpack VGroup/Group containers into atomic 2D mobject leaves."""
    if is_atomic_mobject(mob):
        return [(mob, name_hint)]

    if isinstance(mob, (VGroup, Group)) or (len(getattr(mob, "submobjects", [])) > 0 and not isinstance(mob, VMobject)):
        leaves: list[tuple[Mobject, str]] = []
        subs = list(getattr(mob, "submobjects", []))
        if not subs:
            return []
        for idx, sub in enumerate(subs, start=1):
            sub_hint = f"{name_hint}_{idx}" if len(subs) > 1 else name_hint
            leaves.extend(flatten_mobjects(sub, sub_hint))
        return leaves

    # Single custom VMobject leaf (possibly with no children or empty points)
    return [(mob, name_hint)]


def _safe_float(val: Any, default: float = 0.0, ndigits: int = 4) -> float:
    try:
        f = float(val)
        if not math.isfinite(f):
            return default
        return round(f, ndigits)
    except Exception:
        return default


def _extract_center(mob: Mobject) -> tuple[float, float]:
    try:
        c = mob.get_center()
        return _safe_float(c[0]), _safe_float(c[1])
    except Exception:
        return 0.0, 0.0


def _extract_style(mob: Mobject) -> tuple[str, str, float, float, float]:
    """Return (stroke_color, fill_color, fill_opacity, stroke_width, opacity)."""
    stroke_col = "#38bdf8"
    fill_col = "#0284c7"
    fill_op = 0.0
    stroke_w = 3.0
    opacity = 1.0

    try:
        sc = getattr(mob, "stroke_color", None)
        if sc is None:
            sc = getattr(mob, "color", None)
        stroke_col = extract_color_hex(sc, "#38bdf8")
    except Exception:
        pass
    try:
        fc = getattr(mob, "fill_color", None)
        fill_col = extract_color_hex(fc, stroke_col)
    except Exception:
        fill_col = stroke_col
    try:
        raw_fo = getattr(mob, "fill_opacity", None)
        if raw_fo is not None:
            fo = float(raw_fo)
            if math.isfinite(fo):
                fill_op = max(0.0, min(1.0, round(fo, 3)))
    except Exception:
        pass
    try:
        raw_sw = getattr(mob, "stroke_width", None)
        if raw_sw is not None:
            sw = float(raw_sw)
            if math.isfinite(sw):
                stroke_w = max(0.0, min(20.0, round(sw, 2)))
    except Exception:
        pass
    try:
        raw_so = getattr(mob, "stroke_opacity", None)
        if raw_so is not None and fill_op == 0.0:
            so = float(raw_so)
            if math.isfinite(so) and so < 0.99:
                opacity = max(0.0, min(1.0, round(so, 3)))
    except Exception:
        pass
    return stroke_col, fill_col, fill_op, stroke_w, opacity


def _downsample_points_2d(pts: np.ndarray, cx: float, cy: float, max_pts: int = 120) -> list[list[float]]:
    if pts is None or len(pts) == 0:
        return []
    n = len(pts)
    # Preserve exact 4k cubic Bezier structure whenever already reasonably sized
    if n <= max_pts:
        return [[_safe_float(p[0] - cx, ndigits=3), _safe_float(p[1] - cy, ndigits=3)] for p in pts]
    # Uniformly downsample into smooth curve samples
    idxs = np.linspace(0, n - 1, max_pts, dtype=int)
    return [[_safe_float(pts[i, 0] - cx, ndigits=3), _safe_float(pts[i, 1] - cy, ndigits=3)] for i in idxs]


def _extract_subpaths(mob: Mobject, cx: float, cy: float) -> tuple[list[list[list[float]]], list[dict[str, Any]]]:
    """Extract 2D local point arrays and per-subpath styles from any VMobject tree."""
    subpaths: list[list[list[float]]] = []
    substyles: list[dict[str, Any]] = []

    def walk(m: Mobject) -> None:
        pts = getattr(m, "points", None)
        if pts is not None and len(pts) >= 2:
            sp = _downsample_points_2d(np.asarray(pts), cx, cy, max_pts=120)
            if len(sp) >= 2:
                sc, fc, fo, sw, op = _extract_style(m)
                subpaths.append(sp)
                substyles.append(
                    {
                        "stroke_color": sc,
                        "stroke_width": sw,
                        "stroke_opacity": op,
                        "fill_color": fc,
                        "fill_opacity": fo,
                    }
                )
        for sub in getattr(m, "submobjects", []):
            walk(sub)

    walk(mob)
    return subpaths, substyles


def decompile_mobject(
    mob: Mobject,
    name: str,
    z_index: int = 0,
    obj_id: str | None = None,
    track_index: int = 0,
) -> SceneObject:
    """Convert a single atomic Manim Mobject into an editable ManimStudio SceneObject."""
    cx, cy = _extract_center(mob)
    stroke_col, fill_col, fill_op, stroke_w, opacity = _extract_style(mob)
    track_col = TRACK_PALETTE[track_index % len(TRACK_PALETTE)]

    def make(kind: str, params: dict[str, Any], **overrides: Any) -> SceneObject:
        return SceneObject(
            id=obj_id or new_id(kind),
            name=name,
            kind=kind,
            x=cx,
            y=cy,
            z_index=int(getattr(mob, "z_index", z_index) or z_index),
            scale=overrides.get("scale", 1.0),
            rotation=overrides.get("rotation", 0.0),
            color=overrides.get("color", stroke_col),
            fill_color=overrides.get("fill_color", fill_col),
            fill_opacity=overrides.get("fill_opacity", fill_op),
            stroke_width=overrides.get("stroke_width", stroke_w),
            opacity=overrides.get("opacity", opacity),
            initially_visible=False,
            visible=True,
            locked=False,
            track_color=overrides.get("track_color", track_col),
            params=params,
        )

    # 1. Text
    if isinstance(mob, Text):
        txt = str(getattr(mob, "original_text", None) or getattr(mob, "text", ""))
        fs = _safe_float(getattr(mob, "font_size", 42.0), 42.0, ndigits=1)
        font = str(getattr(mob, "font", "") or "")
        col = fill_col if fill_op > 0 else stroke_col
        return make(
            "text",
            {"text": txt, "font_size": fs, "font": font},
            color=col,
            fill_color=col,
            fill_opacity=1.0,
            stroke_width=0.0,
        )

    # 2. MathTex / Tex
    if isinstance(mob, (MathTex, Tex)):
        tex_str = str(getattr(mob, "tex_string", "x"))
        fs = _safe_float(getattr(mob, "font_size", 48.0), 48.0, ndigits=1)
        col = fill_col if fill_op > 0 else stroke_col
        return make(
            "mathtex",
            {"latex": tex_str, "font_size": fs},
            color=col,
            fill_color=col,
            fill_opacity=1.0,
        )

    # 3. NumberPlane
    if isinstance(mob, NumberPlane):
        xr = list(getattr(mob, "x_range", [-7, 7, 1]))
        yr = list(getattr(mob, "y_range", [-4, 4, 1]))
        x_len = _safe_float(getattr(mob, "x_length", None) or mob.width, 14.0, ndigits=2)
        y_len = _safe_float(getattr(mob, "y_length", None) or mob.height, 8.0, ndigits=2)
        # Extract background grid line style when available
        bg_col = stroke_col
        bg_sw = 1.6
        if hasattr(mob, "background_lines") and len(mob.background_lines) > 0:
            line_style = _extract_style(mob.background_lines[0])
            bg_col = line_style[0]
            bg_sw = max(0.8, line_style[3])
        return make(
            "number_plane",
            {
                "x_min": _safe_float(xr[0], -7.0, 2),
                "x_max": _safe_float(xr[1], 7.0, 2),
                "x_step": _safe_float(xr[2] if len(xr) > 2 else 1.0, 1.0, 2),
                "y_min": _safe_float(yr[0], -4.0, 2),
                "y_max": _safe_float(yr[1], 4.0, 2),
                "y_step": _safe_float(yr[2] if len(yr) > 2 else 1.0, 1.0, 2),
                "x_length": x_len,
                "y_length": y_len,
                "faded_line_ratio": int(getattr(mob, "faded_line_ratio", 2) or 2),
            },
            color=bg_col,
            stroke_width=bg_sw,
            fill_opacity=0.0,
        )

    # 4. Axes
    if isinstance(mob, Axes):
        xr = list(getattr(mob, "x_range", [-3, 3, 1]))
        yr = list(getattr(mob, "y_range", [-2, 2, 1]))
        x_len = _safe_float(getattr(mob, "x_length", None) or mob.width, 7.0, ndigits=2)
        y_len = _safe_float(getattr(mob, "y_length", None) or mob.height, 4.0, ndigits=2)
        return make(
            "axes",
            {
                "x_min": _safe_float(xr[0], -3.0, 2),
                "x_max": _safe_float(xr[1], 3.0, 2),
                "x_step": _safe_float(xr[2] if len(xr) > 2 else 1.0, 1.0, 2),
                "y_min": _safe_float(yr[0], -2.0, 2),
                "y_max": _safe_float(yr[1], 2.0, 2),
                "y_step": _safe_float(yr[2] if len(yr) > 2 else 1.0, 1.0, 2),
                "x_length": x_len,
                "y_length": y_len,
            },
            stroke_width=max(1.5, stroke_w),
            fill_opacity=0.0,
        )

    # 5. Dot
    if isinstance(mob, Dot):
        r = _safe_float(getattr(mob, "radius", None) or mob.width * 0.5, 0.14, ndigits=3)
        col = fill_col if fill_op > 0 else stroke_col
        return make("dot", {"radius": max(0.03, r)}, color=col, fill_color=col, fill_opacity=1.0)

    # 6. Annulus
    if isinstance(mob, Annulus):
        inner_r = _safe_float(getattr(mob, "inner_radius", 0.5), 0.5, ndigits=3)
        outer_r = _safe_float(getattr(mob, "outer_radius", 1.0), 1.0, ndigits=3)
        return make("annulus", {"inner_radius": inner_r, "outer_radius": outer_r})

    # 7. Circle (must precede Arc check because Circle subclasses Arc in Manim)
    if isinstance(mob, Circle):
        r = _safe_float(getattr(mob, "radius", None) or mob.width * 0.5, 1.0, ndigits=3)
        return make("circle", {"radius": max(0.05, r)})

    # 8. Arc
    if isinstance(mob, Arc):
        r = _safe_float(getattr(mob, "radius", 1.0), 1.0, ndigits=3)
        sa_deg = _safe_float(float(getattr(mob, "start_angle", 0.0)) / DEGREES, 0.0, ndigits=1)
        ang_deg = _safe_float(float(getattr(mob, "angle", 1.0)) / DEGREES, 90.0, ndigits=1)
        return make(
            "arc",
            {"radius": max(0.05, r), "start_angle": sa_deg, "angle": ang_deg},
            fill_opacity=0.0,
        )

    # 9. Square
    if isinstance(mob, Square):
        return make("square", {"side_length": max(0.05, _safe_float(mob.width, 1.8, 3))})

    # 10. RoundedRectangle
    if isinstance(mob, RoundedRectangle):
        cr = _safe_float(getattr(mob, "corner_radius", 0.2), 0.2, ndigits=3)
        return make(
            "rounded_rectangle",
            {
                "width": max(0.05, _safe_float(mob.width, 2.8, 3)),
                "height": max(0.05, _safe_float(mob.height, 1.4, 3)),
                "corner_radius": cr,
            },
        )

    # 11. Rectangle
    if isinstance(mob, Rectangle):
        return make(
            "rectangle",
            {
                "width": max(0.05, _safe_float(mob.width, 2.6, 3)),
                "height": max(0.05, _safe_float(mob.height, 1.5, 3)),
            },
        )

    # 12. RegularPolygon
    if isinstance(mob, RegularPolygon):
        verts = mob.get_vertices()
        n = max(3, len(verts))
        if len(verts) > 0:
            dists = [math.hypot(float(v[0] - cx), float(v[1] - cy)) for v in verts]
            r = _safe_float(sum(dists) / len(dists), 1.0, 3)
        else:
            r = 1.0
        return make("regular_polygon", {"n": n, "radius": max(0.05, r)})

    # 13. Star / Triangle / Polygon -> lossless local polygon vertices
    if isinstance(mob, (Star, Triangle, Polygon)):
        verts = mob.get_vertices()
        local_verts = [
            [_safe_float(v[0] - cx, 0.0, 3), _safe_float(v[1] - cy, 0.0, 3)]
            for v in verts
        ]
        return make("polygon", {"vertices": local_verts})

    # 14. Arrow / Vector
    if isinstance(mob, (Arrow, Vector)) and len(getattr(mob, "points", [])) >= 2:
        st = mob.get_start()
        en = mob.get_end()
        return make(
            "arrow",
            {
                "start_x": _safe_float(st[0] - cx, -1.0, 3),
                "start_y": _safe_float(st[1] - cy, 0.0, 3),
                "end_x": _safe_float(en[0] - cx, 1.0, 3),
                "end_y": _safe_float(en[1] - cy, 0.0, 3),
                "buff": 0.0,
            },
            color=stroke_col if stroke_w > 0 else fill_col,
            fill_color=stroke_col if stroke_w > 0 else fill_col,
            fill_opacity=1.0,
        )

    # 15. DashedLine
    if isinstance(mob, DashedLine):
        subs = list(getattr(mob, "submobjects", []))
        if len(getattr(mob, "points", [])) >= 2:
            st = mob.get_start()
            en = mob.get_end()
        elif subs:
            st = subs[0].get_start()
            en = subs[-1].get_end()
        else:
            st = np.array([cx - 1.5, cy, 0.0])
            en = np.array([cx + 1.5, cy, 0.0])
        dl = _safe_float(getattr(mob, "dash_length", 0.14), 0.14, 3)
        return make(
            "dashed_line",
            {
                "start_x": _safe_float(st[0] - cx, -1.5, 3),
                "start_y": _safe_float(st[1] - cy, 0.0, 3),
                "end_x": _safe_float(en[0] - cx, 1.5, 3),
                "end_y": _safe_float(en[1] - cy, 0.0, 3),
                "dash_length": max(0.02, dl),
            },
            fill_opacity=0.0,
        )

    # 16. Line
    if isinstance(mob, Line) and len(getattr(mob, "points", [])) >= 2:
        st = mob.get_start()
        en = mob.get_end()
        return make(
            "line",
            {
                "start_x": _safe_float(st[0] - cx, -1.5, 3),
                "start_y": _safe_float(st[1] - cy, 0.0, 3),
                "end_x": _safe_float(en[0] - cx, 1.5, 3),
                "end_y": _safe_float(en[1] - cy, 0.0, 3),
            },
            fill_opacity=0.0,
        )

    # 17. Universal lossless 2D VMobject fallback (ParametricFunction, FunctionGraph, TracedPath, etc.)
    subpaths, substyles = _extract_subpaths(mob, cx, cy)
    params: dict[str, Any] = {"subpaths": subpaths}
    if substyles and any(
        st["stroke_color"] != stroke_col
        or abs(st["stroke_width"] - stroke_w) > 0.1
        or abs(st["stroke_opacity"] - opacity) > 0.02
        or st["fill_color"] != fill_col
        or abs(st["fill_opacity"] - fill_op) > 0.02
        for st in substyles
    ):
        params["substyles"] = substyles
    return make("bezier_path", params)
