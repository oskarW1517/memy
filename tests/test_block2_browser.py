"""Block 2 — browser manager and scraper session architecture tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from modules.browser_manager.persona import chrome_user_data_dir
from modules.browser_manager.profile_lock import (
    ProfileLockError,
    ensure_profile_unlocked,
    scan_profile_locks,
)
from modules.browser_manager.session_mode import BrowserSessionMode
from modules.database.config import DatabaseConfig
from modules.database.connection import Database
from modules.database.embedding_queue import EmbeddingTaskQueue
from modules.database.meme_repository import MemeRepository
from modules.database.models import MemeRecord
from modules.database.pipeline import PipelineStage
from modules.scraper.context import ScrapeContext, ScraperPurpose


class Block2PersonaPathTests(unittest.TestCase):
    def test_authenticated_and_anonymous_profiles_are_separate(self) -> None:
        auth = chrome_user_data_dir("test-persona", BrowserSessionMode.AUTHENTICATED)
        anon = chrome_user_data_dir("test-persona", BrowserSessionMode.ANONYMOUS)
        self.assertNotEqual(auth, anon)
        self.assertTrue(str(auth).endswith("chrome-data") or auth.name == "chrome-data")
        self.assertIn("anonymous", anon.name)


class Block2ProfileLockTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.persona_id = "lock-test"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_detects_singleton_lock_file(self) -> None:
        profile = chrome_user_data_dir(self.persona_id, BrowserSessionMode.AUTHENTICATED)
        lock_file = profile.joinpath("SingletonLock")
        lock_file.write_text("locked", encoding="utf-8")

        report = scan_profile_locks(self.persona_id, BrowserSessionMode.AUTHENTICATED)
        self.assertTrue(report.is_locked)
        self.assertIn(lock_file.resolve(), report.lock_files)

    def test_interactive_abort_raises(self) -> None:
        profile = chrome_user_data_dir(self.persona_id, BrowserSessionMode.AUTHENTICATED)
        profile.joinpath("SingletonLock").write_text("x", encoding="utf-8")

        with self.assertRaises(ProfileLockError):
            ensure_profile_unlocked(
                self.persona_id,
                BrowserSessionMode.AUTHENTICATED,
                input_func=lambda _: "2",
                max_retries=1,
            )

    def test_retry_after_lock_cleared(self) -> None:
        profile = chrome_user_data_dir(self.persona_id, BrowserSessionMode.AUTHENTICATED)
        lock_file = profile.joinpath("SingletonLock")
        lock_file.write_text("x", encoding="utf-8")

        calls = {"n": 0}

        def fake_input(_: str) -> str:
            calls["n"] += 1
            if calls["n"] == 1:
                lock_file.unlink()
                return "1"
            return "2"

        report = ensure_profile_unlocked(
            self.persona_id,
            BrowserSessionMode.AUTHENTICATED,
            input_func=fake_input,
            max_retries=3,
        )
        self.assertFalse(report.is_locked)


class Block2SchemaV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        db_file = Path(self._tmp.name) / "block2.db"
        self.db = Database(
            DatabaseConfig(
                db_path=db_file,
                clip_embedding_dimensions=512,
                vector_backend="sqlite-vec",
                sqlite_vss_extension_path=None,
            )
        )

    def tearDown(self) -> None:
        self.db.close()
        self._tmp.cleanup()

    def test_pipeline_state_has_robustness_columns(self) -> None:
        memes = MemeRepository(self.db.connection)
        memes.insert_meme(MemeRecord(meme_id="p1", source_platform="9gag"))
        memes.set_pipeline_failure(
            "p1",
            PipelineStage.OCR_COMPLETE,
            "ocr timeout",
            retryable=True,
        )
        self.db.connection.commit()

        state = memes.get_pipeline_state("p1")
        assert state is not None
        self.assertEqual(state.failure_reason, "ocr timeout")
        self.assertTrue(state.retryable)
        self.assertIsNotNone(state.stage_updated_at)

    def test_embedding_task_sets_locked_at_and_retry_count(self) -> None:
        memes = MemeRepository(self.db.connection)
        queue = EmbeddingTaskQueue(self.db.connection)
        memes.insert_meme(MemeRecord(meme_id="e1", source_platform="9gag"))
        memes.set_pipeline_stage("e1", PipelineStage.OCR_COMPLETE)
        queue.enqueue_for_meme("e1", priority=5)
        self.db.connection.commit()

        task = queue.claim_next("worker-a")
        assert task is not None
        self.assertEqual(task.worker_id, "worker-a")
        self.assertEqual(task.priority, 5)
        self.assertEqual(task.retry_count, 1)
        self.assertIsNotNone(task.locked_at)


class Block2ScraperContextTests(unittest.TestCase):
    def test_scrape_context_modes(self) -> None:
        auth = ScrapeContext(
            platform="9gag",
            persona_id="persona-1",
            mode=BrowserSessionMode.AUTHENTICATED,
        )
        anon = ScrapeContext(
            platform="9gag",
            persona_id="persona-1",
            mode=BrowserSessionMode.ANONYMOUS,
            purpose=ScraperPurpose.SCRAPE,
        )
        self.assertTrue(auth.is_authenticated)
        self.assertTrue(anon.is_anonymous)


if __name__ == "__main__":
    unittest.main()
