"""Background job runner for long-running dashboard actions (Block 9).

Wraps a callable in a daemon thread, captures its stdout/stderr into an
in-memory buffer, and tracks status so the web UI can poll progress without
blocking the HTTP request. This is what lets a human "start scripts" (pipeline,
OCR, embed, scrape, ...) from the browser: the console ``launcher.py`` command
functions run in the background and their output streams back to the page.

Jobs are process-local — V1 is single-user and local-first (PRD), so an
in-memory registry is sufficient; nothing is persisted.
"""

from __future__ import annotations

import contextlib
import io
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class Job:
    """A single background action and its captured output."""

    id: str
    name: str
    status: str = "running"  # running | done | failed
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    exit_code: int | None = None
    _buffer: io.StringIO = field(default_factory=io.StringIO, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def log(self) -> str:
        with self._lock:
            return self._buffer.getvalue()


class JobRunner:
    """Thread-safe registry of in-process background jobs."""

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def start(self, name: str, func: Callable[[], int]) -> Job:
        """Run ``func`` in a daemon thread; return the (running) job handle."""
        job = Job(id=uuid.uuid4().hex[:12], name=name)
        with self._lock:
            self._jobs[job.id] = job
        thread = threading.Thread(target=self._run, args=(job, func), daemon=True)
        thread.start()
        return job

    def _run(self, job: Job, func: Callable[[], int]) -> None:
        buffer = job._buffer
        try:
            with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(
                buffer
            ):
                code = func()
            job.exit_code = int(code) if code is not None else 0
            job.status = "done" if job.exit_code == 0 else "failed"
        except Exception as exc:  # noqa: BLE001 — surface any error in the log
            buffer.write(f"\n[error] {exc!r}\n")
            job.exit_code = 1
            job.status = "failed"
        finally:
            job.finished_at = time.time()

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)


# Process-wide runner (single-user local dashboard).
runner = JobRunner()
