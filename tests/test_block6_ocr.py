"""Block 6 — OCR + language detection tests."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from modules.database.config import DatabaseConfig
from modules.database.connection import Database
from modules.database.models import MemeRecord
from modules.database.meme_repository import MemeRepository
from modules.database.pipeline import PipelineStage
from modules.ocr.engine import (
    BaseOcrEngine,
    OcrEngineResult,
    OcrError,
    run_ocr_on_image,
)
from modules.ocr.language import SUPPORTED_LANGUAGES, detect_language
from modules.ocr.processor import process_meme_ocr


class StubEngine(BaseOcrEngine):
    """In-memory engine for chain tests (no torch/opencv needed)."""

    def __init__(
        self,
        name: str = "stub",
        text: str = "hello world",
        confidence: float | None = 0.9,
        fail: bool = False,
    ) -> None:
        self.name = name
        self._text = text
        self._confidence = confidence
        self._fail = fail

    def read_image(self, image_path: Path) -> OcrEngineResult:
        if self._fail:
            raise OcrError(f"{self.name} simulated failure")
        return OcrEngineResult(
            text=self._text, confidence=self._confidence, engine=self.name
        )


def _row(meme_id: str, sanitized=None, local=None) -> sqlite3.Row:
    """Build a real ``sqlite3.Row`` shaped like the launcher query."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT ? AS meme_id, ? AS sanitized_file_path, ? AS local_file_path",
        (
            meme_id,
            str(sanitized) if sanitized else None,
            str(local) if local else None,
        ),
    ).fetchone()
    conn.close()
    return row


class DetectLanguageTests(unittest.TestCase):
    def test_polish_diacritics_detected(self) -> None:
        self.assertEqual(detect_language("To jest świetny mem z łąki"), "pl")

    def test_english_text_detected(self) -> None:
        self.assertEqual(
            detect_language("This is a simple english caption for a meme image"),
            "en",
        )

    def test_empty_text_returns_none(self) -> None:
        self.assertIsNone(detect_language(None))
        self.assertIsNone(detect_language("   "))

    def test_short_text_falls_back_to_english(self) -> None:
        self.assertEqual(detect_language("LOL"), "en")

    def test_supported_languages_constant(self) -> None:
        self.assertIn("pl", SUPPORTED_LANGUAGES)
        self.assertIn("en", SUPPORTED_LANGUAGES)


class OcrEngineChainTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _png(self, name: str = "img.png") -> Path:
        path = self.tmp / name
        Image.new("RGB", (8, 8), color=(0, 128, 0)).save(path, "PNG")
        return path

    def test_falls_back_to_second_engine(self) -> None:
        img = self._png()
        result = run_ocr_on_image(
            img,
            engines=[
                StubEngine(name="easyocr", fail=True),
                StubEngine(name="tesseract", text="fallback text"),
            ],
        )
        self.assertEqual(result.engine, "tesseract")
        self.assertEqual(result.text, "fallback text")

    def test_all_engines_fail_raises(self) -> None:
        img = self._png()
        with self.assertRaises(OcrError) as ctx:
            run_ocr_on_image(
                img,
                engines=[
                    StubEngine(name="a", fail=True),
                    StubEngine(name="b", fail=True),
                ],
            )
        self.assertIn("all OCR engines failed", str(ctx.exception))

    def test_missing_file_raises(self) -> None:
        with self.assertRaises(OcrError):
            run_ocr_on_image(self.tmp / "nope.png", engines=[StubEngine()])


class ProcessMemeOcrTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_image_meme_is_processed(self) -> None:
        img = self.tmp / "meme.png"
        Image.new("RGB", (8, 8), color=(255, 255, 0)).save(img, "PNG")
        row = _row("meme-1", sanitized=img)

        result = process_meme_ocr(
            row,
            engines=[StubEngine(text="this is a test meme caption in english")],
        )

        self.assertTrue(result.ok, msg=result.reason)
        self.assertEqual(result.engine, "stub")
        self.assertEqual(result.language, "en")
        self.assertIn("meme caption", result.text or "")

    def test_missing_media_fails(self) -> None:
        row = _row("meme-2", sanitized=self.tmp / "ghost.png")
        result = process_meme_ocr(row, engines=[StubEngine()])
        self.assertFalse(result.ok)
        self.assertIn("no local media file", result.reason or "")

    def test_video_frame_extraction_failure(self) -> None:
        video = self.tmp / "clip.mp4"
        video.write_bytes(b"not a real video")
        row = _row("meme-3", sanitized=video)
        result = process_meme_ocr(row, engines=[StubEngine()])
        self.assertFalse(result.ok)
        self.assertIn("OpenCV", result.reason or "")

    def test_falls_back_to_local_file_when_sanitized_missing(self) -> None:
        local = self.tmp / "raw.jpg"
        Image.new("RGB", (8, 8), color=(10, 20, 30)).save(local, "JPEG")
        row = _row("meme-4", sanitized=self.tmp / "gone.png", local=local)
        result = process_meme_ocr(
            row, engines=[StubEngine(text="hello there general kenobi")]
        )
        self.assertTrue(result.ok, msg=result.reason)


class OcrPipelineDbTests(unittest.TestCase):
    """process_meme_ocr + repository: sanitized -> ocr_complete stage advance."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        db_file = root / "test_block6.db"
        self.config = DatabaseConfig(
            db_path=db_file,
            clip_embedding_dimensions=512,
            vector_backend="sqlite-vec",
            sqlite_vss_extension_path=None,
        )
        self.db = Database(self.config)
        self.repo = MemeRepository(self.db.connection)
        self.root = root

    def tearDown(self) -> None:
        self.db.close()
        self._tmp.cleanup()

    def _insert_sanitized_meme(self, meme_id: str, file_name: str) -> Path:
        media_dir = self.root / "media" / "sanitized" / "9gag"
        media_dir.mkdir(parents=True, exist_ok=True)
        local = media_dir / file_name
        Image.new("RGB", (6, 6), color=(0, 255, 0)).save(local, "PNG")
        self.repo.insert_meme(
            MemeRecord(
                meme_id=meme_id,
                source_platform="9gag",
                local_file_path=str(local),
                sanitized_file_path=str(local),
            )
        )
        self.repo.set_pipeline_stage(meme_id, PipelineStage.SANITIZED)
        return local

    def test_ocr_advances_stage_and_saves_result(self) -> None:
        self._insert_sanitized_meme("meme-ocr-1", "raw_001.png")
        row = self.db.connection.execute(
            "SELECT * FROM memes WHERE meme_id = ?", ("meme-ocr-1",)
        ).fetchone()

        result = process_meme_ocr(
            row, engines=[StubEngine(text="this is a test meme caption in english")]
        )
        self.assertTrue(result.ok, msg=result.reason)

        # Mirror launcher flow: persist OCR + advance stage.
        self.repo.set_ocr_result(
            "meme-ocr-1", result.text, result.language, result.confidence
        )
        self.repo.set_pipeline_stage("meme-ocr-1", PipelineStage.OCR_COMPLETE)

        self.assertEqual(
            self.repo.get_pipeline_stage("meme-ocr-1"),
            PipelineStage.OCR_COMPLETE,
        )
        stored = self.db.connection.execute(
            """
            SELECT ocr_text, detected_language, ocr_confidence
            FROM memes WHERE meme_id = ?
            """,
            ("meme-ocr-1",),
        ).fetchone()
        self.assertIn("caption", stored["ocr_text"])
        self.assertEqual(stored["detected_language"], "en")
        self.assertIsNotNone(stored["ocr_confidence"])

    def test_schema_has_ocr_confidence_column(self) -> None:
        cols = {r[1] for r in self.db.connection.execute("PRAGMA table_info(memes)")}
        self.assertIn("ocr_confidence", cols)


if __name__ == "__main__":
    unittest.main()

