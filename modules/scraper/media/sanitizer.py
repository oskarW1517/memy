"""
Media sanitizer (Block 5, PRD Component C).

Validates downloaded media on disk (magic bytes), strips EXIF/metadata from
images via Pillow re-encode, and writes sanitized copies to
``data/media/sanitized/{platform}/`` with normalized filenames.

Videos (mp4/webm) are validated by magic bytes and copied as-is — V1 has no
ffmpeg in the stack, so container metadata is not stripped for video yet.

No OCR/embeddings here; pipeline stage advances scraped -> sanitized only.
"""

from __future__ import annotations

import logging
import shutil
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, PngImagePlugin

from modules.scraper.media.validator import (
    detect_mime_from_magic,
    extension_for_mime,
    looks_like_html,
)

logger = logging.getLogger(__name__)

_IMAGE_MIMES = frozenset(
    {"image/jpeg", "image/png", "image/gif", "image/webp"}
)
_VIDEO_MIMES = frozenset({"video/mp4", "video/webm"})

_MAGIC_READ_BYTES = 16


class SanitizeError(RuntimeError):
    """Raised when a media file fails sanitization validation."""


@dataclass(frozen=True)
class SanitizeResult:
    meme_id: str
    ok: bool
    detected_mime: str | None = None
    sanitized_path: Path | None = None
    reason: str | None = None


def detect_file_mime(path: Path) -> str | None:
    """Detect MIME from on-disk magic bytes (first 16 bytes)."""
    with path.open("rb") as fh:
        header = fh.read(_MAGIC_READ_BYTES)
    if looks_like_html(header, None):
        return None
    return detect_mime_from_magic(header)


def strip_image_metadata(src: Path, dst: Path) -> None:
    """
    Re-encode an image without EXIF/text metadata.

    JPEG: Pillow drops EXIF on save unless explicitly passed.
    PNG:  empty PngInfo + popped 'exif' info entry.
    GIF/WebP: re-saved (multi-frame preserved).
    """
    img = Image.open(src)
    fmt = (img.format or "").upper()

    if fmt == "JPEG":
        img.save(dst, "JPEG", quality=95)
    elif fmt == "PNG":
        out = img.copy()
        out.info.pop("exif", None)
        out.save(dst, pnginfo=PngImagePlugin.PngInfo())
    elif fmt in ("GIF", "WEBP"):
        n_frames = getattr(img, "n_frames", 1) or 1
        if n_frames <= 1:
            img.save(dst)
        else:
            frames = []
            for i in range(n_frames):
                img.seek(i)
                frames.append(img.copy())
            frames[0].save(
                dst,
                save_all=True,
                append_images=frames[1:],
                duration=img.info.get("duration", 100),
                loop=img.info.get("loop", 0),
            )
    else:
        raise SanitizeError(f"Unsupported image format for sanitization: {fmt}")


def sanitize_file(src: Path, dst: Path) -> str:
    """
    Validate ``src`` on disk and write a sanitized copy to ``dst``.

    Returns the detected MIME type. Raises SanitizeError on any validation
    failure (missing file, unknown magic bytes, HTML body, bad format).
    """
    if not src.is_file():
        raise SanitizeError(f"Source file missing: {src}")

    mime = detect_file_mime(src)
    if mime is None:
        raise SanitizeError(
            f"Rejected: unknown magic bytes or HTML body in {src.name}"
        )
    if mime not in _IMAGE_MIMES and mime not in _VIDEO_MIMES:
        raise SanitizeError(f"Rejected: unsupported media type {mime}")

    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        if mime in _IMAGE_MIMES:
            strip_image_metadata(src, dst)
        else:
            # Video: validated copy (no container metadata stripping in V1).
            shutil.copyfile(src, dst)
    except SanitizeError:
        raise
    except Exception as exc:  # Pillow decode errors, IO errors, ...
        _remove_quietly(dst)
        raise SanitizeError(f"Sanitization failed for {src.name}: {exc}") from exc

    if not dst.is_file() or dst.stat().st_size == 0:
        _remove_quietly(dst)
        raise SanitizeError(f"Sanitized output missing or empty: {dst}")

    return mime


def sanitize_meme(
    meme_row: sqlite3.Row,
    *,
    sanitized_root: Path,
) -> SanitizeResult:
    """
    Sanitize one scraped meme row (``memes`` table).

    Normalized output name: ``{meme_id}{ext}`` under
    ``sanitized_root/{platform}/``.
    """
    meme_id = str(meme_row["meme_id"])
    platform = str(meme_row["source_platform"] or "unknown")
    local_raw = meme_row["local_file_path"]

    if not local_raw:
        return SanitizeResult(
            meme_id=meme_id, ok=False, reason="no local_file_path in DB"
        )

    src = Path(local_raw)
    if not src.is_file():
        return SanitizeResult(
            meme_id=meme_id, ok=False, detected_mime=None,
            reason=f"source file missing: {src}",
        )

    try:
        mime = detect_file_mime(src)
    except OSError as exc:
        return SanitizeResult(meme_id=meme_id, ok=False, reason=str(exc))

    if mime is None or mime not in _IMAGE_MIMES | _VIDEO_MIMES:
        return SanitizeResult(
            meme_id=meme_id, ok=False, detected_mime=mime,
            reason="magic-byte validation failed on disk",
        )

    dst = sanitized_root / platform / f"{meme_id}{extension_for_mime(mime)}"
    try:
        mime = sanitize_file(src, dst)
    except SanitizeError as exc:
        return SanitizeResult(
            meme_id=meme_id, ok=False, detected_mime=None, reason=str(exc)
        )

    logger.info("Sanitized %s -> %s", meme_id, dst)
    return SanitizeResult(
        meme_id=meme_id, ok=True, detected_mime=mime, sanitized_path=dst
    )


def _remove_quietly(path: Path) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass