"""Source capabilities and pluggable collection adapters."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from app.core.config import get_settings
from app.modules.collection.transport import CollectionError, FetchPolicy, StaticTransport


@dataclass(frozen=True)
class Source:
    code: str
    name: str
    base_url: str
    capability: str


SOURCES = {source.code: source for source in (
    Source("gem", "Government e-Marketplace", "https://bidplus.gem.gov.in/all-bids", "authorization_required"),
    Source("cppp", "Central Public Procurement Portal", "https://eprocure.gov.in/eprocure/app", "manual_only"),
    Source("maharashtra", "Maharashtra e-Procurement", "https://mahatenders.gov.in/nicgep/app", "manual_only"),
    Source("gujarat", "Gujarat e-Procurement", "https://tender.nprocure.com", "manual_only"),
    Source("karnataka", "Karnataka Public Procurement Portal", "https://kppp.karnataka.gov.in", "manual_only"),
    Source("rajasthan_sppp", "Rajasthan State Public Procurement Portal", "https://sppp.rajasthan.gov.in/", "probe_only"),
    Source("tamil_nadu", "Tamil Nadu Tenders", "https://tntenders.gov.in", "manual_only"),
    Source("uttar_pradesh", "Uttar Pradesh e-Tender", "https://etender.up.nic.in", "manual_only"),
    Source("data_gov_in", "Open Government Data", "https://data.gov.in", "unsupported_live"),
)}


@dataclass(frozen=True)
class AdapterResult:
    """A record or an individually reportable adapter failure."""

    data: dict | None = None
    failure_code: str | None = None
    cursor: str | None = None


class SourceAdapter(Protocol):
    def records(self, *, limit: int) -> Iterable[AdapterResult]:
        """Yield bounded raw records using approved listing/detail requests only."""
        ...


@runtime_checkable
class IncrementalAdapter(SourceAdapter, Protocol):
    def incremental_records(self, *, limit: int, cursor: str | None) -> Iterable[AdapterResult]:
        """Yield records in checkpoint order with an opaque position after each record."""
        ...


class ManualAdapter:
    def __init__(self, records: list[dict]):
        self.input = records

    def records(self, *, limit: int) -> Iterable[AdapterResult]:
        for record in self.input[:limit]:
            yield AdapterResult(data=record)


class RajasthanAccessProbe:
    """GET the public Bid search page and stop before challenge or dynamic interaction."""

    url = "https://sppp.rajasthan.gov.in/bidsearch.php"

    def __init__(self):
        self.transport = StaticTransport(FetchPolicy("sppp.rajasthan.gov.in", frozenset({"/bidsearch.php"})))

    def records(self, *, limit: int) -> Iterable[AdapterResult]:
        # In the observed markup the transport detects the CAPTCHA form.
        self.transport.get(self.url)
        # A changed page is not evidence that automated collection is permitted.
        raise CollectionError("listing_access_unverified")


@dataclass(frozen=True)
class NetworkAdapter:
    factory: type
    mode: str
    enabled_setting: str

    def enabled(self) -> bool:
        return bool(getattr(get_settings(), self.enabled_setting))


NETWORK_ADAPTERS = {
    "rajasthan_sppp": NetworkAdapter(RajasthanAccessProbe, "access_probe", "COLLECTION_ENABLE_RAJASTHAN_PROBE"),
}
