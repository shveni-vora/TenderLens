"""Bounded anonymous GETs for approved static HTML sources."""

import re
from dataclasses import dataclass
from time import monotonic, sleep
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup

from app.core.config import get_settings


class CollectionError(Exception):
    def __init__(self, code: str, *, blocked: bool = False):
        super().__init__(code)
        self.code = code
        self.blocked = blocked


@dataclass(frozen=True)
class FetchPolicy:
    hostname: str
    paths: frozenset[str]

    def allows(self, url: str) -> bool:
        parsed = urlsplit(url)
        return (
            parsed.scheme == "https" and parsed.netloc == self.hostname
            and parsed.path in self.paths and not parsed.fragment
        )


class StaticTransport:
    def __init__(self, policy: FetchPolicy):
        self.policy = policy
        self.settings = get_settings()
        self.last_request: float | None = None
        self.requests = 0

    def get(self, url: str) -> BeautifulSoup:
        if not self.policy.allows(url):
            raise CollectionError("unapproved_url", blocked=True)
        for attempt in range(self.settings.COLLECTION_RETRIES + 1):
            try:
                return self._get_once(url)
            except (requests.exceptions.SSLError, requests.exceptions.ProxyError) as exc:
                raise CollectionError("tls_or_proxy_error") from exc
            except (requests.ConnectionError, requests.Timeout) as exc:
                if attempt == self.settings.COLLECTION_RETRIES:
                    raise CollectionError("transport_error") from exc
            except CollectionError as exc:
                if exc.code != "transient_http_error" or attempt == self.settings.COLLECTION_RETRIES:
                    raise
            sleep(self.settings.COLLECTION_BACKOFF_SECONDS * 2 ** attempt)
        raise AssertionError("Retry budget exhausted")

    def _get_once(self, url: str) -> BeautifulSoup:
        if self.requests >= self.settings.COLLECTION_MAX_REQUESTS:
            raise CollectionError("request_budget_exhausted")
        if self.last_request is not None:
            sleep(max(0, self.settings.COLLECTION_INTERVAL_SECONDS - (monotonic() - self.last_request)))
        self.requests += 1
        self.last_request = monotonic()
        deadline = self.last_request + self.settings.COLLECTION_TIMEOUT_SECONDS
        with requests.get(
            url, allow_redirects=False, stream=True,
            auth=lambda request: request,
            timeout=self.settings.COLLECTION_TIMEOUT_SECONDS,
            headers={"User-Agent": "TenderLens/0.1 public procurement feasibility and collection",
                     "Accept": "text/html,application/xhtml+xml"},
        ) as response:
            status = response.status_code
            if response.headers.get("CF-Mitigated", "").casefold() == "challenge":
                raise CollectionError("portal_challenge_or_login", blocked=True)
            if status in {401, 403, 429, 451} or 300 <= status < 400:
                raise CollectionError(f"portal_http_{status}", blocked=True)
            if status == 503 and "Retry-After" in response.headers:
                raise CollectionError("portal_retry_after", blocked=True)
            if status in {500, 502, 503, 504}:
                raise CollectionError("transient_http_error")
            if status != 200:
                raise CollectionError(f"portal_http_{status}")
            media_type = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
            if media_type not in {"text/html", "application/xhtml+xml"}:
                raise CollectionError("unexpected_content_type")
            body = bytearray()
            for chunk in response.iter_content(16384):
                if monotonic() > deadline:
                    raise requests.Timeout()
                body.extend(chunk)
                if len(body) > 2_000_000:
                    raise CollectionError("page_too_large")
        soup = BeautifulSoup(bytes(body), "html.parser", from_encoding=response.encoding if response.encoding != "ISO-8859-1" else None)
        title = soup.title.get_text(" ", strip=True).casefold() if soup.title else ""
        challenge = soup.select_one('input[type="password"], input[name*="captcha" i], iframe[src*="captcha" i], #challenge-form')
        if challenge or re.search(r"access denied|captcha|just a moment|request blocked|verify you are human", title):
            raise CollectionError("portal_challenge_or_login", blocked=True)
        return soup
