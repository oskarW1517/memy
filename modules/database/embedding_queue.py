"""
Background-ready embedding task queue.

Enqueue after OCR — never during scrape. Workers claim tasks with row-level locking.
"""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone

from modules.database.models import EmbeddingTask
from modules.database.pipeline import EMBEDDING_ENQUEUE_PREREQUISITES, PipelineStage
from modules.database.meme_repository import MemeRepository


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class EmbeddingTaskQueue:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._conn = connection
        self._memes = MemeRepository(connection)

    def enqueue_for_meme(
        self,
        meme_id: str,
        *,
        priority: int = 0,
        available_at: str | None = None,
    ) -> EmbeddingTask:
        """
        Queue CLIP embedding generation for ``meme_id``.

        Caller must have completed OCR (``ocr_complete`` stage) first.
        """
        stage = self._memes.get_pipeline_stage(meme_id)
        if stage not in EMBEDDING_ENQUEUE_PREREQUISITES:
            raise ValueError(
                f"Cannot enqueue embedding for {meme_id}: pipeline stage is "
                f"{stage!r}, expected one of {sorted(EMBEDDING_ENQUEUE_PREREQUISITES)}"
            )

        created = _utc_now()
        when = available_at or created
        task_id = str(uuid.uuid4())
        self._conn.execute(
            """
            INSERT INTO embedding_tasks (
                task_id, meme_id, status, priority,
                created_at, available_at, retry_count, attempt_count
            ) VALUES (?, ?, 'pending', ?, ?, ?, 0, 0)
            """,
            (task_id, meme_id, priority, created, when),
        )
        self._memes.set_pipeline_stage(meme_id, PipelineStage.EMBEDDING_QUEUED)

        return EmbeddingTask(
            task_id=task_id,
            meme_id=meme_id,
            status="pending",
            priority=priority,
            created_at=created,
            available_at=when,
        )

    def claim_next(self, worker_id: str) -> EmbeddingTask | None:
        """Claim one pending task for a background worker (SQLite IMMEDIATE)."""
        now = _utc_now()
        self._conn.execute("BEGIN IMMEDIATE")
        try:
            row = self._conn.execute(
                """
                SELECT task_id, meme_id, status, priority, created_at, available_at,
                       started_at, completed_at, locked_at, worker_id,
                       retry_count, attempt_count, max_attempts, last_error
                FROM embedding_tasks
                WHERE status = 'pending'
                  AND available_at <= ?
                ORDER BY priority DESC, created_at ASC
                LIMIT 1
                """,
                (now,),
            ).fetchone()

            if row is None:
                self._conn.execute("ROLLBACK")
                return None

            updated = self._conn.execute(
                """
                UPDATE embedding_tasks
                SET status = 'processing',
                    worker_id = ?,
                    locked_at = ?,
                    started_at = ?,
                    retry_count = retry_count + 1,
                    attempt_count = attempt_count + 1
                WHERE task_id = ? AND status = 'pending'
                """,
                (worker_id, now, now, row["task_id"]),
            ).rowcount

            if updated != 1:
                self._conn.execute("ROLLBACK")
                return None

            self._conn.execute("COMMIT")
            return EmbeddingTask(
                task_id=str(row["task_id"]),
                meme_id=str(row["meme_id"]),
                status="processing",
                priority=int(row["priority"]),
                created_at=str(row["created_at"]),
                available_at=str(row["available_at"]),
                started_at=now,
                locked_at=now,
                worker_id=worker_id,
                retry_count=int(row["retry_count"]) + 1,
                attempt_count=int(row["attempt_count"]) + 1,
                max_attempts=int(row["max_attempts"]),
                last_error=row["last_error"],
            )
        except Exception:
            self._conn.execute("ROLLBACK")
            raise

    def mark_completed(self, task_id: str) -> None:
        self._conn.execute(
            """
            UPDATE embedding_tasks
            SET status = 'completed',
                completed_at = ?,
                locked_at = NULL,
                worker_id = NULL
            WHERE task_id = ?
            """,
            (_utc_now(), task_id),
        )

    def mark_failed(self, task_id: str, error: str) -> None:
        self._conn.execute(
            """
            UPDATE embedding_tasks
            SET status = 'failed',
                completed_at = ?,
                locked_at = NULL,
                last_error = ?
            WHERE task_id = ?
            """,
            (_utc_now(), error, task_id),
        )

    def requeue_failed(
        self, task_id: str, *, delay_available_at: str | None = None
    ) -> None:
        """Return a failed task to pending if retries remain."""
        row = self._conn.execute(
            """
            SELECT retry_count, max_attempts FROM embedding_tasks WHERE task_id = ?
            """,
            (task_id,),
        ).fetchone()
        if row is None:
            raise KeyError(task_id)
        if int(row["retry_count"]) >= int(row["max_attempts"]):
            return

        when = delay_available_at or _utc_now()
        self._conn.execute(
            """
            UPDATE embedding_tasks
            SET status = 'pending',
                available_at = ?,
                started_at = NULL,
                locked_at = NULL,
                worker_id = NULL,
                last_error = NULL
            WHERE task_id = ?
            """,
            (when, task_id),
        )
