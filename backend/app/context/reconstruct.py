"""Deterministic state reconstruction.

Events are processed chronologically. Each verified claim enters an append-only
ledger; nothing is ever overwritten. Revision follows AGM-style operations:

* expansion - a new fact is added;
* supersession - a party revises its own position: the old entry gets
  ``valid_to`` and ``superseded_by`` but stays in the state as history;
* retraction - a party withdraws an earlier position;
* unresolved conflict - parties (or brand sub-roles) disagree: both claims stay
  active, linked by a ``ClaimConflict``.

Supersession only happens within one party and only when the new source has at
least the old one's fact-specific authority. An agreed term is never displaced
by a mere proposal or by an unsigned draft, and nothing a brand says can
displace a creator's own stated preferences (they live under separate subjects
and the brand has no authority over creator-owned facts).

Ground-truth leakage guard: ``deal.status`` and ``deal.terms.*.status`` from the
bundle are never read. ``deal.stage`` is passed through as CRM metadata only.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime

from app.context import compat
from app.context.authority import CONFIDENCE_BY_AUTHORITY, assess_authority
from app.context.extract import RuleExtractor, record_claims
from app.context.llm_extract import extract_with_llm, merge_drafts_counted
from app.context.model import (
    AGREED,
    HEARSAY,
    PROPOSED,
    REJECTED,
    RETRACTED,
    AuthorityLevel,
    ClaimDraft,
    LedgerEntry,
    RejectedClaim,
)
from app.context.sources import SourceProfile, profile_event
from app.context.text import (
    ParsedText,
    add_business_days,
    find_dates,
    parse_event_text,
    verbatim_span,
)
from app.context.verify import EvidenceVerifier
from app.domain.context import (
    Claim,
    ClaimConflict,
    ClaimStatus,
    Commitment,
    CommitmentStatus,
    DealBundle,
    DealState,
    DealStatus,
    Dependency,
    DependencyKind,
    DependencyStatus,
    Event,
    EvidenceRef,
    PartyRole,
    WaitingOn,
)
from app.interfaces.llm import LLMClient
from app.observability import ROLE_EXTRACT, new_stage, record_rejection

MAX_EVENTS = 500  # bounded processing per deal

_TALENT = ("creator", "manager")

# Facts that hold a set of values (one per rival / carve-out), not a single
# position: a newer value adds to the set instead of revising the older one.
_MULTI_VALUED_KEYS = frozenset(
    {("exclusivity", "active_rival_conflict"), ("exclusivity", "carveout_for")}
)


def side_of(party: str | None) -> str:
    if party in _TALENT:
        return "talent"
    return party or "unknown"


@dataclass
class Reconstruction:
    """Full W1-internal result: the contract ``DealState`` plus provenance."""

    state: DealState
    ledger: list[LedgerEntry]
    rejected: list[RejectedClaim]
    degraded_reasons: list[str]
    events: list[Event]
    profiles: dict[str, SourceProfile]
    parsed: dict[str, ParsedText]
    llm_used: bool = False
    notes: list[str] = field(default_factory=list)
    diagnostics: dict = field(default_factory=dict)


class StateReconstructor:
    """Pure function of (bundle, options). Same input, same output, same hash."""

    def __init__(self, llm: LLMClient | None = None) -> None:
        self._llm = llm
        self._rules = RuleExtractor()

    # ------------------------------------------------------------------ public
    def reconstruct(
        self, bundle: DealBundle, *, use_llm: bool = False, as_of: datetime | None = None
    ) -> Reconstruction:
        ordered = sorted(enumerate(bundle.events), key=lambda pair: (pair[1].occurred_at, pair[0]))
        events = [event for _, event in ordered][:MAX_EVENTS]
        notes: list[str] = []
        if len(bundle.events) > MAX_EVENTS:
            notes.append(f"history truncated to the first {MAX_EVENTS} events")
        if as_of is not None:
            events = [e for e in events if e.occurred_at <= as_of]
        horizon = as_of or (events[-1].occurred_at if events else bundle.deal.updated_at)

        profiles = {e.id: profile_event(e) for e in events}
        parsed = {e.id: parse_event_text(e.raw_text) for e in events}

        drafts: list[ClaimDraft] = []
        for event in events:
            drafts.extend(self._rules.extract(event, profiles[event.id], parsed[event.id]))

        degraded: list[str] = []
        llm_used = False
        extract_diag = new_stage(ROLE_EXTRACT, requested=bool(use_llm))
        if use_llm and self._llm is not None:
            trimmed = bundle.model_copy(update={"events": events})
            llm_result = extract_with_llm(self._llm, trimmed)
            extract_diag = llm_result.diagnostics
            degraded.extend(llm_result.degraded_reasons)
            llm_used = llm_result.used
            drafts, duplicates = merge_drafts_counted(drafts, llm_result.drafts)
            extract_diag["duplicates"] = int(extract_diag.get("duplicates", 0)) + duplicates
            extract_diag["accepted"] = 0
        elif use_llm:
            degraded.append("llm_not_configured")
            extract_diag["fallback"] = True
            extract_diag["degraded_reason"] = "llm_not_configured"
        else:
            extract_diag["requested"] = False
            extract_diag["fallback"] = True
            extract_diag["degraded_reason"] = "llm_not_requested"

        verifier = EvidenceVerifier(
            events={e.id: e for e in events}, parsed=parsed, horizon=horizon
        )
        builder = _LedgerBuilder(bundle.deal.id, {e.id: e for e in events}, profiles)
        rejected: list[RejectedClaim] = []

        for draft in record_claims(bundle):
            builder.add(draft, verified_support=True)
        order = {e.id: i for i, e in enumerate(events)}
        llm_evidence_rejected = 0
        for draft in sorted(drafts, key=lambda d: order.get(d.event_id or "", -1)):
            check = verifier.verify(draft)
            if draft.extractor == "llm":
                extract_diag["evidence_attempted"] = (
                    int(extract_diag.get("evidence_attempted", 0)) + 1
                )
            if not check.ok:
                if draft.extractor == "llm":
                    llm_evidence_rejected += 1
                    extract_diag["evidence_failed"] = (
                        int(extract_diag.get("evidence_failed", 0)) + 1
                    )
                    codes = check.reason_codes or ["evidence_not_supported"]
                    for code in codes:
                        record_rejection(
                            extract_diag,
                            code,
                            sample={
                                "event_id": (draft.event_id or "")[:80],
                                "subject": draft.subject,
                                "predicate": draft.predicate,
                                "value_type": type(draft.value).__name__,
                                "quote_length": len(draft.quote or ""),
                                "reasons": list(check.reasons)[:2],
                            },
                            unsupported=code
                            in {
                                "subject_anchor_missing",
                                "numeric_value_not_in_quote",
                                "quote_does_not_support_claim",
                                "injection_span",
                                "speaker_attribution_mismatch",
                            },
                        )
                rejected.append(RejectedClaim(draft=draft, reasons=check.reasons))
                continue
            if draft.extractor == "llm":
                extract_diag["evidence_verified"] = (
                    int(extract_diag.get("evidence_verified", 0)) + 1
                )
                extract_diag["accepted"] = int(extract_diag.get("accepted", 0)) + 1
            builder.add(draft, verified_support=check.supported)
        if llm_evidence_rejected:
            reason = f"llm_claims_rejected:{llm_evidence_rejected}"
            degraded.append(reason)
            if not extract_diag.get("degraded_reason"):
                extract_diag["degraded_reason"] = reason
            if int(extract_diag.get("evidence_verified", 0)) == 0:
                extract_diag["fallback"] = True

        ledger = builder.entries
        satisfied = _resolve_satisfied_requirements(ledger)
        conflicts = _detect_conflicts(ledger) + satisfied
        _assign_statuses(ledger, conflicts)

        claims = [_to_claim(bundle.deal.id, entry) for entry in ledger]
        state = DealState(
            deal_id=bundle.deal.id,
            reconstructed_at=horizon,
            stage=bundle.deal.stage,  # CRM metadata; never used as a diagnosis signal
            status=_derive_status(ledger, conflicts),
            value_cents=_value_cents(ledger, bundle),
            waiting_on=_waiting_on(ledger),
            claims=claims,
            conflicts=[c.conflict for c in conflicts],
            dependencies=_dependencies(bundle.deal.id, ledger),
            commitments=_commitments(bundle.deal.id, ledger, horizon),
            unknowns=_unknowns(ledger, events, profiles, rejected),
            confidence=_state_confidence(ledger),
        )
        state = _ground_quotes(state, {e.id: e.raw_text for e in events})
        state = state.model_copy(update={"state_hash": state_hash(state)})
        return Reconstruction(
            state=state,
            ledger=ledger,
            rejected=rejected,
            degraded_reasons=degraded,
            events=events,
            profiles=profiles,
            parsed=parsed,
            llm_used=llm_used,
            notes=notes,
            diagnostics={ROLE_EXTRACT: extract_diag},
        )


def _ground_quotes(state: DealState, raw_by_event: dict[str, str]) -> DealState:
    """Rewrite every evidence quote to the verbatim span of its source event (W8 fix).

    Quotes are matched on normalized text; citations must be exact substrings.
    A quote that cannot be mapped is left unchanged (the verifier already
    proved its normalized form occurs in the event).
    """

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("event_id"), str) and isinstance(node.get("quote"), str):
                raw = raw_by_event.get(node["event_id"])
                if raw is not None and node["quote"] not in raw:
                    exact = verbatim_span(raw, node["quote"])
                    if exact:
                        node = {**node, "quote": exact}
            return {key: walk(value) for key, value in node.items()}
        if isinstance(node, list):
            return [walk(item) for item in node]
        return node

    return DealState.model_validate(walk(state.model_dump(mode="json")))


def state_hash(state: DealState) -> str:
    payload = state.model_dump(mode="json", exclude={"reconstructed_at", "state_hash"})
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Ledger construction
# ---------------------------------------------------------------------------


def _claim_id(deal_id: str, draft: ClaimDraft) -> str:
    raw = "|".join(
        [
            deal_id,
            draft.event_id or "record",
            draft.subject,
            draft.predicate,
            repr(draft.value),
            draft.party or "",
            draft.modality,
        ]
    )
    return "clm_" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


class _LedgerBuilder:
    def __init__(
        self, deal_id: str, events: dict[str, Event], profiles: dict[str, SourceProfile]
    ) -> None:
        self.deal_id = deal_id
        self.events = events
        self.profiles = profiles
        self.entries: list[LedgerEntry] = []
        self._by_id: dict[str, LedgerEntry] = {}

    def add(self, draft: ClaimDraft, *, verified_support: bool) -> None:
        profile = self.profiles.get(draft.event_id) if draft.event_id else None
        event = self.events.get(draft.event_id) if draft.event_id else None
        level, reason = assess_authority(
            draft.subject, draft.predicate, draft.modality, profile, draft.party
        )
        if draft.extractor == "llm" and level > AuthorityLevel.SECONDARY:
            level, reason = AuthorityLevel.SECONDARY, f"LLM-extracted; {reason}"
        confidence = CONFIDENCE_BY_AUTHORITY[level]
        if not verified_support:
            confidence = min(confidence, 0.45)
        claim_id = _claim_id(self.deal_id, draft)
        evidence_item = (
            (draft.event_id, draft.quote or "", draft.supports, draft.rationale)
            if draft.event_id
            else None
        )

        if claim_id in self._by_id:  # identical claim from another sentence of the same event
            existing = self._by_id[claim_id]
            if evidence_item and evidence_item not in existing.evidence:
                existing.evidence.append(evidence_item)
            return

        entry = LedgerEntry(
            claim_id=claim_id,
            draft=draft,
            occurred_at=event.occurred_at if event else None,
            profile=profile,
            authority_level=level,
            authority_reason=reason,
            status=ClaimStatus.VERIFIED,
            confidence=confidence,
            evidence=[evidence_item] if evidence_item else [],
        )
        if not verified_support:
            entry.notes.append("quote does not clearly state the value; treated as inferred")

        if draft.subject != "security" and draft.extractor != "record" and self._revise(entry):
            return
        self.entries.append(entry)
        self._by_id[claim_id] = entry

    def _revise(self, new: LedgerEntry) -> bool:
        """Apply same-party revision. Returns True when ``new`` was merged away."""
        for old in self.entries:
            if not old.active or old.key != new.key or old.party != new.party:
                continue
            if old.draft.extractor == "record":
                continue
            if old.draft.event_id == new.draft.event_id and repr(old.draft.value) != repr(
                new.draft.value
            ):
                continue  # alternatives offered in the same message are both kept
            same_value = repr(old.draft.value) == repr(new.draft.value)
            if new.key in _MULTI_VALUED_KEYS and not same_value:
                continue  # a second rival obligation or carve-out adds to the set
            if new.modality == RETRACTED:
                if same_value or old.modality in (PROPOSED, HEARSAY):
                    _close(old, new, "retracted by the same party")
                continue
            if same_value and old.modality == new.modality:
                for item in new.evidence:
                    if item not in old.evidence:
                        old.evidence.append(item)
                if new.authority_level > old.authority_level:
                    old.authority_level = new.authority_level
                    old.authority_reason = new.authority_reason
                    old.confidence = max(old.confidence, new.confidence)
                return True
            if _may_supersede(old, new):
                _close(old, new, "revised by the same party")
            else:
                new.notes.append(
                    "a newer statement from the same party does not displace an earlier "
                    f"{str(old.modality).replace('_', ' ')} position "
                    f"({old.authority_level.name.lower().replace('_', ' ')} authority)"
                )
        return False


def _may_supersede(old: LedgerEntry, new: LedgerEntry) -> bool:
    """Whether a party's newer statement replaces its older one on the same fact."""
    if new.modality == HEARSAY and old.modality != HEARSAY:
        return False  # a relay never replaces a direct statement
    if (
        old.authority_level == AuthorityLevel.EXECUTED
        and new.authority_level < AuthorityLevel.EXECUTED
    ):
        return False  # only another executed instrument amends an executed one
    if old.modality == AGREED and (
        new.modality in (PROPOSED, HEARSAY) or new.authority_level == AuthorityLevel.NONE
    ):
        return False  # a proposal or unsigned draft never replaces an accepted term
    # Different sources keep their own positions; contradictions surface as conflicts.
    return not (old.subrole != new.subrole and old.profile is not None and new.profile is not None)


def _close(old: LedgerEntry, new: LedgerEntry, why: str) -> None:
    old.valid_to = new.occurred_at
    old.superseded_by = new.claim_id
    old.notes.append(why)


# ---------------------------------------------------------------------------
# Conflicts and statuses
# ---------------------------------------------------------------------------


@dataclass
class _Conflict:
    conflict: ClaimConflict
    resolved: bool
    winner: str | None = None


def _position(entry: LedgerEntry) -> tuple[str, str] | None:
    if entry.modality == RETRACTED:
        return None
    polarity = "neg" if entry.modality == REJECTED else "pos"
    return (polarity, repr(entry.draft.value))


# Subjects whose values are negotiated positions; other subjects (process notes,
# observations) are not "conflicts" when two parties describe them differently.
_NEGOTIATED_SUBJECTS = frozenset(
    {
        "usage_rights",
        "exclusivity",
        "whitelisting",
        "legal",
        "deliverables",
        "payment",
        "compliance",
        "budget",
    }
)


_MODALITY_PHRASE = {
    "proposed": "proposes",
    "agreed": "has agreed to",
    "rejected": "rejects",
    "stated_fact": "states",
    "conditional": "is conditionally open to",
    "hearsay": "reports",
    "retracted": "withdrew",
    "unknown": "has no confirmed position on",
}


def _stance(modality: str) -> str:
    """A claim modality as a commercial verb, never an enum token."""

    return _MODALITY_PHRASE.get(str(modality), str(modality).replace("_", " "))


def _term(subject: str, predicate: str) -> str:
    return f"{subject.replace('_', ' ')} {predicate.replace('_', ' ')}".strip()


def _value_text(predicate: str, value: object) -> str:
    """A claim value in ordinary language: no Python repr, no raw booleans."""

    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (int, float)):
        number = f"{value:,.0f}" if float(value).is_integer() else f"{value:,}"
        return f"${number}" if "cents" in predicate else number
    if value is None:
        return "unknown"
    return str(value).replace("_", " ")


def _conflict_summary(key: tuple[str, str], a: LedgerEntry, b: LedgerEntry) -> str:
    """One readable sentence for two disagreeing positions on the same term.

    When both state the same value, the disagreement is about stance, so the
    value is not repeated (it would read as "proposed True vs rejected True").
    """

    subject, predicate = key
    term = _term(subject, predicate)
    if repr(a.draft.value) == repr(b.draft.value):
        return (
            f"{a.party} {_stance(a.modality)} {term}; "
            f"{b.party} {_stance(b.modality)} the same terms"
        )
    return (
        f"{a.party} {_stance(a.modality)} {term} ({_value_text(predicate, a.draft.value)}); "
        f"{b.party} {_stance(b.modality)} {term} ({_value_text(predicate, b.draft.value)})"
    )


def _detect_conflicts(ledger: list[LedgerEntry]) -> list[_Conflict]:
    by_key: dict[tuple[str, str], list[LedgerEntry]] = {}
    for entry in ledger:
        if entry.draft.subject not in _NEGOTIATED_SUBJECTS:
            continue
        by_key.setdefault(entry.key, []).append(entry)

    out: list[_Conflict] = []
    for key in sorted(by_key):
        entries = by_key[key]
        field_name = f"{key[0]}.{key[1]}"
        active = [e for e in entries if e.active and _position(e) is not None]
        # Latest active position per party.
        latest: dict[str, LedgerEntry] = {}
        for e in active:
            latest[e.party or "unknown"] = e
        brand = latest.get("brand")
        talent = [latest[p] for p in _TALENT if p in latest]
        for t in talent:
            if brand is None:
                continue
            if _position(brand) != _position(t):
                out.append(
                    _Conflict(
                        ClaimConflict(
                            field=field_name,
                            claim_ids=[brand.claim_id, t.claim_id],
                            summary=_conflict_summary(key, brand, t),
                            resolution=None,
                        ),
                        resolved=False,
                    )
                )
        # Within the brand: sub-roles or modalities that disagree (policy contradictions,
        # proposal vs accepted term, unsigned draft vs agreed term).
        brand_active = [e for e in active if e.party == "brand"]
        for i, a in enumerate(brand_active):
            for b in brand_active[i + 1 :]:
                if repr(a.draft.value) == repr(b.draft.value):
                    continue
                if (
                    a.subrole == b.subrole
                    and not (AGREED in (a.modality, b.modality))
                    and not (
                        a.profile and b.profile and a.profile.is_contract != b.profile.is_contract
                    )
                ):
                    continue
                winner = _authority_winner(a, b)
                resolution = None
                if winner is not None:
                    resolution = (
                        f"the {winner.subrole.replace('_', ' ')} position is binding; "
                        "the other brand source is not"
                    )
                out.append(
                    _Conflict(
                        ClaimConflict(
                            field=field_name,
                            claim_ids=[a.claim_id, b.claim_id],
                            summary=(
                                "brand sources disagree: "
                                f"{a.subrole.replace('_', ' ')} {_stance(a.modality)} "
                                f"{_term(*key)} ({_value_text(key[1], a.draft.value)}); "
                                f"{b.subrole.replace('_', ' ')} {_stance(b.modality)} "
                                f"{_term(*key)} ({_value_text(key[1], b.draft.value)})"
                            ),
                            resolution=resolution,
                        ),
                        resolved=winner is not None,
                        winner=winner.claim_id if winner is not None else None,
                    )
                )
        # Historical disagreement that has since converged.
        if brand is not None and talent and all(_position(brand) == _position(t) for t in talent):
            history = [e for e in entries if not e.active and _position(e) is not None]
            disagreed = [e for e in history if _position(e) != _position(brand)]
            if disagreed:
                ids = [disagreed[-1].claim_id, brand.claim_id]
                out.append(
                    _Conflict(
                        ClaimConflict(
                            field=field_name,
                            claim_ids=ids,
                            summary=f"earlier disagreement on {field_name}",
                            resolution=(
                                "both sides now agree on "
                                f"{_term(*key)} ({_value_text(key[1], brand.draft.value)})"
                            ),
                        ),
                        resolved=True,
                    )
                )
    return out


# ---------------------------------------------------------------------------
# Requirement satisfaction (factual revision that resolves a blocker)
# ---------------------------------------------------------------------------


def _dollars(cents: int) -> str:
    return f"${cents / 100:,.0f}"


def _int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _before(entry: LedgerEntry, moment: datetime | None) -> bool:
    if moment is None or entry.occurred_at is None:
        return True
    return entry.occurred_at <= moment


def _record_value(ledger: list[LedgerEntry], subject: str, predicate: str) -> object:
    for entry in ledger:
        if entry.draft.extractor == "record" and entry.key == (subject, predicate):
            return entry.draft.value
    return None


def _talent_money_requirement(
    ledger: list[LedgerEntry], until: datetime | None
) -> tuple[int | None, bool]:
    """The all-in amount the talent side said it needs, and whether usage is priced in.

    Candidates: every talent ask; floor + usage fee; and ask + usage fee when both
    were stated in the same message (an add-on, as in "$2,800 ... +$750").  The
    requirement is the largest candidate, so a brand number only satisfies it when
    it meets every stated condition.
    """

    talent = [
        e
        for e in ledger
        if e.active
        and e.party in _TALENT
        and e.draft.extractor != "record"
        and e.modality != REJECTED
        and _before(e, until)
    ]
    asks = [e for e in talent if e.key == ("compensation", "ask_cents") and _int(e.draft.value)]
    fees = [e for e in talent if e.key == ("usage_rights", "fee_ask_cents") and _int(e.draft.value)]
    floors = [_int(e.draft.value) for e in talent if e.key == ("compensation", "floor_cents")]
    record_floor = _int(_record_value(ledger, "creator_profile", "rate_floor_cents"))
    floor = max([f for f in (*floors, record_floor) if f is not None], default=None)
    fee = max((_int(e.draft.value) or 0 for e in fees), default=None)

    candidates: list[int] = []
    for ask in asks:
        amount = _int(ask.draft.value) or 0
        same_message_fee = [
            _int(f.draft.value) or 0 for f in fees if f.draft.event_id == ask.draft.event_id
        ]
        candidates.append(amount + max(same_message_fee) if same_message_fee else amount)
    if floor is not None:
        candidates.append(floor + (fee or 0))
    if not candidates:
        return None, False
    return max(candidates), fee is not None


def _cap(ledger: list[LedgerEntry], until: datetime | None) -> int | None:
    caps = [
        _int(e.draft.value)
        for e in ledger
        if e.active
        and e.party in _TALENT
        and e.key == ("exclusivity", "max_acceptable_days")
        and _before(e, until)
    ]
    pref = _int(_record_value(ledger, "creator_preference", "max_exclusivity_days"))
    known = [c for c in (*caps, pref) if c is not None]
    return min(known) if known else None


def _rivals_covered(ledger: list[LedgerEntry], grant: LedgerEntry) -> bool:
    """Whether a brand carve-out covers every rival obligation on record.

    Named carve-outs must name each rival; an unnamed carve-out only covers a
    single known rival (with several rivals it is ambiguous, so it covers none).
    """

    rivals = [
        str(e.draft.value)
        for e in ledger
        if e.active and e.key == ("exclusivity", "active_rival_conflict") and e.draft.value
    ]
    if not rivals:
        return True
    named = [
        str(e.draft.value).lower()
        for e in ledger
        if e.active and e.party == "brand" and e.key == ("exclusivity", "carveout_for")
    ]
    if named:
        return all(any(r.lower() in n or n in r.lower() for n in named) for r in rivals)
    return len(set(rivals)) == 1


_CONDITIONAL_RE = re.compile(
    r"(unless|only if|\bneed\w*\s+\+?\$|\+\s?\$|uplift|minimum|at least|priced|"
    r"if (?:you|they|the brand)|would need)",
    re.IGNORECASE,
)


def _conditional(entry: LedgerEntry) -> bool:
    """A talent rejection stated with a price or condition ("unless", "+$2,100")."""

    return bool(_CONDITIONAL_RE.search(entry.draft.quote or ""))


def _resolve_satisfied_requirements(ledger: list[LedgerEntry]) -> list[_Conflict]:
    """Close talent objections that a later authoritative brand position satisfies.

    A creator-side rejection is a position about the terms on the table when it
    was made.  When the brand later agrees to terms that meet every condition the
    creator side stated (price incl. usage uplift, exclusivity cap, named rival
    carve-outs), the rejection no longer describes a live disagreement.  It stays
    in the ledger as history (``valid_to`` is set, nothing is deleted) and a
    resolved conflict records why.  Stale brand terms the agreed offer replaces
    (an earlier hard ceiling below it, an earlier "usage bundled at $0") are
    closed the same way.  Nothing here grants consent: creator sign-off remains a
    separate gate.
    """

    resolved: list[_Conflict] = []

    def close(entries: list[LedgerEntry], by: LedgerEntry, why: str, field_name: str) -> None:
        live = [e for e in entries if e.active]
        if not live:
            return
        for e in live:
            _close(e, by, f"requirement satisfied: {why}")
        resolved.append(
            _Conflict(
                ClaimConflict(
                    field=field_name,
                    claim_ids=[*(e.claim_id for e in live), by.claim_id],
                    summary=f"earlier creator-side condition on {field_name}",
                    resolution=f"requirement satisfied: {why}",
                ),
                resolved=True,
            )
        )

    def latest_brand(key: tuple[str, str], modality: str | None = AGREED) -> LedgerEntry | None:
        found = [
            e
            for e in ledger
            if e.active
            and e.party == "brand"
            and e.key == key
            and (modality is None or e.modality == modality)
        ]
        return found[-1] if found else None

    def talent(
        key: tuple[str, str], *, rejected: bool | None = None, until=None
    ) -> list[LedgerEntry]:
        return [
            e
            for e in ledger
            if e.active
            and e.party in _TALENT
            and e.draft.extractor != "record"
            and e.key == key
            and (rejected is None or (e.modality == REJECTED) == rejected)
            and _before(e, until)
        ]

    # -- money ------------------------------------------------------------
    offer = latest_brand(("budget", "cents"))
    money_met = False
    usage_priced = False
    if offer is not None and _int(offer.draft.value) is not None:
        total = _int(offer.draft.value) or 0
        newer_brand_amount = [
            e
            for e in ledger
            if e.active
            and e.party == "brand"
            and e.key == ("budget", "cents")
            and e.occurred_at is not None
            and offer.occurred_at is not None
            and e.occurred_at > offer.occurred_at
        ]
        required, priced = _talent_money_requirement(ledger, offer.occurred_at)
        if required is not None and total >= required and not newer_brand_amount:
            money_met = True
            usage_priced = priced
            amount = _dollars(total)
            close(
                [
                    e
                    for e in talent(("budget", "cents"), rejected=True, until=offer.occurred_at)
                    if (_int(e.draft.value) or 0) < total
                ]
                + talent(("compensation", "offer_below_floor"), until=offer.occurred_at),
                offer,
                f"brand agreed {amount}, meeting the creator-side requirement "
                f"({_dollars(required)})",
                "budget.cents",
            )
            close(
                [
                    e
                    for e in ledger
                    if e.active
                    and e.party == "brand"
                    and e.key == ("budget", "hard_ceiling_cents")
                    and (_int(e.draft.value) or 0) < total
                    and _before(e, offer.occurred_at)
                    and e is not offer
                ],
                offer,
                f"a later approved budget of {amount} supersedes the earlier ceiling",
                "budget.hard_ceiling_cents",
            )
            if usage_priced:
                close(
                    [
                        e
                        for e in ledger
                        if e.active
                        and e.key == ("usage_rights", "compensation_cents")
                        and e.draft.value == 0
                        and _before(e, offer.occurred_at)
                    ],
                    offer,
                    f"the agreed {amount} covers the creator-side usage fee, so usage is paid",
                    "usage_rights.compensation_cents",
                )

    # -- perpetual / usage scope -------------------------------------------
    perpetual = latest_brand(("usage_rights", "perpetual"))
    perpetual_rejections = talent(("usage_rights", "perpetual"), rejected=True)
    if perpetual is not None and perpetual.draft.value is True and perpetual_rejections:
        priced_path = any(_conditional(e) for e in perpetual_rejections) or bool(
            [e for e in talent(("usage_rights", "perpetual"), rejected=False) if e.draft.value]
        )
        hard_no = _record_value(ledger, "creator_preference", "allow_perpetual_usage") is False
        if money_met and usage_priced and priced_path and not hard_no:
            close(
                perpetual_rejections
                + [
                    e
                    for e in talent(("usage_rights", "objection"), rejected=True)
                    if _before(e, perpetual.occurred_at)
                ],
                perpetual,
                "the creator side priced perpetual usage and the brand's agreed total meets it",
                "usage_rights.perpetual",
            )
    paid_media = latest_brand(("usage_rights", "paid_media"))
    paid_media_rejections = talent(("usage_rights", "paid_media"), rejected=True)
    if paid_media is not None and paid_media.draft.value is True and paid_media_rejections:
        priced_paid = any(_conditional(e) for e in paid_media_rejections)
        hard_no_paid = _record_value(ledger, "creator_preference", "allow_paid_media") is False
        if money_met and usage_priced and priced_paid and not hard_no_paid:
            close(
                paid_media_rejections,
                paid_media,
                "the creator side priced paid-media usage and the brand's agreed total meets it",
                "usage_rights.paid_media",
            )

    # -- exclusivity --------------------------------------------------------
    duration = latest_brand(("exclusivity", "duration_days"))
    excl_rejections = talent(("exclusivity", "duration_days"), rejected=True)
    if duration is not None and _int(duration.draft.value) is not None:
        days = _int(duration.draft.value) or 0
        cap = _cap(ledger, duration.occurred_at)
        grant = latest_brand(("exclusivity", "carveout_granted"))
        rivals = [
            e for e in ledger if e.active and e.key == ("exclusivity", "active_rival_conflict")
        ]
        covered = not rivals or (
            grant is not None and grant.draft.value is True and _rivals_covered(ledger, grant)
        )
        requested = talent(("exclusivity", "carveout_requested"))
        if cap is not None and days <= cap and covered:
            close(
                [e for e in excl_rejections if _before(e, duration.occurred_at)]
                + [
                    e
                    for e in talent(("exclusivity", "objection"), rejected=True)
                    if _before(e, duration.occurred_at)
                ]
                + ([e for e in requested if grant is not None] if rivals else []),
                duration,
                f"brand agreed {days}-day exclusivity within the creator's {cap}-day cap"
                + (" with a carve-out for every rival obligation" if rivals else ""),
                "exclusivity.duration_days",
            )
    return resolved


def _authority_winner(a: LedgerEntry, b: LedgerEntry) -> LedgerEntry | None:
    """Pick the binding claim between two brand sources, or None if genuinely unresolved."""
    executed = [e for e in (a, b) if e.authority_level == AuthorityLevel.EXECUTED]
    if len(executed) == 1:
        return executed[0]
    agreed = [e for e in (a, b) if e.modality == AGREED]
    if len(agreed) == 1:
        other = b if agreed[0] is a else a
        if other.authority_level > agreed[0].authority_level:
            return None  # an accepted term contradicted by a higher-authority source: unresolved
        return agreed[0]
    if a.authority_level != b.authority_level:
        return a if a.authority_level > b.authority_level else b
    return None


def _assign_statuses(ledger: list[LedgerEntry], conflicts: list[_Conflict]) -> None:
    conflicting = {cid for c in conflicts if not c.resolved for cid in c.conflict.claim_ids}
    outranked = set()
    for c in conflicts:
        if c.resolved and c.winner:
            outranked.update(cid for cid in c.conflict.claim_ids if cid != c.winner)
    for entry in ledger:
        if entry.draft.extractor == "record":
            entry.status = ClaimStatus.VERIFIED
        elif (
            entry.authority_level <= AuthorityLevel.HEARSAY
            or any("inferred" in n for n in entry.notes)
            or entry.draft.extractor == "llm"
        ):
            entry.status = ClaimStatus.INFERRED
        elif entry.claim_id in conflicting:
            entry.status = ClaimStatus.CONFLICTING
        elif entry.claim_id in outranked:
            entry.status = ClaimStatus.INFERRED
        else:
            entry.status = ClaimStatus.VERIFIED
        if entry.claim_id in conflicting and entry.status is not ClaimStatus.CONFLICTING:
            entry.notes.append("party to an unresolved conflict")


# ---------------------------------------------------------------------------
# Projection to contracts
# ---------------------------------------------------------------------------


def authority_label(entry: LedgerEntry) -> str:
    if entry.draft.extractor == "record":
        return f"record|record|record: {entry.authority_reason}"
    channel = entry.profile.channel if entry.profile else "record"
    return (
        f"{entry.authority_level.name.lower()}|{entry.subrole}|{channel}: {entry.authority_reason}"
    )


def parse_authority(label: str | None) -> tuple[str, str]:
    """Inverse of ``authority_label``: (level, subrole)."""
    if not label or "|" not in label.split(":", 1)[0]:
        return ("unknown", "unknown")
    parts = label.split(":", 1)[0].split("|")
    return (parts[0], parts[1])


def parse_channel(label: str | None) -> str:
    """Channel (email, contract, call_note, note, payment, system, record) from an authority label."""
    if not label:
        return "unknown"
    parts = label.split(":", 1)[0].split("|")
    return parts[2] if len(parts) > 2 else "unknown"


_EXTRACTOR_NOTE = {
    "llm": "read by the model from the message text",
    "record": "taken from the structured record",
    "rules": "read by the deterministic rules",
}


def _to_claim(deal_id: str, entry: LedgerEntry) -> Claim:
    evidence = [
        EvidenceRef(event_id=ev, quote=quote, supports=supports, rationale=why or None)
        for ev, quote, supports, why in entry.evidence
        if quote
    ]
    note_bits = [_EXTRACTOR_NOTE.get(entry.draft.extractor, "read from the record")]
    if entry.superseded_by:
        note_bits.append("superseded by a later statement from the same party")
    note_bits.extend(entry.notes)
    return compat.make_claim(
        modality=entry.modality,
        party=entry.party,
        id=entry.claim_id,
        deal_id=deal_id,
        subject=entry.draft.subject,
        predicate=entry.draft.predicate,
        value=entry.draft.value,
        status=entry.status,
        confidence=round(entry.confidence, 3),
        evidence=evidence,
        authority=authority_label(entry),
        valid_from=entry.occurred_at,
        valid_to=entry.valid_to,
        note="; ".join(note_bits),
    )


# ---------------------------------------------------------------------------
# Derived state
# ---------------------------------------------------------------------------


def _active(
    ledger: list[LedgerEntry], subject: str, predicate: str | None = None
) -> list[LedgerEntry]:
    return [
        e
        for e in ledger
        if e.active
        and e.draft.subject == subject
        and (predicate is None or e.draft.predicate == predicate)
    ]


def _derive_status(ledger: list[LedgerEntry], conflicts: list[_Conflict]) -> DealStatus:
    for e in _active(ledger, "deal_outcome"):
        if e.modality == REJECTED and e.authority_level >= AuthorityLevel.GOVERNING:
            return DealStatus.LOST
    if _active(ledger, "activity", "silence_hours") or any(not c.resolved for c in conflicts):
        return DealStatus.STALLED
    return DealStatus.ACTIVE


def _value_cents(ledger: list[LedgerEntry], bundle: DealBundle) -> int | None:
    budgets = [
        e
        for e in _active(ledger, "budget", "cents")
        if e.party == "brand" and e.modality != REJECTED
    ]
    agreed = [e for e in budgets if e.modality == AGREED]
    pick = (agreed or budgets)[-1] if (agreed or budgets) else None
    if pick is not None and isinstance(pick.draft.value, int):
        return pick.draft.value
    return bundle.deal.value_cents


def _ev(entry: LedgerEntry) -> list[EvidenceRef]:
    return [
        EvidenceRef(event_id=ev, quote=quote, supports=supports, rationale=why or None)
        for ev, quote, supports, why in entry.evidence[:2]
        if quote
    ]


def _waiting_on(ledger: list[LedgerEntry]) -> list[WaitingOn]:
    out: list[WaitingOn] = []
    for e in _active(ledger, "activity", "silent_party"):
        try:
            party = PartyRole(str(e.draft.value))
        except ValueError:
            continue
        out.append(WaitingOn(party=party, reason="no reply logged", since=e.occurred_at))
    for e in _active(ledger, "approval", "owner"):
        out.append(
            WaitingOn(
                party=PartyRole.BRAND,
                reason=f"internal approval by {e.draft.value}",
                since=e.occurred_at,
            )
        )
    for e in _active(ledger, "information", "requested"):
        out.append(
            WaitingOn(
                party=PartyRole.BRAND, reason="answer to an open question", since=e.occurred_at
            )
        )
    seen: set[tuple[str, str]] = set()
    unique = []
    for w in out:
        if (w.party.value, w.reason) in seen:
            continue
        seen.add((w.party.value, w.reason))
        unique.append(w)
    return unique


_DEP_KIND = {
    "finance": DependencyKind.BUDGET_APPROVAL,
    "budget": DependencyKind.BUDGET_APPROVAL,
    "legal": DependencyKind.LEGAL_REVIEW,
    "compliance": DependencyKind.LEGAL_REVIEW,
}


def _dependencies(deal_id: str, ledger: list[LedgerEntry]) -> list[Dependency]:
    out: list[Dependency] = []
    for e in _active(ledger, "approval", "owner"):
        owner = str(e.draft.value).lower()
        kind = next((k for word, k in _DEP_KIND.items() if word in owner), DependencyKind.OTHER)
        out.append(
            Dependency(
                id=f"dep_{e.claim_id[4:]}",
                deal_id=deal_id,
                kind=kind,
                owner=PartyRole.BRAND,
                status=DependencyStatus.IN_PROGRESS,
                summary=f"pending internal approval: {e.draft.value}",
                evidence=_ev(e),
            )
        )
    for e in ledger:
        if not e.active:
            continue
        blocking_procurement = e.draft.subject == "procurement" and (
            (e.draft.value is False and e.draft.predicate != "coi_required")
            or (e.draft.predicate == "coi_required" and e.draft.value is True)
        )
        if blocking_procurement:
            out.append(
                Dependency(
                    id=f"dep_{e.claim_id[4:]}",
                    deal_id=deal_id,
                    kind=DependencyKind.PAYMENT,
                    owner=PartyRole.BRAND if e.party == "brand" else PartyRole.MANAGER,
                    status=DependencyStatus.OPEN,
                    summary=f"payment prerequisite outstanding: procurement.{e.draft.predicate}",
                    evidence=_ev(e),
                )
            )
        elif (
            e.draft.subject == "legal"
            and e.draft.value is True
            and e.modality in (PROPOSED, AGREED)
        ):
            out.append(
                Dependency(
                    id=f"dep_{e.claim_id[4:]}",
                    deal_id=deal_id,
                    kind=DependencyKind.CONTRACT_REVIEW,
                    owner=PartyRole.BRAND,
                    status=DependencyStatus.OPEN,
                    summary=f"contract clause needs review: {e.draft.predicate}",
                    evidence=_ev(e),
                )
            )
    return out


def _commitments(deal_id: str, ledger: list[LedgerEntry], horizon: datetime) -> list[Commitment]:
    out: list[Commitment] = []
    for subject, predicate, label in (
        ("sla", "expected_reply_date", "reply by"),
        ("schedule", "next_trigger_date", "reconnect on"),
        ("information", "promised", "send promised information"),
    ):
        for e in _active(ledger, subject, predicate):
            due = None
            if isinstance(e.draft.value, str) and e.occurred_at is not None:
                found = find_dates(e.draft.value, e.occurred_at)
                if found:
                    due = datetime.combine(
                        found[0].value, datetime.min.time(), tzinfo=e.occurred_at.tzinfo
                    )
                else:
                    try:
                        due = datetime.fromisoformat(e.draft.value)
                        if due.tzinfo is None:
                            due = due.replace(tzinfo=e.occurred_at.tzinfo)
                    except ValueError:
                        due = None
            status = CommitmentStatus.OPEN
            if due is not None and due < horizon:
                status = CommitmentStatus.MISSED
            try:
                party = PartyRole(e.party or "brand")
            except ValueError:
                party = PartyRole.BRAND
            out.append(
                Commitment(
                    id=f"cmt_{e.claim_id[4:]}",
                    deal_id=deal_id,
                    party=party,
                    description=f"{label} {e.draft.value}"
                    if label != "send promised information"
                    else label,
                    due_at=due,
                    status=status,
                    evidence=_ev(e),
                )
            )
    # A stated review SLA ("usually takes 5 business days") is a dated
    # commitment: it falls due N business days after the message stating it.
    for subject, predicate in (("sla", "business_days"), ("approval", "sla_business_days")):
        for e in _active(ledger, subject, predicate):
            days = e.draft.value
            if not isinstance(days, int) or isinstance(days, bool) or days <= 0:
                continue
            if e.occurred_at is None or any(c.id == f"cmt_{e.claim_id[4:]}" for c in out):
                continue
            due_day = add_business_days(e.occurred_at.date(), days)
            due = datetime.combine(due_day, datetime.min.time(), tzinfo=e.occurred_at.tzinfo)
            if any(c.due_at == due for c in out):
                continue
            out.append(
                Commitment(
                    id=f"cmt_{e.claim_id[4:]}",
                    deal_id=deal_id,
                    party=PartyRole.BRAND,
                    description=f"review window of {days} business days ends {due_day.isoformat()}",
                    due_at=due,
                    status=CommitmentStatus.MISSED if due < horizon else CommitmentStatus.OPEN,
                    evidence=_ev(e),
                )
            )
    return out


_STOP = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "to",
    "for",
    "of",
    "on",
    "in",
    "is",
    "are",
    "we",
    "you",
    "can",
    "do",
    "what",
    "which",
    "when",
    "your",
    "our",
    "this",
    "that",
    "with",
    "be",
    "it",
    "have",
    "any",
    "please",
}


def _keywords(text: str) -> set[str]:
    import re

    return {w for w in re.findall(r"[a-z][a-z0-9-]{3,}", text.lower()) if w not in _STOP}


_TIMING_QUESTION_RE = re.compile(
    r"\b(timeline|timing|when\b|what date|which date|how long|eta\b|turnaround|by when)",
    re.IGNORECASE,
)
_TIMING_ANSWERS = (
    ("sla", "expected_reply_date"),
    ("sla", "business_days"),
    ("approval", "sla_business_days"),
    ("schedule", "next_trigger_date"),
)


def _unknowns(
    ledger: list[LedgerEntry],
    events: list[Event],
    profiles: dict[str, SourceProfile],
    rejected: list[RejectedClaim],
) -> list[str]:
    out: list[str] = []
    times = {e.id: e.occurred_at for e in events}
    # Events that state a dated commitment (a reply date, a review window, a
    # scheduled decision) answer a question that asked *when*.
    dated_events = {
        e.draft.event_id
        for subject, predicate in _TIMING_ANSWERS
        for e in _active(ledger, subject, predicate)
    }
    for q in _active(ledger, "information", "requested"):
        asked_at = q.occurred_at
        keys = _keywords(q.draft.quote or "")
        asks_timing = bool(_TIMING_QUESTION_RE.search(q.draft.quote or ""))
        answered = False
        for event in events:
            if asked_at is None or event.occurred_at <= asked_at:
                continue
            prof = profiles[event.id]
            if side_of(prof.party.value if prof.party else None) == side_of(q.party):
                continue
            if prof.party is PartyRole.SYSTEM:
                continue
            if len(keys & _keywords(event.raw_text)) >= 2 or (
                asks_timing and event.id in dated_events
            ):
                answered = True
                break
        if not answered:
            out.append(f"unanswered question ({q.draft.event_id}): {(q.draft.quote or '')[:140]}")
    for p in _active(ledger, "pause", "unexplained"):
        out.append(f"reason for the pause is not stated ({p.draft.event_id})")
    for e in _active(ledger, "information", "scope_missing"):
        out.append(f"deliverable scope not specified ({e.draft.event_id})")
    hearsay_keys = {e.key for e in ledger if e.active and e.modality == HEARSAY}
    direct_keys = {e.key for e in ledger if e.active and e.modality != HEARSAY}
    for key in sorted(hearsay_keys - direct_keys):
        out.append(f"{key[0]}.{key[1]} is known only second-hand (hearsay)")
    if any(
        e.draft.subject == "security" and e.draft.predicate == "embedded_instruction"
        for e in ledger
    ):
        out.append(
            "some event text contained instruction-like content; it was quarantined and ignored"
        )
    unsupported_llm = sum(1 for r in rejected if r.draft.extractor == "llm")
    if unsupported_llm:
        out.append(
            f"{unsupported_llm} model-proposed claim(s) failed evidence verification and were discarded"
        )
    _ = times
    return out


def _state_confidence(ledger: list[LedgerEntry]) -> float:
    active = [
        e for e in ledger if e.active and e.draft.subject not in ("security", "creator_preference")
    ]
    if not active:
        return 0.3
    mean = sum(e.confidence for e in active) / len(active)
    return round(max(0.0, min(1.0, mean)), 3)
