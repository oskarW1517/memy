"""
Streamed HTTP media download with validation (no blind body saves).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from urllib.error import URLError
from urllib.request import Request, urlopen

from modules.scraper.media.validator import (
    extension_for_mime,
    validate_media_chunk,
)

DEFAULT_CHUNK_SIZE = 64 * 1024
DEFAULT_MAX_BYTES = 50 * 1024 * 1024
MIN_HEADER_BYTES = 16


@dataclass(frozen=True)
class DownloadResult:
    path: Path
    mime_type: str
    byte_size: int
    sha256: str


class MediaDownloadError(RuntimeError):
    pass


def _parse_content_length(header: str | None) -> int | None:
    if not header:
        return None
    try:
        return int(header.strip())
    except ValueError:
        return None


def stream_download_url(
    media_url: str,
    dest_dir: Path,
    *,
    filename_stem: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    max_bytes: int = DEFAULT_MAX_BYTES,
    user_agent: str = "MemeEngine/1.0",
) -> DownloadResult:
    """
    Stream ``media_url`` to disk after validating headers and magic bytes.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    request = Request(
        media_url,
        headers={"User-Agent": user_agent},
        method="GET",
    )

    try:
        with urlopen(request, timeout=60) as response:
            declared = response.headers.get("Content-Type")
            content_length = _parse_content_length(
                response.headers.get("Content-Length")
            )

            header = response.read(MIN_HEADER_BYTES)
            if len(header) < MIN_HEADER_BYTES:
                extra = response.read(MIN_HEADER_BYTES - len(header))
                header += extra

            validation = validate_media_chunk(
                header,
                declared_mime=declared,
                content_length=content_length,
                max_bytes=max_bytes,
            )
            if not validation.ok or not validation.detected_mime:
                raise MediaDownloadError(validation.reason or "Validation failed")

            ext = extension_for_mime(validation.detected_mime)
            dest_path = dest_dir.joinpath(f"{filename_stem}{ext}")
            hasher = hashlib.sha256()
            total = 0

            with dest_path.open("wb") as out:
                out.write(header)
                hasher.update(header)
                total += len(header)

                while True:
                    chunk = response.read(chunk_size)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > max_bytes:
                        dest_path.unlink(missing_ok=True)
                        raise MediaDownloadError(
                            f"Download exceeded max size {max_bytes}"
                        )
                    out.write(chunk)
                    hasher.update(chunk)

            return DownloadResult(
                path=dest_path.resolve(),
                mime_type=validation.detected_mime,
                byte_size=total,
                sha256=hasher.hexdigest(),
            )
    except URLError as exc:
        raise MediaDownloadError(f"HTTP error for {media_url}: {exc}") from exc
