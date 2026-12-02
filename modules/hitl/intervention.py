from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from modules.scraper.consent.handler import prompt_human_resume

@dataclass(frozen=True)
class InterventionRequest:

    platform: str
    issue: str
    url: str | None = None
    details: str | None = None

def format_intervention(request: InterventionRequest) -> str:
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
    print(format_intervention(request))
    return prompt_human_resume(
        f"[{request.platform}] {request.issue} — automation is paused.",
        input_func=input_func,
    )
