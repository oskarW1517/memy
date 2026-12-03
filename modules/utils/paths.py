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

def logs_dir(*parts: str) -> Path:
    return data_dir("logs", *parts)

def engine_log_path() -> Path:
    return logs_dir("engine.log")

def huggingface_cache_dir() -> Path:
    """Root of the HF Hub model cache.

    Mirrors the library's own resolution order: ``HF_CACHE_DIR`` names the cache
    directory itself, ``HF_HOME`` points at its parent (cache lives in
    ``<HF_HOME>/hub``), and the default is ``~/.cache/huggingface/hub``.
    """
    import os

    raw = os.environ.get("HF_CACHE_DIR", "").strip()
    if raw:
        return Path(raw).expanduser()
    raw = os.environ.get("HF_HOME", "").strip()
    if raw:
        root = Path(raw).expanduser()
        return root / "hub" if root.name != "hub" else root
    return Path.home() / ".cache" / "huggingface" / "hub"
