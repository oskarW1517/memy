from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from langdetect import DetectorFactory

from modules.analyzer.language import (
    LanguageEstimate,
    classify_pending,
    estimate_from_row,
    estimate_language,
    set_manual_language,
    write_language_to_derived,
)
from modules.database.meme_repository import MemeRepository

SCHEMA = """
CREATE TABLE memes (
    meme_id TEXT PRIMARY KEY,
    source_platform TEXT,
    caption_text TEXT,
    categories TEXT,
    tags TEXT,
    ocr_text TEXT,
    detected_language TEXT
);
CREATE TABLE meme_pipeline_state (
    meme_id TEXT PRIMARY KEY,
    stage TEXT NOT NULL
);
"""

# Polish spelled with diacritics (\u017c = Ł, \u00f3 = ó, \u0102 = Đ, \u0107 = Đ)
# plus ASCII-only Polish words, so the file stays readable in any encoding.
POLISH_DIACRITIC = "Pr\u017czyby\u00f3 pol\u0102\u0107 \u017czyszli \u00d3\u00f3"
POLISH_PLAIN = (
    "zabawne ciekawostki trudko szyszljaskowo boryanszky demitya zaprzewski"
)
ENGLISH = (
    "this is a perfectly ordinary english caption about cats and dogs "
    "everywhere online"
)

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
    categories: list[str] | None = None,
    tags: list[str] | None = None,
    ocr: str | None = None,
    stage: str = "ocr_complete",
    language: str | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO memes (meme_id, source_platform, caption_text, categories,
                           tags, ocr_text, detected_language)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            meme_id,
            platform,
            caption,
            json.dumps(categories) if categories is not None else None,
            json.dumps(tags) if tags is not None else None,
            ocr,
            language,
        ),
    )
    conn.execute(
        "INSERT INTO meme_pipeline_state VALUES (?, ?)", (meme_id, stage)
    )

class EstimateLanguageTests(unittest.TestCase):
    def setUp(self) -> None:
        # langdetect samples sentences; a fixed seed makes estimates stable.
        DetectorFactory.seed = 0

    def test_empty_text_returns_none(self) -> None:
        estimate = estimate_language()
        self.assertIsNone(estimate.language)
        self.assertEqual(estimate.source, "none")
        self.assertEqual(estimate.text_length, 0)

    def test_short_text_returns_none(self) -> None:
        estimate = estimate_language(caption_text="memy")
        self.assertIsNone(estimate.language)
        self.assertEqual(estimate.source, "none")

    def test_polish_text(self) -> None:
        estimate = estimate_language(caption_text=POLISH_PLAIN)
        self.assertEqual(estimate.language, "pl")
        self.assertEqual(estimate.source, "text")
        self.assertGreaterEqual(estimate.confidence, 0.55)

    def test_english_text(self) -> None:
        estimate = estimate_language(caption_text=ENGLISH)
        self.assertEqual(estimate.language, "en")
        self.assertEqual(estimate.source, "text")

    def test_polish_diacritics_in_categories_win(self) -> None:
        estimate = estimate_language(
            caption_text="funny meme compilation of the week",
            categories=[POLISH_DIACRITIC],
        )
        self.assertEqual(estimate.language, "pl")
        self.assertEqual(estimate.source, "diacritics")
        self.assertEqual(estimate.confidence, 0.92)

    def test_polish_categories_with_english_seo_tags_and_garbage_ocr(self) -> None:
        estimate = estimate_language(
            categories=["humor", "zabawne", "ciekawostki"],
            tags=["funny", "meme", "best of"],
            ocr_text="1234 5678 !@#$ qw 90",
        )
        self.assertEqual(estimate.language, "pl")

    def test_garbage_ocr_alone_returns_none(self) -> None:
        estimate = estimate_language(ocr_text="1234 5678 90 ## !! @@ zz qq")
        self.assertIsNone(estimate.language)
        self.assertEqual(estimate.source, "none")

class EstimateFromRowTests(unittest.TestCase):
    def setUp(self) -> None:
        DetectorFactory.seed = 0
        self.conn = _connection()

    def test_reads_json_columns(self) -> None:
        _seed(
            self.conn,
            "m-1",
            caption=POLISH_PLAIN,
            categories=["humor"],
            tags=["funny"],
        )
        row = self.conn.execute(
            "SELECT * FROM memes WHERE meme_id = ?", ("m-1",)
        ).fetchone()
        estimate = estimate_from_row(row)
        self.assertEqual(estimate.meme_id, "m-1")
        self.assertEqual(estimate.language, "pl")

    def test_broken_json_columns_are_ignored(self) -> None:
        self.conn.execute(
            "INSERT INTO memes (meme_id, source_platform, caption_text,"
            " categories, tags, ocr_text)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            ("m-2", "9gag", ENGLISH, "{not json", "[oops", None),
        )
        row = self.conn.execute(
            "SELECT * FROM memes WHERE meme_id = ?", ("m-2",)
        ).fetchone()
        estimate = estimate_from_row(row)
        self.assertEqual(estimate.language, "en")

class ClassifyPendingTests(unittest.TestCase):
    def setUp(self) -> None:
        DetectorFactory.seed = 0
        self._tmp = tempfile.TemporaryDirectory()
        self.derived_dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_writes_language_and_derived_json(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-pl", caption=POLISH_PLAIN)
        _seed(conn, "m-en", caption=ENGLISH)

        results = classify_pending(conn, repo, derived_dir=self.derived_dir)
        conn.commit()

        self.assertEqual(len(results), 2)
        self.assertEqual(
            {r.meme_id: r.language for r in results}, {"m-pl": "pl", "m-en": "en"}
        )

        stored = {
            row["meme_id"]: row["detected_language"]
            for row in conn.execute(
                "SELECT meme_id, detected_language FROM memes"
            )
        }
        self.assertEqual(stored, {"m-pl": "pl", "m-en": "en"})

        record = json.loads(
            (self.derived_dir / "m-pl.json").read_text(encoding="utf-8")
        )
        self.assertEqual(record["detected_language"], "pl")
        self.assertEqual(record["language_source"], "text")
        self.assertGreaterEqual(record["language_confidence"], 0.55)

    def test_skips_already_detected(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-done", caption=ENGLISH, language="en")
        _seed(conn, "m-pending", caption=POLISH_PLAIN)
        _seed(conn, "m-early", caption=POLISH_PLAIN, stage="sanitized")

        results = classify_pending(conn, repo, derived_dir=self.derived_dir)
        conn.commit()

        self.assertEqual([r.meme_id for r in results], ["m-pending"])

    def test_force_reestimates(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-wrong", caption=ENGLISH, language="de")

        results = classify_pending(
            conn, repo, force=True, derived_dir=self.derived_dir
        )
        conn.commit()

        self.assertEqual([r.meme_id for r in results], ["m-wrong"])
        stored = conn.execute(
            "SELECT detected_language FROM memes WHERE meme_id = 'm-wrong'"
        ).fetchone()[0]
        self.assertEqual(stored, "en")

    def test_platform_filter(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-a", platform="9gag", caption=POLISH_PLAIN)
        _seed(conn, "m-b", platform="jebzdzidy", caption=ENGLISH)

        results = classify_pending(
            conn, repo, platform="jebzdzidy", derived_dir=self.derived_dir
        )
        self.assertEqual([r.meme_id for r in results], ["m-b"])

class ManualOverrideTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.derived_dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_set_manual_language_pins_and_clears(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-1", caption=ENGLISH)

        set_manual_language(repo, "m-1", "pl")
        stored = conn.execute(
            "SELECT detected_language FROM memes WHERE meme_id = 'm-1'"
        ).fetchone()[0]
        self.assertEqual(stored, "pl")

        set_manual_language(repo, "m-1", None)
        stored = conn.execute(
            "SELECT detected_language FROM memes WHERE meme_id = 'm-1'"
        ).fetchone()[0]
        self.assertIsNone(stored)

    def test_write_language_to_derived_merges_existing_record(self) -> None:
        path = self.derived_dir / "m-1.json"
        path.write_text(
            json.dumps(
                {
                    "meme_id": "m-1",
                    "ocr_text": "some text",
                    "nsfw_flag": False,
                    "nsfw_source": "classifier",
                }
            ),
            encoding="utf-8",
        )

        write_language_to_derived(
            LanguageEstimate(
                meme_id="m-1",
                language="pl",
                confidence=0.71,
                source="text",
                text_length=42,
            ),
            path,
        )

        merged = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(merged["detected_language"], "pl")
        self.assertEqual(merged["language_confidence"], 0.71)
        self.assertEqual(merged["language_source"], "text")
        self.assertEqual(merged["ocr_text"], "some text")
        self.assertEqual(merged["nsfw_source"], "classifier")

    def test_write_language_to_derived_keeps_none_language(self) -> None:
        path = self.derived_dir / "m-2.json"

        write_language_to_derived(
            LanguageEstimate(
                meme_id="m-2",
                language=None,
                confidence=0.35,
                source="none",
                text_length=3,
            ),
            path,
        )

        record = json.loads(path.read_text(encoding="utf-8"))
        self.assertIsNone(record["detected_language"])
        self.assertEqual(record["language_confidence"], 0.35)
        self.assertEqual(record["language_source"], "none")

if __name__ == "__main__":
    unittest.main()





