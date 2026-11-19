"""
Chrome profile lock detection and safe human-guided recovery.

Never deletes or mutates profile data automatically.
"""

from __future__ import annotations

import enum
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from modules.browser_manager.persona import chrome_user_data_dir
from modules.browser_manager.session_mode import BrowserSessionMode

# Chrome lock artifacts (Windows + cross-platform names).
CHROME_LOCK_FILENAMES: tuple[str, ...] = (
    "SingletonLock",
    "SingletonSocket",
    "SingletonCookie",
    "lockfile",
)

CHROME_LOCK_RELATIVE_DIRS: tuple[str, ...] = (
    "",
    "Default",
)


@dataclass(frozen=True)
class ProfileLockReport:
    persona_id: str
    mode: BrowserSessionMode
    profile_path: Path
    lock_files: tuple[Path, ...]

    @property
    def is_locked(self) -> bool:
        return len(self.lock_files) > 0


class ProfileLockError(RuntimeError):
    """Raised when profile locks block startup and user chose abort."""

    def __init__(self, report: ProfileLockReport, message: str) -> None:
        super().__init__(message)
        self.report = report


class ProfileLockResolution(enum.StrEnum):
    RETRY = "retry"
    ABORT = "abort"
    SHOW_PATHS = "show_paths"


def scan_profile_locks(
    persona_id: str,
    mode: BrowserSessionMode = BrowserSessionMode.AUTHENTICATED,
) -> ProfileLockReport:
    """Return lock files present under the persona Chrome profile."""
    profile_path = chrome_user_data_dir(persona_id, mode)
    found: list[Path] = []

    for rel_dir in CHROME_LOCK_RELATIVE_DIRS:
        base = profile_path if not rel_dir else profile_path.joinpath(rel_dir)
        if not base.is_dir() and rel_dir:
            continue
        for name in CHROME_LOCK_FILENAMES:
            candidate = base.joinpath(name)
            if candidate.exists():
                found.append(candidate.resolve())

    return ProfileLockReport(
        persona_id=persona_id,
        mode=mode,
        profile_path=profile_path,
        lock_files=tuple(found),
    )


def format_lock_report(report: ProfileLockReport) -> str:
    lines = [
        "CHROME PROFILE LOCK DETECTED",
        "",
        f"Persona: {report.persona_id}",
        f"Mode: {report.mode.value}",
        f"Profile path: {report.profile_path}",
        "",
        "Lock files found:",
    ]
    for path in report.lock_files:
        lines.append(f"  - {path}")
    lines.extend(
        [
            "",
            "This usually means Chrome did not shut down cleanly.",
            "Meme Engine will NOT delete or repair your profile automatically.",
            "",
            "Options:",
            "  1) Close all Chrome windows using this profile, then retry",
            "  2) Abort this operation",
            "  3) Show lock paths again",
        ]
    )
    return "\n".join(lines)


def prompt_profile_lock_resolution(
    report: ProfileLockReport,
    *,
    input_func: Callable[[str], str] = input,
) -> ProfileLockResolution:
    """
    Ask the operator how to proceed. Never modifies profile files.
    """
    while True:
        print(format_lock_report(report))
        choice = input_func(
            "\nEnter choice [1=retry / 2=abort / 3=show paths]: "
        ).strip().lower()

        if choice in ("1", "retry", "r"):
            return ProfileLockResolution.RETRY
        if choice in ("2", "abort", "a", "q", "quit"):
            return ProfileLockResolution.ABORT
        if choice in ("3", "show", "s"):
            return ProfileLockResolution.SHOW_PATHS
        print("Invalid choice. Please enter 1, 2, or 3.")


def ensure_profile_unlocked(
    persona_id: str,
    mode: BrowserSessionMode,
    *,
    interactive: bool = True,
    input_func: Callable[[str], str] = input,
    max_retries: int = 5,
) -> ProfileLockReport:
    """
    Block until profile is unlocked or user aborts.

    Raises ``ProfileLockError`` on abort. Never deletes lock files.
    """
    retries = 0
    while True:
        report = scan_profile_locks(persona_id, mode)
        if not report.is_locked:
            return report

        if not interactive:
            raise ProfileLockError(
                report,
                "Chrome profile is locked and interactive resolution is disabled.",
            )

        resolution = prompt_profile_lock_resolution(report, input_func=input_func)
        if resolution == ProfileLockResolution.ABORT:
            raise ProfileLockError(
                report,
                "Operation aborted due to Chrome profile lock.",
            )
        if resolution == ProfileLockResolution.SHOW_PATHS:
            continue

        retries += 1
        if retries >= max_retries:
            raise ProfileLockError(
                report,
                f"Profile still locked after {max_retries} retries.",
            )
