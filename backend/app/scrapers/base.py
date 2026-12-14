from typing import Iterable, Protocol

from ..services.ingest import RawOffer


class PriceSource(Protocol):
    """Anything that can yield RawOffers. Add a new platform/provider by implementing this."""
    name: str

    def fetch(self) -> Iterable[RawOffer]: ...
