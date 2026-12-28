"""Core data models and catalogs for ManimStudio projects."""

from __future__ import annotations

import copy
import hashlib
import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def new_id(prefix: str = "id") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


OBJECT_CATALOG: dict[str, dict[str, Any]] = {
    "circle": {
        "label": "Circle",
        "category": "Shapes",
        "icon": "◯",
        "default_entrance": "Create",
        "color": "#38bdf8",
        "fill_color": "#0284c7",
        "fill_opacity": 0.25,
        "params": {"radius": 1.0},
    },
    "square": {
        "label": "Square",
        "category": "Shapes",
        "icon": "□",
        "default_entrance": "Create",
        "color": "#34d399",
        "fill_color": "#059669",
        "fill_opacity": 0.25,
        "params": {"side_length": 1.8},
    },
    "rectangle": {
        "label": "Rectangle",
        "category": "Shapes",
        "icon": "▭",
        "default_entrance": "Create",
        "color": "#60a5fa",
        "fill_color": "#2563eb",
        "fill_opacity": 0.25,
        "params": {"width": 2.6, "height": 1.5},
    },
    "rounded_rectangle": {
        "label": "Rounded Rect",
        "category": "Shapes",
        "icon": "▢",
        "default_entrance": "DrawBorderThenFill",
        "color": "#818cf8",
        "fill_color": "#4f46e5",
        "fill_opacity": 0.25,
        "params": {"width": 2.8, "height": 1.4, "corner_radius": 0.25},
    },
    "triangle": {
        "label": "Triangle",
        "category": "Shapes",
        "icon": "△",
        "default_entrance": "Create",
        "color": "#f472b6",
        "fill_color": "#db2777",
        "fill_opacity": 0.25,
        "params": {},
    },
    "regular_polygon": {
        "label": "Polygon",
        "category": "Shapes",
        "icon": "⬡",
        "default_entrance": "Create",
        "color": "#fbbf24",
        "fill_color": "#d97706",
        "fill_opacity": 0.22,
        "params": {"n": 6, "radius": 1.1},
    },
    "star": {
        "label": "Star",
        "category": "Shapes",
        "icon": "★",
        "default_entrance": "SpinInFromNothing",
        "color": "#facc15",
        "fill_color": "#eab308",
        "fill_opacity": 0.3,
        "params": {"n": 5, "outer_radius": 1.1, "inner_radius": 0.5},
    },
    "annulus": {
        "label": "Annulus",
        "category": "Shapes",
        "icon": "◎",
        "default_entrance": "Create",
        "color": "#2dd4bf",
        "fill_color": "#0d9488",
        "fill_opacity": 0.45,
        "params": {"inner_radius": 0.6, "outer_radius": 1.1},
    },
    "dot": {
        "label": "Dot",
        "category": "Lines & Graphs",
        "icon": "●",
        "default_entrance": "GrowFromCenter",
        "color": "#f59e0b",
        "fill_color": "#f59e0b",
        "fill_opacity": 1.0,
        "params": {"radius": 0.14},
    },
    "line": {
        "label": "Line",
        "category": "Lines & Graphs",
        "icon": "╱",
        "default_entrance": "Create",
        "color": "#cbd5e1",
        "fill_color": "#cbd5e1",
        "fill_opacity": 0.0,
        "params": {"start_x": -1.5, "start_y": -0.5, "end_x": 1.5, "end_y": 0.5},
    },
    "arrow": {
        "label": "Arrow",
        "category": "Lines & Graphs",
        "icon": "➜",
        "default_entrance": "Create",
        "color": "#fb923c",
        "fill_color": "#fb923c",
        "fill_opacity": 1.0,
        "params": {"start_x": -1.4, "start_y": 0.0, "end_x": 1.4, "end_y": 0.0, "buff": 0.0},
    },
    "axes": {
        "label": "Axes",
        "category": "Lines & Graphs",
        "icon": "┼",
        "default_entrance": "Create",
        "color": "#94a3b8",
        "fill_color": "#94a3b8",
        "fill_opacity": 0.0,
        "params": {
            "x_min": -3.0,
            "x_max": 3.0,
            "x_step": 1.0,
            "y_min": -2.0,
            "y_max": 2.0,
            "y_step": 1.0,
            "x_length": 7.0,
            "y_length": 4.0,
        },
    },
    "function_graph": {
        "label": "Function Plot",
        "category": "Lines & Graphs",
        "icon": "∿",
        "default_entrance": "Create",
        "color": "#38bdf8",
        "fill_color": "#38bdf8",
        "fill_opacity": 0.0,
        "params": {
            "expression": "sin(x)",
            "x_min": -3.14,
            "x_max": 3.14,
            "x_scale": 1.0,
            "y_scale": 1.0,
        },
    },
    "text": {
        "label": "Text",
        "category": "Text & Math",
        "icon": "T",
        "default_entrance": "Write",
        "color": "#f8fafc",
        "fill_color": "#f8fafc",
        "fill_opacity": 1.0,
        "params": {
            "text": "Manim Studio",
            "font_size": 48,
            "font": "",
        },
    },
    "mathtex": {
        "label": "MathTex",
        "category": "Text & Math",
        "icon": "∑",
        "default_entrance": "Write",
        "color": "#fde047",
        "fill_color": "#fde047",
        "fill_opacity": 1.0,
        "params": {
            "latex": r"e^{i\pi} + 1 = 0",
            "font_size": 52,
        },
    },
    "polygon": {
        "label": "Polygon",
        "category": "Shapes",
        "icon": "▱",
        "default_entrance": "Create",
        "color": "#a78bfa",
        "fill_color": "#6d28d9",
        "fill_opacity": 0.28,
        "params": {
            "vertices": [[-1.0, -0.7], [1.0, -0.7], [0.6, 0.9], [-0.8, 0.7]],
        },
    },
    "arc": {
        "label": "Arc",
        "category": "Shapes",
        "icon": "⌒",
        "default_entrance": "Create",
        "color": "#fbbf24",
        "fill_color": "#fbbf24",
        "fill_opacity": 0.0,
        "params": {
            "radius": 1.0,
            "start_angle": 0.0,
            "angle": 120.0,
        },
    },
    "dashed_line": {
        "label": "Dashed Line",
        "category": "Lines & Graphs",
        "icon": "┄",
        "default_entrance": "Create",
        "color": "#94a3b8",
        "fill_color": "#94a3b8",
        "fill_opacity": 0.0,
        "params": {
            "start_x": -1.5,
            "start_y": 0.0,
            "end_x": 1.5,
            "end_y": 0.0,
            "dash_length": 0.14,
        },
    },
    "number_plane": {
        "label": "Number Plane",
        "category": "Lines & Graphs",
        "icon": "⊞",
        "default_entrance": "Create",
        "color": "#38bdf8",
        "fill_color": "#38bdf8",
        "fill_opacity": 0.0,
        "params": {
            "x_min": -7.0,
            "x_max": 7.0,
            "x_step": 1.0,
            "y_min": -4.0,
            "y_max": 4.0,
            "y_step": 1.0,
            "x_length": 14.0,
            "y_length": 8.0,
            "faded_line_ratio": 2,
        },
    },
    "bezier_path": {
        "label": "Bezier Path",
        "category": "Lines & Graphs",
        "icon": "〰",
        "default_entrance": "Create",
        "color": "#f472b6",
        "fill_color": "#f472b6",
        "fill_opacity": 0.0,
        "params": {
            "subpaths": [[[-1.5, 0.0], [-0.5, 1.2], [0.5, -1.2], [1.5, 0.0]]],
        },
    },
    "fourier_epicycles": {
        "label": "Fourier Epicycles",
        "category": "Lines & Graphs",
        "icon": "◌",
        "default_entrance": "Create",
        "color": "#f472b6",
        "fill_color": "#f472b6",
        "fill_opacity": 0.0,
        "params": {
            "shape": "heart",
            "harmonics": 15,
            "radius_scale": 0.145,
            "circle_color": "#38bdf8",
            "alt_circle_color": "#818cf8",
            "vector_color": "#e2e8f0",
            "tip_color": "#fb7185",
            "ref_color": "#1e293b",
            "show_ref": True,
        },
    },
}

ANIMATION_CATEGORIES: dict[str, str] = {
    "entrance": "#10b981",
    "exit": "#ef4444",
    "transform": "#3b82f6",
    "emphasis": "#a855f7",
}

ANIMATION_CATALOG: dict[str, dict[str, Any]] = {
    # Entrance
    "Create": {"category": "entrance", "color": "#10b981", "duration": 1.0, "params": {}},
    "FadeIn": {"category": "entrance", "color": "#10b981", "duration": 0.8, "params": {}},
    "Write": {"category": "entrance", "color": "#10b981", "duration": 1.2, "params": {}},
    "GrowFromCenter": {"category": "entrance", "color": "#10b981", "duration": 0.8, "params": {}},
    "DrawBorderThenFill": {"category": "entrance", "color": "#10b981", "duration": 1.2, "params": {}},
    "SpinInFromNothing": {"category": "entrance", "color": "#10b981", "duration": 1.0, "params": {}},
    # Exit
    "Uncreate": {"category": "exit", "color": "#ef4444", "duration": 0.9, "params": {}},
    "FadeOut": {"category": "exit", "color": "#ef4444", "duration": 0.8, "params": {}},
    "ShrinkToCenter": {"category": "exit", "color": "#ef4444", "duration": 0.8, "params": {}},
    # Transform
    "MoveTo": {
        "category": "transform",
        "color": "#3b82f6",
        "duration": 1.0,
        "params": {"target_x": 2.0, "target_y": 0.0},
    },
    "Shift": {
        "category": "transform",
        "color": "#3b82f6",
        "duration": 1.0,
        "params": {"dx": 1.5, "dy": 0.5},
    },
    "ScaleTo": {
        "category": "transform",
        "color": "#3b82f6",
        "duration": 0.8,
        "params": {"factor": 1.5},
    },
    "RotateBy": {
        "category": "transform",
        "color": "#3b82f6",
        "duration": 1.0,
        "params": {"angle": 90.0},
    },
    "SetColor": {
        "category": "transform",
        "color": "#3b82f6",
        "duration": 0.8,
        "params": {"color": "#f43f5e"},
    },
    "SetOpacity": {
        "category": "transform",
        "color": "#3b82f6",
        "duration": 0.6,
        "params": {"opacity": 0.3},
    },
    "ApplyMatrix": {
        "category": "transform",
        "color": "#3b82f6",
        "duration": 1.2,
        "params": {"a": 1.0, "b": 1.0, "c": 0.0, "d": 1.0},
    },
    "TransformTo": {
        "category": "transform",
        "color": "#3b82f6",
        "duration": 1.0,
        "params": {"target_id": ""},
    },
    "ReplacementTransform": {
        "category": "transform",
        "color": "#3b82f6",
        "duration": 1.0,
        "params": {"target_id": ""},
    },
    # Emphasis
    "Indicate": {
        "category": "emphasis",
        "color": "#a855f7",
        "duration": 0.9,
        "params": {"color": "#fde047", "scale_factor": 1.2},
    },
    "Circumscribe": {
        "category": "emphasis",
        "color": "#a855f7",
        "duration": 1.0,
        "params": {"color": "#fde047"},
    },
    "Flash": {
        "category": "emphasis",
        "color": "#a855f7",
        "duration": 0.8,
        "params": {"color": "#fde047"},
    },
    "Wiggle": {
        "category": "emphasis",
        "color": "#a855f7",
        "duration": 0.9,
        "params": {"scale_value": 1.15},
    },
}

RATE_FUNCTIONS: list[str] = [
    "smooth",
    "linear",
    "rush_into",
    "rush_from",
    "there_and_back",
    "ease_in_out_cubic",
    "ease_out_bounce",
]

RESOLUTION_PRESETS: list[tuple[str, int, int]] = [
    ("1080p HD (16:9)", 1920, 1080),
    ("720p HD (16:9)", 1280, 720),
    ("4K UHD (16:9)", 3840, 2160),
    ("Vertical 1080×1920 (9:16)", 1080, 1920),
    ("Square 1080×1080 (1:1)", 1080, 1080),
]

QUALITY_PRESETS: list[tuple[str, str]] = [
    ("480p15 (Draft)", "-ql"),
    ("720p30 (Medium)", "-qm"),
    ("1080p60 (High)", "-qh"),
    ("4K60 (Production)", "-qk"),
]

TRACK_PALETTE: list[str] = [
    "#38bdf8",
    "#34d399",
    "#fbbf24",
    "#f472b6",
    "#a78bfa",
    "#fb923c",
    "#2dd4bf",
    "#60a5fa",
]


@dataclass
class ProjectSettings:
    name: str = "Untitled Manim Project"
    width: int = 1920
    height: int = 1080
    fps: int = 30
    duration: float = 8.0
    background_color: str = "#0f111a"
    preview_height: int = 360
    quality_preset: str = "720p30 (Medium)"
    credits: str = ""

    @property
    def aspect_ratio(self) -> float:
        return self.width / max(self.height, 1)

    @property
    def frame_height(self) -> float:
        return 8.0

    @property
    def frame_width(self) -> float:
        return self.frame_height * self.aspect_ratio

    @property
    def preview_width(self) -> int:
        w = int(round(self.preview_height * self.aspect_ratio))
        return max(160, w + (w % 2))

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "duration": self.duration,
            "background_color": self.background_color,
            "preview_height": self.preview_height,
            "quality_preset": self.quality_preset,
            "credits": self.credits,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProjectSettings":
        return cls(
            name=str(data.get("name", "Untitled Manim Project")),
            width=int(data.get("width", 1920)),
            height=int(data.get("height", 1080)),
            fps=int(data.get("fps", 30)),
            duration=float(data.get("duration", 8.0)),
            background_color=str(data.get("background_color", "#0f111a")),
            preview_height=int(data.get("preview_height", 360)),
            quality_preset=str(data.get("quality_preset", "720p30 (Medium)")),
            credits=str(data.get("credits", "")),
        )


@dataclass
class SceneObject:
    id: str
    name: str
    kind: str
    x: float = 0.0
    y: float = 0.0
    z_index: int = 0
    scale: float = 1.0
    rotation: float = 0.0  # degrees
    color: str = "#58a6ff"
    fill_color: str = "#1f6feb"
    fill_opacity: float = 0.25
    stroke_width: float = 4.0
    opacity: float = 1.0
    initially_visible: bool = False
    visible: bool = True
    locked: bool = False
    track_color: str = "#38bdf8"
    params: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create_default(
        cls,
        kind: str,
        name: str | None = None,
        index: int = 1,
        **overrides: Any,
    ) -> "SceneObject":
        meta = OBJECT_CATALOG.get(kind, OBJECT_CATALOG["circle"])
        params = copy.deepcopy(meta.get("params", {}))
        if "params" in overrides:
            params.update(overrides.pop("params"))
        obj = cls(
            id=overrides.pop("id", new_id(kind)),
            name=name or f"{meta['label']} {index}",
            kind=kind,
            color=overrides.pop("color", meta["color"]),
            fill_color=overrides.pop("fill_color", meta["fill_color"]),
            fill_opacity=overrides.pop("fill_opacity", meta["fill_opacity"]),
            track_color=overrides.pop(
                "track_color", TRACK_PALETTE[(index - 1) % len(TRACK_PALETTE)]
            ),
            params=params,
        )
        for k, v in overrides.items():
            if hasattr(obj, k):
                setattr(obj, k, v)
        return obj

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "kind": self.kind,
            "x": float(self.x),
            "y": float(self.y),
            "z_index": int(self.z_index),
            "scale": float(self.scale),
            "rotation": float(self.rotation),
            "color": self.color,
            "fill_color": self.fill_color,
            "fill_opacity": float(self.fill_opacity),
            "stroke_width": float(self.stroke_width),
            "opacity": float(self.opacity),
            "initially_visible": bool(self.initially_visible),
            "visible": bool(self.visible),
            "locked": bool(self.locked),
            "track_color": self.track_color,
            "params": copy.deepcopy(self.params),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SceneObject":
        return cls(
            id=str(data["id"]),
            name=str(data.get("name", "Object")),
            kind=str(data.get("kind", "circle")),
            x=float(data.get("x", 0.0)),
            y=float(data.get("y", 0.0)),
            z_index=int(data.get("z_index", 0)),
            scale=float(data.get("scale", 1.0)),
            rotation=float(data.get("rotation", 0.0)),
            color=str(data.get("color", "#58a6ff")),
            fill_color=str(data.get("fill_color", "#1f6feb")),
            fill_opacity=float(data.get("fill_opacity", 0.25)),
            stroke_width=float(data.get("stroke_width", 4.0)),
            opacity=float(data.get("opacity", 1.0)),
            initially_visible=bool(data.get("initially_visible", False)),
            visible=bool(data.get("visible", True)),
            locked=bool(data.get("locked", False)),
            track_color=str(data.get("track_color", "#38bdf8")),
            params=copy.deepcopy(data.get("params", {})),
        )


@dataclass
class AnimationClip:
    id: str
    object_id: str
    anim_type: str
    start_time: float = 0.0
    duration: float = 1.0
    rate_func: str = "smooth"
    params: dict[str, Any] = field(default_factory=dict)

    @property
    def end_time(self) -> float:
        return self.start_time + max(self.duration, 0.05)

    @property
    def category(self) -> str:
        return ANIMATION_CATALOG.get(self.anim_type, {}).get("category", "transform")

    @property
    def color(self) -> str:
        return ANIMATION_CATALOG.get(self.anim_type, {}).get("color", "#3b82f6")

    @classmethod
    def create_default(
        cls,
        object_id: str,
        anim_type: str,
        start_time: float = 0.0,
        duration: float | None = None,
        rate_func: str = "smooth",
        **param_overrides: Any,
    ) -> "AnimationClip":
        meta = ANIMATION_CATALOG.get(anim_type, ANIMATION_CATALOG["FadeIn"])
        params = copy.deepcopy(meta.get("params", {}))
        params.update(param_overrides)
        return cls(
            id=new_id("clip"),
            object_id=object_id,
            anim_type=anim_type,
            start_time=max(0.0, float(start_time)),
            duration=max(0.1, float(duration if duration is not None else meta["duration"])),
            rate_func=rate_func,
            params=params,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "object_id": self.object_id,
            "anim_type": self.anim_type,
            "start_time": float(self.start_time),
            "duration": float(self.duration),
            "rate_func": self.rate_func,
            "params": copy.deepcopy(self.params),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AnimationClip":
        return cls(
            id=str(data["id"]),
            object_id=str(data["object_id"]),
            anim_type=str(data.get("anim_type", "FadeIn")),
            start_time=float(data.get("start_time", 0.0)),
            duration=max(0.1, float(data.get("duration", 1.0))),
            rate_func=str(data.get("rate_func", "smooth")),
            params=copy.deepcopy(data.get("params", {})),
        )


@dataclass
class Project:
    settings: ProjectSettings = field(default_factory=ProjectSettings)
    objects: list[SceneObject] = field(default_factory=list)
    clips: list[AnimationClip] = field(default_factory=list)
    mode: str = "visual"  # "visual" | "custom"
    custom_code: str = ""

    def get_object(self, object_id: str | None) -> SceneObject | None:
        if not object_id:
            return None
        for obj in self.objects:
            if obj.id == object_id:
                return obj
        return None

    def get_clip(self, clip_id: str | None) -> AnimationClip | None:
        if not clip_id:
            return None
        for clip in self.clips:
            if clip.id == clip_id:
                return clip
        return None

    def clips_for_object(self, object_id: str) -> list[AnimationClip]:
        return sorted(
            [c for c in self.clips if c.object_id == object_id],
            key=lambda c: (c.start_time, c.end_time),
        )

    def next_z_index(self) -> int:
        if not self.objects:
            return 0
        return max(obj.z_index for obj in self.objects) + 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "mode": self.mode,
            "custom_code": self.custom_code,
            "settings": self.settings.to_dict(),
            "objects": [o.to_dict() for o in self.objects],
            "clips": [c.to_dict() for c in self.clips],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Project":
        settings = ProjectSettings.from_dict(data.get("settings", {}))
        objects = [SceneObject.from_dict(o) for o in data.get("objects", [])]
        clips = [AnimationClip.from_dict(c) for c in data.get("clips", [])]
        return cls(
            settings=settings,
            objects=objects,
            clips=clips,
            mode=str(data.get("mode", "visual")),
            custom_code=str(data.get("custom_code", "")),
        )

    def content_hash(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]

    def save(self, path: str | Path) -> None:
        p = Path(path)
        p.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "Project":
        p = Path(path)
        data = json.loads(p.read_text(encoding="utf-8"))
        return cls.from_dict(data)
