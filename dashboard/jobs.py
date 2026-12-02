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

    id: str
    name: str
    status: str = "running"
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    exit_code: int | None = None
    _buffer: io.StringIO = field(default_factory=io.StringIO, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def log(self) -> str:
        with self._lock:
            return self._buffer.getvalue()

class JobRunner:

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def start(self, name: str, func: Callable[[], int]) -> Job:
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
        except Exception as exc:
            buffer.write(f"\n[error] {exc!r}\n")
            job.exit_code = 1
            job.status = "failed"
        finally:
            job.finished_at = time.time()

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

runner = JobRunner()
