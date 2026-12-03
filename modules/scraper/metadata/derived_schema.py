from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

@dataclass
class DerivedMetadata:

    meme_id: str
    ocr_text: str | None = None
    detected_language: str | None = None
    nsfw_flag: bool | None = None
    nsfw_confidence: float | None = None
    nsfw_source: str | None = None
    nsfw_matched: list[str] | None = None
    language_confidence: float | None = None
    language_source: str | None = None
    content_flags: list[str] | None = None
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
