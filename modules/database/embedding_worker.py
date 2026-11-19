"""
Background embedding worker stub (Block 7+ implements CLIP inference).

Block 1 defines the queue contract only — workers claim tasks, generate vectors
outside the scrape path, then persist via ``EmbeddingRepository``.
"""

from __future__ import annotations

from typing import Callable, Sequence

from modules.database.connection import Database
from modules.database.embedding_queue import EmbeddingTaskQueue
from modules.database.embedding_repository import EmbeddingRepository


class EmbeddingWorker:
    """
    Minimal worker loop for future background processes.

    ``embed_fn`` will call CLIP in Block 7; Block 1 tests pass a fake embedder.
    """

    def __init__(
        self,
        database: Database,
        embed_fn: Callable[[str], Sequence[float]],
        *,
        worker_id: str = "worker-1",
    ) -> None:
        self._db = database
        self._embed_fn = embed_fn
        self._worker_id = worker_id
        self._queue = EmbeddingTaskQueue(database.connection)
        self._vectors = EmbeddingRepository(
            database.connection, database.vector_extension
        )

    def run_once(self) -> bool:
        """Process at most one queued task. Returns True if work was done."""
        task = self._queue.claim_next(self._worker_id)
        if task is None:
            return False

        try:
            vector = self._embed_fn(task.meme_id)
            self._vectors.upsert_embedding(task.meme_id, vector)
            self._queue.mark_completed(task.task_id)
            self._db.connection.commit()
            return True
        except Exception as exc:  # noqa: BLE001 — worker boundary
            self._queue.mark_failed(task.task_id, str(exc))
            self._db.connection.commit()
            raise
