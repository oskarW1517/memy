"""
Derived metadata — produced after scrape by analyzer / duplicate engine.

Block 3 does NOT populate these fields. Stored separately from source snapshots.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass
class DerivedMetadata:
    """Analyzer outputs (Blocks 5–7)."""

    meme_id: str
    ocr_text: str | None = None
    detected_language: str | None = None
    nsfw_flag: bool | None = None
    nsfw_confidence: float | None = None
    nsfw_source: str | None = None  # "classifier" | "human"
    nsfw_matched: list[str] | None = None
    embedding_id: str | None = None
    duplicate_status: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def load_if_exists(cls, path: Path) -> DerivedMetadata | None:
        if not path.is_file():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(**data)
