"""Non-blocking QProcess client for the persistent Manim rendering worker."""

from __future__ import annotations

import sys
from collections import OrderedDict
from typing import Any

import orjson

from PySide6.QtCore import QObject, QProcess, QTimer, Signal
from PySide6.QtGui import QImage

from manim_studio.models.project import Project


class ManimRenderClient(QObject):
    """Manages a persistent manim_worker subprocess with stateful project sync & LRU cache."""

    frame_ready = Signal(int, float, QImage, dict, list)  # req_id, time, img, bboxes, warnings
    render_error = Signal(str)
    worker_status = Signal(str)
    log_message = Signal(str)

    def __init__(self, parent: QObject | None = None, cache_size: int = 300) -> None:
        super().__init__(parent)
        self._proc: QProcess | None = None
        self._next_req_id = 1
        self._in_flight: dict[str, Any] | None = None
        self._pending: dict[str, Any] | None = None
        self._pending_sync: dict[str, Any] | None = None
        self._synced_rev: int = -1
        self._last_project_dict: dict[str, Any] | None = None
        self._buf = bytearray()
        self._awaiting_header: dict[str, Any] | None = None
        self._cache: OrderedDict[tuple[int, float, int, int], tuple[QImage, dict, list]] = OrderedDict()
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

    def is_busy(self) -> bool:
        return self._in_flight is not None or self._pending_sync is not None

    def has_cached_frame(self, rev: int, time_s: float, pixel_width: int, pixel_height: int) -> bool:
        key = (int(rev), round(max(0.0, float(time_s)), 3), int(pixel_width), int(pixel_height))
        return key in self._cache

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
        # Re-sync last known project revision after worker restart
        if self._last_project_dict is not None and self._synced_rev >= 0:
            self._pending_sync = {
                "cmd": "set_project",
                "request_id": self._alloc_req_id(),
                "rev": self._synced_rev,
                "project": self._last_project_dict,
            }
        self._flush_next()

    def _alloc_req_id(self) -> int:
        rid = self._next_req_id
        self._next_req_id += 1
        return rid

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
                    self._awaiting_header = orjson.loads(header_bytes)
                except Exception as exc:
                    self.render_error.emit(f"Invalid worker response header: {exc}")
                    self._in_flight = None
                    self._flush_next()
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
                if req and req.get("cmd") == "render":
                    cache_key = req["cache_key"]
                    self._cache[cache_key] = (img, bboxes, warnings)
                    self._cache.move_to_end(cache_key)
                    while len(self._cache) > self._cache_size:
                        self._cache.popitem(last=False)
                    self.frame_ready.emit(req["request_id"], req["time"], img, bboxes, warnings)
                self.worker_status.emit("Ready")
            elif header.get("ok"):
                # Ack from set_project / ping
                self.worker_status.emit("Ready")
            else:
                err = str(header.get("error", "Unknown render error"))
                self.render_error.emit(err)
                self.worker_status.emit("Error")

            self._flush_next()

    def clear_cache(self) -> None:
        self._cache.clear()

    def sync_project(self, rev: int, project: Project) -> None:
        """Send project payload to worker ONLY when rev changes."""
        rev = int(rev)
        if rev == self._synced_rev and self._pending_sync is None:
            return
        pdict = project.to_dict()
        self._synced_rev = rev
        self._last_project_dict = pdict
        self._pending_sync = {
            "cmd": "set_project",
            "request_id": self._alloc_req_id(),
            "rev": rev,
            "project": pdict,
        }
        if self._in_flight is None:
            self._flush_next()

    def request_frame(
        self,
        rev: int,
        time_s: float,
        pixel_width: int,
        pixel_height: int,
        force: bool = False,
    ) -> int:
        req_id = self._alloc_req_id()
        rev = int(rev)
        t_rounded = round(max(0.0, float(time_s)), 3)
        pw = int(pixel_width)
        ph = int(pixel_height)
        cache_key = (rev, t_rounded, pw, ph)

        if not force and cache_key in self._cache:
            img, bboxes, warnings = self._cache[cache_key]
            self._cache.move_to_end(cache_key)
            self.frame_ready.emit(req_id, t_rounded, img, bboxes, warnings)
            return req_id

        self._pending = {
            "cmd": "render",
            "request_id": req_id,
            "rev": rev,
            "cache_key": cache_key,
            "time": t_rounded,
            "pixel_width": pw,
            "pixel_height": ph,
        }
        if self._in_flight is None:
            self._flush_next()
        return req_id

    def _flush_next(self) -> None:
        if self._in_flight is not None:
            return
        if self._proc is None or self._proc.state() != QProcess.ProcessState.Running:
            return
        # Always flush latest project sync before rendering a frame
        if self._pending_sync is not None:
            req = self._pending_sync
            self._pending_sync = None
            self._in_flight = req
            self.worker_status.emit("Syncing scene…")
            payload = orjson.dumps(req) + b"\n"
            self._proc.write(payload)
            return
        if self._pending is not None:
            req = self._pending
            self._pending = None
            self._in_flight = req
            self.worker_status.emit("Rendering…")
            payload = (
                orjson.dumps(
                    {
                        "cmd": "render",
                        "request_id": req["request_id"],
                        "rev": req["rev"],
                        "time": req["time"],
                        "pixel_width": req["pixel_width"],
                        "pixel_height": req["pixel_height"],
                    }
                )
                + b"\n"
            )
            self._proc.write(payload)

    def shutdown(self) -> None:
        self._shutting_down = True
        self._pending = None
        self._pending_sync = None
        if self._proc is not None:
            if self._proc.state() != QProcess.ProcessState.NotRunning:
                self._proc.closeWriteChannel()
                if not self._proc.waitForFinished(1200):
                    self._proc.kill()
                    self._proc.waitForFinished(800)
            self._proc = None
