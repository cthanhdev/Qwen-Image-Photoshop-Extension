"""Atomic File-Queue IPC watcher for firewall-resilient CEP communication."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

RequestDispatcher = Callable[[str, dict[str, Any]], tuple[int, dict[str, Any]]]


def write_json_atomic(path: Path, payload: dict[str, Any]) -> Path:
    """Write JSON atomically using a temporary file in the same directory and `os.replace`."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
    tmp_path = path.parent / tmp_name
    data = json.dumps(payload, ensure_ascii=False, indent=2)
    try:
        with open(tmp_path, "w", encoding="utf-8") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return path


class FileIPCWatcher:
    """Polls `IPC_DIR/requests/*.json` and emits atomic responses and progress files."""

    def __init__(
        self,
        ipc_dir: Path,
        dispatcher: RequestDispatcher,
        poll_interval_sec: float = 0.15,
    ) -> None:
        self.ipc_dir = Path(ipc_dir)
        self.requests_dir = self.ipc_dir / "requests"
        self.responses_dir = self.ipc_dir / "responses"
        self.progress_dir = self.ipc_dir / "progress"
        self._dispatcher = dispatcher
        self._poll_interval_sec = max(0.02, float(poll_interval_sec))
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def ensure_dirs(self) -> None:
        """Create required IPC queue subdirectories if they do not exist."""
        self.requests_dir.mkdir(parents=True, exist_ok=True)
        self.responses_dir.mkdir(parents=True, exist_ok=True)
        self.progress_dir.mkdir(parents=True, exist_ok=True)

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        """Start the background daemon watcher thread."""
        if self.is_running:
            return
        self.ensure_dirs()
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            name="qwen-ipc-watcher",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        """Signal the background thread to stop and wait up to `timeout` seconds."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None

    def write_progress(self, job_id: str, payload: dict[str, Any]) -> Path:
        """Atomically publish live progress for `job_id` to `IPC_DIR/progress/{job_id}.json`."""
        self.progress_dir.mkdir(parents=True, exist_ok=True)
        body = dict(payload)
        body["job_id"] = job_id
        body.setdefault("updated_at", time.time())
        return write_json_atomic(self.progress_dir / f"{job_id}.json", body)

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                processed = self.process_once()
            except Exception:
                logger.exception("Unhandled error in File-Queue IPC watcher loop")
                processed = 0
            if processed == 0:
                self._stop_event.wait(self._poll_interval_sec)

    def process_once(self) -> int:
        """Process all pending JSON request files currently in `IPC_DIR/requests/`."""
        self.ensure_dirs()
        req_files = sorted(
            p
            for p in self.requests_dir.glob("*.json")
            if p.is_file() and not p.name.startswith(".")
        )
        processed = 0
        for req_path in req_files:
            if self._stop_event.is_set():
                break
            self._handle_request_file(req_path)
            processed += 1
        return processed

    def _handle_request_file(self, req_path: Path) -> None:
        fallback_id = req_path.stem
        try:
            raw_text = req_path.read_text(encoding="utf-8")
            envelope = json.loads(raw_text)
            if not isinstance(envelope, dict):
                raise ValueError("IPC request payload must be a JSON object")
        except Exception as exc:
            logger.warning("Invalid IPC request file %s: %s", req_path.name, exc)
            write_json_atomic(
                self.responses_dir / f"{fallback_id}.json",
                {
                    "id": fallback_id,
                    "ok": False,
                    "status_code": 400,
                    "error": "invalid_request",
                    "detail": str(exc),
                },
            )
            self._safe_unlink(req_path)
            return

        req_id = str(envelope.get("id") or fallback_id)
        action = str(envelope.get("action") or envelope.get("endpoint") or "").strip()
        payload = envelope.get("payload")
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            write_json_atomic(
                self.responses_dir / f"{req_id}.json",
                {
                    "id": req_id,
                    "ok": False,
                    "status_code": 400,
                    "error": "invalid_payload",
                    "detail": "Field 'payload' must be a JSON object",
                },
            )
            self._safe_unlink(req_path)
            return

        try:
            status_code, data = self._dispatcher(action, payload)
            ok = 200 <= status_code < 300
            response: dict[str, Any] = {
                "id": req_id,
                "ok": ok,
                "status_code": status_code,
            }
            if ok:
                response["data"] = data
            else:
                response["error"] = data.get("error", "request_failed")
                response["detail"] = data.get("detail")
        except Exception as exc:
            logger.exception("Error dispatching IPC action '%s' (id=%s)", action, req_id)
            response = {
                "id": req_id,
                "ok": False,
                "status_code": 500,
                "error": "internal_error",
                "detail": str(exc),
            }

        write_json_atomic(self.responses_dir / f"{req_id}.json", response)
        self._safe_unlink(req_path)

    @staticmethod
    def _safe_unlink(path: Path) -> None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not delete processed IPC request file: %s", path.name)
