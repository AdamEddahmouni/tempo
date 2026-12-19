"""Wiring between W5's persistence and the integrated engine.

``build_integrated_engine`` is the callable W5 loads through
``ADI_ENGINE_FACTORY=app.integration.factory:build_integrated_engine`` (and the
default ``ADI_ENGINE=integrated`` selection). It accepts the keyword arguments
W5's factory loader offers (``reader``, ``llm``, ``settings``).
"""

from __future__ import annotations

from typing import Any

from app.context.bundles import UnknownDealError
from app.domain.context import DealBundle, DealState
from app.domain.intelligence import Decision, Policy, PreferenceSnapshot
from app.integration.engine import IntegratedDealEngine
from app.interfaces.llm import LLMClient


class ReaderBundleSource:
    """``DealBundleSource`` over W5's read-only ``DatabaseReader`` (no SQL here)."""

    def __init__(self, reader: Any) -> None:
        self._reader = reader

    def get_bundle(self, deal_id: str) -> DealBundle:
        found = self._reader.get_deal_with_parties(deal_id)
        if found is None:
            raise UnknownDealError(deal_id)
        deal, creator, brand = found
        events = sorted(self._reader.list_events(deal_id), key=lambda e: (e.occurred_at, e.id))
        return DealBundle(creator=creator, brand=brand, deal=deal, events=events)


class ReaderDecisionStore:
    """``DecisionStore`` over W5's ``DatabaseReader``."""

    def __init__(self, reader: Any) -> None:
        self._reader = reader

    def get_decision(self, decision_id: str) -> Decision | None:
        return self._reader.get_decision(decision_id)

    def latest_decision(self, deal_id: str) -> Decision | None:
        return self._reader.latest_decision(deal_id)

    def state_for_decision(self, decision: Decision) -> DealState | None:
        if not decision.state_hash:
            return None
        return self._reader.state_by_hash(decision.deal_id, decision.state_hash)

    def latest_preference_snapshot(self) -> PreferenceSnapshot | None:
        return self._reader.latest_preference_snapshot()

    def list_preference_snapshots(self) -> list[PreferenceSnapshot]:
        return list(self._reader.list_preference_snapshots())

    def list_policies(self) -> list[Policy]:
        return list(self._reader.list_policies())


def build_integrated_engine(
    reader: Any, llm: LLMClient | None = None, settings: Any = None
) -> IntegratedDealEngine:
    """Factory for W5. The W0 mock provider is never treated as a real model."""
    del settings  # reserved; the engine has no settings of its own yet
    return IntegratedDealEngine(
        ReaderBundleSource(reader),
        llm=llm,
        store=ReaderDecisionStore(reader),
    )
