"""Pre-Block-4 architecture refinement tests."""

from __future__ import annotations

import unittest

from modules.scraper.consent.handler import ConsentOutcome, ConsentProvider, ConsentState
from modules.scraper.consent.providers import (
    InMobiCmpConsentHandler,
    SourcepointConsentHandler,
)
from modules.scraper.media.host_allowlist import assert_allowed_media_host, is_allowed_media_host
from modules.scraper.media.resolution import MediaFidelityTier, ResolutionSource
from modules.scraper.media.resolver import build_minimal_resolution, download_resolved_media
from modules.scraper.ninegag.media_resolver import NineGagMediaResolver
from modules.scraper.observability import ScrapeObservabilityNotes


class PreBlock4HostAllowlistTests(unittest.TestCase):
    def test_9gag_9cache_allowed(self) -> None:
        url = "https://img-9gag-fun.9cache.com/photo/abc_460sv.mp4"
        self.assertTrue(is_allowed_media_host("9gag", url))

    def test_jbzd_allowed(self) -> None:
        url = "https://i1.jbzd.com.pl/contents/2026/05/normal/abc.jpg"
        self.assertTrue(is_allowed_media_host("jebzdzidy", url))

    def test_random_host_rejected(self) -> None:
        with self.assertRaises(ValueError):
            assert_allowed_media_host("9gag", "https://evil.example.com/a.jpg")


class PreBlock4MediaResolutionTests(unittest.TestCase):
    def test_ninegag_thumbnail_upgrade_attempt(self) -> None:
        thumb = (
            "https://miscmedia-9gag-fun.9cache.com/images/"
            "thumbnail-facebook/1683177904.702_eWU6aP_100x100.jpg"
        )
        meta = NineGagMediaResolver().resolve(original_url=thumb)
        self.assertEqual(meta.quality_tier, MediaFidelityTier.THUMBNAIL)
        self.assertIsNotNone(meta.thumbnail_url)
        self.assertTrue(meta.fallback_attempts)

    def test_fidelity_metadata_flags(self) -> None:
        meta = build_minimal_resolution(
            "https://img-9gag-fun.9cache.com/photo/abc.jpg",
            source=ResolutionSource.FEED_DOM,
        )
        self.assertIsNotNone(meta.preferred_download_url)


class PreBlock4ConsentTests(unittest.TestCase):
    def test_sourcepoint_escalates_human(self) -> None:
        handler = SourcepointConsentHandler()
        state = ConsentState(
            provider=ConsentProvider.SOURCEPOINT,
            detected=True,
        )
        result = handler.attempt_safe_interaction(None, state)  # type: ignore[arg-type]
        self.assertEqual(result.outcome, ConsentOutcome.REQUIRES_HUMAN)

    def test_inmobi_escalates_human(self) -> None:
        handler = InMobiCmpConsentHandler()
        state = ConsentState(provider=ConsentProvider.INMOBI_CMP, detected=True)
        result = handler.attempt_safe_interaction(None, state)  # type: ignore[arg-type]
        self.assertEqual(result.outcome, ConsentOutcome.REQUIRES_HUMAN)

    def test_prompt_human_resume_continues(self) -> None:
        from modules.scraper.consent.handler import prompt_human_resume

        answers = iter(["resume"])
        self.assertTrue(prompt_human_resume("test", input_func=lambda _p: next(answers)))

    def test_prompt_human_resume_aborts(self) -> None:
        from modules.scraper.consent.handler import prompt_human_resume

        answers = iter(["abort"])
        self.assertFalse(prompt_human_resume("test", input_func=lambda _p: next(answers)))

    def test_prompt_human_resume_eof_continues(self) -> None:
        from modules.scraper.consent.handler import prompt_human_resume

        def eof_input(_prompt: str) -> str:
            raise EOFError

        self.assertTrue(prompt_human_resume("test", input_func=eof_input))


class PreBlock4ObservabilityTests(unittest.TestCase):
    def test_observability_notes(self) -> None:
        obs = ScrapeObservabilityNotes(platform="jebzdzidy")
        obs.mark_expand_click()
        obs.mark_fallback("post-page extraction used")
        self.assertTrue(obs.expand_click_required)
        self.assertTrue(obs.fallback_path_used)


if __name__ == "__main__":
    unittest.main()
