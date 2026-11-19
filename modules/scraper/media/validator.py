"""
Media response validation — magic bytes, MIME, size, HTML rejection.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Magic-byte signatures (first bytes).
_SIGNATURES: list[tuple[str, bytes]] = [
    ("image/jpeg", b"\xff\xd8\xff"),
    ("image/png", b"\x89PNG\r\n\x1a\n"),
    ("image/gif", b"GIF87a"),
    ("image/gif", b"GIF89a"),
    ("video/webm", b"\x1a\x45\xdf\xa3"),
]

_WEBP_RIFF = b"RIFF"
_HTML_MARKERS = (b"<!DOCTYPE", b"<!doctype", b"<html", b"<HTML")


@dataclass(frozen=True)
class MediaValidationResult:
    ok: bool
    detected_mime: str | None
    reason: str | None = None


def detect_mime_from_magic(header: bytes) -> str | None:
    if header.startswith(_WEBP_RIFF) and len(header) >= 12 and header[8:12] == b"WEBP":
        return "image/webp"
    if len(header) >= 12 and header[4:8] == b"ftyp":
        return "video/mp4"
    for mime, sig in _SIGNATURES:
        if header.startswith(sig):
            return mime
    return None


def looks_like_html(header: bytes, declared_mime: str | None) -> bool:
    if declared_mime and "html" in declared_mime.lower():
        return True
    stripped = header.lstrip()
    return any(stripped.startswith(marker) for marker in _HTML_MARKERS)


def validate_content_type(declared: str | None) -> bool:
    if not declared:
        return True
    lowered = declared.split(";")[0].strip().lower()
    if lowered in ("text/html", "application/xhtml+xml", "text/plain"):
        return False
    return lowered.startswith("image/") or lowered.startswith("video/")


def validate_media_chunk(
    header: bytes,
    *,
    declared_mime: str | None = None,
    content_length: int | None = None,
    max_bytes: int = 50 * 1024 * 1024,
) -> MediaValidationResult:
    if content_length is not None and content_length > max_bytes:
        return MediaValidationResult(
            ok=False,
            detected_mime=None,
            reason=f"Content-Length {content_length} exceeds max {max_bytes}",
        )

    if not validate_content_type(declared_mime):
        return MediaValidationResult(
            ok=False,
            detected_mime=declared_mime,
            reason=f"Rejected declared type: {declared_mime}",
        )

    if looks_like_html(header, declared_mime):
        return MediaValidationResult(
            ok=False,
            detected_mime=declared_mime,
            reason="Body looks like HTML, not media",
        )

    detected = detect_mime_from_magic(header)
    if detected is None:
        return MediaValidationResult(
            ok=False,
            detected_mime=declared_mime,
            reason="Unknown or missing media magic bytes",
        )

    if declared_mime:
        declared_base = declared_mime.split(";")[0].strip().lower()
        detected_base = detected.split(";")[0].strip().lower()
        if declared_base != detected_base and not (
            declared_base.startswith("image/") and detected_base.startswith("image/")
        ):
            # Allow image/jpeg vs image/jpg style looseness
            if not (
                declared_base in ("image/jpg", "image/jpeg")
                and detected_base == "image/jpeg"
            ):
                return MediaValidationResult(
                    ok=False,
                    detected_mime=detected,
                    reason=(
                        f"MIME mismatch: declared {declared_mime}, "
                        f"magic {detected}"
                    ),
                )

    return MediaValidationResult(ok=True, detected_mime=detected)


def extension_for_mime(mime: str) -> str:
    mapping = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/gif": ".gif",
        "image/webp": ".webp",
        "video/mp4": ".mp4",
        "video/webm": ".webm",
    }
    return mapping.get(mime.split(";")[0].strip().lower(), ".bin")
