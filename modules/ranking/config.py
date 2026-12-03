from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Dict, List, Optional

from modules.utils.paths import get_project_root

@dataclass(frozen=True)
class RankingWeights:

    engagement: float = 0.25
    freshness: float = 0.15
    language_match: float = 0.20
    uniqueness: float = 0.20
    ocr_richness: float = 0.10
    platform_diversity: float = 0.10

    def validate(self) -> None:
        total = (
            self.engagement
            + self.freshness
            + self.language_match
            + self.uniqueness
            + self.ocr_richness
            + self.platform_diversity
        )
        if not (0.99 <= total <= 1.01):
            raise ValueError(f"Ranking weights must sum to 1.0, current sum: {total}")

@dataclass(frozen=True)
class RankingRules:

    max_candidates: int = 10
    exclude_duplicate_status: List[str] = field(
        default_factory=lambda: ["exact_duplicate", "variant"]
    )
    min_quality_score: float = 0.5
    target_platform: Optional[str] = None
    min_likes: int = 0
    min_comments: int = 0

@dataclass(frozen=True)
class LanguageProfile:

    preferred_languages: List[str] = field(default_factory=lambda: ["en"])
    account_id: str = "default"

@dataclass(frozen=True)
class RankingConfig:

    weights: RankingWeights
    rules: RankingRules
    language_profiles: Dict[str, LanguageProfile]

    def preferred_language_profile(self) -> Optional[LanguageProfile]:
        if "default" in self.language_profiles:
            return self.language_profiles["default"]
        if self.language_profiles:
            return next(iter(self.language_profiles.values()))
        return None

def load_ranking_config(
    config_path: Optional[Path] = None,
    lang_pref_path: Optional[Path] = None,
) -> RankingConfig:
    root = get_project_root()
    config_path = config_path or (root / "inputs" / "ranking_rules.json")
    lang_pref_path = lang_pref_path or (root / "inputs" / "language_preferences.json")

    rules_data: dict = {}
    if config_path.is_file():
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        rules_data = raw.get("upload_selection", raw) or {}
    rules = RankingRules(
        max_candidates=rules_data.get("max_candidates", 10),
        exclude_duplicate_status=rules_data.get(
            "exclude_duplicate_status", ["exact_duplicate", "variant"]
        ),
        min_quality_score=rules_data.get("min_quality_score", 0.5),
        target_platform=rules_data.get("target_platform"),
        min_likes=rules_data.get("min_likes", 0),
        min_comments=rules_data.get("min_comments", 0),
    )

    weights = RankingWeights()
    weights_data = rules_data.get("weights") or {}
    if weights_data:
        unknown = set(weights_data) - {
            f for f in RankingWeights.__dataclass_fields__
        }
        if unknown:
            raise ValueError(
                "Unknown ranking weight key(s) in "
                f"{config_path}: {', '.join(sorted(unknown))}"
            )
        weights = replace(
            weights,
            **{key: float(value) for key, value in weights_data.items()},
        )
    weights.validate()

    profiles: Dict[str, LanguageProfile] = {}
    if lang_pref_path.is_file():
        lang_data = json.loads(lang_pref_path.read_text(encoding="utf-8"))
        for acc_id, data in (lang_data.get("account_profiles") or {}).items():
            profiles[acc_id] = LanguageProfile(
                preferred_languages=data.get("preferred_languages", ["en"]),
                account_id=acc_id,
            )

    return RankingConfig(weights=weights, rules=rules, language_profiles=profiles)
