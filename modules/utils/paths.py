from __future__ import annotations

from pathlib import Path

def get_project_root() -> Path:
    return Path(__file__).resolve().parents[2]

def data_dir(*parts: str) -> Path:
    return get_project_root().joinpath("data", *parts)

def inputs_dir(*parts: str) -> Path:
    return get_project_root().joinpath("inputs", *parts)

def browser_profile_dir(persona_id: str) -> Path:
    return get_project_root().joinpath(
        "browser_profiles", persona_id, "chrome-data"
    )

def sqlite_db_path() -> Path:
    return data_dir("metadata", "sqlite", "meme_engine.db")

def scrape_snapshots_dir(platform: str, meme_id: str) -> Path:
    return data_dir("scrape_snapshots", platform, meme_id)

def derived_metadata_path(meme_id: str) -> Path:
    return data_dir("metadata", "derived", f"{meme_id}.json")

def media_download_dir(platform: str) -> Path:
    return data_dir("media", "images", platform)

def media_sanitized_dir(platform: str) -> Path:
    return data_dir("media", "sanitized", platform)

def deprecated_chromadb_dir() -> Path:
    return data_dir("metadata", "chromadb")
