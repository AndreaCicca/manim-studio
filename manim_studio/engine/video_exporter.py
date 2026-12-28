"""Video exporter and custom-code Manim CLI runner with ffmpeg frame extraction."""

from __future__ import annotations

import ast
import re
import shutil
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal


def detect_scene_class(code: str) -> str:
    """Return the first Scene subclass defined in Python code, defaulting to MainScene."""
    try:
        tree = ast.parse(code)
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                for base in node.bases:
                    if isinstance(base, ast.Name) and "Scene" in base.id:
                        return node.name
                    if isinstance(base, ast.Attribute) and "Scene" in base.attr:
                        return node.name
    except SyntaxError:
        pass
    return "MainScene"


class VideoExporter(QObject):
    """Runs Manim CLI to export MP4/GIF or extract frames for custom-code canvas preview."""

    log_output = Signal(str, bool)  # text, is_error
    progress_changed = Signal(int)  # 0..100
    export_finished = Signal(bool, str, str)  # ok, output_path, error
    preview_ready = Signal(bool, list, float, str)  # ok, frame_paths, fps, error

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._proc: QProcess | None = None
        self._mode: str = "idle"
        self._work_dir: Path | None = None
        self._target_output: str = ""
        self._preview_dir: Path | None = None
        self._preview_fps: float = 15.0
        self._video_path: Path | None = None
        self._is_gif: bool = False

    def is_busy(self) -> bool:
        return self._proc is not None and self._proc.state() != QProcess.ProcessState.NotRunning

    def cancel(self) -> None:
        if self._proc and self._proc.state() != QProcess.ProcessState.NotRunning:
            self._proc.kill()
            self.log_output.emit("Render cancelled by user.", True)
        self._mode = "idle"

    def export_code(
        self,
        code: str,
        output_path: str,
        quality_flag: str = "-qm",
        fps: int | None = None,
        is_gif: bool = False,
    ) -> None:
        if self.is_busy():
            self.log_output.emit("A render job is already running.", True)
            return

        self._cleanup_work_dir()
        self._work_dir = Path(tempfile.mkdtemp(prefix="manimstudio_export_"))
        script_path = self._work_dir / "scene.py"
        script_path.write_text(code, encoding="utf-8")
        scene_name = detect_scene_class(code)

        self._mode = "export"
        self._target_output = output_path
        self._is_gif = is_gif

        args = [
            "-m",
            "manim",
            "render",
            quality_flag,
            "--progress_bar",
            "none",
            "--media_dir",
            str(self._work_dir / "media"),
        ]
        if is_gif:
            args.extend(["--format", "gif"])
        if fps is not None and quality_flag == "-ql":
            pass
        elif fps is not None:
            args.extend(["--fps", str(int(fps))])
        args.extend([str(script_path), scene_name])

        self.log_output.emit(f"Running: {sys.executable} {' '.join(args)}", False)
        self.progress_changed.emit(10)
        self._start_proc(sys.executable, args, self._on_export_manim_done)

    def render_custom_preview(
        self,
        code: str,
        fps: float = 15.0,
        resolution: tuple[int, int] = (640, 360),
    ) -> None:
        if self.is_busy():
            self.log_output.emit("A render job is already running.", True)
            return

        self._cleanup_work_dir()
        self._work_dir = Path(tempfile.mkdtemp(prefix="manimstudio_preview_"))
        self._preview_dir = self._work_dir / "frames"
        self._preview_dir.mkdir(parents=True, exist_ok=True)
        self._preview_fps = float(fps)

        script_path = self._work_dir / "scene.py"
        script_path.write_text(code, encoding="utf-8")
        scene_name = detect_scene_class(code)

        w, h = resolution
        args = [
            "-m",
            "manim",
            "render",
            "-ql",
            "-r",
            f"{w},{h}",
            "--fps",
            str(int(round(fps))),
            "--progress_bar",
            "none",
            "--media_dir",
            str(self._work_dir / "media"),
            str(script_path),
            scene_name,
        ]
        self._mode = "preview_manim"
        self.log_output.emit(f"Rendering custom preview ({scene_name})…", False)
        self.progress_changed.emit(15)
        self._start_proc(sys.executable, args, self._on_preview_manim_done)

    def _start_proc(self, program: str, args: list[str], on_done) -> None:
        proc = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        path_val = env.value("PATH", "")
        parts = [p for p in path_val.split(":") if p]
        for extra in ("/opt/homebrew/bin", "/usr/local/bin"):
            if extra not in parts:
                parts.append(extra)
        env.insert("PATH", ":".join(parts))
        proc.setProcessEnvironment(env)
        proc.readyReadStandardOutput.connect(self._on_stdout)
        proc.readyReadStandardError.connect(self._on_stderr)
        proc.errorOccurred.connect(self._on_proc_error)
        proc.finished.connect(on_done)
        self._proc = proc
        proc.start(program, args)

    def _on_proc_error(self, _err) -> None:
        if not self._proc:
            return
        msg = f"Process failed to start or crashed: {self._proc.errorString()}"
        self.log_output.emit(msg, True)
        if self._mode == "export":
            self._mode = "idle"
            self.progress_changed.emit(0)
            self.export_finished.emit(False, "", msg)
        elif self._mode in ("preview_manim", "preview_ffmpeg"):
            self._mode = "idle"
            self.progress_changed.emit(0)
            self.preview_ready.emit(False, [], self._preview_fps, msg)

    def _on_stdout(self) -> None:
        if not self._proc:
            return
        text = bytes(self._proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        for line in text.splitlines():
            if line.strip():
                self.log_output.emit(line, False)
                m = re.search(r"(\d{1,3})%", line)
                if m:
                    pct = min(90, max(10, int(m.group(1))))
                    self.progress_changed.emit(pct)

    def _on_stderr(self) -> None:
        if not self._proc:
            return
        text = bytes(self._proc.readAllStandardError()).decode("utf-8", errors="replace")
        for line in text.splitlines():
            if line.strip():
                self.log_output.emit(line, True)

    def _find_rendered_file(self, ext: str) -> Path | None:
        if not self._work_dir:
            return None
        media = self._work_dir / "media" / "videos"
        if not media.exists():
            return None
        candidates = [
            p for p in media.rglob(f"*{ext}") if "partial_movie_files" not in p.parts
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return candidates[0]

    def _on_export_manim_done(self, exit_code: int, _status) -> None:
        self._mode = "idle"
        if exit_code != 0:
            self.progress_changed.emit(0)
            self.export_finished.emit(False, "", f"Manim exited with code {exit_code}")
            return
        ext = ".gif" if self._is_gif else ".mp4"
        found = self._find_rendered_file(ext)
        if not found:
            self.progress_changed.emit(0)
            self.export_finished.emit(False, "", f"No output {ext} file produced.")
            return
        dest = Path(self._target_output)
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(found, dest)
        except Exception as exc:
            err_msg = f"Failed to save output file '{dest}': {exc}"
            self.log_output.emit(err_msg, True)
            self.progress_changed.emit(0)
            self.export_finished.emit(False, "", err_msg)
            return
        self.progress_changed.emit(100)
        self.log_output.emit(f"Export complete: {dest}", False)
        self.export_finished.emit(True, str(dest), "")

    def _on_preview_manim_done(self, exit_code: int, _status) -> None:
        if exit_code != 0:
            self._mode = "idle"
            self.progress_changed.emit(0)
            self.preview_ready.emit(False, [], self._preview_fps, f"Manim exited with code {exit_code}")
            return
        found = self._find_rendered_file(".mp4")
        if not found or not self._preview_dir:
            self._mode = "idle"
            self.progress_changed.emit(0)
            self.preview_ready.emit(False, [], self._preview_fps, "No preview MP4 produced.")
            return
        self._video_path = found
        ffmpeg_bin = shutil.which("ffmpeg")
        if not ffmpeg_bin:
            self._mode = "idle"
            self.progress_changed.emit(0)
            self.preview_ready.emit(False, [], self._preview_fps, "ffmpeg not found in PATH.")
            return

        self._mode = "preview_ffmpeg"
        self.progress_changed.emit(75)
        self.log_output.emit("Extracting frames with ffmpeg…", False)
        pattern = str(self._preview_dir / "frame_%05d.png")
        args = ["-y", "-i", str(found), pattern]
        self._start_proc(ffmpeg_bin, args, self._on_ffmpeg_done)

    def _on_ffmpeg_done(self, exit_code: int, _status) -> None:
        self._mode = "idle"
        if exit_code != 0 or not self._preview_dir:
            self.progress_changed.emit(0)
            self.preview_ready.emit(False, [], self._preview_fps, f"ffmpeg exited with code {exit_code}")
            return
        frames = sorted(str(p) for p in self._preview_dir.glob("frame_*.png"))
        self.progress_changed.emit(100)
        self.log_output.emit(f"Custom preview ready: {len(frames)} frames.", False)
        self.preview_ready.emit(True, frames, self._preview_fps, "")

    def _cleanup_work_dir(self) -> None:
        if self._work_dir and self._work_dir.exists():
            shutil.rmtree(self._work_dir, ignore_errors=True)
        self._work_dir = None

    def cleanup(self) -> None:
        self.cancel()
        self._cleanup_work_dir()
