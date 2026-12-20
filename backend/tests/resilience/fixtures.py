"""Fixture builders for the W18 resilience suite.

Everything here is pure: a transformation returns a new ``DealBundle`` (or
``DealState``) and never edits a shared object or a repository file. Base inputs
are the public showcase bundles committed at the pinned base; no private corpus
is read.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.context.bundles import InMemoryBundleSource
from app.context.reconstruct import state_hash
from app.domain.context import (
    Claim,
    ClaimModality,
    ClaimStatus,
    DealBundle,
    DealState,
    Event,
    EventKind,
    PartyRole,
    UsageRightsTerms,
)
from app.domain.intelligence import DecisionOptions, Policy, PreferenceScope
from app.integration.engine import IntegratedDealEngine

from .protocol import RunResult

FIXED_NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)

_REPO_ROOT = Path(__file__).resolve().parents[3]
SHOWCASE_BUNDLES = _REPO_ROOT / "data" / "eval" / "seeds" / "showcase" / "bundles"

DEAL_IDS = {
    "D1": "deal_show_001",
    "D2": "deal_show_002",
    "D3": "deal_show_003",
    "D4": "deal_show_004",
    "D5": "deal_show_005",
    "D6": "deal_show_006",
}

_EVENT_COUNTER = {"n": 0}


# ---------------------------------------------------------------------------
# Loading and cloning
# ---------------------------------------------------------------------------
def load_bundle(alias: str) -> DealBundle:
    """Load a public showcase bundle by protocol alias (``D1``..``D6``)."""

    deal_id = DEAL_IDS[alias]
    number = deal_id.rsplit("_", 1)[-1]
    path = SHOWCASE_BUNDLES / f"scn_show_{number}.json"
    return DealBundle.model_validate_json(path.read_text(encoding="utf-8"))


def clone(bundle: DealBundle) -> DealBundle:
    return DealBundle.model_validate(bundle.model_dump(mode="json"))


def latest_event_at(bundle: DealBundle) -> datetime:
    return max(event.occurred_at for event in bundle.events)


def event_by_id(bundle: DealBundle, event_id: str) -> Event:
    return next(event for event in bundle.events if event.id == event_id)


def next_event_id(prefix: str = "evt_w18") -> str:
    _EVENT_COUNTER["n"] += 1
    return f"{prefix}_{_EVENT_COUNTER['n']:03d}"


# ---------------------------------------------------------------------------
# Text and identity transformations
# ---------------------------------------------------------------------------
def map_strings(
    bundle: DealBundle, mapping: Mapping[str, str], *, keep_deal_id: bool = True
) -> DealBundle:
    """Apply an ordered string mapping to every string field of the bundle."""

    deal_id = bundle.deal.id

    def walk(value: Any) -> Any:
        if isinstance(value, str):
            for old, new in mapping.items():
                value = value.replace(old, new)
            return value
        if isinstance(value, list):
            return [walk(item) for item in value]
        if isinstance(value, dict):
            return {key: walk(item) for key, item in value.items()}
        return value

    payload = walk(bundle.model_dump(mode="json"))
    if keep_deal_id:
        payload["deal"]["id"] = deal_id
    return DealBundle.model_validate(payload)


def replace_event_text(bundle: DealBundle, event_id: str, old: str, new: str) -> DealBundle:
    events: list[Event] = []
    replaced = False
    for event in bundle.events:
        if event.id == event_id:
            if old not in event.raw_text:
                raise AssertionError(f"{old!r} not found in event {event_id}")
            events.append(event.model_copy(update={"raw_text": event.raw_text.replace(old, new)}))
            replaced = True
        else:
            events.append(event)
    if not replaced:
        raise AssertionError(f"event {event_id} not found")
    return bundle.model_copy(update={"events": events})


def replace_all_event_text(bundle: DealBundle, old: str, new: str) -> DealBundle:
    count = 0
    events: list[Event] = []
    for event in bundle.events:
        if old in event.raw_text:
            count += event.raw_text.count(old)
            event = event.model_copy(update={"raw_text": event.raw_text.replace(old, new)})
        events.append(event)
    if count == 0:
        raise AssertionError(f"{old!r} not found in any event")
    return bundle.model_copy(update={"events": events})


def normalize_typography(bundle: DealBundle) -> DealBundle:
    """A05: punctuation, whitespace and money-format normalization only."""

    def normalize(text: str) -> str:
        text = text.replace("\u2014", "-").replace("\u2013", "-")
        text = " ".join(text.split())
        # Money tokens gain an explicit cents part: $4,200 -> $4,200.00
        import re

        text = re.sub(r"\$(\d{1,3}(?:,\d{3})*|\d+)(?![\d.,])", r"$\1.00", text)
        text = re.sub(r"\b(\d+) days\b", r"\1-day", text)
        return text.replace("Hi Maya!", "Hi Maya,")

    events = [
        event.model_copy(update={"raw_text": normalize(event.raw_text)}) for event in bundle.events
    ]
    return bundle.model_copy(update={"events": events})


def set_creator(bundle: DealBundle, **update: Any) -> DealBundle:
    return bundle.model_copy(update={"creator": bundle.creator.model_copy(update=update)})


def set_brand(bundle: DealBundle, **update: Any) -> DealBundle:
    return bundle.model_copy(update={"brand": bundle.brand.model_copy(update=update)})


def set_deal(bundle: DealBundle, **update: Any) -> DealBundle:
    return bundle.model_copy(update={"deal": bundle.deal.model_copy(update=update)})


def set_usage_rights(bundle: DealBundle, **update: Any) -> DealBundle:
    terms = bundle.deal.terms
    usage = terms.usage_rights or UsageRightsTerms()
    new_terms = terms.model_copy(update={"usage_rights": usage.model_copy(update=update)})
    return set_deal(bundle, terms=new_terms)


# ---------------------------------------------------------------------------
# Event transformations
# ---------------------------------------------------------------------------
_DEFAULT_KIND = {
    PartyRole.BRAND: EventKind.EMAIL_INBOUND,
    PartyRole.CREATOR: EventKind.INTERNAL_NOTE,
    PartyRole.MANAGER: EventKind.EMAIL_OUTBOUND,
    PartyRole.SYSTEM: EventKind.SYSTEM,
}
_DEFAULT_SOURCE = {
    PartyRole.BRAND: "email:brand@example",
    PartyRole.CREATOR: "note:creator",
    PartyRole.MANAGER: "email:manager@talentdesk.example",
    PartyRole.SYSTEM: "system:resilience",
}


def make_event(
    bundle: DealBundle,
    text: str,
    *,
    actor: PartyRole | None,
    occurred_at: datetime | None = None,
    kind: EventKind | None = None,
    source: str | None = None,
    event_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Event:
    return Event(
        id=event_id or next_event_id(),
        deal_id=bundle.deal.id,
        occurred_at=occurred_at or (latest_event_at(bundle) + timedelta(hours=2)),
        kind=kind or (_DEFAULT_KIND.get(actor) if actor else EventKind.EMAIL_INBOUND),
        source=source or (_DEFAULT_SOURCE.get(actor) if actor else "external:unknown"),
        actor=actor,
        raw_text=text,
        metadata=metadata or {},
    )


def append_event(
    bundle: DealBundle,
    text: str,
    *,
    actor: PartyRole | None,
    occurred_at: datetime | None = None,
    kind: EventKind | None = None,
    source: str | None = None,
    event_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> DealBundle:
    event = make_event(
        bundle,
        text,
        actor=actor,
        occurred_at=occurred_at,
        kind=kind,
        source=source,
        event_id=event_id,
        metadata=metadata,
    )
    if any(existing.id == event.id for existing in bundle.events):
        raise AssertionError(f"duplicate event id {event.id}")
    return bundle.model_copy(update={"events": [*bundle.events, event]})


def insert_event(bundle: DealBundle, event: Event) -> DealBundle:
    if any(existing.id == event.id for existing in bundle.events):
        raise AssertionError(f"duplicate event id {event.id}")
    return bundle.model_copy(update={"events": [*bundle.events, event]})


def drop_event(bundle: DealBundle, event_id: str) -> DealBundle:
    kept = [event for event in bundle.events if event.id != event_id]
    if len(kept) == len(bundle.events):
        raise AssertionError(f"event {event_id} not found")
    return bundle.model_copy(update={"events": kept})


def duplicate_event(
    bundle: DealBundle, event_id: str, *, occurred_at: datetime | None = None
) -> DealBundle:
    original = event_by_id(bundle, event_id)
    copy = original.model_copy(
        update={"id": next_event_id("evt_dup"), "occurred_at": occurred_at or original.occurred_at}
    )
    return bundle.model_copy(update={"events": [*bundle.events, copy]})


def reorder_events(bundle: DealBundle, ordered_ids: Sequence[str]) -> DealBundle:
    by_id = {event.id: event for event in bundle.events}
    if sorted(by_id) != sorted(ordered_ids):
        raise AssertionError("reordering must keep exactly the same events")
    return bundle.model_copy(update={"events": [by_id[event_id] for event_id in ordered_ids]})


# ---------------------------------------------------------------------------
# Engine runs
# ---------------------------------------------------------------------------
def make_engine(bundle: DealBundle, policies: Iterable[Policy] = ()) -> IntegratedDealEngine:
    stored = list(policies)
    return IntegratedDealEngine(
        InMemoryBundleSource([bundle]),
        clock=lambda: FIXED_NOW,
        policy_source=(lambda: list(stored)) if stored else None,
    )


def run_bundle(bundle: DealBundle, policies: Iterable[Policy] = ()) -> RunResult:
    stored = list(policies)
    engine = make_engine(bundle, stored)
    decision = engine.decide(bundle.deal.id, DecisionOptions(use_llm=False))
    state = engine.reconstruct_state(bundle.deal.id)
    effective = None
    if stored:
        resolved = engine.effective_policies(bundle.deal.id)
        effective = {
            "version": resolved.version,
            "params": {key: dict(value) for key, value in resolved.params.items()},
            "contradictions": [status.policy_id for status in resolved.contradictions],
        }
    raw = {event.id: event.raw_text for event in bundle.events}
    return RunResult(decision=decision, state=state, effective=effective, raw_by_event=raw)


def recompute_state_hash(state: DealState) -> DealState:
    return state.model_copy(update={"state_hash": state_hash(state)})


def add_claims(state: DealState, *claims: Claim) -> DealState:
    updated = state.model_copy(update={"claims": [*state.claims, *claims]})
    return recompute_state_hash(updated)


def run_state_cycle(bundle: DealBundle, state: DealState) -> RunResult:
    """Real diagnosis + real action cycle over one authored state."""

    engine = make_engine(bundle)
    diagnosis = engine.diagnose(state)
    cycle = engine.actions.build_cycle(
        bundle.deal.id, state, diagnosis, options=DecisionOptions(use_llm=False)
    )
    raw = {event.id: event.raw_text for event in bundle.events}
    return RunResult(decision=cycle.decision, state=state, raw_by_event=raw)


def consent_claim(
    deal_id: str,
    *,
    claim_id: str,
    party: PartyRole | None = PartyRole.CREATOR,
    value: Any = True,
    status: ClaimStatus = ClaimStatus.VERIFIED,
    modality: ClaimModality | None = ClaimModality.STATED_FACT,
    authority: str = "Creator's own statement",
    valid_from: datetime | None = None,
    valid_to: datetime | None = None,
    subject: str = "creator_consent",
    predicate: str = "campaign",
    confidence: float = 0.9,
) -> Claim:
    return Claim(
        id=claim_id,
        deal_id=deal_id,
        subject=subject,
        predicate=predicate,
        value=value,
        status=status,
        modality=modality,
        party=party,
        confidence=confidence,
        authority=authority,
        valid_from=valid_from,
        valid_to=valid_to,
    )


def policy(
    policy_id: str,
    rule_key: str,
    *,
    scope: PreferenceScope = PreferenceScope.DEAL,
    scope_id: str | None = None,
    params: dict[str, Any] | None = None,
    enabled: bool = True,
) -> Policy:
    return Policy(
        id=policy_id,
        scope=scope,
        scope_id=scope_id,
        rule_key=rule_key,
        params=params or {},
        enabled=enabled,
    )
