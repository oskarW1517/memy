"""Consent / CMP handling for scrapers."""

from modules.scraper.consent.handler import (
    CompositeConsentHandler,
    ConsentHandler,
    ConsentInteractionResult,
    ConsentOutcome,
    ConsentProvider,
    ConsentState,
    ensure_consent_clear,
    prompt_human_resume,
)
from modules.scraper.consent.providers import (
    InMobiCmpConsentHandler,
    SourcepointConsentHandler,
    default_consent_handler,
)

__all__ = [
    "CompositeConsentHandler",
    "ConsentHandler",
    "ConsentInteractionResult",
    "ConsentOutcome",
    "ConsentProvider",
    "ConsentState",
    "InMobiCmpConsentHandler",
    "SourcepointConsentHandler",
    "default_consent_handler",
    "ensure_consent_clear",
    "prompt_human_resume",
]
