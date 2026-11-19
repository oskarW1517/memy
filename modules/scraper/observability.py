"""
Scraper observability notes — persisted in snapshots for debugging and audits.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from modules.scraper.api_assist import BrowserApiAssistState


@dataclass
class ScrapeObservabilityNotes:
    """
    Records how a scrape run resolved media and handled friction.

    Saved alongside per-meme snapshots (``observability.json``).
    """

    platform: str
    api_assist_used: bool = False
    api_endpoints: list[str] = field(default_factory=list)
    fallback_path_used: bool = False
    consent_interaction: bool = False
    consent_provider: str | None = None
    consent_outcome: str | None = None
    expand_click_required: bool = False
    two_stage_extraction: bool = False
    extraction_stage: str | None = None  # feed | post_page
    notes: list[str] = field(default_factory=list)

    @classmethod
    def from_api_state(
        cls,
        platform: str,
        api_state: BrowserApiAssistState | None,
    ) -> ScrapeObservabilityNotes:
        obs = cls(platform=platform)
        if api_state and api_state.used:
            obs.api_assist_used = True
            obs.api_endpoints = [r.endpoint for r in api_state.records]
            obs.notes.append("browser-first API assist used for metadata/pagination hints")
        return obs

    def mark_fallback(self, reason: str) -> None:
        self.fallback_path_used = True
        self.notes.append(reason)

    def mark_consent(
        self, provider: str | None, outcome: str, *, interacted: bool
    ) -> None:
        self.consent_interaction = interacted
        self.consent_provider = provider
        self.consent_outcome = outcome

    def mark_expand_click(self) -> None:
        self.expand_click_required = True
        self.notes.append("expand-click required to reveal media")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def write_json(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
