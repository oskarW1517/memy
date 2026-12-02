from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from modules.analyzer.nsfw import (
    apply_nsfw,
    classify_pending,
    classify_text,
    human_result,
)
from modules.database.meme_repository import MemeRepository

SCHEMA = """
CREATE TABLE memes (
    meme_id TEXT PRIMARY KEY,
    source_platform TEXT,
    caption_text TEXT,
    ocr_text TEXT,
    nsfw_flag INTEGER
);
CREATE TABLE meme_pipeline_state (
    meme_id TEXT PRIMARY KEY,
    stage TEXT NOT NULL
);
"""

def _connection() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn

def _seed(
    conn: sqlite3.Connection,
    meme_id: str,
    *,
    platform: str = "9gag",
    caption: str | None = None,
    ocr: str | None = None,
    stage: str = "ocr_complete",
    nsfw_flag: int | None = None,
) -> None:
    conn.execute(
        "INSERT INTO memes VALUES (?, ?, ?, ?, ?)",
        (meme_id, platform, caption, ocr, nsfw_flag),
    )
    conn.execute("INSERT INTO meme_pipeline_state VALUES (?, ?)", (meme_id, stage))

class ClassifyTextTests(unittest.TestCase):
    def test_clean_text(self) -> None:
        is_nsfw, _, matched = classify_text("just a funny cat")
        self.assertFalse(is_nsfw)
        self.assertEqual(matched, ())

    def test_english_nsfw_words(self) -> None:
        is_nsfw, confidence, matched = classify_text("this is NSFW content")
        self.assertTrue(is_nsfw)
        self.assertIn("nsfw", matched)
        self.assertGreater(confidence, 0.6)

    def test_polish_nsfw_words(self) -> None:
        is_nsfw, _, matched = classify_text("to jest nagie ciało")
        self.assertTrue(is_nsfw)
        self.assertIn("naga/nagi/nagie/nago", matched)

    def test_empty_text(self) -> None:
        is_nsfw, confidence, _ = classify_text("")
        self.assertFalse(is_nsfw)
        self.assertEqual(confidence, 0.35)

class ClassifyPendingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.derived_dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_skips_early_stages_and_already_flagged(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-scraped", stage="scraped")
        _seed(conn, "m-sanitized", stage="sanitized")
        _seed(conn, "m-ocr-clean", caption="harmless")
        _seed(conn, "m-ready-nsfw", ocr="nude photo", stage="embedding_ready")
        _seed(conn, "m-flagged", caption="porn", nsfw_flag=1)

        results = classify_pending(conn, repo, derived_dir=self.derived_dir)
        conn.commit()

        self.assertEqual(
            sorted(r.meme_id for r in results), ["m-ocr-clean", "m-ready-nsfw"]
        )
        flags = {
            row["meme_id"]: row["nsfw_flag"]
            for row in conn.execute("SELECT meme_id, nsfw_flag FROM memes")
        }
        self.assertIsNone(flags["m-scraped"])
        self.assertIsNone(flags["m-sanitized"])
        self.assertEqual(flags["m-ocr-clean"], 0)
        self.assertEqual(flags["m-ready-nsfw"], 1)
        self.assertEqual(flags["m-flagged"], 1)

    def test_force_reclassifies_flagged_memes(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-clean", caption="totally fine")

        results = classify_pending(
            conn, repo, force=True, derived_dir=self.derived_dir
        )
        self.assertEqual([r.meme_id for r in results], ["m-clean"])

    def test_platform_filter(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-a", platform="9gag")
        _seed(conn, "m-b", platform="jebzdzidy")

        results = classify_pending(
            conn, repo, platform="jebzdzidy", derived_dir=self.derived_dir
        )
        self.assertEqual([r.meme_id for r in results], ["m-b"])

    def test_writes_derived_metadata_json(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-nsfw", ocr="naked")

        classify_pending(conn, repo, derived_dir=self.derived_dir)
        conn.commit()

        record = json.loads(
            (self.derived_dir / "m-nsfw.json").read_text(encoding="utf-8")
        )
        self.assertTrue(record["nsfw_flag"])
        self.assertEqual(record["nsfw_source"], "classifier")
        self.assertIn("naked", record["nsfw_matched"])

class HumanOverrideTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.derived_dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_human_set_and_clear(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-1")
        _seed(conn, "m-2", nsfw_flag=1)

        apply_nsfw(
            repo, human_result("m-1", True), derived_path=self.derived_dir / "m-1.json"
        )
        apply_nsfw(
            repo, human_result("m-2", False), derived_path=self.derived_dir / "m-2.json"
        )
        conn.commit()

        flags = {
            row["meme_id"]: row["nsfw_flag"]
            for row in conn.execute("SELECT meme_id, nsfw_flag FROM memes")
        }
        self.assertEqual(flags["m-1"], 1)
        self.assertEqual(flags["m-2"], 0)

        record = json.loads(
            (self.derived_dir / "m-1.json").read_text(encoding="utf-8")
        )
        self.assertEqual(record["nsfw_source"], "human")

if __name__ == "__main__":
    unittest.main()