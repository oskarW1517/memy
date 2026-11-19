"""Generic human-intervention pause (PRD Component G).

Any automation step that cannot proceed safely (captcha, expired login,
cookie wall, browser verification, ...) builds an ``InterventionRequest``
and calls :func:`pause_for_intervention`. The block printed matches the
PRD "ACTION REQUIRED" format; the operator resolves the issue manually in
the browser and types ``resume``.

Resume/abort/EOF semantics live in a single place:
``modules.scraper.consent.handler.prompt_human_resume`` (Block 4).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from modules.scraper.consent.handler import prompt_human_resume


@dataclass(frozen=True)
class InterventionRequest:
    """Context describing why automation is paused."""

    platform: str
    issue: str
    url: str | None = None
    details: str | None = None


def format_intervention(request: InterventionRequest) -> str:
    """Render the PRD-style ACTION REQUIRED block."""
    lines = [
        "",
        "ACTION REQUIRED",
        f"Platform: {request.platform}",
    ]
    if request.url:
        lines.append(f"Current URL: {request.url}")
    lines.append(f"Issue: {request.issue}")
    if request.details:
        lines.append(request.details)
    lines.append(
        "Please resolve the issue manually, then type 'resume' to continue."
    )
    return "\n".join(lines)


def pause_for_intervention(
    request: InterventionRequest,
    *,
    input_func: Callable[[str], str] = input,
) -> bool:
    """Print the ACTION REQUIRED block and wait for resume/abort.

    Returns True to continue, False when the operator aborts.
    On EOF (non-interactive stdin) warns and continues — V1 lenient behavior.
    """
    print(format_intervention(request))
    return prompt_human_resume(
        f"[{request.platform}] {request.issue} — automation is paused.",
        input_func=input_func,
    )
