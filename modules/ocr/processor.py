"""Per-meme OCR processing: stage ``sanitized`` -> ``ocr_complete``.

Mirrors the Block 5 sanitizer shape: :func:`process_meme_ocr` is pure
(reads files, returns a result) and the caller (launcher) persists the
outcome to the database.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from dataclasses import dataclass
from pathlib import Path

from modules.ocr.engine import OcrEngineResult, run_ocr_on_image
from modules.ocr.language import detect_language

_IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"})


@dataclass(frozen=True)
class OcrMemeResult:
    """Outcome of OCR + language detection for one meme."""

    meme_id: str
    ok: bool
    text: str | None = None
    confidence: float | None = None
    engine: str | None = None
    language: str | None = None
    reason: str | None = None


def _ocr_source_path(row: sqlite3.Row) -> Path | None:
    """Prefer the sanitized copy; fall back to the raw local file."""
    keys = row.keys()
    for key in ("sanitized_file_path", "local_file_path"):
        if key not in keys:
            continue
        value = row[key]
        if value:
            path = Path(str(value))
            if path.is_file():
                return path
    return None


def _prepare_image(source: Path) -> tuple[Path | None, str | None]:
    """Resolve an OCR-able image for *source*.

    Images pass through unchanged. Videos yield their first frame as a
    temporary PNG (the returned temp path must be deleted by the caller).

    Returns ``(image_path_or_None, temp_path_to_delete_or_None)``.
    """
    if source.suffix.lower() in _IMAGE_SUFFIXES:
        return source, None

    try:
        import cv2  # opencv-python (requirements.txt)
    except ImportError:
        return None, None

    capture = cv2.VideoCapture(str(source))
    try:
        ok, frame = capture.read()
    finally:
        capture.release()
    if not ok or frame is None:
        return None, None

    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    tmp.close()
    cv2.imwrite(tmp.name, frame)
    return Path(tmp.name), tmp.name


def process_meme_ocr(
    row: sqlite3.Row,
    engines=None,
) -> OcrMemeResult:
    """Run OCR + language detection for one meme row (no DB writes).

    ``engines`` allows injecting a custom engine chain (tests); by default
    the standard EasyOCR -> Tesseract chain is used.
    """
    meme_id = str(row["meme_id"])
    source = _ocr_source_path(row)
    if source is None:
        return OcrMemeResult(
            meme_id=meme_id, ok=False, reason="no local media file found"
        )

    image_path, temp_path = _prepare_image(source)
    try:
        if image_path is None:
            return OcrMemeResult(
                meme_id=meme_id,
                ok=False,
                reason=(
                    "video frame extraction failed (OpenCV)"
                    if source.suffix.lower() not in _IMAGE_SUFFIXES
                    else f"unreadable media file: {source.name}"
                ),
            )

        engine_result = run_ocr_on_image(image_path, engines=engines)
    except Exception as exc:
        return OcrMemeResult(meme_id=meme_id, ok=False, reason=str(exc))
    finally:
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except OSError:
                pass

    text = (engine_result.text or "").strip()
    language = detect_language(text) if text else None
    return OcrMemeResult(
        meme_id=meme_id,
        ok=True,
        text=text or None,
        confidence=engine_result.confidence,
        engine=engine_result.engine,
        language=language,
    )
