"""Block 3 — media validation and download tests."""

from __future__ import annotations

import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from modules.scraper.media.stream_downloader import MediaDownloadError, stream_download_url
from modules.scraper.media.validator import validate_media_chunk


class Block3MediaValidatorTests(unittest.TestCase):
    def test_rejects_html_body(self) -> None:
        header = b"<!DOCTYPE html><html>"
        result = validate_media_chunk(
            header, declared_mime="text/html", content_length=500
        )
        self.assertFalse(result.ok)

    def test_accepts_jpeg_magic(self) -> None:
        header = b"\xff\xd8\xff\xe0" + b"\x00" * 12
        result = validate_media_chunk(header, declared_mime="image/jpeg")
        self.assertTrue(result.ok)
        self.assertEqual(result.detected_mime, "image/jpeg")

    def test_rejects_mime_html_declared(self) -> None:
        header = b"\xff\xd8\xff\xe0" + b"\x00" * 12
        result = validate_media_chunk(header, declared_mime="text/html")
        self.assertFalse(result.ok)


class Block3StreamDownloadTests(unittest.TestCase):
    def test_stream_download_validates_before_write(self) -> None:
        jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 100
        mock_response = MagicMock()
        mock_response.headers = {
            "Content-Type": "image/jpeg",
            "Content-Length": str(len(jpeg)),
        }
        mock_response.read = MagicMock(side_effect=[jpeg[:32], jpeg[32:], b""])
        mock_response.__enter__ = MagicMock(return_value=mock_response)
        mock_response.__exit__ = MagicMock(return_value=False)

        with tempfile.TemporaryDirectory() as tmp:
            with patch("modules.scraper.media.stream_downloader.urlopen", return_value=mock_response):
                result = stream_download_url(
                    "https://example.com/fake.jpg",
                    Path(tmp),
                    filename_stem="test-meme",
                )
            self.assertTrue(result.path.is_file())
            self.assertEqual(result.mime_type, "image/jpeg")

    def test_stream_download_rejects_html(self) -> None:
        html = b"<!DOCTYPE html><html><body>error</body></html>"
        mock_response = MagicMock()
        mock_response.headers = {
            "Content-Type": "text/html",
            "Content-Length": str(len(html)),
        }
        mock_response.read = MagicMock(return_value=html)
        mock_response.__enter__ = MagicMock(return_value=mock_response)
        mock_response.__exit__ = MagicMock(return_value=False)

        with tempfile.TemporaryDirectory() as tmp:
            with patch("modules.scraper.media.stream_downloader.urlopen", return_value=mock_response):
                with self.assertRaises(MediaDownloadError):
                    stream_download_url(
                        "https://example.com/error.html",
                        Path(tmp),
                        filename_stem="bad",
                    )


if __name__ == "__main__":
    unittest.main()
