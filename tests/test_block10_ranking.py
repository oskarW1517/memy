"""Block 10 — ranking engine tests (no browser/model needed)."""

from __future__ import annotations

import sqlite3
import unittest
from datetime import datetime, timedelta, timezone

from modules.ranking.config import RankingConfig, RankingWeights, load_ranking_config
from modules.ranking.scorer import (
    compute_quality_score,
    score_engagement,
    score_freshness,
    score_language,
    score_ocr_richness,
    score_platform_diversity,
    score_uniqueness,
)
from modules.ranking.selector import select_upload_candidates

MEMES_TABLE = """
CREATE TABLE memes (
    meme_id TEXT PRIMARY KEY,
    source_platform TEXT,
    detected_language TEXT,
    duplicate_status TEXT,
    likes_count INTEGER,
    comments_count INTEGER,
    download_timestamp TEXT,
    ocr_text TEXT,
    upload_status TEXT
)
"""


def _connection() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(MEMES_TABLE)
    return conn


def _seed(conn: sqlite3.Connection, meme_id: str, **overrides) -> None:
    row = {
        "meme_id": meme_id,
        "source_platform": "9gag",
        "detected_language": "en",
        "duplicate_status": "unique",
        "likes_count": 100,
        "comments_count": 10,
        "download_timestamp": datetime.now(timezone.utc).isoformat(),
        "ocr_text": None,
        "upload_status": None,
    }
    row.update(overrides)
    conn.execute(
        """INSERT INTO memes (meme_id, source_platform, detected_language,
               duplicate_status, likes_count, comments_count,
               download_timestamp, ocr_text, upload_status)
           VALUES (:meme_id, :source_platform, :detected_language,
                   :duplicate_status, :likes_count, :comments_count,
                   :download_timestamp, :ocr_text, :upload_status)""",
        row,
    )


class ConfigTests(unittest.TestCase):
    def test_load_from_real_input_files(self) -> None:
        config = load_ranking_config()
        # inputs/ranking_rules.json nests rules under "upload_selection".
        self.assertEqual(config.rules.max_candidates, 3)
        self.assertEqual(config.rules.min_quality_score, 0.0)
        self.assertEqual(
            config.rules.exclude_duplicate_status, ["exact_duplicate", "variant"]
        )
        # inputs/language_preferences.json defines persona-1 with pl+en.
        profile = config.preferred_language_profile()
        assert profile is not None
        self.assertEqual(profile.account_id, "persona-1")
        self.assertEqual(profile.preferred_languages, ["pl", "en"])

    def test_weights_sum_to_one(self) -> None:
        weights = RankingWeights()
        weights.validate()  # must not raise
        total = (
            weights.engagement
            + weights.freshness
            + weights.language_match
            + weights.uniqueness
            + weights.ocr_richness
            + weights.platform_diversity
        )
        self.assertAlmostEqual(total, 1.0)

    def test_validate_rejects_bad_sum(self) -> None:
        with self.assertRaises(ValueError):
            RankingWeights(engagement=0.9).validate()


class ScorerTests(unittest.TestCase):
    def test_engagement_log_scale_and_cap(self) -> None:
        self.assertEqual(score_engagement(0, 0), 0.0)
        # log1p(100) + log1p(10) ≈ 4.615+2.398 = 7.01 → /10
        self.assertAlmostEqual(score_engagement(100, 10), 0.7013, places=3)
        # Huge counts saturate at 1.0.
        self.assertEqual(score_engagement(10_000, 10_000), 1.0)

    def test_freshness_decays_over_30_days(self) -> None:
        now = datetime.now(timezone.utc).isoformat()
        old = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat()
        self.assertGreater(score_freshness(now), 0.99)
        self.assertEqual(score_freshness(old), 0.0)
        self.assertEqual(score_freshness("not-a-date"), 0.0)

    def test_language_match(self) -> None:
        from modules.ranking.config import LanguageProfile

        profile = LanguageProfile(preferred_languages=["pl", "en"], account_id="p1")
        self.assertEqual(score_language("pl", profile), 1.0)
        self.assertEqual(score_language("de", profile), 0.0)
        self.assertEqual(score_language(None, profile), 0.0)

    def test_uniqueness_mapping(self) -> None:
        self.assertEqual(score_uniqueness("unique"), 1.0)
        self.assertEqual(score_uniqueness("needs_review"), 0.5)
        self.assertEqual(score_uniqueness("variant"), 0.25)
        self.assertEqual(score_uniqueness("exact_duplicate"), 0.0)
        self.assertEqual(score_uniqueness("unknown-status"), 0.0)

    def test_ocr_richness_caps_at_20_words(self) -> None:
        self.assertEqual(score_ocr_richness(0), 0.0)
        self.assertEqual(score_ocr_richness(10), 0.5)
        self.assertEqual(score_ocr_richness(40), 1.0)

    def test_platform_diversity(self) -> None:
        self.assertEqual(score_platform_diversity("9gag", None), 1.0)
        self.assertEqual(score_platform_diversity("9gag", "jebzdzidy"), 1.0)
        self.assertEqual(score_platform_diversity("jebzdzidy", "jebzdzidy"), 0.0)


class QualityScoreTests(unittest.TestCase):
    def test_all_components_full_marks_gives_one(self) -> None:
        weights = RankingWeights()
        score = compute_quality_score(weights, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0)
        self.assertEqual(score, 1.0)

    def test_weighted_sum(self) -> None:
        weights = RankingWeights()
        # Only engagement contributes → exactly its weight.
        score = compute_quality_score(weights, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        self.assertEqual(score, 0.25)
        # Half freshness + half uniqueness.
        score = compute_quality_score(weights, 0.0, 0.5, 0.0, 0.5, 0.0, 0.0)
        self.assertAlmostEqual(score, 0.15 * 0.5 + 0.20 * 0.5)


class SelectorTests(unittest.TestCase):
    def _config(self, **rule_overrides) -> RankingConfig:
        from modules.ranking.config import LanguageProfile, RankingRules

        rules = RankingRules(**rule_overrides)
        return RankingConfig(
            weights=RankingWeights(),
            rules=rules,
            language_profiles={"default": LanguageProfile(["en"], "default")},
        )

    def test_excludes_duplicates_and_uploaded(self) -> None:
        conn = _connection()
        _seed(conn, "m-unique", likes_count=500)
        _seed(conn, "m-dup", duplicate_status="exact_duplicate", likes_count=9999)
        _seed(conn, "m-variant", duplicate_status="variant", likes_count=9999)
        _seed(conn, "m-uploaded", upload_status="uploaded", likes_count=9999)

        candidates = select_upload_candidates(conn, self._config())
        self.assertEqual([c.meme_id for c in candidates], ["m-unique"])

    def test_sorts_by_score_desc_and_caps_at_max(self) -> None:
        conn = _connection()
        _seed(conn, "low", likes_count=10, comments_count=1)
        _seed(conn, "high", likes_count=5000, comments_count=400)
        _seed(conn, "mid", likes_count=200, comments_count=20)

        candidates = select_upload_candidates(conn, self._config(max_candidates=2))
        self.assertEqual([c.meme_id for c in candidates], ["high", "mid"])
        self.assertGreater(candidates[0].score, candidates[1].score)

    def test_min_quality_score_threshold(self) -> None:
        conn = _connection()
        # No OCR text, plain 'en' language, fresh, unique → decent but < 0.99.
        _seed(conn, "plain", likes_count=2, comments_count=0)

        strict = self._config(min_quality_score=0.99)
        self.assertEqual(select_upload_candidates(conn, strict), [])

        loose = self._config(min_quality_score=0.0)
        self.assertEqual(
            [c.meme_id for c in select_upload_candidates(conn, loose)], ["plain"]
        )

    def test_language_hard_filter(self) -> None:
        conn = _connection()
        _seed(conn, "en-meme", detected_language="en")
        _seed(conn, "de-meme", detected_language="de")

        candidates = select_upload_candidates(conn, self._config())
        self.assertEqual([c.meme_id for c in candidates], ["en-meme"])


if __name__ == "__main__":
    unittest.main()
