"""Block 8 — human intervention + duplicate review tests (no browser/model)."""

from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from modules.database.collection_repository import CollectionRepository
from modules.database.config import DatabaseConfig
from modules.database.connection import Database
from modules.database.embedding_repository import EmbeddingRepository
from modules.database.meme_repository import MemeRepository
from modules.database.models import MemeRecord
from modules.hitl.intervention import (
    InterventionRequest,
    format_intervention,
    pause_for_intervention,
)
from modules.hitl.review import (
    ReviewDecision,
    prompt_review_decision,
    run_duplicate_review,
)


def _unit(angle_deg: float, dim: int = 8) -> list[float]:
    """Unit vector at *angle* from the x-axis in a 2-D plane inside ``dim``-D."""
    vec = [0.0] * dim
    rad = math.radians(angle_deg)
    vec[0] = math.cos(rad)
    vec[1] = math.sin(rad)
    return vec


class InterventionTests(unittest.TestCase):
    def test_format_contains_required_fields(self) -> None:
        req = InterventionRequest(
            platform="9gag",
            url="https://9gag.com/login",
            issue="Captcha detected",
        )
        text = format_intervention(req)
        self.assertIn("ACTION REQUIRED", text)
        self.assertIn("Platform: 9gag", text)
        self.assertIn("Current URL: https://9gag.com/login", text)
        self.assertIn("Issue: Captcha detected", text)

    def test_format_omits_optional_fields(self) -> None:
        req = InterventionRequest(platform="jbzd", issue="Login expired")
        text = format_intervention(req)
        self.assertNotIn("Current URL:", text)

    def test_pause_resume_continues(self) -> None:
        req = InterventionRequest(platform="9gag", issue="Captcha detected")
        self.assertTrue(
            pause_for_intervention(req, input_func=lambda _p: "resume")
        )

    def test_pause_abort_stops(self) -> None:
        req = InterventionRequest(platform="jbzd", issue="Login expired")
        self.assertFalse(pause_for_intervention(req, input_func=lambda _p: "abort"))

    def test_pause_eof_continues_leniently(self) -> None:
        def eof(_prompt: str) -> str:
            raise EOFError

        req = InterventionRequest(platform="9gag", issue="Cookie wall")
        self.assertTrue(pause_for_intervention(req, input_func=eof))


class PromptDecisionTests(unittest.TestCase):
    def test_choices_map_to_decisions(self) -> None:
        for raw, expected in (
            ("1", ReviewDecision.EXACT_DUPLICATE),
            ("2", ReviewDecision.VARIANT),
            ("3", ReviewDecision.UNIQUE),
            ("4", ReviewDecision.CREATE_COLLECTION),
        ):
            self.assertEqual(
                prompt_review_decision(lambda _p: raw), expected
            )

    def test_invalid_then_valid(self) -> None:
        answers = iter(["9", "x", "2"])
        self.assertEqual(
            prompt_review_decision(lambda _p: next(answers)),
            ReviewDecision.VARIANT,
        )

    def test_eof_returns_none(self) -> None:
        def eof(_prompt: str) -> str:
            raise EOFError

        self.assertIsNone(prompt_review_decision(eof))


class _ReviewDbTestCase(unittest.TestCase):
    """Shared temp-DB fixture (8-d vectors keep vec0 tables tiny)."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        config = DatabaseConfig(
            db_path=root / "test_block8.db",
            clip_embedding_dimensions=8,
            vector_backend="sqlite-vec",
            sqlite_vss_extension_path=None,
        )
        self.db = Database(config)
        self.repo = MemeRepository(self.db.connection)
        self.vectors = EmbeddingRepository(
            self.db.connection, self.db.vector_extension
        )
        self.collections = CollectionRepository(self.db.connection)
        self.root = root

    def tearDown(self) -> None:
        self.db.close()
        self._tmp.cleanup()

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
        # upsert_embedding also advances the stage to embedding_ready.
        self.vectors.upsert_embedding(meme_id, vector)

    def _make_review_pair(self) -> None:
        """Older + newer twin 35° apart (needs_review band)."""
        self._insert_ready_meme("m-old", _unit(0.0), "2026-01-01T00:00:00+00:00")
        self._insert_ready_meme("m-new", _unit(35.0), "2026-01-02T00:00:00+00:00")
        # As the Block 7 dedupe scan would have left it.
        self.repo.set_duplicate_status("m-new", "needs_review")

    def _status(self, meme_id: str) -> str:
        return str(self.repo.get_meme(meme_id)["duplicate_status"])

    def _collection_of(self, meme_id: str):
        return self.repo.get_meme(meme_id)["collection_id"]


class DuplicateReviewTests(_ReviewDbTestCase):
    """run_duplicate_review over stored vectors (no CLIP model needed)."""

    def test_exact_decision_marks_newer_twin_only(self) -> None:
        self._make_review_pair()
        counts = run_duplicate_review(
            self.db.connection,
            self.vectors,
            self.repo,
            self.collections,
            input_func=lambda _p: "1",
        )
        self.assertEqual(counts["exact_duplicate"], 1)
        self.assertEqual(self._status("m-old"), "unique")
        self.assertEqual(self._status("m-new"), "exact_duplicate")

    def test_variant_decision(self) -> None:
        self._make_review_pair()
        counts = run_duplicate_review(
            self.db.connection,
            self.vectors,
            self.repo,
            self.collections,
            input_func=lambda _p: "2",
        )
        self.assertEqual(counts["variant"], 1)
        self.assertEqual(self._status("m-new"), "variant")

    def test_unique_decision(self) -> None:
        self._make_review_pair()
        counts = run_duplicate_review(
            self.db.connection,
            self.vectors,
            self.repo,
            self.collections,
            input_func=lambda _p: "3",
        )
        self.assertEqual(counts["unique"], 1)
        self.assertEqual(self._status("m-new"), "unique")

    def test_collection_decision_assigns_both_and_resolves_queue(self) -> None:
        self._make_review_pair()
        answers = iter(["4", "cats"])
        counts = run_duplicate_review(
            self.db.connection,
            self.vectors,
            self.repo,
            self.collections,
            input_func=lambda _p: next(answers),
        )
        self.assertEqual(counts["create_collection"], 1)

        col_old = self._collection_of("m-old")
        col_new = self._collection_of("m-new")
        self.assertIsNotNone(col_old)
        self.assertEqual(col_old, col_new)

        row = self.collections.get_collection(str(col_new))
        self.assertIsNotNone(row)
        self.assertEqual(row["collection_name"], "cats")
        # Newer twin resolved as variant so the queue stays idempotent.
        self.assertEqual(self._status("m-new"), "variant")

    def test_review_is_idempotent(self) -> None:
        self._make_review_pair()
        first = run_duplicate_review(
            self.db.connection,
            self.vectors,
            self.repo,
            self.collections,
            input_func=lambda _p: "2",
        )
        second = run_duplicate_review(
            self.db.connection,
            self.vectors,
            self.repo,
            self.collections,
            input_func=lambda _p: "1",
        )
        self.assertEqual(first["variant"], 1)
        self.assertEqual(sum(second.values()), 0)
        self.assertEqual(self._status("m-new"), "variant")

    def test_eof_skips_without_changing_status(self) -> None:
        self._make_review_pair()

        def eof(_prompt: str) -> str:
            raise EOFError

        counts = run_duplicate_review(
            self.db.connection,
            self.vectors,
            self.repo,
            self.collections,
            input_func=eof,
        )
        self.assertEqual(counts["skipped"], 1)
        self.assertEqual(self._status("m-new"), "needs_review")

    def test_platform_filter_excludes_other_platforms(self) -> None:
        self._make_review_pair()
        counts = run_duplicate_review(
            self.db.connection,
            self.vectors,
            self.repo,
            self.collections,
            platform="jebzdzidy",
            input_func=lambda _p: "1",
        )
        self.assertEqual(sum(counts.values()), 0)


class CollectionRepositoryTests(_ReviewDbTestCase):
    def test_create_and_get(self) -> None:
        collection_id = self.collections.create_collection(
            "test-col", theme="animals"
        )
        row = self.collections.get_collection(collection_id)
        self.assertIsNotNone(row)
        self.assertEqual(row["collection_name"], "test-col")
        self.assertEqual(row["theme"], "animals")
        self.assertIsNone(self.collections.get_collection("nope"))


if __name__ == "__main__":
    unittest.main()

