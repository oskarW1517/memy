from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from modules.scraper.media.stream_downloader import (
    MediaDownloadError,
    stream_download_url,
)


class MediaFilenameHardeningTests(unittest.TestCase):

    def test_relative_traversal_stem_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with patch(
                "modules.scraper.media.stream_downloader.urlopen"
            ) as net:
                with self.assertRaises(MediaDownloadError):
                    stream_download_url(
                        "https://img-9gag-fun.9cache.com/a.jpg",
                        Path(tmp),
                        filename_stem="../../escape",
                    )
            net.assert_not_called()

    def test_windows_path_and_control_char_stems_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for stem in ("..\\escape", "a/b", "C:\\x\\evil", "nul\x00char", ".."):
                with self.subTest(stem=stem):
                    with self.assertRaises(MediaDownloadError):
                        stream_download_url(
                            "https://img-9gag-fun.9cache.com/a.jpg",
                            Path(tmp),
                            filename_stem=stem,
                        )

    def _jpeg_response(self, final_url: str):
        jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 100
        response = MagicMock()
        response.headers = {
            "Content-Type": "image/jpeg",
            "Content-Length": str(len(jpeg)),
        }
        response.read = MagicMock(side_effect=[jpeg[:32], jpeg[32:], b""])
        response.geturl.return_value = final_url
        response.__enter__ = MagicMock(return_value=response)
        response.__exit__ = MagicMock(return_value=False)
        return response

    def test_final_url_after_redirect_must_pass_the_validator(self) -> None:
        from modules.scraper.media.host_allowlist import assert_allowed_media_host

        with tempfile.TemporaryDirectory() as tmp:
            response = self._jpeg_response("https://evil.example.com/a.jpg")
            with patch(
                "modules.scraper.media.stream_downloader.urlopen",
                return_value=response,
            ):
                with self.assertRaisesRegex(MediaDownloadError, "Final media host"):
                    stream_download_url(
                        "https://img-9gag-fun.9cache.com/a.jpg",
                        Path(tmp),
                        filename_stem="9gag_p1",
                        redirect_validator=lambda url: assert_allowed_media_host(
                            "9gag", url
                        ),
                    )
            self.assertEqual(list(Path(tmp).rglob("*")), [])

    def test_allowed_final_url_still_downloads(self) -> None:
        from modules.scraper.media.host_allowlist import assert_allowed_media_host

        with tempfile.TemporaryDirectory() as tmp:
            response = self._jpeg_response(
                "https://img-9gag-fun.9cache.com/a.jpg"
            )
            with patch(
                "modules.scraper.media.stream_downloader.urlopen",
                return_value=response,
            ):
                result = stream_download_url(
                    "https://img-9gag-fun.9cache.com/a.jpg",
                    Path(tmp),
                    filename_stem="9gag_p1",
                    redirect_validator=lambda url: assert_allowed_media_host(
                        "9gag", url
                    ),
                )
            self.assertEqual(result.path.parent, Path(tmp).resolve())
            self.assertEqual(result.path.name, "9gag_p1.jpg")


class DashboardHardeningTests(unittest.TestCase):
    def _debug_flag_with_env(self, value):
        from dashboard.app import dashboard_debug_enabled

        previous = os.environ.get("MEME_ENGINE_DASHBOARD_DEBUG")
        if value is None:
            os.environ.pop("MEME_ENGINE_DASHBOARD_DEBUG", None)
        else:
            os.environ["MEME_ENGINE_DASHBOARD_DEBUG"] = value
        try:
            return dashboard_debug_enabled()
        finally:
            if previous is None:
                os.environ.pop("MEME_ENGINE_DASHBOARD_DEBUG", None)
            else:
                os.environ["MEME_ENGINE_DASHBOARD_DEBUG"] = previous

    def test_werkzeug_debug_is_off_by_default(self) -> None:
        self.assertFalse(self._debug_flag_with_env(None))
        self.assertFalse(self._debug_flag_with_env("0"))
        self.assertTrue(self._debug_flag_with_env("1"))

    def test_cross_site_origin_blocked_loopback_allowed(self) -> None:
        from dashboard.app import is_blocked_cross_site_request

        self.assertFalse(is_blocked_cross_site_request(None))
        for allowed in ("http://127.0.0.1:5000", "http://localhost:5000", "http://[::1]:5000"):
            self.assertFalse(is_blocked_cross_site_request(allowed), msg=allowed)
        for blocked in ("http://evil.example.com", "https://evil.example.com:8443", "null"):
            self.assertTrue(is_blocked_cross_site_request(blocked), msg=blocked)

    def test_media_route_only_serves_media_suffixes(self) -> None:
        from dashboard.app import _resolve_media_path

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            image = root / "meme.png"
            image.write_bytes(b"\x89PNG\r\n\x1a\n")
            database = root / "meme_engine.db"
            database.write_bytes(b"sqlite header")

            self.assertEqual(_resolve_media_path(str(image)), image)
            self.assertIsNone(_resolve_media_path(str(database)))
            self.assertIsNone(_resolve_media_path(str(root / ".env")))


class RankingWeightsAreDataDrivenTests(unittest.TestCase):
    def _write_rules(self, payload: dict) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "ranking_rules.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_weights_come_from_inputs_json(self) -> None:
        from modules.ranking.config import load_ranking_config

        path = self._write_rules(
            {
                "upload_selection": {
                    "max_candidates": 5,
                    "weights": {
                        "engagement": 0.10,
                        "freshness": 0.10,
                        "language_match": 0.30,
                        "uniqueness": 0.20,
                        "ocr_richness": 0.20,
                        "platform_diversity": 0.10,
                    },
                }
            }
        )
        config = load_ranking_config(
            config_path=path, lang_pref_path=path / "missing.json"
        )
        self.assertEqual(config.rules.max_candidates, 5)
        self.assertEqual(config.weights.engagement, 0.10)
        self.assertEqual(config.weights.language_match, 0.30)

    def test_unknown_weight_key_is_reported(self) -> None:
        from modules.ranking.config import load_ranking_config

        path = self._write_rules(
            {"upload_selection": {"weights": {"engagmenet": 0.25}}}
        )
        with self.assertRaisesRegex(ValueError, "Unknown ranking weight key"):
            load_ranking_config(
                config_path=path, lang_pref_path=path / "missing.json"
            )

    def test_shipped_rules_json_matches_code_defaults(self) -> None:
        from modules.ranking.config import RankingWeights, load_ranking_config

        config = load_ranking_config()
        self.assertEqual(config.weights, RankingWeights())


if __name__ == "__main__":
    unittest.main()

