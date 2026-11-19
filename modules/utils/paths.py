"""
Project path helpers.

Avoid hardcoded absolute paths; resolve relative to repository root.
"""

from __future__ import annotations

from pathlib import Path


def get_project_root() -> Path:
    """
    Return repository root (parent of ``modules/``).

    Walks up from this file: modules/utils/paths.py -> repo root.
    """
    return Path(__file__).resolve().parents[2]


def data_dir(*parts: str) -> Path:
    """Path under ``data/``."""
    return get_project_root().joinpath("data", *parts)


def inputs_dir(*parts: str) -> Path:
    """Path under ``inputs/`` (human-maintained; never overwrite at runtime)."""
    return get_project_root().joinpath("inputs", *parts)


def browser_profile_dir(persona_id: str) -> Path:
    """
    Chrome ``--user-data-dir`` for a persona (Block 2+).

    Persistence is the native Chrome profile only — no manual cookie
    export/import or Selenium cookie injection layers.
    """
    return get_project_root().joinpath(
        "browser_profiles", persona_id, "chrome-data"
    )


def sqlite_db_path() -> Path:
    """Primary SQLite database file (metadata + vectors)."""
    return data_dir("metadata", "sqlite", "meme_engine.db")


def scrape_snapshots_dir(platform: str, meme_id: str) -> Path:
    """Debug snapshots per scraped meme (source metadata, HTML, URLs)."""
    return data_dir("scrape_snapshots", platform, meme_id)


def derived_metadata_path(meme_id: str) -> Path:
    """Derived analyzer metadata (OCR, NSFW, etc.) — not written in Block 3."""
    return data_dir("metadata", "derived", f"{meme_id}.json")


def media_download_dir(platform: str) -> Path:
    """Raw downloaded media before sanitization."""
    return data_dir("media", "images", platform)


def media_sanitized_dir(platform: str) -> Path:
    """Sanitized media copies (Block 5+), per platform."""
    return data_dir("media", "sanitized", platform)


def deprecated_chromadb_dir() -> Path:
    """
    Legacy folder from PRD tree diagram — **not used in V1**.

    Vector search uses SQLite + sqlite-vec/sqlite-vss only.
    """
    return data_dir("metadata", "chromadb")
