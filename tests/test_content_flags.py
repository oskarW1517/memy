from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from modules.analyzer.nsfw import (
    ContentResult,
    apply_content_flags,
    classify_content,
    classify_content_pending,
)
from modules.database.meme_repository import MemeRepository

SCHEMA = """
CREATE TABLE memes (
    meme_id TEXT PRIMARY KEY,
    source_platform TEXT,
    caption_text TEXT,
    ocr_text TEXT,
    nsfw_flag INTEGER,
    content_flags TEXT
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
    content_flags: list[str] | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO memes (meme_id, source_platform, caption_text, ocr_text,
                           nsfw_flag, content_flags)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            meme_id,
            platform,
            caption,
            ocr,
            nsfw_flag,
            json.dumps(content_flags) if content_flags is not None else None,
        ),
    )
    conn.execute(
        "INSERT INTO meme_pipeline_state VALUES (?, ?)", (meme_id, stage)
    )

class ClassifyContentTests(unittest.TestCase):
    def test_clean_text(self) -> None:
        flags, confidence = classify_content("just a funny cat photo")
        self.assertEqual(flags, ())
        self.assertEqual(confidence, 0.60)

    def test_nsfw_flag(self) -> None:
        flags, confidence = classify_content("this is NSFW nude content")
        self.assertIn("nsfw", flags)
        self.assertGreater(confidence, 0.60)

    def test_racist_flag(self) -> None:
        flags, _ = classify_content("a racist joke about skin colour")
        self.assertIn("racist", flags)

    def test_antisemitism_flag(self) -> None:
        # Patterns are Polish: "antysemityzm" / "nazistka".
        flags, _ = classify_content("antysemityzm nad nazistka")
        self.assertIn("antisemitism", flags)

    def test_anime_and_furry_flags(self) -> None:
        flags, _ = classify_content("an anime fanart and a furry commission")
        self.assertIn("anime", flags)
        self.assertIn("furry", flags)

    def test_safety_flags_precede_style_flags(self) -> None:
        flags, _ = classify_content(
            "an anime meme that also contains racist slurs"
        )
        self.assertLess(flags.index("racist"), flags.index("anime"))

class ApplyContentFlagsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.derived_dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_human_nsfw_override_writes_flags(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-1")

        apply_content_flags(
            repo,
            ContentResult(
                meme_id="m-1",
                flags=("nsfw",),
                confidence=1.0,
                source="human",
                matched={"nsfw": ("nude",)},
            ),
            derived_path=self.derived_dir / "m-1.json",
            connection=conn,
        )

        row = conn.execute(
            "SELECT nsfw_flag, content_flags FROM memes WHERE meme_id = 'm-1'"
        ).fetchone()
        self.assertEqual(row["nsfw_flag"], 1)
        self.assertEqual(json.loads(row["content_flags"]), ["nsfw"])

        record = json.loads(
            (self.derived_dir / "m-1.json").read_text(encoding="utf-8")
        )
        self.assertEqual(record["nsfw_source"], "human")
        self.assertEqual(record["content_flags"], ["nsfw"])

    def test_clean_flags_store_empty_list(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-2")

        apply_content_flags(
            repo,
            ContentResult(
                meme_id="m-2",
                flags=(),
                confidence=0.6,
                source="classifier",
            ),
            derived_path=self.derived_dir / "m-2.json",
            connection=conn,
        )

        row = conn.execute(
            "SELECT nsfw_flag, content_flags FROM memes WHERE meme_id = 'm-2'"
        ).fetchone()
        self.assertEqual(row["nsfw_flag"], 0)
        self.assertEqual(json.loads(row["content_flags"]), [])

class ClassifyContentPendingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.derived_dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_clean_meme_gets_empty_list(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-clean", caption="just a funny cat")

        results = classify_content_pending(
            conn, repo, derived_dir=self.derived_dir
        )
        conn.commit()

        self.assertEqual([r.meme_id for r in results], ["m-clean"])
        self.assertEqual(results[0].flags, ())
        self.assertEqual(results[0].source, "classifier")

        row = conn.execute(
            "SELECT nsfw_flag, content_flags FROM memes WHERE meme_id = 'm-clean'"
        ).fetchone()
        self.assertEqual(row["nsfw_flag"], 0)
        self.assertEqual(json.loads(row["content_flags"]), [])

    def test_sets_flags_and_keeps_nsfw_in_sync(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-racist", caption="racist joke")
        _seed(conn, "m-nsfw", caption="nude painting")
        _seed(conn, "m-anime", ocr="anime fanart")

        results = classify_content_pending(
            conn, repo, derived_dir=self.derived_dir
        )
        conn.commit()

        flags = {r.meme_id: r.flags for r in results}
        self.assertEqual(flags, {"m-racist": ("racist",), "m-nsfw": ("nsfw",), "m-anime": ("anime",)})

        rows = {
            row["meme_id"]: (row["nsfw_flag"], json.loads(row["content_flags"]))
            for row in conn.execute(
                "SELECT meme_id, nsfw_flag, content_flags FROM memes"
            )
        }
        self.assertEqual(rows["m-racist"], (0, ["racist"]))
        self.assertEqual(rows["m-nsfw"], (1, ["nsfw"]))
        self.assertEqual(rows["m-anime"], (0, ["anime"]))

    def test_skips_already_classified(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-flagged", caption="racist joke", content_flags=["racist"])
        _seed(conn, "m-nsfw", caption="nude", nsfw_flag=1)
        _seed(conn, "m-pending", caption="nazi propaganda")
        _seed(conn, "m-early", caption="anime", stage="sanitized")

        results = classify_content_pending(
            conn, repo, derived_dir=self.derived_dir
        )

        self.assertEqual([r.meme_id for r in results], ["m-pending"])

    def test_force_reclassifies(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-flagged", caption="anime fanart", content_flags=["racist"])

        results = classify_content_pending(
            conn, repo, force=True, derived_dir=self.derived_dir
        )
        conn.commit()

        self.assertEqual([r.meme_id for r in results], ["m-flagged"])
        row = conn.execute(
            "SELECT content_flags FROM memes WHERE meme_id = 'm-flagged'"
        ).fetchone()
        self.assertEqual(json.loads(row["content_flags"]), ["anime"])

    def test_writes_derived_metadata_json(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-anime", caption="anime and furry fanart")

        classify_content_pending(conn, repo, derived_dir=self.derived_dir)
        conn.commit()

        record = json.loads(
            (self.derived_dir / "m-anime.json").read_text(encoding="utf-8")
        )
        self.assertEqual(record["content_flags"], ["anime", "furry"])

    def test_platform_filter(self) -> None:
        conn = _connection()
        repo = MemeRepository(conn)
        _seed(conn, "m-a", platform="9gag", caption="racist joke")
        _seed(conn, "m-b", platform="jebzdzidy", caption="anime fanart")

        results = classify_content_pending(
            conn, repo, platform="jebzdzidy", derived_dir=self.derived_dir
        )

        self.assertEqual([r.meme_id for r in results], ["m-b"])

if __name__ == "__main__":
    unittest.main()


