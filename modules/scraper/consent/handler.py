"""
Consent / CMP handler abstraction.

Detect overlays, classify provider, attempt safe interaction, escalate to human.
Do NOT hardcode "accept all" inside platform scraper modules.
"""

from __future__ import annotations

import enum
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver


class ConsentProvider(enum.StrEnum):
    SOURCEPOINT = "sourcepoint"
    INMOBI_CMP = "inmobi_cmp"
    UNKNOWN = "unknown"
    NONE = "none"


class ConsentOutcome(enum.StrEnum):
    NOT_PRESENT = "not_present"
    DISMISSED = "dismissed"
    REQUIRES_HUMAN = "requires_human"
    FAILED = "failed"


@dataclass
class ConsentState:
    """Detected consent overlay state."""

    provider: ConsentProvider
    detected: bool
    details: str | None = None


@dataclass
class ConsentInteractionResult:
    outcome: ConsentOutcome
    provider: ConsentProvider
    message: str | None = None


class ConsentHandler(ABC):
    """Platform-agnostic consent handler strategy."""

    @abstractmethod
    def detect(self, driver: WebDriver) -> ConsentState:
        """Return whether a consent overlay appears to be present."""

    @abstractmethod
    def attempt_safe_interaction(
        self, driver: WebDriver, state: ConsentState
    ) -> ConsentInteractionResult:
        """
        Attempt minimal safe interaction (e.g. visible reject/continue if configured).

        Must NOT blindly click generic "accept all" without provider-specific logic.
        """

    def escalate_human(self, state: ConsentState) -> ConsentInteractionResult:
        """Human intervention path when automation cannot proceed safely."""
        return ConsentInteractionResult(
            outcome=ConsentOutcome.REQUIRES_HUMAN,
            provider=state.provider,
            message=(
                "Consent overlay detected. Please dismiss manually in the browser, "
                "then type 'resume' to continue."
            ),
        )


@dataclass
class CompositeConsentHandler(ConsentHandler):
    """
    Chain of provider-specific handlers.

    Scrapers call ``ensure_consent_clear()`` before feed navigation.
    """

    handlers: list[ConsentHandler] = field(default_factory=list)

    def detect(self, driver: WebDriver) -> ConsentState:
        for handler in self.handlers:
            state = handler.detect(driver)
            if state.detected:
                return state
        return ConsentState(provider=ConsentProvider.NONE, detected=False)

    def attempt_safe_interaction(
        self, driver: WebDriver, state: ConsentState
    ) -> ConsentInteractionResult:
        if not state.detected:
            return ConsentInteractionResult(
                outcome=ConsentOutcome.NOT_PRESENT,
                provider=ConsentProvider.NONE,
            )
        for handler in self.handlers:
            detected = handler.detect(driver)
            if detected.detected:
                result = handler.attempt_safe_interaction(driver, detected)
                if result.outcome != ConsentOutcome.FAILED:
                    return result
        return self.escalate_human(state)


def ensure_consent_clear(
    driver: WebDriver,
    handler: ConsentHandler,
    *,
    interactive: bool = True,
) -> ConsentInteractionResult:
    """
    Detect consent and attempt safe dismissal; escalate if needed.

    When ``interactive`` is False, returns REQUIRES_HUMAN immediately on detection.
    """
    state = handler.detect(driver)
    if not state.detected:
        return ConsentInteractionResult(
            outcome=ConsentOutcome.NOT_PRESENT,
            provider=ConsentProvider.NONE,
        )
    if not interactive:
        return handler.escalate_human(state)
    result = handler.attempt_safe_interaction(driver, state)
    if result.outcome in (
        ConsentOutcome.REQUIRES_HUMAN,
        ConsentOutcome.FAILED,
    ):
        return handler.escalate_human(state)
    return result


def prompt_human_resume(
    message: str,
    *,
    input_func: Callable[[str], str] = input,
) -> bool:
    """
    Human-in-the-loop pause: wait until the operator dismisses the overlay
    in the browser and types 'resume'.

    Returns True to continue, False when the operator aborts.
    On EOF (non-interactive stdin) warns and continues — V1 lenient behavior.
    """
    print(f"\n[HUMAN REQUIRED] {message}")
    while True:
        try:
            answer = input_func(
                "Dismiss the overlay in the browser, then type 'resume' to continue (or 'abort'): "
            ).strip().lower()
        except EOFError:
            print("[HUMAN REQUIRED] No interactive terminal detected; continuing without pause.")
            return True
        if answer in ("resume", "r"):
            return True
        if answer in ("abort", "a", "q", "quit"):
            return False
