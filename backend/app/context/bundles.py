"""Deal-history sources the engine reads from.

These are read-only adapters, not a persistence layer. W5 owns storage; it can
satisfy ``DealBundleSource`` with its repository and inject it into the
pipeline. The in-memory and directory sources exist for tests, the CLI and
fixture-backed demos.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Protocol, runtime_checkable

from app.domain.context import DealBundle, Event


class UnknownDealError(KeyError):
    """Raised when a source has no bundle for the requested deal id."""


@runtime_checkable
class DealBundleSource(Protocol):
    def get_bundle(self, deal_id: str) -> DealBundle: ...


class InMemoryBundleSource:
    def __init__(self, bundles: Iterable[DealBundle] = ()) -> None:
        self._bundles: dict[str, DealBundle] = {}
        for bundle in bundles:
            self.put(bundle)

    def put(self, bundle: DealBundle) -> None:
        self._bundles[bundle.deal.id] = bundle

    def append_event(self, deal_id: str, event: Event) -> DealBundle:
        """Return (and store) a copy of the bundle with one more event. History is never edited."""
        bundle = self.get_bundle(deal_id)
        if any(e.id == event.id for e in bundle.events):
            raise ValueError(f"event {event.id} already recorded for {deal_id}")
        updated = DealBundle.model_validate(
            {
                **bundle.model_dump(mode="json"),
                "events": [
                    *bundle.model_dump(mode="json")["events"],
                    event.model_dump(mode="json"),
                ],
            }
        )
        self._bundles[deal_id] = updated
        return updated

    def get_bundle(self, deal_id: str) -> DealBundle:
        try:
            return self._bundles[deal_id]
        except KeyError as exc:
            raise UnknownDealError(deal_id) from exc

    def deal_ids(self) -> list[str]:
        return sorted(self._bundles)


class DirectoryBundleSource:
    """Loads every ``*.json`` DealBundle under a directory (non-recursive by default)."""

    def __init__(self, root: str | Path, *, recursive: bool = False, max_files: int = 2000) -> None:
        self._root = Path(root)
        pattern = "**/*.json" if recursive else "*.json"
        self._index: dict[str, Path] = {}
        for path in sorted(self._root.glob(pattern))[:max_files]:
            try:
                bundle = DealBundle.model_validate_json(path.read_text(encoding="utf-8"))
            except ValueError:
                continue  # not a bundle (e.g. a spec or manifest); skip
            self._index[bundle.deal.id] = path

    def get_bundle(self, deal_id: str) -> DealBundle:
        path = self._index.get(deal_id)
        if path is None:
            raise UnknownDealError(deal_id)
        return DealBundle.model_validate_json(path.read_text(encoding="utf-8"))

    def deal_ids(self) -> list[str]:
        return sorted(self._index)
