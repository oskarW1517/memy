"""
Database configuration loaded from environment / ``.env``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from modules.utils.paths import get_project_root, sqlite_db_path


@dataclass(frozen=True)
class DatabaseConfig:
    """Runtime database settings."""

    db_path: Path
    clip_embedding_dimensions: int
    vector_backend: str  # auto | sqlite-vec | sqlite-vss
    sqlite_vss_extension_path: Path | None


def _env_path(name: str, default: Path) -> Path:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    return Path(raw).expanduser().resolve()


def _load_dotenv_file() -> None:
    """Load ``.env`` from project root into ``os.environ`` (no extra dependency)."""
    env_file = get_project_root() / ".env"
    if not env_file.is_file():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_database_config() -> DatabaseConfig:
    _load_dotenv_file()
    root = get_project_root()
    default_db = sqlite_db_path()

    db_path = _env_path("MEME_ENGINE_DB_PATH", default_db)
    if not db_path.is_absolute():
        db_path = (root / db_path).resolve()

    dim_raw = os.environ.get("MEME_ENGINE_CLIP_DIM", "512").strip()
    clip_dim = int(dim_raw)

    backend = os.environ.get("MEME_ENGINE_VECTOR_BACKEND", "auto").strip().lower()
    vss_path_raw = os.environ.get("SQLITE_VSS_EXTENSION_PATH", "").strip()
    vss_path = Path(vss_path_raw).expanduser().resolve() if vss_path_raw else None

    return DatabaseConfig(
        db_path=db_path,
        clip_embedding_dimensions=clip_dim,
        vector_backend=backend,
        sqlite_vss_extension_path=vss_path,
    )
