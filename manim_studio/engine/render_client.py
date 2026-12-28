"""Non-blocking QProcess client for the persistent Manim rendering worker."""

from __future__ import annotations

import json
import sys
from collections import OrderedDict
from typing import Any

from PySide6.QtCore import QObject, QProcess, QTimer, Signal
from PySide6.QtGui import QImage

from manim_studio.models.project import Project


class ManimRenderClient(QObject):
    """Manages a persistent manim_worker subprocess with coalescing & LRU frame cache."""

    frame_ready = Signal(int, float, QImage, dict, list)  # req_id, time, img, bboxes, warnings
    render_error = Signal(str)
    worker_status = Signal(str)
    log_message = Signal(str)

    def __init__(self, parent: QObject | None = None, cache_size: int = 240) -> None:
        super().__init__(parent)
        self._proc: QProcess | None = None
        self._next_req_id = 1
        self._in_flight: dict[str, Any] | None = None
        self._pending: dict[str, Any] | None = None
        self._buf = bytearray()
        self._awaiting_header: dict[str, Any] | None = None
        self._cache: OrderedDict[tuple[str, float, int, int], tuple[QImage, dict, list]] = OrderedDict()
        self._cache_size = cache_size
        self._restarting = False
        self._shutting_down = False
        self._restart_attempts = 0
        self._start_worker()

    def _start_worker(self) -> None:
        if self._shutting_down:
            return
        self._buf.clear()
        self._awaiting_header = None
        self._in_flight = None

        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        proc.readyReadStandardOutput.connect(self._on_stdout)
        proc.readyReadStandardError.connect(self._on_stderr)
        proc.finished.connect(self._on_finished)
        proc.errorOccurred.connect(self._on_error)
        proc.start(sys.executable, ["-u", "-m", "manim_studio.engine.manim_worker"])
        self._proc = proc
        self.worker_status.emit("Starting renderer…")

    def _on_error(self, _err) -> None:
        if self._shutting_down:
            return
        if self._proc:
            self.render_error.emit(f"Worker process error: {self._proc.errorString()}")

    def _on_finished(self, exit_code: int, _exit_status) -> None:
        if self._shutting_down:
            return
        self.log_message.emit(f"[worker exited with code {exit_code}]")
        self._in_flight = None
        self._awaiting_header = None
        if not self._restarting and self._restart_attempts < 3:
            self._restarting = True
            self._restart_attempts += 1
            delay_ms = 500 * self._restart_attempts
            self.worker_status.emit(f"Restarting renderer ({self._restart_attempts})…")
            QTimer.singleShot(delay_ms, self._do_restart)

    def _do_restart(self) -> None:
        self._restarting = False
        self._start_worker()
        self._flush_pending()

    def _on_stderr(self) -> None:
        if not self._proc:
            return
        data = bytes(self._proc.readAllStandardError()).decode("utf-8", errors="replace")
        for line in data.splitlines():
            if line.strip():
                self.log_message.emit(line)

    def _on_stdout(self) -> None:
        if not self._proc:
            return
        chunk = bytes(self._proc.readAllStandardOutput())
        if not chunk:
            return
        self._buf.extend(chunk)
        self._parse_buffer()

    def _parse_buffer(self) -> None:
        while True:
            if self._awaiting_header is None:
                nl = self._buf.find(b"\n")
                if nl < 0:
                    return
                header_bytes = bytes(self._buf[:nl])
                del self._buf[: nl + 1]
                try:
                    self._awaiting_header = json.loads(header_bytes.decode("utf-8"))
                except Exception as exc:
                    self.render_error.emit(f"Invalid worker response header: {exc}")
                    self._in_flight = None
                    self._flush_pending()
                    return

            header = self._awaiting_header
            byte_len = int(header.get("byte_len", 0))
            if len(self._buf) < byte_len:
                return

            payload = bytes(self._buf[:byte_len])
            del self._buf[:byte_len]
            self._awaiting_header = None
            req = self._in_flight
            self._in_flight = None
            self._restart_attempts = 0

            if header.get("ok") and byte_len > 0:
                w = int(header["width"])
                h = int(header["height"])
                img = QImage(payload, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
                bboxes = header.get("bboxes", {})
                warnings = header.get("warnings", [])
                if req:
                    cache_key = req["cache_key"]
                    self._cache[cache_key] = (img, bboxes, warnings)
                    self._cache.move_to_end(cache_key)
                    while len(self._cache) > self._cache_size:
                        self._cache.popitem(last=False)
                    self.frame_ready.emit(req["request_id"], req["time"], img, bboxes, warnings)
                self.worker_status.emit("Ready")
            elif header.get("ok"):
                self.worker_status.emit("Ready")
            else:
                err = str(header.get("error", "Unknown render error"))
                self.render_error.emit(err)
                self.worker_status.emit("Error")

            self._flush_pending()

    def clear_cache(self) -> None:
        self._cache.clear()

    def request_frame(
        self,
        project: Project,
        time_s: float,
        pixel_width: int,
        pixel_height: int,
        force: bool = False,
    ) -> int:
        req_id = self._next_req_id
        self._next_req_id += 1
        t_rounded = round(max(0.0, float(time_s)), 3)
        proj_hash = project.content_hash()
        cache_key = (proj_hash, t_rounded, int(pixel_width), int(pixel_height))

        if not force and cache_key in self._cache:
            img, bboxes, warnings = self._cache[cache_key]
            self._cache.move_to_end(cache_key)
            self.frame_ready.emit(req_id, t_rounded, img, bboxes, warnings)
            return req_id

        req = {
            "request_id": req_id,
            "cache_key": cache_key,
            "time": t_rounded,
            "pixel_width": int(pixel_width),
            "pixel_height": int(pixel_height),
            "project": project.to_dict(),
        }
        self._pending = req
        if self._in_flight is None:
            self._flush_pending()
        return req_id

    def _flush_pending(self) -> None:
        if self._pending is None or self._in_flight is not None:
            return
        if self._proc is None or self._proc.state() != QProcess.ProcessState.Running:
            return
        req = self._pending
        self._pending = None
        self._in_flight = req
        self.worker_status.emit("Rendering…")
        payload = json.dumps(
            {
                "request_id": req["request_id"],
                "project": req["project"],
                "time": req["time"],
                "pixel_width": req["pixel_width"],
                "pixel_height": req["pixel_height"],
            }
        ) + "\n"
        self._proc.write(payload.encode("utf-8"))

    def shutdown(self) -> None:
        self._shutting_down = True
        self._pending = None
        if self._proc is not None:
            if self._proc.state() != QProcess.ProcessState.NotRunning:
                self._proc.closeWriteChannel()
                if not self._proc.waitForFinished(1200):
                    self._proc.kill()
                    self._proc.waitForFinished(800)
            self._proc = None
