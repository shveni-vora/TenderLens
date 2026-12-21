"""Traversal for a reviewed server-rendered listing and detail page."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.modules.collection.adapters import AdapterResult
from app.modules.collection.transport import CollectionError, StaticTransport


@dataclass(frozen=True)
class ListingRecord:
    data: dict
    detail_href: str | None = None


@dataclass(frozen=True)
class ListingPage:
    records: tuple[ListingRecord, ...]
    next_href: str | None = None


class StaticListingAdapter:
    """A portal supplies its reviewed parsers and path allowlist."""

    def __init__(
        self,
        transport: StaticTransport,
        start_url: str,
        parse_listing: Callable[[BeautifulSoup, str], ListingPage],
        parse_detail: Callable[[BeautifulSoup, str], dict],
    ):
        self.transport = transport
        self.start_url = start_url
        self.parse_listing = parse_listing
        self.parse_detail = parse_detail

    def records(self, *, limit: int) -> Iterable[AdapterResult]:
        remaining = limit
        url = self.start_url
        seen_pages = set()
        while remaining and url:
            if url in seen_pages:
                raise CollectionError("pagination_cycle")
            seen_pages.add(url)
            listing = self.parse_listing(self.transport.get(url), url)
            for item in listing.records:
                data = item.data
                if item.detail_href:
                    detail_url = urljoin(url, item.detail_href)
                    try:
                        detail = self.parse_detail(self.transport.get(detail_url), detail_url)
                    except CollectionError as exc:
                        if exc.blocked or exc.code == "request_budget_exhausted":
                            raise
                        yield AdapterResult(failure_code=exc.code)
                    else:
                        if "external_id" in detail and detail["external_id"] != data.get("external_id"):
                            yield AdapterResult(failure_code="detail_identifier_mismatch")
                        else:
                            yield AdapterResult(data={**data, **detail})
                else:
                    yield AdapterResult(data=data)
                remaining -= 1
                if not remaining:
                    return
            url = urljoin(url, listing.next_href) if listing.next_href else ""
