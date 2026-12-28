"""Generate standalone runnable Manim CE Python code from a Project."""

from __future__ import annotations

import keyword
import re
from typing import Any

from manim_studio.models.project import AnimationClip, Project, SceneObject

SAFE_MATH_NAMES = {"sin", "cos", "tan", "exp", "log", "sqrt", "abs", "pi", "e"}


def _sanitize_var_name(name: str, fallback: str, used: set[str]) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", name.strip().lower())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    if not cleaned or cleaned[0].isdigit() or keyword.iskeyword(cleaned):
        cleaned = fallback
    candidate = cleaned
    counter = 2
    while candidate in used:
        candidate = f"{cleaned}_{counter}"
        counter += 1
    used.add(candidate)
    return candidate


def _fmt_float(val: Any) -> str:
    f = float(val)
    if abs(f) < 1e-9:
        return "0.0"
    s = f"{f:.3f}".rstrip("0").rstrip(".")
    if "." not in s:
        s += ".0"
    return s


def _normalize_expr(expr: str) -> str:
    expr = (expr or "sin(x)").strip()
    mapping = {
        "sin": "np.sin",
        "cos": "np.cos",
        "tan": "np.tan",
        "exp": "np.exp",
        "log": "np.log",
        "sqrt": "np.sqrt",
        "abs": "np.abs",
        "pi": "np.pi",
        "e": "np.e",
    }
    # Replace standalone math identifiers not already prefixed with np.
    def repl(match: re.Match[str]) -> str:
        prefix = match.group(1) or ""
        token = match.group(2)
        if prefix == ".":
            return match.group(0)
        return mapping.get(token, token)

    return re.sub(r"(\.)?\b(sin|cos|tan|exp|log|sqrt|abs|pi|e)\b", repl, expr)


def _object_expr(obj: SceneObject) -> list[str]:
    p = obj.params
    kind = obj.kind
    lines: list[str] = []

    if kind == "circle":
        lines.append(f"Circle(radius={_fmt_float(p.get('radius', 1.0))})")
    elif kind == "square":
        lines.append(f"Square(side_length={_fmt_float(p.get('side_length', 1.8))})")
    elif kind == "rectangle":
        lines.append(
            f"Rectangle(width={_fmt_float(p.get('width', 2.6))}, "
            f"height={_fmt_float(p.get('height', 1.5))})"
        )
    elif kind == "rounded_rectangle":
        lines.append(
            f"RoundedRectangle(width={_fmt_float(p.get('width', 2.8))}, "
            f"height={_fmt_float(p.get('height', 1.4))}, "
            f"corner_radius={_fmt_float(p.get('corner_radius', 0.25))})"
        )
    elif kind == "triangle":
        lines.append("Triangle()")
    elif kind == "regular_polygon":
        n = max(3, int(p.get("n", 6)))
        radius = _fmt_float(p.get("radius", 1.1))
        lines.append(f"RegularPolygon(n={n}, radius={radius})")
    elif kind == "star":
        n = max(3, int(p.get("n", 5)))
        outer_r = _fmt_float(p.get("outer_radius", 1.1))
        inner_r = _fmt_float(p.get("inner_radius", 0.5))
        lines.append(f"Star(n={n}, outer_radius={outer_r}, inner_radius={inner_r})")
    elif kind == "annulus":
        lines.append(
            f"Annulus(inner_radius={_fmt_float(p.get('inner_radius', 0.6))}, "
            f"outer_radius={_fmt_float(p.get('outer_radius', 1.1))})"
        )
    elif kind == "dot":
        lines.append(
            f"Dot(radius={_fmt_float(p.get('radius', 0.14))}, color={obj.color!r})"
        )
    elif kind == "line":
        sx = _fmt_float(p.get("start_x", -1.5))
        sy = _fmt_float(p.get("start_y", -0.5))
        ex = _fmt_float(p.get("end_x", 1.5))
        ey = _fmt_float(p.get("end_y", 0.5))
        lines.append(f"Line([{sx}, {sy}, 0], [{ex}, {ey}, 0])")
    elif kind == "arrow":
        sx = _fmt_float(p.get("start_x", -1.4))
        sy = _fmt_float(p.get("start_y", 0.0))
        ex = _fmt_float(p.get("end_x", 1.4))
        ey = _fmt_float(p.get("end_y", 0.0))
        buff = _fmt_float(p.get("buff", 0.0))
        lines.append(f"Arrow([{sx}, {sy}, 0], [{ex}, {ey}, 0], buff={buff})")
    elif kind == "axes":
        lines.append(
            "Axes("
            f"x_range=[{_fmt_float(p.get('x_min', -3.0))}, {_fmt_float(p.get('x_max', 3.0))}, {_fmt_float(p.get('x_step', 1.0))}], "
            f"y_range=[{_fmt_float(p.get('y_min', -2.0))}, {_fmt_float(p.get('y_max', 2.0))}, {_fmt_float(p.get('y_step', 1.0))}], "
            f"x_length={_fmt_float(p.get('x_length', 7.0))}, "
            f"y_length={_fmt_float(p.get('y_length', 4.0))}, "
            "tips=True)"
        )
    elif kind == "function_graph":
        expr = _normalize_expr(str(p.get("expression", "sin(x)")))
        xmin = _fmt_float(p.get("x_min", -3.14))
        xmax = _fmt_float(p.get("x_max", 3.14))
        xscale = _fmt_float(p.get("x_scale", 1.0))
        yscale = _fmt_float(p.get("y_scale", 1.0))
        lines.append(
            f"FunctionGraph(lambda x: ({expr}) * {yscale}, x_range=[{xmin}, {xmax}, 0.05]).stretch({xscale}, 0)"
        )
    elif kind == "text":
        txt = repr(str(p.get("text", "Text")))
        fs = _fmt_float(p.get("font_size", 48))
        font = str(p.get("font", "")).strip()
        font_arg = f", font={font!r}" if font else ""
        lines.append(f"Text({txt}, font_size={fs}{font_arg})")
    elif kind == "mathtex":
        tex = repr(str(p.get("latex", r"e^{i\pi} + 1 = 0")))
        fs = _fmt_float(p.get("font_size", 52))
        lines.append(f"MathTex({tex}, font_size={fs})")
    elif kind == "polygon":
        raw_verts = p.get("vertices") or [[-1.0, -0.7], [1.0, -0.7], [0.6, 0.9], [-0.8, 0.7]]
        v_strs = ", ".join(f"[{_fmt_float(v[0])}, {_fmt_float(v[1])}, 0]" for v in raw_verts)
        lines.append(f"Polygon({v_strs})")
    elif kind == "arc":
        lines.append(
            f"Arc(radius={_fmt_float(p.get('radius', 1.0))}, "
            f"start_angle={_fmt_float(p.get('start_angle', 0.0))} * DEGREES, "
            f"angle={_fmt_float(p.get('angle', 120.0))} * DEGREES)"
        )
    elif kind == "dashed_line":
        sx = _fmt_float(p.get("start_x", -1.5))
        sy = _fmt_float(p.get("start_y", 0.0))
        ex = _fmt_float(p.get("end_x", 1.5))
        ey = _fmt_float(p.get("end_y", 0.0))
        dl = _fmt_float(p.get("dash_length", 0.14))
        lines.append(f"DashedLine([{sx}, {sy}, 0], [{ex}, {ey}, 0], dash_length={dl})")
    elif kind == "number_plane":
        lines.append(
            "NumberPlane("
            f"x_range=[{_fmt_float(p.get('x_min', -7.0))}, {_fmt_float(p.get('x_max', 7.0))}, {_fmt_float(p.get('x_step', 1.0))}], "
            f"y_range=[{_fmt_float(p.get('y_min', -4.0))}, {_fmt_float(p.get('y_max', 4.0))}, {_fmt_float(p.get('y_step', 1.0))}], "
            f"x_length={_fmt_float(p.get('x_length', 14.0))}, "
            f"y_length={_fmt_float(p.get('y_length', 8.0))}, "
            f"faded_line_ratio={max(0, int(p.get('faded_line_ratio', 2)))}, "
            f"background_line_style={{'stroke_color': {obj.color!r}, 'stroke_width': {_fmt_float(obj.stroke_width)}, 'stroke_opacity': 0.65}})"
        )
    elif kind == "bezier_path":
        subpaths = p.get("subpaths") or [[[-1.5, 0.0], [-0.5, 1.2], [0.5, -1.2], [1.5, 0.0]]]
        if len(subpaths) == 1:
            pts_lit = repr([[round(float(pt[0]), 4), round(float(pt[1]), 4), 0.0] for pt in subpaths[0]])
            method = "set_points" if len(subpaths[0]) >= 4 and len(subpaths[0]) % 4 == 0 else "set_points_smoothly"
            lines.append(f"VMobject().{method}(np.array({pts_lit}))")
        else:
            sub_exprs = []
            for sp in subpaths:
                if len(sp) < 2:
                    continue
                pts_lit = repr([[round(float(pt[0]), 4), round(float(pt[1]), 4), 0.0] for pt in sp])
                method = "set_points" if len(sp) >= 4 and len(sp) % 4 == 0 else "set_points_smoothly"
                sub_exprs.append(f"VMobject().{method}(np.array({pts_lit}))")
            lines.append(f"VGroup({', '.join(sub_exprs)})" if sub_exprs else "VMobject()")
    elif kind == "fourier_epicycles":
        lines.append("VMobject()")
    else:
        lines.append("Circle()")
    return lines


def _clip_anim_expr(clip: AnimationClip, var_name: str, var_map: dict[str, str] | None = None) -> str:
    p = clip.params
    t = clip.anim_type
    rf = f"rate_func=rate_functions.{clip.rate_func}"
    rt = f"run_time={_fmt_float(clip.duration)}"

    if t in ("FadeIn", "FadeOut"):
        sx = float(p.get("shift_x", 0.0))
        sy = float(p.get("shift_y", 0.0))
        if abs(sx) > 1e-4 or abs(sy) > 1e-4:
            return f"{t}({var_name}, shift=np.array([{_fmt_float(sx)}, {_fmt_float(sy)}, 0]), {rt}, {rf})"
        return f"{t}({var_name}, {rt}, {rf})"
    if t in ("Create", "Write", "GrowFromCenter", "DrawBorderThenFill", "SpinInFromNothing", "Uncreate", "ShrinkToCenter"):
        return f"{t}({var_name}, {rt}, {rf})"
    if t == "MoveTo":
        tx = _fmt_float(p.get("target_x", 0.0))
        ty = _fmt_float(p.get("target_y", 0.0))
        return f"{var_name}.animate({rt}, {rf}).move_to([{tx}, {ty}, 0])"
    if t == "Shift":
        dx = _fmt_float(p.get("dx", 1.0))
        dy = _fmt_float(p.get("dy", 0.0))
        return f"{var_name}.animate({rt}, {rf}).shift([{dx}, {dy}, 0])"
    if t == "ScaleTo":
        factor = _fmt_float(p.get("factor", 1.5))
        return f"{var_name}.animate({rt}, {rf}).scale({factor})"
    if t == "RotateBy":
        angle = _fmt_float(p.get("angle", 90.0))
        return f"Rotate({var_name}, angle={angle} * DEGREES, {rt}, {rf})"
    if t == "SetColor":
        col = str(p.get("color", "#f43f5e"))
        return f"{var_name}.animate({rt}, {rf}).set_color({col!r})"
    if t == "SetOpacity":
        op = _fmt_float(p.get("opacity", 0.3))
        return f"{var_name}.animate({rt}, {rf}).set_opacity({op})"
    if t == "ApplyMatrix":
        a, b = _fmt_float(p.get("a", 1.0)), _fmt_float(p.get("b", 1.0))
        c, d = _fmt_float(p.get("c", 0.0)), _fmt_float(p.get("d", 1.0))
        return f"{var_name}.animate({rt}, {rf}).apply_matrix([[{a}, {b}], [{c}, {d}]])"
    if t in ("TransformTo", "ReplacementTransform"):
        tid = str(p.get("target_id", ""))
        tvar = var_map.get(tid) if var_map else None
        cls_name = "Transform" if t == "TransformTo" else "ReplacementTransform"
        if tvar:
            return f"{cls_name}({var_name}, {tvar}.copy(), {rt}, {rf})"
        return f"Indicate({var_name}, {rt}, {rf})"
    if t == "Indicate":
        col = str(p.get("color", "#fde047"))
        sf = _fmt_float(p.get("scale_factor", 1.2))
        return f"Indicate({var_name}, color={col!r}, scale_factor={sf}, {rt}, {rf})"
    if t == "Circumscribe":
        col = str(p.get("color", "#fde047"))
        return f"Circumscribe({var_name}, color={col!r}, {rt}, {rf})"
    if t == "Flash":
        col = str(p.get("color", "#fde047"))
        return f"Flash({var_name}, color={col!r}, {rt}, {rf})"
    if t == "Wiggle":
        sv = _fmt_float(p.get("scale_value", 1.15))
        return f"Wiggle({var_name}, scale_value={sv}, {rt}, {rf})"
    return f"FadeIn({var_name}, {rt}, {rf})"


def _clip_anim_expr_plain(clip: AnimationClip, var_name: str, var_map: dict[str, str] | None = None) -> str:
    """Variant without run_time/rate_func so self.play(a1, a2, run_time=...) can share them."""
    p = clip.params
    t = clip.anim_type
    if t in ("FadeIn", "FadeOut"):
        sx = float(p.get("shift_x", 0.0))
        sy = float(p.get("shift_y", 0.0))
        if abs(sx) > 1e-4 or abs(sy) > 1e-4:
            return f"{t}({var_name}, shift=np.array([{_fmt_float(sx)}, {_fmt_float(sy)}, 0]))"
        return f"{t}({var_name})"
    if t in ("Create", "Write", "GrowFromCenter", "DrawBorderThenFill", "SpinInFromNothing", "Uncreate", "ShrinkToCenter"):
        return f"{t}({var_name})"
    if t == "MoveTo":
        tx = _fmt_float(p.get("target_x", 0.0))
        ty = _fmt_float(p.get("target_y", 0.0))
        return f"{var_name}.animate.move_to([{tx}, {ty}, 0])"
    if t == "Shift":
        dx = _fmt_float(p.get("dx", 1.0))
        dy = _fmt_float(p.get("dy", 0.0))
        return f"{var_name}.animate.shift([{dx}, {dy}, 0])"
    if t == "ScaleTo":
        factor = _fmt_float(p.get("factor", 1.5))
        return f"{var_name}.animate.scale({factor})"
    if t == "RotateBy":
        angle = _fmt_float(p.get("angle", 90.0))
        return f"Rotate({var_name}, angle={angle} * DEGREES)"
    if t == "SetColor":
        col = str(p.get("color", "#f43f5e"))
        return f"{var_name}.animate.set_color({col!r})"
    if t == "SetOpacity":
        op = _fmt_float(p.get("opacity", 0.3))
        return f"{var_name}.animate.set_opacity({op})"
    if t == "ApplyMatrix":
        a, b = _fmt_float(p.get("a", 1.0)), _fmt_float(p.get("b", 1.0))
        c, d = _fmt_float(p.get("c", 0.0)), _fmt_float(p.get("d", 1.0))
        return f"{var_name}.animate.apply_matrix([[{a}, {b}], [{c}, {d}]])"
    if t in ("TransformTo", "ReplacementTransform"):
        tid = str(p.get("target_id", ""))
        tvar = var_map.get(tid) if var_map else None
        cls_name = "Transform" if t == "TransformTo" else "ReplacementTransform"
        if tvar:
            return f"{cls_name}({var_name}, {tvar}.copy())"
        return f"Indicate({var_name})"
    if t == "Indicate":
        col = str(p.get("color", "#fde047"))
        sf = _fmt_float(p.get("scale_factor", 1.2))
        return f"Indicate({var_name}, color={col!r}, scale_factor={sf})"
    if t == "Circumscribe":
        col = str(p.get("color", "#fde047"))
        return f"Circumscribe({var_name}, color={col!r})"
    if t == "Flash":
        col = str(p.get("color", "#fde047"))
        return f"Flash({var_name}, color={col!r})"
    if t == "Wiggle":
        sv = _fmt_float(p.get("scale_value", 1.15))
        return f"Wiggle({var_name}, scale_value={sv})"
    return f"FadeIn({var_name})"


def _emit_fourier_object_setup(obj: SceneObject, var: str, lines: list[str]) -> str:
    """Emit authentic DFT + ValueTracker + always_redraw epicycles + TracedPath setup."""
    p = obj.params
    shape = str(p.get("shape", "heart"))
    harmonics = max(1, int(p.get("harmonics", 15)))
    rscale = _fmt_float(p.get("radius_scale", 0.145))
    c1 = str(p.get("circle_color", "#38bdf8"))
    c2 = str(p.get("alt_circle_color", "#818cf8"))
    vec_col = str(p.get("vector_color", "#e2e8f0"))
    tip_col = str(p.get("tip_color", "#fb7185"))
    ref_col = str(p.get("ref_color", "#1e293b"))
    show_ref = bool(p.get("show_ref", True))
    sc = _fmt_float(obj.scale)
    ox = _fmt_float(obj.x)
    oy = _fmt_float(obj.y)

    lines.append(f"        # Procedural Fourier Epicycles ({shape}, {harmonics} harmonics)")
    lines.append(f"        _ts_{var} = np.linspace(0, 2 * np.pi, 180, endpoint=False)")
    if shape == "star":
        lines.append(f"        _r_{var} = 1.65 + 0.72 * np.cos(5.0 * _ts_{var})")
        lines.append(f"        _z_{var} = (_r_{var} * np.cos(_ts_{var}) + 1j * _r_{var} * np.sin(_ts_{var})) * ({rscale} / 0.145)")
    elif shape == "infinity":
        lines.append(f"        _d_{var} = 1.0 + np.sin(_ts_{var}) ** 2")
        lines.append(f"        _z_{var} = (2.65 * np.cos(_ts_{var}) / _d_{var} + 1j * 2.65 * np.sin(_ts_{var}) * np.cos(_ts_{var}) / _d_{var}) * ({rscale} / 0.145)")
    elif shape == "clover":
        lines.append(f"        _r_{var} = 2.25 * np.cos(3.0 * _ts_{var})")
        lines.append(f"        _z_{var} = (_r_{var} * np.cos(_ts_{var}) + 1j * _r_{var} * np.sin(_ts_{var})) * ({rscale} / 0.145)")
    else:
        lines.append(f"        _xs_{var} = 16.0 * np.sin(_ts_{var}) ** 3")
        lines.append(f"        _ys_{var} = 13.0 * np.cos(_ts_{var}) - 5.0 * np.cos(2 * _ts_{var}) - 2.0 * np.cos(3 * _ts_{var}) - np.cos(4 * _ts_{var})")
        lines.append(f"        _z_{var} = (_xs_{var} + 1j * _ys_{var}) * {rscale} - 0.15j")

    lines.append(f"        _fft_{var} = np.fft.fft(_z_{var}) / len(_z_{var})")
    lines.append(f"        _freqs_{var} = np.fft.fftfreq(len(_z_{var}), d=1.0 / len(_z_{var}))")
    lines.append(f"        _comps_{var} = sorted([(int(round(f)), complex(c), float(abs(c))) for f, c in zip(_freqs_{var}, _fft_{var}) if abs(c) > 0.008], key=lambda item: item[2], reverse=True)[:{harmonics}]")
    lines.append(f"        _phase_{var} = ValueTracker(0.0)")
    lines.append(f"        _origin_{var} = np.array([{ox}, {oy}, 0.0])")
    lines.append(f"        def _tip_{var}(t_val):")
    lines.append(f"            pos = _origin_{var}.copy()")
    lines.append(f"            for freq, coeff, _amp in _comps_{var}:")
    lines.append(f"                v = coeff * np.exp(1j * freq * t_val)")
    lines.append(f"                pos = pos + np.array([v.real, v.imag, 0.0]) * {sc}")
    lines.append(f"            return pos")
    lines.append(f"        def _build_epi_{var}():")
    lines.append(f"            t_val = _phase_{var}.get_value()")
    lines.append(f"            g = VGroup()")
    lines.append(f"            pos = _origin_{var}.copy()")
    lines.append(f"            for idx, (freq, coeff, amp) in enumerate(_comps_{var}):")
    lines.append(f"                v = coeff * np.exp(1j * freq * t_val)")
    lines.append(f"                nxt = pos + np.array([v.real, v.imag, 0.0]) * {sc}")
    lines.append(f"                cc = {c1!r} if idx % 2 == 0 else {c2!r}")
    lines.append(f"                circ = Circle(radius=max(0.005, amp * {sc}), stroke_color=cc, stroke_width=1.4, stroke_opacity=0.52).move_to(pos)")
    lines.append(f"                vec = Line(pos, nxt, color={vec_col!r}, stroke_width=1.8, stroke_opacity=0.9)")
    lines.append(f"                g.add(circ, vec)")
    lines.append(f"                pos = nxt")
    lines.append(f"            g.add(Dot(pos, radius=0.18 * {sc}, color={tip_col!r}, fill_opacity=0.28), Dot(pos, radius=0.075 * {sc}, color={tip_col!r}))")
    lines.append(f"            return g")
    lines.append(f"        _epi_{var} = always_redraw(_build_epi_{var})")
    lines.append(f"        _proxy_{var} = always_redraw(lambda: Dot(_tip_{var}(_phase_{var}.get_value()), radius=0.001, fill_opacity=0.0))")
    if show_ref:
        lines.append(f"        _ref_{var} = VMobject(stroke_color={ref_col!r}, stroke_width=2.0).set_points_smoothly([_tip_{var}(t) for t in np.linspace(0, 2 * np.pi, 180)])")
    lines.append(f"        {var} = TracedPath(_proxy_{var}.get_center, stroke_color={obj.color!r}, stroke_width={_fmt_float(obj.stroke_width)}, dissipating_time=None)")
    return var


def generate_manim_code(project: Project) -> str:
    """Generate clean, standalone Manim CE Python code from a visual Project."""
    lines: list[str] = [
        "from manim import *",
        "import numpy as np",
        "",
        "",
        "class MainScene(Scene):",
        "    def construct(self):",
        f"        self.camera.background_color = {project.settings.background_color!r}",
    ]

    visible_objects = [o for o in project.objects if o.visible]
    visible_objects.sort(key=lambda o: o.z_index)

    if not visible_objects:
        lines.append("        self.wait(1.0)")
        return "\n".join(lines) + "\n"

    lines.append("")
    lines.append("        # --- Scene Objects ---")

    used_names: set[str] = {"self", "np", "x"}
    var_map: dict[str, str] = {}
    fourier_vars: dict[str, str] = {}
    initially_visible_vars: list[str] = []

    for idx, obj in enumerate(visible_objects, start=1):
        var = _sanitize_var_name(obj.name, f"{obj.kind}_{idx}", used_names)
        var_map[obj.id] = var

        if obj.kind == "fourier_epicycles":
            _emit_fourier_object_setup(obj, var, lines)
            fourier_vars[obj.id] = var
            if obj.initially_visible:
                initially_visible_vars.append(var)
            continue

        ctor = _object_expr(obj)[0]
        lines.append(f"        {var} = {ctor}")

        if obj.kind in ("text", "mathtex"):
            lines.append(f"        {var}.set_color({obj.color!r})")
        elif obj.kind in ("line", "dashed_line", "arrow", "axes", "function_graph", "arc"):
            lines.append(
                f"        {var}.set_stroke(color={obj.color!r}, width={_fmt_float(obj.stroke_width)})"
            )
            if obj.kind == "arrow":
                lines.append(f"        {var}.set_color({obj.color!r})")
        elif obj.kind == "number_plane":
            pass
        elif obj.kind == "bezier_path":
            lines.append(
                f"        {var}.set_stroke(color={obj.color!r}, width={_fmt_float(obj.stroke_width)})"
            )
            if obj.fill_opacity > 1e-4:
                lines.append(
                    f"        {var}.set_fill(color={obj.fill_color!r}, opacity={_fmt_float(obj.fill_opacity)})"
                )
        elif obj.kind == "dot":
            lines.append(f"        {var}.set_color({obj.color!r})")
        else:
            lines.append(
                f"        {var}.set_stroke(color={obj.color!r}, width={_fmt_float(obj.stroke_width)})"
            )
            lines.append(
                f"        {var}.set_fill(color={obj.fill_color!r}, opacity={_fmt_float(obj.fill_opacity)})"
            )

        if abs(obj.scale - 1.0) > 1e-4:
            lines.append(f"        {var}.scale({_fmt_float(obj.scale)})")
        if abs(obj.rotation) > 1e-4:
            lines.append(f"        {var}.rotate({_fmt_float(obj.rotation)} * DEGREES)")
        if abs(obj.x) > 1e-4 or abs(obj.y) > 1e-4:
            lines.append(
                f"        {var}.move_to([{_fmt_float(obj.x)}, {_fmt_float(obj.y)}, 0])"
            )
        if obj.z_index != 0:
            lines.append(f"        {var}.set_z_index({obj.z_index})")
        if abs(obj.opacity - 1.0) > 1e-4:
            lines.append(f"        {var}.set_opacity({_fmt_float(obj.opacity)})")

        if obj.initially_visible:
            initially_visible_vars.append(var)

    if initially_visible_vars:
        lines.append("")
        lines.append(f"        self.add({', '.join(initially_visible_vars)})")

    active_clips = sorted(
        [c for c in project.clips if c.object_id in var_map],
        key=lambda c: (c.start_time, c.end_time),
    )

    lines.append("")
    lines.append("        # --- Timeline Animations ---")

    cursor = 0.0
    if active_clips:
        # Cluster overlapping clips into connected time intervals.
        clusters: list[list[AnimationClip]] = []
        current_cluster: list[AnimationClip] = [active_clips[0]]
        cluster_end = active_clips[0].end_time

        for clip in active_clips[1:]:
            if clip.start_time < cluster_end - 1e-4:
                current_cluster.append(clip)
                cluster_end = max(cluster_end, clip.end_time)
            else:
                clusters.append(current_cluster)
                current_cluster = [clip]
                cluster_end = clip.end_time
        clusters.append(current_cluster)

        for cluster in clusters:
            c_start = min(c.start_time for c in cluster)
            c_end = max(c.end_time for c in cluster)
            gap = c_start - cursor
            if gap > 0.02:
                lines.append(f"        self.wait({_fmt_float(gap)})")
                cursor = c_start

            if len(cluster) == 1:
                c = cluster[0]
                if c.anim_type == "Create" and c.object_id in fourier_vars:
                    fv = fourier_vars[c.object_id]
                    fobj = project.get_object(c.object_id)
                    show_ref = bool(fobj.params.get("show_ref", True)) if fobj else True
                    if show_ref:
                        lines.append(f"        self.add(_ref_{fv}, _proxy_{fv}, {fv}, _epi_{fv})")
                    else:
                        lines.append(f"        self.add(_proxy_{fv}, {fv}, _epi_{fv})")
                    lines.append(
                        f"        self.play(_phase_{fv}.animate.set_value(2 * np.pi), run_time={_fmt_float(c.duration)}, rate_func=rate_functions.{c.rate_func})"
                    )
                    lines.append(f"        self.remove(_epi_{fv}, _proxy_{fv})")
                else:
                    expr = _clip_anim_expr(c, var_map[c.object_id], var_map)
                    lines.append(f"        self.play({expr})")
                cursor = max(cursor, c.end_time)
            else:
                same_window = all(
                    abs(c.start_time - c_start) < 1e-3
                    and abs(c.duration - cluster[0].duration) < 1e-3
                    and c.rate_func == cluster[0].rate_func
                    for c in cluster
                )
                if same_window:
                    exprs = [_clip_anim_expr_plain(c, var_map[c.object_id], var_map) for c in cluster]
                    rf = cluster[0].rate_func
                    rt = _fmt_float(cluster[0].duration)
                    lines.append("        self.play(")
                    for e in exprs:
                        lines.append(f"            {e},")
                    lines.append(f"            run_time={rt},")
                    lines.append(f"            rate_func=rate_functions.{rf},")
                    lines.append("        )")
                else:
                    lines.append("        self.play(")
                    lines.append("            AnimationGroup(")
                    # Group clips by object_id so multiple clips on the same mobject
                    # inside one overlapping cluster are chained via Succession.
                    by_obj: dict[str, list[AnimationClip]] = {}
                    for c in cluster:
                        by_obj.setdefault(c.object_id, []).append(c)

                    for oid, obj_clips in by_obj.items():
                        obj_clips.sort(key=lambda x: (x.start_time, x.end_time))
                        steps: list[str] = []
                        t_cur = c_start
                        for c in obj_clips:
                            gap_local = c.start_time - t_cur
                            if gap_local > 0.02:
                                steps.append(f"Wait({_fmt_float(gap_local)})")
                            steps.append(_clip_anim_expr(c, var_map[oid], var_map))
                            t_cur = max(t_cur, c.end_time)
                        if len(steps) == 1:
                            lines.append(f"                {steps[0]},")
                        else:
                            lines.append(f"                Succession({', '.join(steps)}),")
                    lines.append("                lag_ratio=0.0,")
                    lines.append("            )")
                    lines.append("        )")
                cursor = max(cursor, c_end)

    trailing = project.settings.duration - cursor
    if trailing > 0.05:
        lines.append(f"        self.wait({_fmt_float(trailing)})")

    return "\n".join(lines) + "\n"
