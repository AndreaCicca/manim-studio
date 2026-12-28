"""Trace-driven compiler transforming any 2D Manim CE Scene script into a ManimStudio Project."""

from __future__ import annotations

import argparse
import ast
import inspect
import math
import sys
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from manim import (
    DEGREES,
    AddTextLetterByLetter,
    AnimationGroup,
    Circumscribe,
    Create,
    DrawBorderThenFill,
    FadeIn,
    FadeOut,
    Flash,
    GrowArrow,
    GrowFromCenter,
    GrowFromEdge,
    GrowFromPoint,
    Indicate,
    LaggedStart,
    Mobject,
    ReplacementTransform,
    Rotate,
    Scene,
    ShrinkToCenter,
    SpinInFromNothing,
    Succession,
    ThreeDScene,
    TracedPath,
    Transform,
    Uncreate,
    Unwrite,
    ValueTracker,
    Wait,
    Wiggle,
    Write,
    rate_functions,
    tempconfig,
)
from manim.animation.animation import prepare_animation

from manim_studio.compiler.decompiler import decompile_mobject, extract_color_hex, flatten_mobjects
from manim_studio.models.project import (
    RATE_FUNCTIONS,
    AnimationClip,
    Project,
    ProjectSettings,
    SceneObject,
    new_id,
)

# Check if Manim exposes ShowCreation (legacy alias)
try:
    from manim import ShowCreation  # type: ignore[attr-defined]
except ImportError:
    ShowCreation = Create


@dataclass
class CompilerDiagnostic:
    level: str  # "info" | "warning" | "error"
    message: str
    line: int | None = None


@dataclass
class CompileResult:
    ok: bool
    project: Project | None
    scene_name: str
    diagnostics: list[CompilerDiagnostic] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)


def list_scenes_in_source(source: str) -> list[tuple[str, bool]]:
    """Return [(class_name, is_3d)] for Scene subclasses discovered statically via AST."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    scenes: list[tuple[str, bool]] = []
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        for base in node.bases:
            bname = ""
            if isinstance(base, ast.Name):
                bname = base.id
            elif isinstance(base, ast.Attribute):
                bname = base.attr
            if "Scene" in bname:
                is_3d = "ThreeD" in bname
                scenes.append((node.name, is_3d))
                break
    return scenes


def _match_rate_func_name(rf: Any) -> str:
    if rf is None:
        return "smooth"
    for name in RATE_FUNCTIONS:
        fn = getattr(rate_functions, name, None)
        if fn is not None and rf is fn:
            return name
    rf_name = getattr(rf, "__name__", "")
    if rf_name in RATE_FUNCTIONS:
        return rf_name
    return "smooth"


def _humanize_var(name: str) -> str:
    cleaned = name.replace("_", " ").strip()
    if not cleaned:
        return "Object"
    return cleaned[0].upper() + cleaned[1:]


def _infer_caller_names(target_mobs: list[Any]) -> dict[int, str]:
    """Inspect caller frame locals inside construct() to recover readable variable names."""
    inferred: dict[int, str] = {}
    target_ids = {id(m) for m in target_mobs}
    frame = inspect.currentframe()
    try:
        cur = frame
        while cur is not None:
            if cur.f_code.co_name == "construct":
                for var_name, val in cur.f_locals.items():
                    if var_name in ("self", "cls") or var_name.startswith("_"):
                        continue
                    if id(val) in target_ids:
                        inferred[id(val)] = _humanize_var(var_name)
                break
            cur = cur.f_back
    finally:
        del frame
    return inferred


def _unpack_animations(anim: Any, start_offset: float = 0.0, scale_rt: float = 1.0) -> list[tuple[float, float, Any]]:
    """Recursively expand AnimationGroup / LaggedStart / Succession into flat (offset, duration, leaf_anim)."""
    anim = prepare_animation(anim)

    if isinstance(anim, (AnimationGroup, LaggedStart, Succession)):
        try:
            anim.build_animations_with_timings()
            timings = list(getattr(anim, "anims_with_timings", []))
        except Exception:
            timings = []

        if timings:
            out: list[tuple[float, float, Any]] = []
            natural_end = max((float(en) for _a, _st, en in timings), default=1.0)
            desired_rt = float(getattr(anim, "run_time", natural_end) or natural_end)
            # Only rescale when caller explicitly changed AnimationGroup run_time
            inner_scale = scale_rt
            if natural_end > 1e-4 and abs(desired_rt - natural_end) > 1e-3:
                inner_scale *= desired_rt / natural_end
            for sub, st, en in timings:
                sub_offset = start_offset + float(st) * inner_scale
                sub_dur = max(0.05, (float(en) - float(st)) * inner_scale)
                if isinstance(sub, (AnimationGroup, LaggedStart, Succession)):
                    out.extend(_unpack_animations(sub, start_offset=sub_offset, scale_rt=inner_scale))
                else:
                    out.append((sub_offset, sub_dur, sub))
            return out

    dur = max(0.05, float(getattr(anim, "run_time", 1.0) or 1.0) * scale_rt)
    return [(start_offset, dur, anim)]


class _CompilerHarness:
    """State tracker attached to the instrumented Scene subclass during dry-run compilation."""

    def __init__(self, project: Project) -> None:
        self.project = project
        self.diagnostics: list[CompilerDiagnostic] = []
        self.t_cursor: float = 0.0
        self.mob_to_ids: dict[int, list[str]] = {}
        self.id_to_mob: dict[str, Mobject] = {}
        self.mob_names: dict[int, str] = {}
        self.z_counter: int = 1
        self.track_counter: int = 0
        self.traced_paths: list[tuple[TracedPath, str]] = []
        self.always_redraw_mobs: list[tuple[Mobject, str]] = []
        self.warned_always_redraw = False
        self.warned_value_tracker = False

    def diag(self, level: str, msg: str) -> None:
        if not any(d.message == msg for d in self.diagnostics):
            self.diagnostics.append(CompilerDiagnostic(level=level, message=msg))

    def _is_dynamic_redraw(self, mob: Mobject) -> bool:
        if isinstance(mob, TracedPath):
            return False
        for upd in getattr(mob, "updaters", []):
            if getattr(upd, "__name__", "") == "<lambda>" or "redraw" in getattr(upd, "__qualname__", ""):
                return True
        return False

    def register_mobject(
        self,
        mob: Mobject,
        name_hint: str | None = None,
        initially_visible: bool = False,
    ) -> list[str]:
        if isinstance(mob, ValueTracker):
            return []
        mid = id(mob)
        if mid in self.mob_to_ids:
            return self.mob_to_ids[mid]

        hint = name_hint or self.mob_names.get(mid) or type(mob).__name__
        leaves = flatten_mobjects(mob, hint)
        if not leaves:
            return []

        ids: list[str] = []
        for leaf_mob, leaf_name in leaves:
            lid = id(leaf_mob)
            if lid in self.mob_to_ids:
                ids.extend(self.mob_to_ids[lid])
                continue
            oid = new_id("obj")
            obj = decompile_mobject(
                leaf_mob,
                name=leaf_name,
                z_index=self.z_counter,
                obj_id=oid,
                track_index=self.track_counter,
            )
            self.z_counter += 1
            self.track_counter += 1
            obj.initially_visible = initially_visible
            self.project.objects.append(obj)
            self.mob_to_ids[lid] = [oid]
            self.id_to_mob[oid] = leaf_mob
            ids.append(oid)

        self.mob_to_ids[mid] = ids
        return ids

    def _add_clip(
        self,
        object_id: str,
        anim_type: str,
        start_time: float,
        duration: float,
        rate_func: str = "smooth",
        **params: Any,
    ) -> None:
        clip = AnimationClip(
            id=new_id("clip"),
            object_id=object_id,
            anim_type=anim_type,
            start_time=round(max(0.0, start_time), 3),
            duration=round(max(0.1, duration), 3),
            rate_func=rate_func,
            params=params,
        )
        self.project.clips.append(clip)

    def _compile_method_animation(
        self,
        anim: Any,
        t0: float,
        dur: float,
        rf: str,
        mob: Mobject,
        obj_ids: list[str],
    ) -> bool:
        """Inspect _MethodAnimation (.animate.*) and emit matching ManimStudio clips."""
        methods = list(getattr(anim, "methods", []))
        if not methods:
            return False

        # Snapshot pre-centers and pre-widths
        pre_centers = {
            oid: (float(self.id_to_mob[oid].get_center()[0]), float(self.id_to_mob[oid].get_center()[1]))
            for oid in obj_ids
            if oid in self.id_to_mob
        }
        pre_widths = {
            oid: max(1e-4, float(self.id_to_mob[oid].width))
            for oid in obj_ids
            if oid in self.id_to_mob
        }

        handled = False
        handled_move_via_method = False

        for mwa in methods:
            m_fn = getattr(mwa, "method", None)
            m_name = getattr(m_fn, "__name__", "")
            args = tuple(getattr(mwa, "args", ()))
            kwargs = dict(getattr(mwa, "kwargs", {}))

            if m_name == "apply_matrix" and args:
                mat = np.asarray(args[0], dtype=float)
                a, b = float(mat[0, 0]), float(mat[0, 1])
                c, d = float(mat[1, 0]), float(mat[1, 1])
                for oid in obj_ids:
                    self._add_clip(oid, "ApplyMatrix", t0, dur, rf, a=round(a, 4), b=round(b, 4), c=round(c, 4), d=round(d, 4))
                handled = True
                handled_move_via_method = True

            elif m_name == "shift" and args:
                vec = np.asarray(args[0], dtype=float)
                dx, dy = float(vec[0]), float(vec[1])
                for oid in obj_ids:
                    self._add_clip(oid, "Shift", t0, dur, rf, dx=round(dx, 3), dy=round(dy, 3))
                handled = True
                handled_move_via_method = True

            elif m_name == "scale" and args:
                factor = max(0.05, float(args[0]))
                for oid in obj_ids:
                    self._add_clip(oid, "ScaleTo", t0, dur, rf, factor=round(factor, 3))
                handled = True

            elif m_name == "rotate" and args:
                ang_deg = float(args[0]) / DEGREES
                for oid in obj_ids:
                    self._add_clip(oid, "RotateBy", t0, dur, rf, angle=round(ang_deg, 2))
                handled = True

            elif m_name in ("set_color", "set_fill", "set_stroke"):
                col_arg = args[0] if args else kwargs.get("color")
                if col_arg is not None:
                    hx = extract_color_hex(col_arg, "#f43f5e")
                    for oid in obj_ids:
                        self._add_clip(oid, "SetColor", t0, dur, rf, color=hx)
                    handled = True
                if "opacity" in kwargs:
                    op = max(0.0, min(1.0, float(kwargs["opacity"])))
                    for oid in obj_ids:
                        self._add_clip(oid, "SetOpacity", t0, dur, rf, opacity=round(op, 3))
                    handled = True

            elif m_name == "set_opacity" and args:
                op = max(0.0, min(1.0, float(args[0])))
                for oid in obj_ids:
                    self._add_clip(oid, "SetOpacity", t0, dur, rf, opacity=round(op, 3))
                handled = True

            elif m_name in ("move_to", "next_to", "to_edge", "to_corner", "align_to", "center"):
                # Will compute exact final world coordinates after anim finishes!
                handled = True

        # Execute the animation to advance live geometry state accurately
        try:
            anim.begin()
            anim.interpolate(1.0)
            anim.finish()
        except Exception as exc:
            self.diag("warning", f"Could not finalize .animate on {type(mob).__name__}: {exc}")
            return handled

        # Compute exact post-position MoveTo for layout-based methods (move_to/next_to/to_corner/etc.)
        if not handled_move_via_method:
            for oid in obj_ids:
                lmob = self.id_to_mob.get(oid)
                if lmob is None or oid not in pre_centers:
                    continue
                px, py = pre_centers[oid]
                nx, ny = float(lmob.get_center()[0]), float(lmob.get_center()[1])
                if math.hypot(nx - px, ny - py) > 0.015:
                    self._add_clip(oid, "MoveTo", t0, dur, rf, target_x=round(nx, 3), target_y=round(ny, 3))
                    handled = True

        if not handled:
            # Generic fallback: detect uniform scale change if any
            for oid in obj_ids:
                lmob = self.id_to_mob.get(oid)
                if lmob is None or oid not in pre_widths:
                    continue
                ratio = float(lmob.width) / pre_widths[oid]
                if abs(ratio - 1.0) > 0.05:
                    self._add_clip(oid, "ScaleTo", t0, dur, rf, factor=round(ratio, 3))
                    handled = True
        return handled

    def _compile_leaf_animation(self, anim: Any, t0: float, dur: float, scene: Scene) -> None:
        if isinstance(anim, Wait):
            return

        mob = getattr(anim, "mobject", None)
        if mob is None:
            return

        # Special handling: ValueTracker animations drive TracedPath & always_redraw
        if isinstance(mob, ValueTracker):
            if not self.warned_value_tracker:
                self.diag(
                    "info",
                    "ValueTracker detected: stepping tracker to bake TracedPath curves and sample always_redraw visuals.",
                )
                self.warned_value_tracker = True
            self._step_value_tracker(anim, t0, dur, scene)
            return

        rf = _match_rate_func_name(getattr(anim, "rate_func", None))
        is_method_anim = type(anim).__name__ == "_MethodAnimation" or hasattr(anim, "methods")

        # Exact Transform / ReplacementTransform ONLY (FadeIn, GrowFromCenter, Indicate, etc. all subclass Transform!)
        if type(anim) in (ReplacementTransform, Transform):
            target = getattr(anim, "target_mobject", None)
            src_ids = self.register_mobject(mob)
            if target is None:
                return
            tgt_ids = self.register_mobject(target, initially_visible=False)
            is_replace = type(anim) is ReplacementTransform
            clip_kind = "ReplacementTransform" if is_replace else "TransformTo"
            n_pair = min(len(src_ids), len(tgt_ids))
            for i in range(n_pair):
                self._add_clip(src_ids[i], clip_kind, t0, dur, rf, target_id=tgt_ids[i])
            # Handle mismatched group counts gracefully
            for extra_src in src_ids[n_pair:]:
                self._add_clip(extra_src, "FadeOut", t0, dur, rf)
            for extra_tgt in tgt_ids[n_pair:]:
                self._add_clip(extra_tgt, "FadeIn", t0, dur, rf)
            try:
                anim.begin()
                anim.interpolate(1.0)
                anim.finish()
            except Exception:
                pass
            return

        obj_ids = self.register_mobject(mob)
        if not obj_ids:
            return

        if is_method_anim:
            ok = self._compile_method_animation(anim, t0, dur, rf, mob, obj_ids)
            if not ok:
                self.diag(
                    "warning",
                    f"Unsupported .animate method on {type(mob).__name__} at t={t0:.2f}s (geometry state preserved).",
                )
            return

        # Standard Entrance / Exit / Transform / Emphasis Animations
        cls_name = type(anim).__name__

        if isinstance(anim, (Create, ShowCreation)):
            for oid in obj_ids:
                self._add_clip(oid, "Create", t0, dur, rf)
        elif isinstance(anim, FadeIn):
            sv = getattr(anim, "shift_vector", None)
            sx, sy = (float(sv[0]), float(sv[1])) if sv is not None and len(sv) >= 2 else (0.0, 0.0)
            extra = {"shift_x": round(sx, 3), "shift_y": round(sy, 3)} if abs(sx) > 1e-3 or abs(sy) > 1e-3 else {}
            for oid in obj_ids:
                self._add_clip(oid, "FadeIn", t0, dur, rf, **extra)
        elif isinstance(anim, (Write, AddTextLetterByLetter)):
            for oid in obj_ids:
                self._add_clip(oid, "Write", t0, dur, rf)
        elif isinstance(anim, DrawBorderThenFill):
            for oid in obj_ids:
                self._add_clip(oid, "DrawBorderThenFill", t0, dur, rf)
        elif isinstance(anim, (GrowFromCenter, GrowFromPoint, GrowFromEdge, GrowArrow)):
            for oid in obj_ids:
                self._add_clip(oid, "GrowFromCenter", t0, dur, rf)
        elif isinstance(anim, SpinInFromNothing):
            for oid in obj_ids:
                self._add_clip(oid, "SpinInFromNothing", t0, dur, rf)
        elif isinstance(anim, (Uncreate, Unwrite)):
            for oid in obj_ids:
                self._add_clip(oid, "Uncreate", t0, dur, rf)
        elif isinstance(anim, FadeOut):
            sv = getattr(anim, "shift_vector", None)
            sx, sy = (float(sv[0]), float(sv[1])) if sv is not None and len(sv) >= 2 else (0.0, 0.0)
            extra = {"shift_x": round(sx, 3), "shift_y": round(sy, 3)} if abs(sx) > 1e-3 or abs(sy) > 1e-3 else {}
            for oid in obj_ids:
                self._add_clip(oid, "FadeOut", t0, dur, rf, **extra)
        elif isinstance(anim, ShrinkToCenter):
            for oid in obj_ids:
                self._add_clip(oid, "ShrinkToCenter", t0, dur, rf)
        elif isinstance(anim, Rotate):
            ang_deg = float(getattr(anim, "angle", np.pi / 2)) / DEGREES
            for oid in obj_ids:
                self._add_clip(oid, "RotateBy", t0, dur, rf, angle=round(ang_deg, 2))
        elif isinstance(anim, Indicate):
            col = extract_color_hex(getattr(anim, "color", "#fde047"), "#fde047")
            sf = float(getattr(anim, "scale_factor", 1.2))
            for oid in obj_ids:
                self._add_clip(oid, "Indicate", t0, dur, rf, color=col, scale_factor=round(sf, 2))
        elif isinstance(anim, Circumscribe):
            col = extract_color_hex(getattr(anim, "color", "#fde047"), "#fde047")
            for oid in obj_ids:
                self._add_clip(oid, "Circumscribe", t0, dur, rf, color=col)
        elif isinstance(anim, Flash):
            col = extract_color_hex(getattr(anim, "color", "#fde047"), "#fde047")
            for oid in obj_ids:
                self._add_clip(oid, "Flash", t0, dur, rf, color=col)
        elif isinstance(anim, Wiggle):
            sv = float(getattr(anim, "scale_value", 1.15))
            for oid in obj_ids:
                self._add_clip(oid, "Wiggle", t0, dur, rf, scale_value=round(sv, 2))
        elif anim.is_introducer():
            self.diag("warning", f"Mapped unsupported introducer '{cls_name}' to FadeIn.")
            for oid in obj_ids:
                self._add_clip(oid, "FadeIn", t0, dur, rf)
        elif anim.is_remover():
            self.diag("warning", f"Mapped unsupported remover '{cls_name}' to FadeOut.")
            for oid in obj_ids:
                self._add_clip(oid, "FadeOut", t0, dur, rf)
        else:
            self.diag("warning", f"Skipped unsupported animation '{cls_name}' at t={t0:.2f}s.")

        try:
            anim.begin()
            anim.interpolate(1.0)
            anim.finish()
        except Exception:
            pass

    def _step_value_tracker(self, anim: Any, t0: float, dur: float, scene: Scene) -> None:
        """Advance a ValueTracker animation over discrete ticks to bake TracedPath & updaters."""
        n_steps = 36
        dt = dur / n_steps
        rf = _match_rate_func_name(getattr(anim, "rate_func", None))
        try:
            anim.begin()
            for i in range(1, n_steps + 1):
                anim.interpolate(i / n_steps)
                # Trigger updaters on all tracked dynamic mobjects and TracedPaths
                for mob in list(scene.mobjects):
                    if isinstance(mob, ValueTracker):
                        continue
                    for upd in list(getattr(mob, "updaters", [])):
                        try:
                            sig = inspect.signature(upd)
                            if len(sig.parameters) >= 2:
                                upd(mob, dt)
                            else:
                                upd(mob)
                        except Exception:
                            pass
            anim.finish()
        except Exception as exc:
            self.diag("warning", f"Error while stepping ValueTracker: {exc}")

        # Bake accumulated TracedPaths as editable bezier_path curves animated with Create
        for tp, name_hint in self.traced_paths:
            if getattr(tp, "points", None) is not None and len(tp.points) >= 4:
                ids = self.register_mobject(tp, name_hint=name_hint, initially_visible=False)
                for oid in ids:
                    # Update existing object if previously registered empty
                    obj = self.project.get_object(oid)
                    if obj is not None:
                        updated = decompile_mobject(tp, name=obj.name, z_index=obj.z_index, obj_id=oid)
                        obj.x, obj.y = updated.x, updated.y
                        obj.params = updated.params
                        obj.color = updated.color
                        obj.stroke_width = updated.stroke_width
                    self._add_clip(oid, "Create", t0, dur, rf)

        # Capture baked snapshot of always_redraw mobjects (at end state)
        for dyn_mob, name_hint in self.always_redraw_mobs:
            if not self.warned_always_redraw:
                self.diag(
                    "warning",
                    "always_redraw mobjects cannot run live Python updaters in the visual timeline; "
                    "a static snapshot at the ValueTracker end state was imported.",
                )
                self.warned_always_redraw = True
            ids = self.register_mobject(dyn_mob, name_hint=name_hint, initially_visible=False)
            for oid in ids:
                obj = self.project.get_object(oid)
                if obj is not None:
                    updated = decompile_mobject(dyn_mob, name=obj.name, z_index=obj.z_index, obj_id=oid)
                    obj.x, obj.y = updated.x, updated.y
                    obj.kind = updated.kind
                    obj.params = updated.params
                    obj.color = updated.color
                    obj.fill_color = updated.fill_color
                    obj.fill_opacity = updated.fill_opacity
                    obj.stroke_width = updated.stroke_width
                self._add_clip(oid, "FadeIn", t0, min(dur, 0.6), "smooth")


def compile_manim_code(
    source: str,
    scene_name: str | None = None,
    project_name: str | None = None,
) -> CompileResult:
    """Compile a 2D Manim CE Python script into an editable ManimStudio Project."""
    diagnostics: list[CompilerDiagnostic] = []

    try:
        ast.parse(source)
    except SyntaxError as exc:
        return CompileResult(
            ok=False,
            project=None,
            scene_name="",
            diagnostics=[CompilerDiagnostic("error", f"Syntax error: {exc.msg}", line=exc.lineno)],
        )

    scenes = list_scenes_in_source(source)
    if not scenes:
        return CompileResult(
            ok=False,
            project=None,
            scene_name="",
            diagnostics=[CompilerDiagnostic("error", "No Scene subclass found in script.")],
        )

    target_name = scene_name
    is_3d = False
    if target_name is None:
        target_name, is_3d = scenes[0]
    else:
        for s_name, s_3d in scenes:
            if s_name == target_name:
                is_3d = s_3d
                break

    if is_3d:
        return CompileResult(
            ok=False,
            project=None,
            scene_name=target_name,
            diagnostics=[
                CompilerDiagnostic(
                    "error",
                    f"Scene '{target_name}' is a 3D ThreeDScene. The visual editor compiler supports 2D Scene scripts only; keep 3D scenes in Custom IDE mode.",
                )
            ],
        )

    # Execute script cleanly inside an isolated module namespace
    mod = types.ModuleType("_manim_compile_target")
    try:
        exec(compile(source, "<manim_script>", "exec"), mod.__dict__)  # noqa: S102
    except Exception as exc:
        return CompileResult(
            ok=False,
            project=None,
            scene_name=target_name,
            diagnostics=[CompilerDiagnostic("error", f"Execution error while importing script: {type(exc).__name__}: {exc}")],
        )

    scene_cls = getattr(mod, target_name, None)
    if scene_cls is None or not isinstance(scene_cls, type) or not issubclass(scene_cls, Scene):
        return CompileResult(
            ok=False,
            project=None,
            scene_name=target_name,
            diagnostics=[CompilerDiagnostic("error", f"Class '{target_name}' is not a valid Manim Scene.")],
        )

    if issubclass(scene_cls, ThreeDScene):
        return CompileResult(
            ok=False,
            project=None,
            scene_name=target_name,
            diagnostics=[
                CompilerDiagnostic(
                    "error",
                    f"Scene '{target_name}' inherits from ThreeDScene and cannot be compiled to the 2D visual editor.",
                )
            ],
        )

    project = Project(
        settings=ProjectSettings(
            name=project_name or target_name,
            width=1920,
            height=1080,
            fps=30,
            duration=6.0,
            background_color="#0f111a",
            preview_height=360,
        ),
        objects=[],
        clips=[],
        mode="visual",
        custom_code="",
    )
    harness = _CompilerHarness(project)

    class _InstrumentedScene(scene_cls):  # type: ignore[valid-type, misc]
        def add(self, *mobjects: Mobject):
            inferred = _infer_caller_names(list(mobjects))
            harness.mob_names.update(inferred)
            for m in mobjects:
                if m not in self.mobjects:
                    self.mobjects.append(m)
                if isinstance(m, ValueTracker):
                    continue
                if isinstance(m, TracedPath):
                    if not any(existing is m for existing, _ in harness.traced_paths):
                        harness.traced_paths.append((m, inferred.get(id(m), "Traced Path")))
                    continue
                if harness._is_dynamic_redraw(m):
                    if not any(existing is m for existing, _ in harness.always_redraw_mobs):
                        harness.always_redraw_mobs.append((m, inferred.get(id(m), type(m).__name__)))
                    continue
                init_vis = harness.t_cursor <= 1e-4
                ids = harness.register_mobject(m, name_hint=inferred.get(id(m)), initially_visible=init_vis)
                if not init_vis:
                    for oid in ids:
                        harness._add_clip(oid, "FadeIn", harness.t_cursor, 0.15, "smooth")
            return self

        def remove(self, *mobjects: Mobject):
            for m in mobjects:
                if m in self.mobjects:
                    self.mobjects.remove(m)
                ids = harness.mob_to_ids.get(id(m), [])
                for oid in ids:
                    harness._add_clip(oid, "FadeOut", harness.t_cursor, 0.15, "smooth")
            return self

        def wait(self, duration: float = 1.0, *args, **kwargs):
            harness.t_cursor += max(0.0, float(duration))
            return self

        def play(self, *args, **kwargs):
            if not args:
                return self
            play_rt = kwargs.get("run_time")
            play_rf = kwargs.get("rate_func")

            # Gather mobject targets to infer readable local variable names
            raw_mobs: list[Any] = []
            for a in args:
                mob = getattr(a, "mobject", None)
                if mob is not None:
                    raw_mobs.append(mob)
                tgt = getattr(a, "target_mobject", None)
                if tgt is not None:
                    raw_mobs.append(tgt)
            harness.mob_names.update(_infer_caller_names(raw_mobs))

            prepared: list[Any] = []
            for a in args:
                pa = prepare_animation(a)
                if play_rt is not None and not isinstance(pa, (AnimationGroup, LaggedStart, Succession)):
                    pa.run_time = float(play_rt)
                if play_rf is not None and not isinstance(pa, (AnimationGroup, LaggedStart, Succession)):
                    pa.rate_func = play_rf
                prepared.append(pa)

            # Respect explicit run_time on top-level call
            natural_max = max((float(getattr(p, "run_time", 1.0) or 1.0) for p in prepared), default=1.0)
            total_rt = float(play_rt) if play_rt is not None else natural_max
            scale = (total_rt / natural_max) if (play_rt is not None and natural_max > 1e-4) else 1.0

            base_t = harness.t_cursor
            for pa in prepared:
                leaves = _unpack_animations(pa, start_offset=0.0, scale_rt=scale)
                for offset, dur, leaf in leaves:
                    harness._compile_leaf_animation(leaf, base_t + offset, dur, self)

            harness.t_cursor += max(0.05, total_rt)
            return self

    with tempconfig(
        {
            "write_to_movie": False,
            "disable_caching": True,
            "verbosity": "ERROR",
            "progress_bar": "none",
        }
    ):
        try:
            instance = _InstrumentedScene()
            instance.setup()
            instance.construct()
            instance.tear_down()
            # Copy background color from camera
            bg = getattr(instance.camera, "background_color", None)
            if bg is not None:
                project.settings.background_color = extract_color_hex(bg, "#0f111a")
        except Exception as exc:
            diagnostics.append(
                CompilerDiagnostic(
                    "error",
                    f"Runtime error during scene compilation ({target_name}): {type(exc).__name__}: {exc}",
                )
            )
            diagnostics.extend(harness.diagnostics)
            return CompileResult(
                ok=False,
                project=None,
                scene_name=target_name,
                diagnostics=diagnostics,
            )

    project.settings.duration = max(2.0, round(harness.t_cursor, 2))
    diagnostics.extend(harness.diagnostics)

    n_warn = sum(1 for d in diagnostics if d.level == "warning")
    stats = {
        "objects": len(project.objects),
        "clips": len(project.clips),
        "duration": project.settings.duration,
        "warnings": n_warn,
    }
    return CompileResult(
        ok=True,
        project=project,
        scene_name=target_name,
        diagnostics=diagnostics,
        stats=stats,
    )


def compile_manim_file(
    path: str | Path,
    scene_name: str | None = None,
) -> CompileResult:
    p = Path(path)
    source = p.read_text(encoding="utf-8")
    return compile_manim_code(source, scene_name=scene_name, project_name=p.stem.replace("_", " ").title())


def cli_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile a 2D Manim CE script into a ManimStudio .mstudio.json project.")
    parser.add_argument("input", help="Path to input Manim Python script (.py)")
    parser.add_argument("-o", "--output", required=True, help="Path to output .mstudio.json file")
    parser.add_argument("--scene", default=None, help="Scene class name to compile")
    args = parser.parse_args(argv)

    result = compile_manim_file(args.input, scene_name=args.scene)
    for d in result.diagnostics:
        print(f"[{d.level.upper()}] {d.message}", file=sys.stderr)
    if not result.ok or result.project is None:
        return 1
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    result.project.save(out)
    print(
        f"Compiled '{result.scene_name}' -> {out} "
        f"({result.stats['objects']} objects, {result.stats['clips']} clips, {result.stats['duration']}s)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(cli_main())
