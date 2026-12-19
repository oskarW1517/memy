from __future__ import annotations

import contextlib
import io
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Callable

from dashboard.activity_log import record

class _LineRecorder:

    def __init__(self, source: str) -> None:
        self._source = source
        self._buffer = io.StringIO()
        self._pending = ""

    def write(self, text: str) -> int:
        self._buffer.write(text)
        self._pending += text
        while True:
            line, sep, rest = self._pending.partition("\n")
            if not sep:
                break
            self._pending = rest
            stripped = line.strip()
            if stripped:
                record(stripped, source=self._source)
        return len(text)

    def flush(self) -> None:
        pass

    def flush_pending(self) -> None:
        stripped = self._pending.strip()
        if stripped:
            record(stripped, source=self._source)
        self._pending = ""

    def value(self) -> str:
        return self._buffer.getvalue()

@dataclass
class Job:

    id: str
    name: str
    status: str = "running"
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    exit_code: int | None = None
    capture: _LineRecorder | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def log(self) -> str:
        if self.capture is None:
            return ""
        return self.capture.value()

class JobRunner:

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def start(self, name: str, func: Callable[[], int]) -> Job:
        with self._lock:
            running = [
                job for job in self._jobs.values()
                if job.name == name and job.status == "running"
            ]
            if running:
                raise RuntimeError(
                    f"Job '{name}' is already running; wait for it to finish."
                )
            job = Job(
                id=uuid.uuid4().hex[:12],
                name=name,
                capture=_LineRecorder(source=f"job:{name}"),
            )
            self._jobs[job.id] = job
        record(f"{job.name} started (job {job.id})", source="job")
        thread = threading.Thread(target=self._run, args=(job, func), daemon=True)
        thread.start()
        return job

    def _run(self, job: Job, func: Callable[[], int]) -> None:
        capture = job.capture
        assert capture is not None
        try:
            with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
                code = func()
            job.exit_code = int(code) if code is not None else 0
            job.status = "done" if job.exit_code == 0 else "failed"
        except Exception as exc:
            capture.write(f"\n[error] {exc!r}\n")
            job.exit_code = 1
            job.status = "failed"
        finally:
            capture.flush_pending()
            job.finished_at = time.time()
            elapsed = job.finished_at - job.started_at
            level = "ERROR" if job.status == "failed" else "INFO"
            record(
                f"{job.name} {job.status} in {elapsed:.1f}s (exit {job.exit_code})",
                source="job",
                level=level,
            )

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

runner = JobRunner()
