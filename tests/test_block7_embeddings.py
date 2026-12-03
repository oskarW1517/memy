from __future__ import annotations

import math
import os
import shutil
import sys
import types
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from modules.database.config import DatabaseConfig
from modules.database.connection import Database
from modules.database.embedding_queue import EmbeddingTaskQueue
from modules.database.embedding_repository import EmbeddingRepository
from modules.database.embedding_worker import EmbeddingWorker
from modules.database.meme_repository import MemeRepository
from modules.database.models import MemeRecord
from modules.database.pipeline import PipelineStage
from modules.dedup.engine import (
    EXACT_COSINE_MIN,
    REVIEW_COSINE_MIN,
    VARIANT_COSINE_MIN,
    classify_distance,
    run_duplicate_scan,
)
from modules.embeddings.clip import (
    CLIP_MODEL_NAME,
    EMBEDDING_DIMENSIONS,
    ClipImageEmbedder,
    EmbeddingError,
    configure_hf_offline,
    hf_model_is_cached,
    hf_snapshot_dir,
)
from modules.utils.paths import huggingface_cache_dir

_OFFLINE_KEYS = ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE")

def _unit(angle_deg: float, dim: int = 8) -> list[float]:
    vec = [0.0] * dim
    rad = math.radians(angle_deg)
    vec[0] = math.cos(rad)
    vec[1] = math.sin(rad)
    return vec

def _dist_for_cosine(cos_sim: float) -> float:
    return math.sqrt(max(0.0, 2.0 * (1.0 - cos_sim)))

class ClassifyDistanceTests(unittest.TestCase):
    def test_exact_bucket(self) -> None:
        self.assertEqual(classify_distance(0.0), "exact_duplicate")
        self.assertEqual(
            classify_distance(_dist_for_cosine(EXACT_COSINE_MIN)),
            "exact_duplicate",
        )

    def test_variant_bucket(self) -> None:
        self.assertEqual(classify_distance(_dist_for_cosine(0.90)), "variant")
        self.assertEqual(
            classify_distance(_dist_for_cosine(VARIANT_COSINE_MIN)), "variant"
        )

    def test_review_bucket(self) -> None:
        self.assertEqual(classify_distance(_dist_for_cosine(0.80)), "needs_review")
        self.assertEqual(
            classify_distance(_dist_for_cosine(REVIEW_COSINE_MIN)), "needs_review"
        )

    def test_far_is_unique(self) -> None:
        self.assertIsNone(classify_distance(_dist_for_cosine(0.70)))
        self.assertIsNone(classify_distance(math.sqrt(2.0)))

class ClipEmbedderTests(unittest.TestCase):
    def test_missing_file_raises_before_model_load(self) -> None:
        embedder = ClipImageEmbedder()
        with self.assertRaises(EmbeddingError):
            embedder.embed_image(Path("no/such/file.png"))
        self.assertIsNone(embedder._model)

    def test_dimension_constant_matches_config(self) -> None:
        self.assertEqual(EMBEDDING_DIMENSIONS, 512)

class _OfflineTestCase(unittest.TestCase):
    """The embedder must stay on the local HF cache once the model is there."""

    _OFFLINE_ENV = ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY", "MEME_ENGINE_HF_OFFLINE")
    _CACHE_ENV = ("HF_HOME", "HF_CACHE_DIR")

    def setUp(self) -> None:
        self._saved_env = {
            key: os.environ.get(key) for key in self._OFFLINE_ENV + self._CACHE_ENV
        }
        for key in self._OFFLINE_ENV + self._CACHE_ENV:
            os.environ.pop(key, None)
        self._tmp = tempfile.TemporaryDirectory()
        self.hf_home = Path(self._tmp.name) / "hfhome"
        os.environ["HF_HOME"] = str(self.hf_home)
        self.snapshot = (
            hf_snapshot_dir()
            / "snapshots"
            / "rev1"
        )
        self.snapshot.mkdir(parents=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()
        for key, value in self._saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _write_weights(self) -> None:
        (self.snapshot / "model.safetensors").write_bytes(b"weights")

    def test_hf_cache_dir_follows_hf_home(self) -> None:
        self.assertEqual(huggingface_cache_dir(), self.hf_home / "hub")
        os.environ["HF_CACHE_DIR"] = str(Path(self._tmp.name) / "cache")
        self.assertEqual(huggingface_cache_dir(), Path(self._tmp.name) / "cache")

    def test_hf_snapshot_dir_uses_hub_layout(self) -> None:
        self.assertEqual(
            hf_snapshot_dir().name,
            "models--openai--clip-vit-base-patch32",
        )

    def test_cached_snapshot_disables_hub_calls(self) -> None:
        self._write_weights()
        self.assertTrue(hf_model_is_cached())
        cached, set_keys = configure_hf_offline()
        self.assertTrue(cached)
        self.assertEqual(set_keys, _OFFLINE_KEYS)
        for key in _OFFLINE_KEYS:
            self.assertEqual(os.environ[key], "1")

    def test_missing_weights_keeps_downloads_allowed(self) -> None:
        self.assertFalse(hf_model_is_cached())
        cached, set_keys = configure_hf_offline()
        self.assertFalse(cached)
        self.assertEqual(set_keys, ())
        self.assertNotIn("HF_HUB_OFFLINE", os.environ)

    def test_empty_config_dir_is_not_cached(self) -> None:
        shutil.rmtree(self.hf_home)
        self.assertFalse(hf_model_is_cached())

    def test_opt_out_flag_allows_hub_calls(self) -> None:
        self._write_weights()
        os.environ["MEME_ENGINE_HF_OFFLINE"] = "0"
        cached, set_keys = configure_hf_offline()
        self.assertTrue(cached)
        self.assertEqual(set_keys, ())
        self.assertNotIn("HF_HUB_OFFLINE", os.environ)

    def test_existing_env_wins_over_the_defaults(self) -> None:
        self._write_weights()
        os.environ["HF_HUB_OFFLINE"] = "0"
        cached, set_keys = configure_hf_offline()
        self.assertTrue(cached)
        self.assertEqual(set_keys, ("TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE"))
        self.assertEqual(os.environ["HF_HUB_OFFLINE"], "0")

    def test_load_model_asks_for_local_only(self) -> None:
        self._write_weights()
        captured: dict = {}

        class _FakeModel:
            def __init__(self, name, **kwargs) -> None:
                captured["name"] = name
                captured["kwargs"] = kwargs

        fake_module = types.SimpleNamespace(SentenceTransformer=_FakeModel)
        with mock.patch.dict(sys.modules, {"sentence_transformers": fake_module}):
            embedder = ClipImageEmbedder()
            model = embedder._load_model()
        self.assertIs(embedder._model, model)
        self.assertEqual(captured["name"], CLIP_MODEL_NAME)
        self.assertTrue(captured["kwargs"]["local_files_only"])
        self.assertEqual(os.environ["HF_HUB_OFFLINE"], "1")

class _DbTestCase(unittest.TestCase):

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        config = DatabaseConfig(
            db_path=root / "test_block7.db",
            clip_embedding_dimensions=8,
            vector_backend="sqlite-vec",
            sqlite_vss_extension_path=None,
        )
        self.db = Database(config)
        self.repo = MemeRepository(self.db.connection)
        self.vectors = EmbeddingRepository(
            self.db.connection, self.db.vector_extension
        )
        self.root = root

    def tearDown(self) -> None:
        self.db.close()
        self._tmp.cleanup()

    def _insert_ocr_complete_meme(self, meme_id: str, ts: str | None = None) -> Path:
        media_dir = self.root / "media" / "sanitized" / "9gag"
        media_dir.mkdir(parents=True, exist_ok=True)
        local = media_dir / f"{meme_id}.png"
        Image.new("RGB", (6, 6), color=(0, 255, 0)).save(local, "PNG")
        self.repo.insert_meme(
            MemeRecord(
                meme_id=meme_id,
                source_platform="9gag",
                local_file_path=str(local),
                sanitized_file_path=str(local),
                download_timestamp=ts,
            )
        )
        self.repo.set_pipeline_stage(meme_id, PipelineStage.OCR_COMPLETE)
        return local

class EmbeddingPipelineDbTests(_DbTestCase):

    def test_enqueue_requires_ocr_complete(self) -> None:
        self._insert_ocr_complete_meme("m-sani-1")
        self.repo.set_pipeline_stage("m-sani-1", PipelineStage.SANITIZED)

        queue = EmbeddingTaskQueue(self.db.connection)
        with self.assertRaises(ValueError):
            queue.enqueue_for_meme("m-sani-1")

    def test_enqueue_advances_to_embedding_queued(self) -> None:
        self._insert_ocr_complete_meme("m-queue-1")
        queue = EmbeddingTaskQueue(self.db.connection)
        task = queue.enqueue_for_meme("m-queue-1")
        self.db.connection.commit()

        self.assertEqual(
            self.repo.get_pipeline_stage("m-queue-1"),
            PipelineStage.EMBEDDING_QUEUED,
        )
        row = self.db.connection.execute(
            "SELECT status FROM embedding_tasks WHERE task_id = ?",
            (task.task_id,),
        ).fetchone()
        self.assertEqual(row["status"], "pending")

    def test_worker_stores_vector_and_completes(self) -> None:
        self._insert_ocr_complete_meme("m-embed-1")
        queue = EmbeddingTaskQueue(self.db.connection)
        task = queue.enqueue_for_meme("m-embed-1")
        self.db.connection.commit()

        worker = EmbeddingWorker(self.db, lambda mid: _unit(0.0))
        self.assertTrue(worker.run_once())
        self.assertFalse(worker.run_once())

        row = self.db.connection.execute(
            "SELECT status FROM embedding_tasks WHERE task_id = ?",
            (task.task_id,),
        ).fetchone()
        self.assertEqual(row["status"], "completed")
        self.assertEqual(
            self.repo.get_pipeline_stage("m-embed-1"),
            PipelineStage.EMBEDDING_READY,
        )

        stored = self.vectors.get_embedding("m-embed-1")
        self.assertIsNotNone(stored)
        self.assertEqual(len(stored), 8)
        self.assertAlmostEqual(stored[0], 1.0, places=5)

    def test_get_embedding_missing_returns_none(self) -> None:
        self.assertIsNone(self.vectors.get_embedding("ghost"))

class DuplicateScanTests(_DbTestCase):

    def _insert_ready_meme(
        self, meme_id: str, vector: list[float], ts: str
    ) -> None:
        media_dir = self.root / "media" / "sanitized" / "9gag"
        media_dir.mkdir(parents=True, exist_ok=True)
        local = media_dir / f"{meme_id}.png"
        Image.new("RGB", (6, 6), color=(0, 255, 0)).save(local, "PNG")
        self.repo.insert_meme(
            MemeRecord(
                meme_id=meme_id,
                source_platform="9gag",
                local_file_path=str(local),
                sanitized_file_path=str(local),
                download_timestamp=ts,
            )
        )
        self.vectors.upsert_embedding(meme_id, vector)

    def _status(self, meme_id: str) -> str:
        return str(self.repo.get_meme(meme_id)["duplicate_status"])

    def test_scan_classifies_twins_and_keeps_older_clean(self) -> None:
        self._insert_ready_meme("m-a", _unit(0.0), "2026-01-01T00:00:00+00:00")
        self._insert_ready_meme("m-b", _unit(0.0), "2026-01-02T00:00:00+00:00")
        self._insert_ready_meme("m-c", _unit(25.0), "2026-01-03T00:00:00+00:00")
        self._insert_ready_meme("m-d", _unit(60.0), "2026-01-04T00:00:00+00:00")
        self._insert_ready_meme("m-e", _unit(100.0), "2026-01-05T00:00:00+00:00")

        counts = run_duplicate_scan(self.db.connection, self.vectors, self.repo)

        self.assertEqual(self._status("m-a"), "unique")
        self.assertEqual(self._status("m-b"), "exact_duplicate")
        self.assertEqual(self._status("m-c"), "variant")
        self.assertEqual(self._status("m-d"), "needs_review")
        self.assertEqual(self._status("m-e"), "unique")
        self.assertEqual(
            counts,
            {
                "exact_duplicate": 1,
                "variant": 1,
                "needs_review": 1,
                "unique": 2,
            },
        )

    def test_scan_is_idempotent(self) -> None:
        self._insert_ready_meme("m-x", _unit(0.0), "2026-01-01T00:00:00+00:00")
        self._insert_ready_meme("m-y", _unit(0.0), "2026-01-02T00:00:00+00:00")

        first = run_duplicate_scan(self.db.connection, self.vectors, self.repo)
        second = run_duplicate_scan(self.db.connection, self.vectors, self.repo)
        self.assertEqual(first["exact_duplicate"], 1)
        self.assertEqual(second["exact_duplicate"], 0)
        self.assertEqual(sum(second.values()), 1)
        self.assertEqual(self._status("m-y"), "exact_duplicate")

    def test_scan_skips_already_classified_memes(self) -> None:
        self._insert_ready_meme("m-a", _unit(0.0), "2026-01-01T00:00:00+00:00")
        self._insert_ready_meme("m-b", _unit(0.0), "2026-01-02T00:00:00+00:00")
        self._insert_ready_meme("m-c", _unit(25.0), "2026-01-03T00:00:00+00:00")

        first = run_duplicate_scan(self.db.connection, self.vectors, self.repo)
        self.assertEqual(first["exact_duplicate"], 1)
        self.assertEqual(first["variant"], 1)

        second = run_duplicate_scan(self.db.connection, self.vectors, self.repo)
        self.assertEqual(
            second, {"exact_duplicate": 0, "variant": 0, "needs_review": 0, "unique": 1}
        )

    def test_new_meme_still_matched_against_classified_library(self) -> None:
        self._insert_ready_meme("m-a", _unit(0.0), "2026-01-01T00:00:00+00:00")
        run_duplicate_scan(self.db.connection, self.vectors, self.repo)

        self._insert_ready_meme("m-b", _unit(0.0), "2026-01-02T00:00:00+00:00")
        counts = run_duplicate_scan(self.db.connection, self.vectors, self.repo)
        self.assertEqual(counts["exact_duplicate"], 1)
        self.assertEqual(self._status("m-b"), "exact_duplicate")

    def test_platform_filter_excludes_other_platforms(self) -> None:
        self._insert_ready_meme("m-p", _unit(0.0), "2026-01-01T00:00:00+00:00")
        counts = run_duplicate_scan(
            self.db.connection, self.vectors, self.repo, platform="jebzdzidy"
        )
        self.assertEqual(sum(counts.values()), 0)

if __name__ == "__main__":
    unittest.main()
