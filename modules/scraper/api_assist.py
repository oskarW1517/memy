from __future__ import annotations

import enum
import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver

class ApiAssistPurpose(enum.StrEnum):

    PAGINATION_HINT = "pagination_hint"
    METADATA_ENRICHMENT = "metadata_enrichment"
    MEDIA_URL_HINT = "media_url_hint"

@dataclass
class ApiAssistRecord:

    purpose: ApiAssistPurpose
    endpoint: str
    success: bool
    notes: str | None = None

@dataclass
class BrowserApiAssistState:

    records: list[ApiAssistRecord] = field(default_factory=list)
    used: bool = False

    def record(
        self,
        purpose: ApiAssistPurpose,
        endpoint: str,
        *,
        success: bool,
        notes: str | None = None,
    ) -> None:
        self.used = True
        self.records.append(
            ApiAssistRecord(
                purpose=purpose,
                endpoint=endpoint,
                success=success,
                notes=notes,
            )
        )

def capture_performance_api_urls(
    driver: WebDriver,
    *,
    url_substrings: tuple[str, ...] = ("/v1/group-posts", "/v1/tag-posts"),
) -> list[str]:
    urls: list[str] = []
    try:
        for entry in driver.get_log("performance"):
            try:
                msg = json.loads(entry["message"])["message"]
            except (KeyError, json.JSONDecodeError):
                continue
            if msg.get("method") != "Network.responseReceived":
                continue
            url = msg.get("params", {}).get("response", {}).get("url", "")
            if url and any(s in url for s in url_substrings):
                urls.append(url)
    except Exception:
        return urls
    return list(dict.fromkeys(urls))

def browser_fetch_json(
    driver: WebDriver,
    url: str,
) -> dict[str, Any] | None:
    script = """
        const url = arguments[0];
        const callback = arguments[arguments.length - 1];
        fetch(url, { credentials: 'include' })
          .then(r => r.json())
          .then(data => callback(data))
          .catch(err => callback({ __error: String(err) }));
    """
    try:
        result = driver.execute_async_script(script, url)
        if isinstance(result, dict) and "__error" in result:
            return None
        return result if isinstance(result, dict) else None
    except Exception:
        return None
