"""Block 1 — SQLite + sqlite-vec hybrid database tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from modules.database.config import DatabaseConfig
from modules.database.connection import Database
from modules.database.embedding_queue import EmbeddingTaskQueue
from modules.database.embedding_repository import EmbeddingRepository
from modules.database.embedding_worker import EmbeddingWorker
from modules.database.models import MemeRecord
from modules.database.meme_repository import MemeRepository
from modules.database.pipeline import PipelineStage
from modules.database.vector_extension import VectorBackendKind


def _fake_clip_vector(seed: float, dimensions: int = 512) -> list[float]:
    """Deterministic pseudo-vector for tests (not real CLIP)."""
    return [((seed + i * 0.001) % 1.0) for i in range(dimensions)]


class Block1DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        db_file = Path(self._tmp.name) / "test_meme_engine.db"
        self.config = DatabaseConfig(
            db_path=db_file,
            clip_embedding_dimensions=512,
            vector_backend="sqlite-vec",
            sqlite_vss_extension_path=None,
        )
        self.db = Database(self.config)

    def tearDown(self) -> None:
        self.db.close()
        self._tmp.cleanup()

    def test_vector_extension_is_sqlite_vec(self) -> None:
        self.assertEqual(
            self.db.vector_extension.kind, VectorBackendKind.SQLITE_VEC
        )
        self.assertIsNotNone(self.db.vector_extension.version)

    def test_meme_insert_and_pipeline_enqueue_worker(self) -> None:
        memes = MemeRepository(self.db.connection)
        queue = EmbeddingTaskQueue(self.db.connection)

        meme_id = "test-meme-001"
        memes.insert_meme(
            MemeRecord(
                meme_id=meme_id,
                source_platform="9gag",
                local_file_path="data/media/images/test.jpg",
            )
        )
        with self.assertRaises(ValueError):
            queue.enqueue_for_meme(meme_id)

        memes.set_pipeline_stage(meme_id, PipelineStage.OCR_COMPLETE)
        task = queue.enqueue_for_meme(meme_id)
        self.db.connection.commit()
        self.assertEqual(task.status, "pending")

        worker = EmbeddingWorker(
            self.db,
            embed_fn=lambda mid: _fake_clip_vector(0.5),
            worker_id="test-worker",
        )
        self.assertTrue(worker.run_once())

        row = memes.get_meme(meme_id)
        assert row is not None
        self.assertEqual(row["embedding_id"], meme_id)
        self.assertEqual(
            memes.get_pipeline_stage(meme_id), PipelineStage.EMBEDDING_READY
        )

    def test_native_vector_similarity_search(self) -> None:
        vectors = EmbeddingRepository(
            self.db.connection, self.db.vector_extension
        )
        memes = MemeRepository(self.db.connection)

        vec_a = [1.0] + [0.0] * 511
        vec_b = [0.0, 1.0] + [0.0] * 510
        memes.insert_meme(MemeRecord(meme_id="vec-a", source_platform="9gag"))
        memes.insert_meme(MemeRecord(meme_id="vec-b", source_platform="9gag"))
        for meme_id, vector in (("vec-a", vec_a), ("vec-b", vec_b)):
            memes.set_pipeline_stage(meme_id, PipelineStage.OCR_COMPLETE)
            vectors.upsert_embedding(meme_id, vector)
            self.db.connection.commit()

        hits = vectors.search_similar(vec_a, limit=1, exclude_meme_id=None)
        self.assertGreaterEqual(len(hits), 1)
        self.assertEqual(hits[0].meme_id, "vec-a")


if __name__ == "__main__":
    unittest.main()
