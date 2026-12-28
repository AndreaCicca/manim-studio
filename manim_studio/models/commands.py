"""QUndoCommand subclasses for ManimStudio editing operations."""

from __future__ import annotations

import copy
from typing import Any, Callable

from PySide6.QtGui import QUndoCommand

from manim_studio.models.project import AnimationClip, Project, ProjectSettings, SceneObject

NotifyCallback = Callable[[str], None]


class AddObjectCommand(QUndoCommand):
    def __init__(
        self,
        project: Project,
        obj: SceneObject,
        initial_clip: AnimationClip | None,
        notify: NotifyCallback,
        description: str | None = None,
    ) -> None:
        super().__init__(description or f"Add {obj.name}")
        self.project = project
        self.obj_data = obj.to_dict()
        self.clip_data = initial_clip.to_dict() if initial_clip else None
        self.notify = notify

    def redo(self) -> None:
        if self.project.get_object(self.obj_data["id"]) is None:
            self.project.objects.append(SceneObject.from_dict(self.obj_data))
        if self.clip_data and self.project.get_clip(self.clip_data["id"]) is None:
            self.project.clips.append(AnimationClip.from_dict(self.clip_data))
        self.notify(f"object_added:{self.obj_data['id']}")

    def undo(self) -> None:
        obj_id = self.obj_data["id"]
        self.project.objects = [o for o in self.project.objects if o.id != obj_id]
        if self.clip_data:
            clip_id = self.clip_data["id"]
            self.project.clips = [c for c in self.project.clips if c.id != clip_id]
        self.notify("object_removed")


class RemoveObjectCommand(QUndoCommand):
    def __init__(
        self,
        project: Project,
        object_id: str,
        notify: NotifyCallback,
    ) -> None:
        obj = project.get_object(object_id)
        super().__init__(f"Delete {obj.name if obj else 'Object'}")
        self.project = project
        self.object_id = object_id
        self.notify = notify
        self.index = next(
            (i for i, o in enumerate(project.objects) if o.id == object_id), -1
        )
        self.obj_data = obj.to_dict() if obj else None
        self.clips_data = [
            c.to_dict() for c in project.clips if c.object_id == object_id
        ]

    def redo(self) -> None:
        self.project.objects = [
            o for o in self.project.objects if o.id != self.object_id
        ]
        self.project.clips = [
            c for c in self.project.clips if c.object_id != self.object_id
        ]
        self.notify("object_removed")

    def undo(self) -> None:
        if self.obj_data is None:
            return
        idx = max(0, min(self.index, len(self.project.objects)))
        self.project.objects.insert(idx, SceneObject.from_dict(self.obj_data))
        for cdata in self.clips_data:
            if self.project.get_clip(cdata["id"]) is None:
                self.project.clips.append(AnimationClip.from_dict(cdata))
        self.notify(f"object_added:{self.obj_data['id']}")


class UpdateObjectCommand(QUndoCommand):
    MERGE_ID = 1001

    def __init__(
        self,
        project: Project,
        object_id: str,
        old_state: dict[str, Any],
        new_state: dict[str, Any],
        notify: NotifyCallback,
        description: str = "Modify Object",
        merge_key: str | None = None,
    ) -> None:
        super().__init__(description)
        self.project = project
        self.object_id = object_id
        self.old_state = copy.deepcopy(old_state)
        self.new_state = copy.deepcopy(new_state)
        self.notify = notify
        self.merge_key = merge_key

    def id(self) -> int:
        return self.MERGE_ID if self.merge_key else -1

    def mergeWith(self, other: QUndoCommand) -> bool:
        if not isinstance(other, UpdateObjectCommand):
            return False
        if (
            not self.merge_key
            or self.merge_key != other.merge_key
            or self.object_id != other.object_id
        ):
            return False
        self.new_state = copy.deepcopy(other.new_state)
        return True

    def _apply(self, state: dict[str, Any]) -> None:
        obj = self.project.get_object(self.object_id)
        if obj is None:
            return
        for k, v in state.items():
            if hasattr(obj, k):
                setattr(obj, k, copy.deepcopy(v))
        self.notify("object_updated")

    def redo(self) -> None:
        self._apply(self.new_state)

    def undo(self) -> None:
        self._apply(self.old_state)


class AddClipCommand(QUndoCommand):
    def __init__(
        self,
        project: Project,
        clip: AnimationClip,
        notify: NotifyCallback,
    ) -> None:
        super().__init__(f"Add {clip.anim_type}")
        self.project = project
        self.clip_data = clip.to_dict()
        self.notify = notify

    def redo(self) -> None:
        if self.project.get_clip(self.clip_data["id"]) is None:
            self.project.clips.append(AnimationClip.from_dict(self.clip_data))
        self.notify(f"clip_added:{self.clip_data['id']}")

    def undo(self) -> None:
        cid = self.clip_data["id"]
        self.project.clips = [c for c in self.project.clips if c.id != cid]
        self.notify("clip_removed")


class RemoveClipCommand(QUndoCommand):
    def __init__(
        self,
        project: Project,
        clip_id: str,
        notify: NotifyCallback,
    ) -> None:
        clip = project.get_clip(clip_id)
        super().__init__(f"Delete {clip.anim_type if clip else 'Clip'}")
        self.project = project
        self.clip_id = clip_id
        self.clip_data = clip.to_dict() if clip else None
        self.notify = notify

    def redo(self) -> None:
        self.project.clips = [c for c in self.project.clips if c.id != self.clip_id]
        self.notify("clip_removed")

    def undo(self) -> None:
        if self.clip_data and self.project.get_clip(self.clip_id) is None:
            self.project.clips.append(AnimationClip.from_dict(self.clip_data))
        self.notify(f"clip_added:{self.clip_data['id']}")


class UpdateClipCommand(QUndoCommand):
    MERGE_ID = 1002

    def __init__(
        self,
        project: Project,
        clip_id: str,
        old_state: dict[str, Any],
        new_state: dict[str, Any],
        notify: NotifyCallback,
        description: str = "Modify Animation",
        merge_key: str | None = None,
    ) -> None:
        super().__init__(description)
        self.project = project
        self.clip_id = clip_id
        self.old_state = copy.deepcopy(old_state)
        self.new_state = copy.deepcopy(new_state)
        self.notify = notify
        self.merge_key = merge_key

    def id(self) -> int:
        return self.MERGE_ID if self.merge_key else -1

    def mergeWith(self, other: QUndoCommand) -> bool:
        if not isinstance(other, UpdateClipCommand):
            return False
        if (
            not self.merge_key
            or self.merge_key != other.merge_key
            or self.clip_id != other.clip_id
        ):
            return False
        self.new_state = copy.deepcopy(other.new_state)
        return True

    def _apply(self, state: dict[str, Any]) -> None:
        clip = self.project.get_clip(self.clip_id)
        if clip is None:
            return
        for k, v in state.items():
            if hasattr(clip, k):
                setattr(clip, k, copy.deepcopy(v))
        self.notify("clip_updated")

    def redo(self) -> None:
        self._apply(self.new_state)

    def undo(self) -> None:
        self._apply(self.old_state)


class UpdateSettingsCommand(QUndoCommand):
    def __init__(
        self,
        project: Project,
        old_settings: dict[str, Any],
        new_settings: dict[str, Any],
        notify: NotifyCallback,
        description: str = "Change Scene Settings",
    ) -> None:
        super().__init__(description)
        self.project = project
        self.old_settings = copy.deepcopy(old_settings)
        self.new_settings = copy.deepcopy(new_settings)
        self.notify = notify

    def redo(self) -> None:
        self.project.settings = ProjectSettings.from_dict(self.new_settings)
        self.notify("settings_updated")

    def undo(self) -> None:
        self.project.settings = ProjectSettings.from_dict(self.old_settings)
        self.notify("settings_updated")


class ReorderObjectsCommand(QUndoCommand):
    def __init__(
        self,
        project: Project,
        old_order: list[tuple[str, int]],
        new_order: list[tuple[str, int]],
        notify: NotifyCallback,
        description: str = "Reorder Layers",
    ) -> None:
        super().__init__(description)
        self.project = project
        self.old_order = old_order
        self.new_order = new_order
        self.notify = notify

    def _apply(self, order: list[tuple[str, int]]) -> None:
        z_map = dict(order)
        for obj in self.project.objects:
            if obj.id in z_map:
                obj.z_index = z_map[obj.id]
        id_rank = {oid: i for i, (oid, _) in enumerate(order)}
        self.project.objects.sort(key=lambda o: id_rank.get(o.id, 9999))
        self.notify("objects_reordered")

    def redo(self) -> None:
        self._apply(self.new_order)

    def undo(self) -> None:
        self._apply(self.old_order)
