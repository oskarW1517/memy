"""Block 5 — Media sanitizer + validation tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from modules.database.config import DatabaseConfig
from modules.database.connection import Database
from modules.database.models import MemeRecord
from modules.database.meme_repository import MemeRepository
from modules.database.pipeline import PipelineStage
from modules.scraper.media.sanitizer import (
    SanitizeError,
    sanitize_file,
    sanitize_meme,
)


def _build_exif() -> bytes:
    """EXIF payload with one tag: Make = 'TEST' (built via Pillow)."""
    exif = Image.Exif()
    exif[0x010F] = "TEST"
    return exif.tobytes()


def _make_jpeg_with_exif(path: Path) -> None:
    img = Image.new("RGB", (8, 8), color=(255, 0, 0))
    img.save(path, "JPEG", exif=_build_exif())


class SanitizeFileTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_jpeg_exif_is_stripped(self) -> None:
        src = self.tmp / "with_exif.jpg"
        _make_jpeg_with_exif(src)
        original = Image.open(src)
        self.assertEqual(original.getexif().get(271), "TEST")

        dst = self.tmp / "out" / "meme-001.jpg"
        mime = sanitize_file(src, dst)

        self.assertEqual(mime, "image/jpeg")
        self.assertTrue(dst.is_file())
        cleaned = Image.open(dst)
        self.assertNotIn(271, cleaned.getexif())

    def test_png_is_sanitized(self) -> None:
        src = self.tmp / "pic.png"
        Image.new("RGBA", (4, 4), color=(0, 255, 0, 128)).save(src, "PNG")

        dst = self.tmp / "out" / "meme-002.png"
        mime = sanitize_file(src, dst)

        self.assertEqual(mime, "image/png")
        cleaned = Image.open(dst)
        cleaned.load()
        self.assertEqual(cleaned.size, (4, 4))

    def test_html_body_is_rejected(self) -> None:
        src = self.tmp / "fake.jpg"
        src.write_bytes(b"<html><body>not really media</body></html>")

        with self.assertRaises(SanitizeError):
            sanitize_file(src, self.tmp / "out" / "meme-003.jpg")

    def test_unknown_magic_bytes_rejected(self) -> None:
        src = self.tmp / "blob.bin"
        src.write_bytes(bytes(range(16)))

        with self.assertRaises(SanitizeError):
            sanitize_file(src, self.tmp / "out" / "meme-004.bin")

    def test_mp4_is_validated_and_copied(self) -> None:
        src = self.tmp / "clip.mp4"
        payload = bytes([0, 0, 0, 24]) + b"ftypisom" + b"\x00" * 64
        src.write_bytes(payload)

        dst = self.tmp / "out" / "meme-005.mp4"
        mime = sanitize_file(src, dst)

        self.assertEqual(mime, "video/mp4")
        self.assertTrue(dst.is_file())
        self.assertEqual(dst.read_bytes(), payload)

    def test_missing_source_raises(self) -> None:
        with self.assertRaises(SanitizeError):
            sanitize_file(
                self.tmp / "nope.jpg", self.tmp / "out" / "meme-006.jpg"
            )


class SanitizeMemePipelineTests(unittest.TestCase):
    """sanitize_meme + repository: scraped -> sanitized stage advance."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        db_file = root / "test_block5.db"
        self.config = DatabaseConfig(
            db_path=db_file,
            clip_embedding_dimensions=512,
            vector_backend="sqlite-vec",
            sqlite_vss_extension_path=None,
        )
        self.db = Database(self.config)
        self.repo = MemeRepository(self.db.connection)
        self.media_dir = root / "media" / "images" / "9gag"
        self.sanitized_root = root / "media" / "sanitized"

    def tearDown(self) -> None:
        self.db.close()
        self._tmp.cleanup()

    def _insert_scraped_meme(self, meme_id: str, file_name: str) -> Path:
        media_dir = self.media_dir
        media_dir.mkdir(parents=True, exist_ok=True)
        local = media_dir / file_name
        Image.new("RGB", (6, 6), color=(0, 0, 255)).save(local, "JPEG")
        self.repo.insert_meme(
            MemeRecord(
                meme_id=meme_id,
                source_platform="9gag",
                local_file_path=str(local),
            )
        )
        self.repo.set_pipeline_stage(meme_id, PipelineStage.SCRAPED)
        return local

    def test_sanitize_meme_advances_stage_and_sets_path(self) -> None:
        self._insert_scraped_meme("meme-pipe-1", "raw_001.jpg")
        row = self.db.connection.execute(
            "SELECT * FROM memes WHERE meme_id = ?", ("meme-pipe-1",)
        ).fetchone()

        result = sanitize_meme(row, sanitized_root=self.sanitized_root)

        self.assertTrue(result.ok, msg=result.reason)
        assert result.sanitized_path is not None
        self.assertEqual(
            result.sanitized_path,
            self.sanitized_root / "9gag" / "meme-pipe-1.jpg",
        )
        self.assertTrue(result.sanitized_path.is_file())

        # Mirror launcher flow: persist path + advance stage.
        self.repo.set_sanitized_path("meme-pipe-1", str(result.sanitized_path))
        self.repo.set_pipeline_stage("meme-pipe-1", PipelineStage.SANITIZED)

        self.assertEqual(
            self.repo.get_pipeline_stage("meme-pipe-1"),
            PipelineStage.SANITIZED,
        )
        stored = self.db.connection.execute(
            "SELECT sanitized_file_path FROM memes WHERE meme_id = ?",
            ("meme-pipe-1",),
        ).fetchone()
        self.assertEqual(
            stored["sanitized_file_path"], str(result.sanitized_path)
        )

    def test_sanitize_meme_missing_local_file_fails(self) -> None:
        self.repo.insert_meme(
            MemeRecord(
                meme_id="meme-pipe-2",
                source_platform="9gag",
                local_file_path=str(self.media_dir / "ghost.jpg"),
            )
        )
        row = self.db.connection.execute(
            "SELECT * FROM memes WHERE meme_id = ?", ("meme-pipe-2",)
        ).fetchone()

        result = sanitize_meme(row, sanitized_root=self.sanitized_root)

        self.assertFalse(result.ok)
        self.assertIn("missing", result.reason or "")


if __name__ == "__main__":
    unittest.main()
