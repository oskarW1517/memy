"""
Browsing modes for scraper and future uploader flows.
"""

from __future__ import annotations

import enum


class BrowserSessionMode(enum.StrEnum):
    """
    ``authenticated`` — primary persona profile (saved logins/sessions).

    ``anonymous`` — separate persistent Chrome profile for logged-out browsing.
    Both use native ``--user-data-dir``; no cookie injection.
    """

    AUTHENTICATED = "authenticated"
    ANONYMOUS = "anonymous"
