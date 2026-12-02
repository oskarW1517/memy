from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from modules.database.connection import Database
from modules.database.meme_repository import MemeRepository
from modules.database.models import MemeRecord
from modules.database.pipeline import PipelineStage

class _DashboardDbTestCase(unittest.TestCase):

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.db_path = root / "test_block9.db"
        self._prev_env = {
            k: os.environ.get(k)
            for k in ("MEME_ENGINE_DB_PATH", "MEME_ENGINE_VECTOR_BACKEND")
        }
        os.environ["MEME_ENGINE_DB_PATH"] = str(self.db_path)
        os.environ["MEME_ENGINE_VECTOR_BACKEND"] = "sqlite-vec"
        self._db: Database | None = None

    def tearDown(self) -> None:
        if self._db is not None:
            self._db.close()
        for key, value in self._prev_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self._tmp.cleanup()

    def _open_db(self) -> Database:
        if self._db is None:
            self._db = Database()
        return self._db

    def _add_meme(
        self,
        meme_id: str,
        *,
        platform: str = "9gag",
        stage: PipelineStage = PipelineStage.EMBEDDING_READY,
        ts: str = "2026-01-05T00:00:00+00:00",
        language: str | None = "en",
        ocr_text: str | None = "hello meme",
        likes: int | None = 42,
        duplicate_status: str = "unique",
        with_image: bool = True,
    ) -> Path | None:
        db = self._open_db()
        repo = MemeRepository(db.connection)
        media_path: Path | None = None
        if with_image:
            media_dir = self.db_path.parent / "media" / platform
            media_dir.mkdir(parents=True, exist_ok=True)
            media_path = media_dir / f"{meme_id}.png"
            Image.new("RGB", (8, 8), color=(200, 30, 30)).save(media_path, "PNG")

        repo.insert_meme(
            MemeRecord(
                meme_id=meme_id,
                source_platform=platform,
                local_file_path=str(media_path) if media_path else None,
                sanitized_file_path=str(media_path) if media_path else None,
                download_timestamp=ts,
                detected_language=language,
                ocr_text=ocr_text,
                likes_count=likes,
                duplicate_status=duplicate_status,
            )
        )
        repo.set_pipeline_stage(meme_id, stage)
        db.connection.commit()
        return media_path

class DataLayerTests(_DashboardDbTestCase):
    def test_overview_not_initialized(self) -> None:
        import dashboard.data as data

        self.assertFalse(self.db_path.is_file())
        overview = data.get_overview()
        self.assertEqual(overview, {"initialized": False})
        self.assertEqual(data.list_memes(), [])
        self.assertIsNone(data.get_meme("nope"))

    def test_overview_aggregates_counts(self) -> None:
        import dashboard.data as data

        self._add_meme("m-1", platform="9gag", stage=PipelineStage.EMBEDDING_READY)
        self._add_meme(
            "m-2",
            platform="jebzdzidy",
            stage=PipelineStage.SCRAPED,
            duplicate_status="exact_duplicate",
        )
        self._add_meme("m-3", platform="9gag", duplicate_status="needs_review")

        overview = data.get_overview()
        self.assertTrue(overview["initialized"])
        self.assertEqual(overview["total_memes"], 3)
        stages = dict(overview["stages"])
        self.assertEqual(stages.get("embedding_ready"), 2)
        self.assertEqual(stages.get("scraped"), 1)
        dupes = dict(overview["duplicate_status"])
        self.assertEqual(dupes.get("unique"), 1)
        self.assertEqual(dupes.get("exact_duplicate"), 1)
        self.assertEqual(dupes.get("needs_review"), 1)
        self.assertEqual(overview["review_queue"], 1)
        platforms = dict(overview["platforms"])
        self.assertEqual(platforms, {"9gag": 2, "jebzdzidy": 1})

    def test_list_memes_returns_display_fields_newest_first(self) -> None:
        import dashboard.data as data

        self._add_meme("m-old", ts="2026-01-01T00:00:00+00:00")
        self._add_meme("m-new", ts="2026-01-09T00:00:00+00:00")

        memes = data.list_memes(limit=10)
        self.assertEqual([m["meme_id"] for m in memes], ["m-new", "m-old"])
        row = memes[0]
        for field in (
            "source_platform",
            "detected_language",
            "ocr_text",
            "likes_count",
            "nsfw_flag",
            "duplicate_status",
            "pipeline_stage",
        ):
            self.assertIn(field, row)
        self.assertEqual(row["pipeline_stage"], "embedding_ready")

    def test_list_memes_respects_limit(self) -> None:
        import dashboard.data as data

        for i in range(5):
            self._add_meme(f"m-{i}")
        self.assertEqual(len(data.list_memes(limit=2)), 2)

    def test_get_meme_unknown_returns_none(self) -> None:
        import dashboard.data as data

        self._open_db()
        self.assertIsNone(data.get_meme("does-not-exist"))

    def test_media_candidates_prefers_sanitized_and_drops_empty(self) -> None:
        import dashboard.data as data

        path = self._add_meme("m-img")
        meme = data.get_meme("m-img")
        assert meme is not None
        candidates = data.media_candidates(meme)
        self.assertEqual(candidates[0], str(path))
        self.assertTrue(all(isinstance(c, str) and c for c in candidates))

    def test_media_candidates_empty_when_no_paths(self) -> None:
        import dashboard.data as data

        self._add_meme("m-noimg", with_image=False)
        meme = data.get_meme("m-noimg")
        assert meme is not None
        self.assertEqual(data.media_candidates(meme), [])

class FlaskAppTests(_DashboardDbTestCase):

    def _client(self):
        from dashboard.app import create_app

        return create_app().test_client()

    def test_index_renders_overview_and_memes(self) -> None:
        self._add_meme("m-1", platform="9gag")
        self._add_meme("m-2", platform="jebzdzidy", duplicate_status="variant")

        resp = self._client().get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("Meme Engine", html)
        self.assertIn("m-1", html)
        self.assertIn("jebzdzidy", html)
        self.assertIn("variant", html)

    def test_index_shows_setup_hint_when_not_initialized(self) -> None:
        resp = self._client().get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("Database not initialized", html)
        self.assertIn("db init", html)

    def test_media_serves_image(self) -> None:
        path = self._add_meme("m-img")
        assert path is not None and path.is_file()

        resp = self._client().get("/media/m-img")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("image/png", resp.headers.get("Content-Type", ""))
        self.assertEqual(resp.data, path.read_bytes())

    def test_media_unknown_id_404(self) -> None:
        self._open_db()
        resp = self._client().get("/media/does-not-exist")
        self.assertEqual(resp.status_code, 404)

    def test_media_without_file_404(self) -> None:
        self._add_meme("m-noimg", with_image=False)
        resp = self._client().get("/media/m-noimg")
        self.assertEqual(resp.status_code, 404)

    def test_delete_meme_removes_state_and_vector(self) -> None:
        from modules.database.embedding_repository import EmbeddingRepository

        self._add_meme("m-del")
        db = self._open_db()
        repo = EmbeddingRepository(db.connection, db.vector_extension)
        repo.upsert_embedding("m-del", [0.1] * 512)
        db.connection.commit()

        hits = repo.search_similar([0.1] * 512, limit=5)
        self.assertEqual([h.meme_id for h in hits], ["m-del"])

        resp = self._client().delete("/api/memes/m-del")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json(), {"deleted": "m-del"})

        self.assertEqual(
            db.connection.execute(
                "SELECT COUNT(*) FROM memes WHERE meme_id = 'm-del'"
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            db.connection.execute(
                "SELECT COUNT(*) FROM meme_pipeline_state WHERE meme_id = 'm-del'"
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            db.connection.execute(
                "SELECT COUNT(*) FROM meme_vectors WHERE meme_id = 'm-del'"
            ).fetchone()[0],
            0,
        )
        self.assertEqual(repo.search_similar([0.1] * 512, limit=5), [])

    def test_delete_unknown_meme_404(self) -> None:
        self._open_db()
        resp = self._client().delete("/api/memes/does-not-exist")
        self.assertEqual(resp.status_code, 404)

if __name__ == "__main__":
    unittest.main()
