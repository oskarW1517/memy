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
        self.log_path = root / "logs" / "engine.log"
        self._prev_env = {
            k: os.environ.get(k)
            for k in (
                "MEME_ENGINE_DB_PATH",
                "MEME_ENGINE_VECTOR_BACKEND",
                "MEME_ENGINE_LOG_PATH",
            )
        }
        os.environ["MEME_ENGINE_DB_PATH"] = str(self.db_path)
        os.environ["MEME_ENGINE_VECTOR_BACKEND"] = "sqlite-vec"
        os.environ["MEME_ENGINE_LOG_PATH"] = str(self.log_path)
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
        human_review: int = 0,
        nsfw: int | None = None,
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
                human_review_required=human_review,
                nsfw_flag=nsfw,
            )
        )
        repo.set_pipeline_stage(meme_id, stage)
        db.connection.commit()
        return media_path

    def _mark_pipeline_failure(
        self,
        meme_id: str,
        reason: str = "ocr timeout",
        *,
        retryable: bool = True,
        stage: PipelineStage = PipelineStage.SCRAPED,
    ) -> None:
        db = self._open_db()
        MemeRepository(db.connection).set_pipeline_stage(
            meme_id, stage, failure_reason=reason, retryable=retryable
        )
        db.connection.commit()

    def _fail_embedding(
        self, meme_id: str, error: str = "model download blocked"
    ) -> None:
        from modules.database.embedding_queue import EmbeddingTaskQueue

        db = self._open_db()
        MemeRepository(db.connection).set_pipeline_stage(
            meme_id, PipelineStage.OCR_COMPLETE
        )
        queue = EmbeddingTaskQueue(db.connection)
        task = queue.enqueue_for_meme(meme_id)
        queue.mark_failed(task.task_id, error)
        db.connection.commit()

    def _duplicate_queue_ids(self) -> list[str]:
        db = self._open_db()
        rows = db.connection.execute(
            "SELECT meme_id FROM memes WHERE duplicate_status <> 'unique' "
            "ORDER BY meme_id"
        ).fetchall()
        return [row["meme_id"] for row in rows]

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

    # --- PRD Component F: duplicate queue, pending reviews, alerts ---

    def test_overview_counts_pending_reviews_and_duplicate_queue(self) -> None:
        import dashboard.data as data

        self._add_meme("d-review", duplicate_status="needs_review")
        self._add_meme("d-variant", duplicate_status="variant")
        self._add_meme("d-exact", duplicate_status="exact_duplicate", nsfw=1)
        self._add_meme("h-flag", duplicate_status="unique", human_review=1)
        self._add_meme("d-unique", duplicate_status="unique")

        overview = data.get_overview()
        self.assertEqual(overview["duplicate_queue"], 3)
        self.assertEqual(overview["pending_reviews"], 2)
        self.assertEqual(overview["review_queue"], 1)

    def test_duplicate_queue_orders_actionable_rows_first(self) -> None:
        import dashboard.data as data

        self._add_meme("q-exact", duplicate_status="exact_duplicate", ts="2026-01-09T00:00:00+00:00", nsfw=1)
        self._add_meme("q-unique", duplicate_status="unique")
        self._add_meme("q-variant", duplicate_status="variant")
        self._add_meme("q-review", duplicate_status="needs_review")

        rows = data.get_duplicate_queue()
        self.assertEqual(
            [row["meme_id"] for row in rows], ["q-review", "q-variant", "q-exact"]
        )
        self.assertNotIn("q-unique", [row["meme_id"] for row in rows])
        self.assertEqual(rows[-1]["nsfw_flag"], 1)

    def test_duplicate_queue_respects_limit(self) -> None:
        import dashboard.data as data

        for index in range(5):
            self._add_meme(f"q-{index}", duplicate_status="variant")
        self.assertEqual(len(data.get_duplicate_queue(limit=2)), 2)

    def test_pending_reviews_cover_human_flag_and_needs_review(self) -> None:
        import dashboard.data as data

        self._add_meme("p-human", duplicate_status="unique", human_review=1)
        self._add_meme("p-dupe", duplicate_status="needs_review")
        self._add_meme("p-clean", duplicate_status="unique")

        rows = data.get_pending_reviews()
        self.assertEqual([row["meme_id"] for row in rows], ["p-human", "p-dupe"])
        self.assertEqual(rows[0]["human_review_required"], 1)

    def test_alerts_report_pipeline_and_embedding_failures(self) -> None:
        import dashboard.data as data

        self._add_meme("a-pipe", stage=PipelineStage.SCRAPED, with_image=False)
        self._add_meme("a-embed")
        self._mark_pipeline_failure("a-pipe", retryable=False)
        self._fail_embedding("a-embed")

        alerts = data.get_alerts()
        self.assertTrue(alerts["available"])
        self.assertEqual(alerts["total"], 2)

        self.assertEqual(alerts["pipeline_failures"]["total"], 1)
        pipe = alerts["pipeline_failures"]["rows"][0]
        self.assertEqual(pipe["meme_id"], "a-pipe")
        self.assertEqual(pipe["failure_reason"], "ocr timeout")
        self.assertEqual(pipe["stage"], "scraped")
        self.assertEqual(pipe["retryable"], 0)

        self.assertEqual(alerts["embedding_failures"]["total"], 1)
        embed = alerts["embedding_failures"]["rows"][0]
        self.assertEqual(embed["meme_id"], "a-embed")
        self.assertEqual(embed["status"], "failed")
        self.assertEqual(embed["last_error"], "model download blocked")

    def test_alerts_are_clear_for_healthy_db(self) -> None:
        import dashboard.data as data

        self._add_meme("m-1")
        alerts = data.get_alerts()
        self.assertTrue(alerts["available"])
        self.assertEqual(alerts["total"], 0)
        self.assertEqual(alerts["pipeline_failures"]["rows"], [])
        self.assertEqual(alerts["embedding_failures"]["rows"], [])

    def test_component_f_helpers_are_empty_before_initialisation(self) -> None:
        import dashboard.data as data

        self.assertFalse(self.db_path.is_file())
        self.assertEqual(data.get_alerts(), {"available": False})
        self.assertEqual(data.get_duplicate_queue(), [])
        self.assertEqual(data.get_pending_reviews(), [])

class ActivityLogTests(unittest.TestCase):

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.log_path = Path(self._tmp.name) / "logs" / "engine.log"
        self._prev_log_env = os.environ.get("MEME_ENGINE_LOG_PATH")
        os.environ["MEME_ENGINE_LOG_PATH"] = str(self.log_path)

    def tearDown(self) -> None:
        if self._prev_log_env is None:
            os.environ.pop("MEME_ENGINE_LOG_PATH", None)
        else:
            os.environ["MEME_ENGINE_LOG_PATH"] = self._prev_log_env
        self._tmp.cleanup()

    def test_record_appends_one_line_per_event_in_order(self) -> None:
        from dashboard.activity_log import activity_log, record

        record("first thing", source="cli")
        record("second thing", source="dashboard", level="WARN")

        lines = self.log_path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("| INFO | cli | first thing", lines[0])
        self.assertIn("| WARN | dashboard | second thing", lines[1])

        entries = activity_log.tail(limit=10)
        self.assertEqual([e["source"] for e in entries["entries"]], ["cli", "dashboard"])
        self.assertEqual([e["level"] for e in entries["entries"]], ["INFO", "WARN"])

    def test_tail_limit_and_cursor_are_incremental(self) -> None:
        from dashboard.activity_log import record, tail

        for index in range(5):
            record(f"step {index}", source="job")

        view = tail(limit=3)
        self.assertEqual([e["message"] for e in view["entries"]], ["step 2", "step 3", "step 4"])
        self.assertEqual(view["total"], 5)

        replay = tail(after=view["cursor"])
        self.assertEqual(replay["entries"], [])

        record("step 5", source="job")
        follow_up = tail(after=view["cursor"])
        self.assertEqual([e["message"] for e in follow_up["entries"]], ["step 5"])

    def _append_foreign_line(self, raw: str) -> None:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(raw + "\n")

    def test_tail_picks_up_lines_written_by_another_process(self) -> None:
        from dashboard.activity_log import record, tail

        record("dashboard started", source="dashboard")
        # Simulate a CLI process appending straight to the file.
        self._append_foreign_line("2026-01-01T00:00:00+00:00 | ERROR | cli | ocr crashed")

        messages = [e["message"] for e in tail(limit=10)["entries"]]
        self.assertEqual(messages, ["dashboard started", "ocr crashed"])
        self.assertEqual(tail(limit=10)["entries"][-1]["level"], "ERROR")

    def test_malformed_and_partial_lines_are_tolerated(self) -> None:
        from dashboard.activity_log import tail

        self._append_foreign_line("no separators here at all")
        # A half-written line (crash / concurrent write) must not be shown yet.
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write("2026-01-01T00:00:00+00:00 | ERROR | cli | mid")

        entries = tail(limit=10)["entries"]
        self.assertEqual([e["message"] for e in entries], ["no separators here at all"])
        self.assertEqual(entries[-1]["source"], "file")

        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(" write continued\n")

        finished = tail(limit=10)["entries"]
        self.assertEqual(finished[-1]["message"], "mid write continued")
        self.assertEqual(finished[-1]["level"], "ERROR")
        self.assertEqual(finished[-1]["source"], "cli")

    def test_tail_filters_by_level_and_query(self) -> None:
        from dashboard.activity_log import record, tail

        record("ocr pass complete", source="job:ocr")
        record("sanitizer choked on frame 12", source="job:sanitize", level="WARN")

        self.assertEqual(
            [e["message"] for e in tail(level="warn")["entries"]],
            ["sanitizer choked on frame 12"],
        )
        self.assertEqual(
            [e["message"] for e in tail(query="OCR")["entries"]],
            ["ocr pass complete"],
        )
        self.assertEqual(
            [e["message"] for e in tail(query="frame 12")["entries"]],
            ["sanitizer choked on frame 12"],
        )

    def test_job_output_and_lifecycle_land_in_the_log_in_order(self) -> None:
        import time

        from dashboard.activity_log import tail
        from dashboard.jobs import runner

        def demo() -> int:
            print("scraper opened the feed")
            print("scraper collected 3 memes")
            return 0

        job = runner.start("demo", demo)
        deadline = time.time() + 5
        while job.status == "running" and time.time() < deadline:
            time.sleep(0.02)

        entries = tail(limit=20)["entries"]
        messages = [e["message"] for e in entries]
        self.assertIn("demo started (job " + job.id + ")", messages)
        self.assertIn("scraper opened the feed", messages)
        self.assertIn("scraper collected 3 memes", messages)
        self.assertTrue(any(m.startswith("demo done in ") for m in messages))
        self.assertLess(
            messages.index("scraper opened the feed"),
            messages.index("scraper collected 3 memes"),
        )
        self.assertLess(
            messages.index("demo started (job " + job.id + ")"),
            messages.index("scraper opened the feed"),
        )
        self.assertEqual(job.log(), "scraper opened the feed\nscraper collected 3 memes\n")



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

    # --- PRD Component F: alerts, pending reviews, actionable duplicate queue ---

    def test_index_surfaces_pending_reviews_and_duplicate_queue(self) -> None:
        self._add_meme("dup-variant", duplicate_status="variant")
        self._add_meme("dup-needs", duplicate_status="needs_review")
        self._add_meme("rev-human", duplicate_status="unique", human_review=1)
        self._add_meme("plain-unique", duplicate_status="unique")

        resp = self._client().get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("Pending reviews", html)
        self.assertIn("Duplicate queue", html)
        self.assertIn('class="row-actions"', html)
        self.assertIn("setDupStatus('dup-variant', this.value)", html)
        for meme_id in ("dup-variant", "dup-needs", "rev-human"):
            self.assertIn(meme_id, html)
        self.assertIn("pill pill-variant", html)

    def test_index_shows_alerts_for_failed_stages(self) -> None:
        self._add_meme("bad-pipe", stage=PipelineStage.SCRAPED)
        self._add_meme("bad-embed")
        self._mark_pipeline_failure("bad-pipe", retryable=False)
        self._fail_embedding("bad-embed")

        html = self._client().get("/").get_data(as_text=True)
        self.assertIn("Pipeline failures", html)
        self.assertIn("Embedding task errors", html)
        self.assertIn("stuck", html)
        self.assertIn("model download blocked", html)

    def test_index_shows_all_clear_when_no_failures(self) -> None:
        self._add_meme("m-ok")
        html = self._client().get("/").get_data(as_text=True)
        self.assertIn("All clear", html)
        self.assertNotIn("Embedding task errors", html)

    def test_set_duplicate_status_roundtrip(self) -> None:
        from modules.database.meme_repository import MemeRepository

        self._add_meme("dup-round", duplicate_status="needs_review")
        client = self._client()

        ok = client.post(
            "/api/memes/dup-round/duplicate_status", json={"status": "variant"}
        )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(
            ok.get_json(),
            {"meme_id": "dup-round", "duplicate_status": "variant"},
        )

        db = self._open_db()
        repo = MemeRepository(db.connection)
        self.assertEqual(
            repo.get_meme("dup-round")["duplicate_status"], "variant"
        )
        self.assertEqual(self._duplicate_queue_ids(), ["dup-round"])

        self.assertEqual(
            client.post(
                "/api/memes/dup-round/duplicate_status", json={"status": "nope"}
            ).status_code,
            400,
        )
        self.assertEqual(
            client.post(
                "/api/memes/missing/duplicate_status", json={"status": "unique"}
            ).status_code,
            404,
        )

    def test_duplicate_status_update_clears_row_from_queue(self) -> None:
        self._add_meme("dup-clear", duplicate_status="exact_duplicate")
        client = self._client()

        self.assertIn("dup-clear", client.get("/").get_data(as_text=True))
        self.assertEqual(
            client.post(
                "/api/memes/dup-clear/duplicate_status", json={"status": "unique"}
            ).status_code,
            200,
        )

        self.assertEqual(self._duplicate_queue_ids(), [])
        body = client.get("/").get_data(as_text=True)
        self.assertIn("All clear", body)

    # --- Activity log tab (what ran, and in which order) ---

    def test_index_renders_activity_log_tab_hidden_by_default(self) -> None:
        self._add_meme("m-log")
        html = self._client().get("/").get_data(as_text=True)

        self.assertIn("Overview</button>", html)
        self.assertIn("Activity log</button>", html)
        self.assertIn('data-tab="panel-log"', html)
        self.assertIn('class="tab-panel" id="panel-log" hidden', html)
        self.assertIn("append-only history:", html)
        self.assertIn(str(self.log_path).lower(), html.lower())
        self.assertIn("engine.log", html)

    def test_index_lists_recorded_events_in_order(self) -> None:
        from dashboard.activity_log import record

        record("first action", source="cli")
        record("second action", source="job:ocr")

        html = self._client().get("/").get_data(as_text=True)
        self.assertIn("Activity log", html)
        self.assertIn("first action", html)
        self.assertIn("second action", html)
        self.assertLess(html.index("first action"), html.index("second action"))
        self.assertIn("pill-lvl-info", html)

    def test_api_log_streams_entries_then_advances_cursor(self) -> None:
        from dashboard.activity_log import record

        client = self._client()
        record("scrape started", source="cli")
        payload = client.get("/api/log").get_json()
        self.assertEqual([e["message"] for e in payload["entries"]], ["scrape started"])
        self.assertGreater(payload["cursor"], 0)

        self.assertEqual(client.get(f"/api/log?after={payload['cursor']}").get_json()["entries"], [])

        record("sanitize started", source="cli")
        follow_up = client.get(f"/api/log?after={payload['cursor']}").get_json()
        self.assertEqual([e["message"] for e in follow_up["entries"]], ["sanitize started"])

    def test_api_log_level_and_query_filters(self) -> None:
        from dashboard.activity_log import record

        client = self._client()
        record("ocr finished", source="job:ocr")
        record("dedupe stuck", source="job:dedupe", level="WARN")

        self.assertEqual(
            [e["message"] for e in client.get("/api/log?level=warn").get_json()["entries"]],
            ["dedupe stuck"],
        )
        self.assertEqual(
            [e["message"] for e in client.get("/api/log?q=ocr").get_json()["entries"]],
            ["ocr finished"],
        )
        self.assertEqual(
            [e["message"] for e in client.get("/api/log?limit=1").get_json()["entries"]],
            ["dedupe stuck"],
        )

    def test_dashboard_actions_are_recorded(self) -> None:
        self._add_meme("m-logdel")
        client = self._client()

        self.assertEqual(client.delete("/api/memes/m-logdel").status_code, 200)
        messages = [e["message"] for e in client.get("/api/log").get_json()["entries"]]
        self.assertIn("deleted meme m-logdel", messages)
        entry = next(
            e for e in client.get("/api/log?q=deleted").get_json()["entries"]
        )
        self.assertEqual(entry["level"], "WARN")
        self.assertEqual(entry["source"], "dashboard")

    def test_topbar_log_button_opens_log_from_any_view(self) -> None:
        self._add_meme("m-loglink")
        from dashboard.activity_log import record

        record("click-through event", source="cli")
        html = self._client().get("/").get_data(as_text=True)

        # Always-visible button in the top bar, plus the jump button on the
        # Overview "Recent activity" card and the log tab itself.
        self.assertIn('class="log-link" id="topbar-log-link"', html)
        self.assertIn("toggleLog()", html)
        self.assertIn('onclick="switchTab(\'panel-log\')">Open full log</button>', html)
        self.assertNotIn('>Open activity log</button>', html)

    def test_pressing_an_action_stays_on_the_current_tab(self) -> None:
        self._add_meme("m-actiontab")
        html = self._client().get("/").get_data(as_text=True)

        # The Actions card must not jump to the log tab any more ...
        actions = html[html.index('<section class="card actions-card"'):html.index("</section>", html.index('<section class="card actions-card"'))]
        self.assertNotIn("switchTab", actions)

        # ... and neither does the shared runJob() handler: it only starts
        # polling so the "Recent activity" card stays live.
        start = html.index("async function runJob(action)")
        end = html.index("}\n", start)
        body = html[start:end]
        self.assertIn("startLogPolling();", body)
        self.assertNotIn("switchTab", body)

    def test_log_route_opens_dashboard_on_the_log_tab(self) -> None:
        from dashboard.activity_log import record

        record("seen on /log", source="job:ocr")
        html = self._client().get("/log").get_data(as_text=True)

        self.assertIn('class="tab-panel" id="panel-overview" hidden', html)
        self.assertIn("var DEFAULT_TAB = 'panel-log';", html)
        self.assertIn("seen on /log", html)
        self.assertIn('class="tab-panel" id="panel-log"', html)

    def test_overview_shows_live_recent_activity_preview(self) -> None:
        from dashboard.activity_log import record

        for index in range(20):
            record(f"event {index}", source="cli")

        html = self._client().get("/").get_data(as_text=True)
        self.assertIn('id="recent-activity"', html)
        self.assertIn('id="preview-body"', html)
        start = html.index('id="preview-body"')
        end = html.index("</table>", start)
        preview = html[start:end]
        self.assertIn("event 19", preview)
        self.assertIn("event 8", preview)
        self.assertNotIn("event 7", preview)

    def test_log_window_is_twice_as_tall_as_before(self) -> None:
        css_path = (
            Path(__file__).resolve().parents[1]
            / "dashboard"
            / "static"
            / "css"
            / "dashboard.css"
        )
        css = css_path.read_text(encoding="utf-8")

        # 62vh -> 124vh: clicking into the log shows a much longer window.
        self.assertIn(".log-scroll { height: 124vh; max-height: 124vh;", css)
        self.assertNotIn("62vh", css)

    def test_activity_log_file_is_created_under_data_logs_by_default(self) -> None:
        from modules.utils.paths import engine_log_path

        self.assertEqual(
            engine_log_path().parts[-3:],
            ("data", "logs", "engine.log"),
        )

if __name__ == "__main__":
    unittest.main()
