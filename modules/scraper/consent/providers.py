"""
Provider-specific consent detectors (minimal safe interaction only).
"""

from __future__ import annotations

from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By

from modules.scraper.consent.handler import (
    ConsentHandler,
    ConsentInteractionResult,
    ConsentOutcome,
    ConsentProvider,
    ConsentState,
)
from selenium.webdriver.remote.webdriver import WebDriver


class SourcepointConsentHandler(ConsentHandler):
    """Sourcepoint / privacy-mgmt overlays (common on 9gag)."""

    IFRAME_HINTS = ("privacy-mgmt.com", "sourcepoint", "sp_message")
    BUTTON_SELECTORS = (
        "button[title*='Accept']",
        "button[title*='Reject']",
        "button.sp_choice_type_11",
        "button.sp_choice_type_12",
    )

    def detect(self, driver: WebDriver) -> ConsentState:
        for iframe in driver.find_elements(By.CSS_SELECTOR, "iframe"):
            try:
                src = (iframe.get_attribute("src") or "").lower()
            except StaleElementReferenceException:
                continue  # page re-rendered between find and inspect
            if any(h in src for h in self.IFRAME_HINTS):
                return ConsentState(
                    provider=ConsentProvider.SOURCEPOINT,
                    detected=True,
                    details=f"iframe: {src[:120]}",
                )
        return ConsentState(provider=ConsentProvider.NONE, detected=False)

    def attempt_safe_interaction(
        self, driver: WebDriver, state: ConsentState
    ) -> ConsentInteractionResult:
        # Pre-Block-4: do not auto-click Accept All — escalate for human.
        return ConsentInteractionResult(
            outcome=ConsentOutcome.REQUIRES_HUMAN,
            provider=ConsentProvider.SOURCEPOINT,
            message="Sourcepoint CMP detected — manual dismiss required in V1.",
        )


class InMobiCmpConsentHandler(ConsentHandler):
    """InMobi CMP (observed on jbzd.com.pl)."""

    SCRIPT_HINTS = ("cmp.inmobi.com", "choice.js")

    def detect(self, driver: WebDriver) -> ConsentState:
        for script in driver.find_elements(By.CSS_SELECTOR, "script[src]"):
            try:
                src = (script.get_attribute("src") or "").lower()
            except StaleElementReferenceException:
                continue  # page re-rendered between find and inspect
            if any(h in src for h in self.SCRIPT_HINTS):
                return ConsentState(
                    provider=ConsentProvider.INMOBI_CMP,
                    detected=True,
                    details=f"script: {src[:120]}",
                )
        body = (driver.find_element(By.TAG_NAME, "body").text or "").lower()
        if "cookie" in body and "zgadzam" in body:
            return ConsentState(
                provider=ConsentProvider.INMOBI_CMP,
                detected=True,
                details="cookie keywords in body",
            )
        return ConsentState(provider=ConsentProvider.NONE, detected=False)

    def attempt_safe_interaction(
        self, driver: WebDriver, state: ConsentState
    ) -> ConsentInteractionResult:
        return ConsentInteractionResult(
            outcome=ConsentOutcome.REQUIRES_HUMAN,
            provider=ConsentProvider.INMOBI_CMP,
            message="InMobi CMP detected — manual dismiss required in V1.",
        )


def default_consent_handler() -> "CompositeConsentHandler":
    from modules.scraper.consent.handler import CompositeConsentHandler

    return CompositeConsentHandler(
        handlers=[SourcepointConsentHandler(), InMobiCmpConsentHandler()]
    )
