"""Activity log for the dashboard (Block 9 UI).

One append-only text file (`data/logs/engine.log`) is the single source of truth, so
runs started from the CLI and runs started from the dashboard share one ordered
history. Line format:

    <iso-utc-timestamp> | <LEVEL> | <source> | <message>

The reader keeps an in-memory ring buffer and re-reads whatever bytes appeared
since the last poll, which is how another process (e.g. `python launcher.py
ocr`) shows up in the dashboard log tab without a restart.
"""

from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from modules.utils.paths import engine_log_path

FIELD_SEP = " | "
LEVEL_NAMES = ("DEBUG", "INFO", "WARN", "ERROR")
MAX_IN_MEMORY = 500
IGNORED_LOGGERS = ("werkzeug", "flask.app")

class ActivityLog:

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: list[dict[str, Any]] = []
        self._count = 0
        self._first_index = 0
        self._source: Path | None = None
        self._offset = 0

    def _resolve_path(self) -> Path:
        raw = os.environ.get("MEME_ENGINE_LOG_PATH", "").strip()
        if raw:
            return Path(raw).expanduser()
        return engine_log_path()

    def _sync_source(self) -> Path:
        path = self._resolve_path()
        if self._source != path:
            self._entries = []
            self._count = 0
            self._first_index = 0
            self._offset = 0
            self._load_history(path)
        return path

    def _load_history(self, path: Path) -> None:
        try:
            with path.open("rb") as fh:
                self._ingest(fh)
        except (OSError, ValueError):
            return

    def _read_new(self, path: Path) -> None:
        if not path.is_file():
            return
        size = path.stat().st_size
        if size < self._offset:
            # Truncated or rotated: re-read from the beginning.
            self._entries = []
            self._count = 0
            self._first_index = 0
            self._offset = 0
            self._load_history(path)
            return
        if size == self._offset:
            return
        try:
            with path.open("rb") as fh:
                fh.seek(self._offset)
                self._ingest(fh)
        except (OSError, ValueError):
            return

    def _ingest(self, fh) -> None:
        data = fh.read()
        if not data:
            return
        chunks = data.split(b"\n")
        if data.endswith(b"\n"):
            usable = chunks[:-1]
        else:
            # A half-written line (crash / concurrent write) must stay unseen.
            usable = chunks[:-1]
        if not usable:
            return
        self._offset += sum(len(line) + 1 for line in usable)
        for raw in usable:
            self._append(self._parse(raw.decode("utf-8", "replace")))

    def _parse(self, raw: str) -> dict[str, Any]:
        parts = raw.split(FIELD_SEP)
        if len(parts) == 4:
            timestamp, level, source, message = (part.strip() for part in parts)
            if level in LEVEL_NAMES:
                return {
                    "ts": timestamp,
                    "level": level,
                    "source": source,
                    "message": message,
                }
        return {
            "ts": "",
            "level": "INFO",
            "source": "file",
            "message": raw.strip(),
        }

    def _append(self, entry: dict[str, Any]) -> None:
        self._count += 1
        stored = dict(entry)
        stored["index"] = self._count
        self._entries.append(stored)
        if len(self._entries) > MAX_IN_MEMORY:
            dropped = len(self._entries) - MAX_IN_MEMORY
            del self._entries[:dropped]
            self._first_index += dropped

    def record(
        self,
        message: str,
        *,
        level: str = "INFO",
        source: str = "engine",
    ) -> dict[str, Any]:
        path = self._sync_source()
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": level if level in LEVEL_NAMES else "INFO",
            "source": str(source),
            "message": str(message),
        }
        line = FIELD_SEP.join(
            (entry["ts"], entry["level"], entry["source"], entry["message"])
        )
        payload = (line + "\n").encode("utf-8")
        with self._lock:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
                self._offset += len(payload)
            except OSError:
                pass
            self._append(entry)
            return dict(entry)

    def tail(
        self,
        *,
        limit: int = 200,
        after: int = 0,
        level: str | None = None,
        query: str | None = None,
    ) -> dict[str, Any]:
        path = self._sync_source()
        self._read_new(path)
        wanted_level = level.strip().upper() if level else None
        wanted_query = query.strip().lower() if query else None
        with self._lock:
            rows = [entry for entry in self._entries if entry["index"] > after]
            if wanted_level:
                rows = [entry for entry in rows if entry["level"] == wanted_level]
            if wanted_query:
                rows = [
                    entry
                    for entry in rows
                    if wanted_query in entry["message"].lower()
                    or wanted_query in entry["source"].lower()
                ]
            if limit and limit > 0:
                rows = rows[-limit:]
            else:
                rows = []
            return {
                "entries": rows,
                "total": self._count,
                "cursor": self._count,
                "path": str(path),
            }

activity_log = ActivityLog()

record = activity_log.record
tail = activity_log.tail

def _level_name(severity: int) -> str:
    if severity >= logging.ERROR:
        return "ERROR"
    if severity >= logging.WARNING:
        return "WARN"
    if severity >= logging.INFO:
        return "INFO"
    return "DEBUG"

def _is_ignored(name: str) -> bool:
    if name == __name__:
        return True
    for ignored in IGNORED_LOGGERS:
        if name == ignored or name.startswith(f"{ignored}."):
            return True
    return False

class _BridgeHandler(logging.Handler):
    """Mirror stdlib log records into the same file so CLI and dashboard share one history."""

    def emit(self, record_obj: logging.LogRecord) -> None:
        if _is_ignored(record_obj.name):
            return
        try:
            message = self.format(record_obj)
        except Exception:  # pragma: no cover - formatting must never raise
            return
        record(message, level=_level_name(record_obj.levelno), source=record_obj.name)

def install_logging_handler(*, level: int = logging.INFO) -> logging.Handler:
    """Attach the bridge handler to the root logger (safe to call more than once)."""
    root = logging.getLogger()
    for handler in root.handlers:
        if isinstance(handler, _BridgeHandler):
            handler.setLevel(level)
            return handler
    handler = _BridgeHandler()
    handler.setLevel(level)
    handler.setFormatter(logging.Formatter("%(message)s"))
    root.addHandler(handler)
    if root.level == logging.NOTSET or root.level > level:
        root.setLevel(level)
    return handler
