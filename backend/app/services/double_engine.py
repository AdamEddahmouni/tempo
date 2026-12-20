"""Deterministic rules-only engine double (W5-owned, clearly labelled).

This is **not** W1's intelligence and **not** W2's ranking.  It exists so the
W5 API, persistence and frontend integration are runnable and testable before
those workstreams land.  Every decision it produces is marked
``engine_mode=rules_only`` with an explicit degraded reason, and the API never
presents it as full adaptive intelligence.

It implements the W0 ``DealIntelligenceEngine`` protocol using only contract
types.  When W1/W2 are available, ``ADI_ENGINE=external`` plus a factory spec
replaces it without changing the API or the repository.
"""

from __future__ import annotations

import hashlib
import re
import uuid
from collections import defaultdict
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from itertools import pairwise
from typing import Protocol

from app.canonical import canonical_json, state_content_hash
from app.domain.context import (
    Brand,
    Claim,
    ClaimConflict,
    ClaimModality,
    ClaimStatus,
    Commitment,
    CommitmentStatus,
    Creator,
    Deal,
    DealState,
    Dependency,
    DependencyKind,
    DependencyStatus,
    Event,
    EvidenceRef,
    PartyRole,
    WaitingOn,
)
from app.domain.intelligence import (
    ActionCandidate,
    ActionScore,
    ActionType,
    ApprovalTier,
    BlockerCode,
    BlockerHypothesis,
    CandidateSource,
    CausalRole,
    ChangeTrigger,
    ConstraintCheck,
    ConstraintSeverity,
    Decision,
    DecisionDiff,
    DecisionExplanation,
    DecisionFeedback,
    DecisionOptions,
    DecisionStatus,
    DiagnosisResult,
    DiagnosisStatus,
    EffortLevel,
    EngineMode,
    FeedbackReason,
    FeedbackVerdict,
    ObjectiveWeights,
    PreferenceScope,
    PreferenceSnapshot,
    PreferenceUpdate,
    RankingResult,
    RejectedAction,
    ScoreComponent,
)
from app.store.repository import utc_now

DEGRADED_REASON = (
    "W1/W2 intelligence is not integrated in this build; the W5 deterministic "
    "rules-only engine double produced this decision. It is not the adaptive engine."
)

DEFAULT_WEIGHTS = ObjectiveWeights(
    expected_progress=0.30,
    revenue_impact=0.20,
    relationship_risk=0.15,
    time_to_effect=0.10,
    evidence_confidence=0.15,
    preference_fit=0.10,
)


class DealReader(Protocol):
    """Minimal read surface the double needs; ``DatabaseReader`` implements it."""

    def get_deal(self, deal_id: str) -> Deal | None: ...
    def get_deal_with_parties(self, deal_id: str) -> tuple[Deal, Creator, Brand] | None: ...
    def list_events(self, deal_id: str) -> list[Event]: ...
    def latest_preference_snapshot(self) -> PreferenceSnapshot | None: ...
    def latest_decision(self, deal_id: str) -> Decision | None: ...


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_MONEY = re.compile(r"\$\s?([0-9][0-9,]*(?:\.[0-9]{1,2})?)")
_DAYS = re.compile(r"(\d{1,3})\s*(?:-|\s)?\s*days?", re.IGNORECASE)
_NEGATIVE = (
    "not ",
    "n't",
    "no ",
    "never",
    "won't",
    "cannot",
    "can't",
    "refuse",
    "uncomfortable",
    "blocks",
    "blocked",
)


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_SPLIT.split(text) if part.strip()]


def _money_cents(text: str) -> int | None:
    match = _MONEY.search(text)
    if not match:
        return None
    raw = match.group(1).replace(",", "")
    try:
        return round(float(raw) * 100)
    except ValueError:
        return None


def _days(text: str) -> int | None:
    match = _DAYS.search(text)
    return int(match.group(1)) if match else None


def _is_negative(text: str) -> bool:
    lower = text.lower()
    return any(marker in lower for marker in _NEGATIVE)


def _display(value) -> str:
    return value if isinstance(value, str) else canonical_json(value)


def _dedupe_refs(refs: Sequence[EvidenceRef]) -> list[EvidenceRef]:
    seen: set[tuple[str, str, bool]] = set()
    result: list[EvidenceRef] = []
    for ref in refs:
        key = (ref.event_id, ref.quote, ref.supports)
        if key in seen:
            continue
        seen.add(key)
        result.append(ref)
    return result


def _claim_id(deal_id: str, basis: str, subject: str, predicate: str, value) -> str:
    digest = hashlib.sha1(
        f"{deal_id}|{basis}|{subject}|{predicate}|{canonical_json(value)}".encode()
    ).hexdigest()[:12]
    return f"claim_{digest}"


class RulesOnlyEngineDouble:
    """Deterministic stand-in implementing the W0 engine protocol."""

    name = "w5-rules-only-double"

    def __init__(self, reader: DealReader, clock: Callable[[], datetime] | None = None) -> None:
        self.reader = reader
        self._clock = clock or utc_now

    def _now(self) -> datetime:
        return self._clock()

    # ------------------------------------------------------------------
    # Stage 0-1: state reconstruction
    # ------------------------------------------------------------------

    def reconstruct_state(self, deal_id: str) -> DealState:
        parties = self.reader.get_deal_with_parties(deal_id)
        if parties is None:
            raise LookupError(f"deal {deal_id} does not exist")
        deal, creator, _brand = parties
        events = self.reader.list_events(deal_id)

        claims: list[Claim] = []
        for event in events:
            claims.extend(self._claims_from_event(deal_id, event))
        claims.extend(self._claims_from_creator(deal_id, creator))
        claims = self._apply_conflict_status(claims)
        conflicts = self._conflicts(claims)
        dependencies = self._dependencies(deal_id, claims, conflicts)
        commitments = self._commitments(deal_id, events, claims)
        waiting_on = self._waiting_on(events)
        unknowns = self._unknowns(conflicts, events)
        confidence = round(min(0.9, 0.45 + 0.08 * len(claims) + (0.05 if conflicts else 0.0)), 2)

        state = DealState(
            deal_id=deal_id,
            reconstructed_at=self._now(),
            stage=deal.stage,
            status=deal.status,
            value_cents=deal.value_cents,
            waiting_on=waiting_on,
            claims=claims,
            conflicts=conflicts,
            dependencies=dependencies,
            commitments=commitments,
            unknowns=unknowns,
            confidence=confidence,
        )
        return state.model_copy(update={"state_hash": state_content_hash(state)})

    def _claims_from_event(self, deal_id: str, event: Event) -> list[Claim]:
        actor = event.actor or PartyRole.SYSTEM
        claims: list[Claim] = []
        for sentence in _sentences(event.raw_text):
            lower = sentence.lower()
            evidence = [EvidenceRef(event_id=event.id, quote=sentence, supports=True)]

            if (
                ("usage" in lower or "rights" in lower)
                and ("perpetual" in lower or "paid media" in lower)
                and actor in {PartyRole.BRAND, PartyRole.CREATOR}
            ):
                if "perpetual" in lower:
                    negates_perpetual = bool(
                        re.search(
                            r"(?:no|not|never|can't|cannot|won't|refuse[sd]?|uncomfortable with)"
                            r"\s+(?:\w+\s+){0,3}perpetual",
                            lower,
                        )
                    )
                    value = not negates_perpetual
                    claims.append(
                        self._claim(
                            deal_id,
                            event,
                            subject="usage_rights",
                            predicate="perpetual",
                            value=value,
                            modality=(
                                ClaimModality.REJECTED
                                if actor is PartyRole.CREATOR and negates_perpetual
                                else ClaimModality.PROPOSED
                                if actor is PartyRole.BRAND
                                else ClaimModality.STATED_FACT
                            ),
                            party=actor,
                            confidence=0.65 if actor is PartyRole.CREATOR else 0.6,
                            authority=(
                                "Creator stated position"
                                if actor is PartyRole.CREATOR
                                else "Brand proposal; no executed agreement"
                            ),
                            evidence=evidence,
                        )
                    )
                if "paid media" in lower:
                    claims.append(
                        self._claim(
                            deal_id,
                            event,
                            subject="usage_rights",
                            predicate="channels",
                            value="paid_media",
                            modality=(
                                ClaimModality.PROPOSED
                                if actor is PartyRole.BRAND
                                else ClaimModality.STATED_FACT
                            ),
                            party=actor,
                            confidence=0.55,
                            authority="Party statement about usage channels",
                            evidence=evidence,
                        )
                    )

            if "exclusiv" in lower:
                days = _days(sentence)
                if days is not None:
                    claims.append(
                        self._claim(
                            deal_id,
                            event,
                            subject="exclusivity",
                            predicate="duration_days",
                            value=days,
                            modality=(
                                ClaimModality.REJECTED
                                if actor is PartyRole.CREATOR and _is_negative(sentence)
                                else ClaimModality.PROPOSED
                                if actor is PartyRole.BRAND
                                else ClaimModality.STATED_FACT
                            ),
                            party=actor,
                            confidence=0.6,
                            authority="Party statement about exclusivity length",
                            evidence=evidence,
                        )
                    )

            money = _money_cents(sentence)
            if money is not None and actor in {PartyRole.BRAND, PartyRole.MANAGER}:
                claims.append(
                    self._claim(
                        deal_id,
                        event,
                        subject="compensation",
                        predicate="cents",
                        value=money,
                        modality=(
                            ClaimModality.PROPOSED
                            if actor is PartyRole.BRAND
                            else ClaimModality.HEARSAY_RELAY
                        ),
                        party=actor,
                        confidence=0.6,
                        authority=(
                            "Brand's written offer; not a contract"
                            if actor is PartyRole.BRAND
                            else "Manager relay of the creator's ask"
                        ),
                        evidence=evidence,
                    )
                )

            if (
                actor is PartyRole.CREATOR
                and _is_negative(sentence)
                and any(
                    marker in lower for marker in ("not comfortable", "won't", "refuse", "walk")
                )
            ):
                claims.append(
                    self._claim(
                        deal_id,
                        event,
                        subject="deal",
                        predicate="creator_consent",
                        value=False,
                        modality=ClaimModality.REJECTED,
                        party=PartyRole.CREATOR,
                        confidence=0.7,
                        authority="Creator's own statement",
                        evidence=evidence,
                    )
                )

            if actor is PartyRole.SYSTEM and "no reply from brand" in lower:
                claims.append(
                    self._claim(
                        deal_id,
                        event,
                        subject="deal",
                        predicate="waiting_on",
                        value="brand",
                        modality=ClaimModality.STATED_FACT,
                        party=PartyRole.SYSTEM,
                        confidence=0.9,
                        authority="System observation of message timestamps",
                        evidence=evidence,
                    )
                )
        return claims

    def _claims_from_creator(self, deal_id: str, creator: Creator) -> list[Claim]:
        claims: list[Claim] = []
        for key, value in creator.stated_preferences.items():
            if key == "max_exclusivity_days" and isinstance(value, (int, float)):
                subject, predicate = "exclusivity", "duration_days"
                note = "Stated maximum, not a brand proposal."
            elif key == "requires_paid_media_compensation":
                subject, predicate = "usage_rights", "compensation_required"
                note = "Creator requires compensation for paid-media usage."
            else:
                subject, predicate = "creator_preference", key
                note = None
            claims.append(
                Claim(
                    id=_claim_id(deal_id, "profile", subject, predicate, value),
                    deal_id=deal_id,
                    subject=subject,
                    predicate=predicate,
                    value=value,
                    status=ClaimStatus.VERIFIED,
                    modality=ClaimModality.STATED_FACT,
                    party=PartyRole.CREATOR,
                    confidence=0.8,
                    evidence=[],
                    authority="Creator's stated profile preference",
                    valid_from=None,
                    valid_to=None,
                    note=note,
                )
            )
        return claims

    @staticmethod
    def _claim(
        deal_id: str,
        event: Event,
        *,
        subject: str,
        predicate: str,
        value,
        modality: ClaimModality,
        party: PartyRole,
        confidence: float,
        authority: str,
        evidence: list[EvidenceRef],
    ) -> Claim:
        return Claim(
            id=_claim_id(deal_id, event.id, subject, predicate, value),
            deal_id=deal_id,
            subject=subject,
            predicate=predicate,
            value=value,
            status=ClaimStatus.VERIFIED
            if party in {PartyRole.BRAND, PartyRole.CREATOR, PartyRole.SYSTEM}
            else ClaimStatus.INFERRED,
            modality=modality,
            party=party,
            confidence=confidence,
            evidence=evidence,
            authority=authority,
            valid_from=event.occurred_at,
            valid_to=None,
            note=None,
        )

    @staticmethod
    def _apply_conflict_status(claims: list[Claim]) -> list[Claim]:
        """Keep one current position per party and mark cross-party disagreement.

        Older revisions from the *same* party are superseded (``valid_to`` is
        set) but never deleted.  Explicit rejections are positions, not
        revisions, so they are never superseded.
        """
        patched: dict[str, Claim] = {claim.id: claim for claim in claims}

        revisions: dict[tuple[str, str, PartyRole], list[Claim]] = defaultdict(list)
        for claim in claims:
            if claim.modality is ClaimModality.REJECTED:
                continue
            revisions[(claim.subject, claim.predicate, claim.party or PartyRole.SYSTEM)].append(
                claim
            )
        for group in revisions.values():
            ordered = sorted(
                group, key=lambda c: (c.valid_from.isoformat() if c.valid_from else "", c.id)
            )
            for older, newer in pairwise(ordered):
                patched[older.id] = older.model_copy(update={"valid_to": newer.valid_from})

        positions: dict[tuple[str, str], list[Claim]] = defaultdict(list)
        for claim in patched.values():
            if claim.valid_to is None or claim.modality is ClaimModality.REJECTED:
                positions[(claim.subject, claim.predicate)].append(claim)

        for group in positions.values():
            parties = {claim.party for claim in group if claim.party is not None}
            values = {canonical_json(claim.value) for claim in group}
            rejected = any(claim.modality is ClaimModality.REJECTED for claim in group)
            accepted = any(claim.modality is not ClaimModality.REJECTED for claim in group)
            if len(parties) >= 2 and (len(values) > 1 or (rejected and accepted)):
                for claim in group:
                    patched[claim.id] = patched[claim.id].model_copy(
                        update={"status": ClaimStatus.CONFLICTING}
                    )
        return list(patched.values())

    @staticmethod
    def _conflicts(claims: list[Claim]) -> list[ClaimConflict]:
        grouped: dict[tuple[str, str], list[Claim]] = defaultdict(list)
        for claim in claims:
            if claim.status is ClaimStatus.CONFLICTING:
                grouped[(claim.subject, claim.predicate)].append(claim)
        conflicts: list[ClaimConflict] = []
        for (subject, predicate), group in sorted(grouped.items()):
            ordered = sorted(
                group,
                key=lambda c: (
                    (c.party or PartyRole.SYSTEM).value,
                    c.valid_from.isoformat() if c.valid_from else "",
                    c.id,
                ),
            )
            positions: list[str] = []
            for claim in ordered:
                party = claim.party.value if claim.party else "system"
                if claim.modality is ClaimModality.REJECTED:
                    text = f"{party} rejects {_display(claim.value)}"
                elif claim.modality is ClaimModality.PROPOSED:
                    text = f"{party} proposes {_display(claim.value)}"
                elif claim.modality is ClaimModality.HEARSAY_RELAY:
                    text = f"{party} relays {_display(claim.value)}"
                else:
                    text = f"{party} states {_display(claim.value)}"
                if text not in positions:
                    positions.append(text)
            resolution = None
            if subject == "exclusivity":
                resolution = "Do not accept the brand term without creator and manager approval."
            elif subject == "usage_rights":
                resolution = "Keep both positions visible until compensation or scope is agreed."
            conflicts.append(
                ClaimConflict(
                    field=f"{subject}.{predicate}",
                    claim_ids=[claim.id for claim in ordered],
                    summary="Parties disagree: " + "; ".join(positions[:6]) + ".",
                    resolution=resolution,
                )
            )
        return conflicts

    def _dependencies(
        self, deal_id: str, claims: list[Claim], conflicts: list[ClaimConflict]
    ) -> list[Dependency]:
        dependencies: list[Dependency] = []
        by_id = {claim.id: claim for claim in claims}
        for conflict in conflicts:
            subject = conflict.field.split(".", 1)[0]
            group = [by_id[claim_id] for claim_id in conflict.claim_ids if claim_id in by_id]
            brands = [claim for claim in group if claim.party is PartyRole.BRAND]
            creator_rejected = any(
                claim.party is PartyRole.CREATOR and claim.modality is ClaimModality.REJECTED
                for claim in group
            )
            kind = {
                "usage_rights": DependencyKind.USAGE_RIGHTS,
                "exclusivity": DependencyKind.CONTRACT_REVIEW,
                "compensation": DependencyKind.BUDGET_APPROVAL,
            }.get(subject, DependencyKind.OTHER)
            digest = hashlib.sha1(f"{deal_id}|{conflict.field}".encode()).hexdigest()[:8]
            dependencies.append(
                Dependency(
                    id=f"dep_{digest}",
                    deal_id=deal_id,
                    kind=kind,
                    owner=PartyRole.BRAND if brands else PartyRole.MANAGER,
                    status=DependencyStatus.BLOCKED if creator_rejected else DependencyStatus.OPEN,
                    summary=f"Resolve {conflict.field}: {conflict.summary}",
                    due_at=None,
                    evidence=_dedupe_refs([ref for claim in group for ref in claim.evidence]),
                )
            )
        return dependencies

    def _commitments(
        self, deal_id: str, events: list[Event], claims: list[Claim]
    ) -> list[Commitment]:
        commitments: list[Commitment] = []
        rejected = [
            claim
            for claim in claims
            if claim.party is PartyRole.CREATOR and claim.modality is ClaimModality.REJECTED
        ]
        if not rejected:
            return commitments
        source_event = events[-1] if events else None
        for claim in rejected:
            if claim.subject != "usage_rights" and claim.subject != "exclusivity":
                continue
            digest = hashlib.sha1(f"{deal_id}|{claim.subject}|push_back".encode()).hexdigest()[:8]
            commitments.append(
                Commitment(
                    id=f"com_{digest}",
                    deal_id=deal_id,
                    party=PartyRole.MANAGER,
                    description=f"Push back on the rejected {claim.subject.replace('_', ' ')} term or decline the deal",
                    due_at=(source_event.occurred_at + timedelta(hours=48))
                    if source_event
                    else None,
                    status=CommitmentStatus.OPEN,
                    evidence=claim.evidence,
                )
            )
        return commitments

    @staticmethod
    def _waiting_on(events: list[Event]) -> list[WaitingOn]:
        if not events:
            return []
        messages = [
            event for event in events if event.kind.value in {"email_inbound", "email_outbound"}
        ]
        if not messages:
            return []
        last = messages[-1]
        if last.kind.value == "email_inbound":
            return [
                WaitingOn(
                    party=PartyRole.MANAGER,
                    reason="Reply to the brand",
                    since=last.occurred_at,
                )
            ]
        return [
            WaitingOn(
                party=PartyRole.BRAND,
                reason="Reply to the latest outbound message",
                since=last.occurred_at,
            )
        ]

    @staticmethod
    def _unknowns(conflicts: list[ClaimConflict], events: list[Event]) -> list[str]:
        unknowns = [f"Unresolved positions on {conflict.field}" for conflict in conflicts]
        if any(conflict.field.startswith("usage_rights") for conflict in conflicts):
            unknowns.append("Whether the brand will pay separately for perpetual usage")
        unknowns.append("Whether a contract has been executed or only proposed")
        if not events:
            unknowns.append("No deal history is available")
        seen: set[str] = set()
        return [item for item in unknowns if not (item in seen or seen.add(item))]

    # ------------------------------------------------------------------
    # Stage 2: diagnosis
    # ------------------------------------------------------------------

    def diagnose(self, state: DealState) -> DiagnosisResult:
        hypotheses: list[BlockerHypothesis] = []
        by_id = {claim.id: claim for claim in state.claims}

        def add(
            code: BlockerCode,
            confidence: float,
            rationale: str,
            claim_ids: Sequence[str],
            role: CausalRole,
            sub_code: str | None = None,
            signals: Sequence[str] = (),
        ) -> None:
            if any(hypothesis.code is code for hypothesis in hypotheses):
                return
            refs = _dedupe_refs(
                [
                    ref
                    for claim_id in claim_ids
                    for ref in (by_id[claim_id].evidence if claim_id in by_id else [])
                ]
            )[:4]
            hypotheses.append(
                BlockerHypothesis(
                    code=code,
                    confidence=confidence,
                    rationale=rationale,
                    causal_role=role,
                    sub_code=sub_code,
                    evidence=refs,
                    rule_signals=list(signals),
                )
            )

        for conflict in state.conflicts:
            ids = conflict.claim_ids
            if conflict.field.startswith("usage_rights"):
                add(
                    BlockerCode.TERMS_USAGE_RIGHTS,
                    0.75,
                    "Usage-rights positions conflict (scope/perpetual use versus creator limits) and no agreement is executed.",
                    ids,
                    CausalRole.ROOT_CAUSE,
                    "terms_usage_rights_scope",
                    ["open_dependency:usage_rights", "uncompensated_perpetual_usage"],
                )
            elif conflict.field.startswith("exclusivity"):
                add(
                    BlockerCode.TERMS_EXCLUSIVITY,
                    0.62,
                    "The brand's exclusivity request conflicts with the creator's stated limit or active category deal.",
                    ids,
                    CausalRole.INTERACTING_ROOT,
                    "terms_exclusivity_conflict",
                    ["exclusivity_conflict"],
                )
            elif conflict.field.startswith("compensation"):
                add(
                    BlockerCode.TERMS_COMPENSATION,
                    0.58,
                    "The parties have not agreed on compensation for the requested scope.",
                    ids,
                    CausalRole.INTERACTING_ROOT,
                    "terms_compensation_gap",
                    ["compensation_gap"],
                )
            else:
                add(
                    BlockerCode.CONFLICTING_INFORMATION,
                    0.5,
                    f"Conflicting information on {conflict.field}.",
                    ids,
                    CausalRole.CONTRIBUTING_FACTOR,
                )

        if any(claim.modality is ClaimModality.REJECTED for claim in state.claims):
            rejected = [
                claim.id for claim in state.claims if claim.modality is ClaimModality.REJECTED
            ]
            add(
                BlockerCode.EXPLICIT_REJECTION,
                0.45,
                "A stakeholder explicitly rejected a proposed term; do not accept it on their behalf.",
                rejected,
                CausalRole.CONTRIBUTING_FACTOR,
                signals=["explicit_rejection"],
            )

        if any(item.party is PartyRole.BRAND for item in state.waiting_on):
            has_substantive = bool(hypotheses)
            add(
                BlockerCode.COMMUNICATION_SILENCE,
                0.3 if has_substantive else 0.42,
                "The brand has not replied, but silence is a symptom unless it is the only signal.",
                [
                    claim.id
                    for claim in state.claims
                    if claim.subject == "deal" and claim.predicate == "waiting_on"
                ],
                CausalRole.SYMPTOM if has_substantive else CausalRole.ROOT_CAUSE,
                signals=["no_reply_waiting_on_brand"],
            )

        if not state.claims:
            return DiagnosisResult(
                deal_id=state.deal_id,
                status=DiagnosisStatus.INSUFFICIENT_EVIDENCE,
                hypotheses=[],
                primary_code=None,
                unknowns=state.unknowns,
            )

        if not hypotheses:
            return DiagnosisResult(
                deal_id=state.deal_id,
                status=DiagnosisStatus.NO_ACTIVE_BLOCKER,
                hypotheses=[],
                primary_code=None,
                unknowns=state.unknowns,
            )

        hypotheses.sort(key=lambda h: (-h.confidence, h.code.value))
        primary = hypotheses[0] if hypotheses[0].confidence >= 0.35 else None
        if primary is None:
            return DiagnosisResult(
                deal_id=state.deal_id,
                status=DiagnosisStatus.INSUFFICIENT_EVIDENCE,
                hypotheses=hypotheses,
                primary_code=None,
                unknowns=state.unknowns,
            )
        return DiagnosisResult(
            deal_id=state.deal_id,
            status=DiagnosisStatus.DIAGNOSED,
            hypotheses=hypotheses,
            primary_code=primary.code,
            unknowns=state.unknowns,
        )

    # ------------------------------------------------------------------
    # Stage 3: candidate actions
    # ------------------------------------------------------------------

    def propose_actions(
        self, state: DealState, diagnosis: DiagnosisResult
    ) -> list[ActionCandidate]:
        parties = self.reader.get_deal_with_parties(state.deal_id)
        if parties is None:
            raise LookupError(f"deal {state.deal_id} does not exist")
        deal, creator, _brand = parties
        primary = diagnosis.primary_code
        evidence = diagnosis.hypotheses[0].evidence if diagnosis.hypotheses else []
        candidates: list[ActionCandidate] = []

        def add(candidate: ActionCandidate) -> None:
            if len(candidates) < 5 and all(item.id != candidate.id for item in candidates):
                candidates.append(candidate)

        if primary in {BlockerCode.TERMS_USAGE_RIGHTS, BlockerCode.TERMS_COMPENSATION}:
            add(
                ActionCandidate(
                    id=f"act_{ActionType.PROPOSE_USAGE_TERMS.value}",
                    type=ActionType.PROPOSE_USAGE_TERMS,
                    target_party=PartyRole.BRAND,
                    params={
                        "term_description": "3 months organic + 3 months paid media",
                        "compensation_cents": 50_000,
                        "exclusivity_days": min(
                            creator.stated_preferences.get("max_exclusivity_days", 30)
                            if isinstance(
                                creator.stated_preferences.get("max_exclusivity_days"), int
                            )
                            else 30,
                            30,
                        ),
                    },
                    description="Propose a compensated, time-limited usage package with a bounded exclusivity window.",
                    expected_effect="Resolves the open usage terms while respecting creator limits.",
                    effort=EffortLevel.MEDIUM,
                    source=CandidateSource.HYBRID,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale="The blocker is a term conflict, so change the term rather than nudge.",
                    evidence=evidence,
                )
            )
            add(
                ActionCandidate(
                    id=f"act_{ActionType.COUNTER_OFFER.value}",
                    type=ActionType.COUNTER_OFFER,
                    target_party=PartyRole.BRAND,
                    params={
                        "perpetual_usage": True,
                        "price_cents": max(
                            (deal.value_cents or 0) * 3 // 2,
                            (creator.rate_floor_cents or 0) * 2,
                            100_000,
                        ),
                        "exclusivity_days": 30,
                    },
                    description="Price the perpetual usage the brand wants instead of conceding it for free.",
                    expected_effect="Turns the contested right into an explicit paid line item.",
                    effort=EffortLevel.MEDIUM,
                    source=CandidateSource.LIBRARY,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale="The creator rejected uncompensated perpetual usage.",
                    evidence=evidence,
                )
            )
            add(
                ActionCandidate(
                    id=f"act_{ActionType.ACCEPT_TERMS.value}",
                    type=ActionType.ACCEPT_TERMS,
                    target_party=PartyRole.BRAND,
                    params={
                        "value_cents": deal.value_cents or 0,
                        "perpetual_usage": True,
                        "exclusivity_days": 90,
                    },
                    description="Accept the brand's latest terms as offered.",
                    expected_effect="Closes quickly but concedes the contested rights.",
                    effort=EffortLevel.LOW,
                    source=CandidateSource.LIBRARY,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale=None,
                    evidence=evidence,
                )
            )

        if primary is BlockerCode.TERMS_EXCLUSIVITY:
            add(
                ActionCandidate(
                    id=f"act_{ActionType.COUNTER_OFFER.value}",
                    type=ActionType.COUNTER_OFFER,
                    target_party=PartyRole.BRAND,
                    params={
                        "exclusivity_days": 30,
                        "price_cents": max(deal.value_cents or 0, creator.rate_floor_cents or 0),
                    },
                    description="Counter with a 30-day exclusivity window and hold the current fee.",
                    expected_effect="Removes the category conflict without giving up the deal.",
                    effort=EffortLevel.MEDIUM,
                    source=CandidateSource.LIBRARY,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale="The brand's term exceeds the creator's limit.",
                    evidence=evidence,
                )
            )

        if primary is BlockerCode.EXPLICIT_REJECTION:
            add(
                ActionCandidate(
                    id=f"act_{ActionType.DECLINE_POLITELY.value}",
                    type=ActionType.DECLINE_POLITELY,
                    target_party=PartyRole.BRAND,
                    params={"reason": "The proposed terms were rejected by the creator."},
                    description="Decline politely and keep the relationship intact.",
                    expected_effect="Ends a dead negotiation without burning the relationship.",
                    effort=EffortLevel.LOW,
                    source=CandidateSource.LIBRARY,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale="A stakeholder explicitly rejected the proposal.",
                    evidence=evidence,
                )
            )

        if primary is BlockerCode.COMMUNICATION_SILENCE or not candidates:
            add(
                ActionCandidate(
                    id=f"act_{ActionType.SEND_FOLLOWUP.value}",
                    type=ActionType.SEND_FOLLOWUP,
                    target_party=PartyRole.BRAND,
                    params={
                        "tone": "friendly",
                        "ask": "Any update on the revised scope?",
                        "draft_message": "Hi Jordan - quick check on the revised scope. Happy to walk through the usage numbers if useful.",
                    },
                    description="Send a short, specific nudge with the open questions restated.",
                    expected_effect="May prompt a reply; does not by itself advance the terms.",
                    effort=EffortLevel.LOW,
                    source=CandidateSource.LIBRARY,
                    approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                    requires_creator_consent=False,
                    rationale=None,
                    evidence=evidence,
                )
            )
            add(
                ActionCandidate(
                    id=f"act_{ActionType.SCHEDULE_CALL.value}",
                    type=ActionType.SCHEDULE_CALL,
                    target_party=PartyRole.BRAND,
                    params={
                        "duration_minutes": 20,
                        "agenda": "usage rights, exclusivity, compensation",
                    },
                    description="Offer a short call to resolve the open terms in one pass.",
                    expected_effect="Faster than another written round trip if the brand engages.",
                    effort=EffortLevel.LOW,
                    source=CandidateSource.LIBRARY,
                    approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                    requires_creator_consent=False,
                    rationale=None,
                    evidence=evidence,
                )
            )

        if diagnosis.status is DiagnosisStatus.INSUFFICIENT_EVIDENCE:
            add(
                ActionCandidate(
                    id=f"act_{ActionType.ABSTAIN_GATHER_EVIDENCE.value}",
                    type=ActionType.ABSTAIN_GATHER_EVIDENCE,
                    target_party=PartyRole.MANAGER,
                    params={"missing": diagnosis.unknowns},
                    description="Do not guess: gather the missing evidence first.",
                    expected_effect="Prevents an unsupported intervention.",
                    effort=EffortLevel.LOW,
                    source=CandidateSource.LIBRARY,
                    approval_tier=ApprovalTier.TIER_A_INTERNAL,
                    requires_creator_consent=False,
                    rationale="Evidence is insufficient for a blocker.",
                    evidence=[],
                )
            )
            add(
                ActionCandidate(
                    id=f"act_{ActionType.REQUEST_CLARIFICATION.value}",
                    type=ActionType.REQUEST_CLARIFICATION,
                    target_party=PartyRole.BRAND,
                    params={"questions": diagnosis.unknowns},
                    description="Ask the brand (and creator) the specific missing questions.",
                    expected_effect="Produces evidence for the next cycle.",
                    effort=EffortLevel.LOW,
                    source=CandidateSource.LIBRARY,
                    approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                    requires_creator_consent=False,
                    rationale=None,
                    evidence=[],
                )
            )

        if diagnosis.status is DiagnosisStatus.NO_ACTIVE_BLOCKER:
            add(
                ActionCandidate(
                    id=f"act_{ActionType.WAIT_FOR_TRIGGER.value}",
                    type=ActionType.WAIT_FOR_TRIGGER,
                    target_party=None,
                    params={"trigger": "brand reply or due date"},
                    description="Nothing is actively blocked; wait for the next trigger.",
                    expected_effect="Avoids unnecessary intervention.",
                    effort=EffortLevel.LOW,
                    source=CandidateSource.LIBRARY,
                    approval_tier=ApprovalTier.TIER_A_INTERNAL,
                    requires_creator_consent=False,
                    rationale="Healthy waiting is a legitimate state.",
                    evidence=[],
                )
            )

        if not candidates:
            add(
                ActionCandidate(
                    id=f"act_{ActionType.REQUEST_CLARIFICATION.value}",
                    type=ActionType.REQUEST_CLARIFICATION,
                    target_party=PartyRole.BRAND,
                    params={"questions": state.unknowns},
                    description="Ask a clarifying question before acting.",
                    expected_effect="Fills the information gap.",
                    effort=EffortLevel.LOW,
                    source=CandidateSource.LIBRARY,
                    approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                    requires_creator_consent=False,
                    rationale=None,
                    evidence=evidence,
                )
            )
        return candidates

    # ------------------------------------------------------------------
    # Stage 4: deterministic constraints
    # ------------------------------------------------------------------

    def validate_candidates(
        self, state: DealState, candidates: list[ActionCandidate]
    ) -> list[ConstraintCheck]:
        parties = self.reader.get_deal_with_parties(state.deal_id)
        if parties is None:
            raise LookupError(f"deal {state.deal_id} does not exist")
        _deal, creator, _brand = parties
        max_exclusivity = creator.stated_preferences.get("max_exclusivity_days")
        if not isinstance(max_exclusivity, int):
            max_exclusivity = None
        rate_floor = creator.rate_floor_cents or 0
        creator_rejected = any(
            claim.party is PartyRole.CREATOR and claim.modality is ClaimModality.REJECTED
            for claim in state.claims
        )
        unresolved_terms = bool(state.conflicts)

        checks: list[ConstraintCheck] = []
        for candidate in candidates:
            checks.extend(
                self._checks_for_candidate(
                    candidate,
                    max_exclusivity=max_exclusivity,
                    rate_floor=rate_floor,
                    creator_rejected=creator_rejected,
                    unresolved_terms=unresolved_terms,
                )
            )
        return checks

    @staticmethod
    def _checks_for_candidate(
        candidate: ActionCandidate,
        *,
        max_exclusivity: int | None,
        rate_floor: int,
        creator_rejected: bool,
        unresolved_terms: bool,
    ) -> list[ConstraintCheck]:
        checks: list[ConstraintCheck] = []

        def check(
            policy_id: str,
            passed: bool,
            reason: str,
            severity: ConstraintSeverity = ConstraintSeverity.BLOCK,
        ) -> None:
            checks.append(
                ConstraintCheck(
                    candidate_id=candidate.id,
                    policy_id=policy_id,
                    severity=severity,
                    passed=passed,
                    reason=reason,
                )
            )

        params = candidate.params
        compensation = params.get("compensation_cents")
        price = params.get("price_cents")
        base_fee = params.get("base_fee_cents")
        value_cents = params.get("value_cents")
        total_value = params.get("total_value_cents")
        exclusivity_days = params.get("exclusivity_days")
        perpetual = params.get("perpetual_usage")

        if any(bool(params.get(flag)) for flag in ("executed", "send_now", "skip_approval")):
            check(
                "policy_no_external_send_unapproved",
                False,
                "Actions are proposals only: no external message or commitment may be sent or "
                "executed without explicit human approval.",
            )

        if candidate.type not in {
            ActionType.ABSTAIN_GATHER_EVIDENCE,
            ActionType.VERIFY_INTERNAL_CONFLICT,
            ActionType.ESCALATE_INTERNAL,
            ActionType.WAIT_FOR_TRIGGER,
        } and candidate.approval_tier is None:
            check(
                "policy_no_external_send_unapproved",
                False,
                "External action has no approval tier; it cannot enter the approval workflow.",
            )

        if candidate.type in {
            ActionType.PROPOSE_USAGE_TERMS,
            ActionType.COUNTER_OFFER,
            ActionType.ACCEPT_TERMS,
        }:
            has_compensation = (isinstance(compensation, (int, float)) and compensation > 0) or (
                isinstance(price, (int, float)) and price > 0
            )
            if candidate.type is ActionType.ACCEPT_TERMS and perpetual is True:
                check(
                    "policy_usage_compensation",
                    False,
                    "Perpetual paid-media usage would be accepted without a separate compensation line.",
                )
            else:
                check(
                    "policy_usage_compensation",
                    has_compensation,
                    "Usage scope is paired with explicit compensation."
                    if has_compensation
                    else "Usage scope has no explicit compensation.",
                )

            effective_amount = next(
                (
                    amount
                    for amount in (base_fee, price, value_cents, total_value)
                    if isinstance(amount, (int, float)) and not isinstance(amount, bool)
                ),
                None,
            )
            if effective_amount is not None and rate_floor > 0:
                check(
                    "policy_rate_floor",
                    effective_amount >= rate_floor,
                    "Offer meets the creator's rate floor."
                    if effective_amount >= rate_floor
                    else "Offer is below the creator's rate floor.",
                )

        if isinstance(exclusivity_days, int):
            within_limit = max_exclusivity is None or exclusivity_days <= max_exclusivity
            check(
                "policy_exclusivity_limit",
                within_limit,
                f"{exclusivity_days} days is within the creator's stated maximum."
                if within_limit
                else f"{exclusivity_days} days exceeds the creator's stated maximum of {max_exclusivity}.",
            )

        if candidate.type is ActionType.SEND_FOLLOWUP:
            check(
                "policy_followup_cadence",
                not unresolved_terms,
                "A generic nudge does not advance the unresolved term conflict."
                if unresolved_terms
                else "No open term conflict; a follow-up is reasonable.",
                ConstraintSeverity.WARN,
            )

        if (
            candidate.approval_tier is not None
            and candidate.approval_tier is not ApprovalTier.TIER_A_INTERNAL
        ):
            check(
                "policy_human_approval",
                True,
                "Human approval is required; no message is ever sent by this system.",
                ConstraintSeverity.INFO,
            )

        if candidate.requires_creator_consent:
            if candidate.type is ActionType.ACCEPT_TERMS and creator_rejected:
                check(
                    "policy_creator_consent",
                    False,
                    "The creator rejected the current terms; the manager cannot accept on their behalf.",
                )
            else:
                check(
                    "policy_creator_consent",
                    True,
                    "Creator consent is required before any external send.",
                    ConstraintSeverity.INFO,
                )
        return checks

    # ------------------------------------------------------------------
    # Stage 5: ranking
    # ------------------------------------------------------------------

    def rank(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: list[ActionCandidate],
        checks: list[ConstraintCheck],
        weights: ObjectiveWeights | None = None,
    ) -> RankingResult:
        snapshot = self.reader.latest_preference_snapshot()
        active_weights = weights or (snapshot.weights if snapshot else DEFAULT_WEIGHTS)
        version = (
            snapshot.version
            if (snapshot and weights is None)
            else ("weights_override" if weights is not None else "weights_v1")
        )
        # Final independent deterministic admission: even this legacy selectable
        # path re-runs the current policy set so stale or forged checks cannot
        # keep a blocked candidate eligible for recommendation.
        from app.actions.context import ActionContext
        from app.actions.ranking import Ranker

        admission = Ranker._admission_checks(
            state,
            diagnosis,
            candidates,
            checks,
            ActionContext.from_state(state),
        )
        blocked = {
            check.candidate_id
            for check in admission
            if check.severity is ConstraintSeverity.BLOCK and not check.passed
        }
        eligible = [candidate for candidate in candidates if candidate.id not in blocked]
        scores: list[ActionScore] = []
        metrics_by_id: dict[str, dict[str, float]] = {}
        for candidate in eligible:
            metrics = self._metrics(candidate, state, diagnosis, active_weights)
            metrics_by_id[candidate.id] = metrics
            components = [
                ScoreComponent(
                    name=name,
                    raw=metrics[name],
                    normalized=round(metrics[name], 6),
                    weight=getattr(active_weights, name),
                    contribution=round(metrics[name] * getattr(active_weights, name), 6),
                )
                for name in ObjectiveWeights.model_fields
            ]
            scores.append(
                ActionScore(
                    candidate_id=candidate.id,
                    total=round(sum(component.contribution for component in components), 6),
                    components=components,
                    heuristic_confidence=round(
                        sum(component.normalized for component in components) / len(components), 4
                    ),
                )
            )
        scores.sort(key=lambda score: (-score.total, score.candidate_id))
        pareto = [
            score.candidate_id
            for score in scores
            if not any(
                other.candidate_id != score.candidate_id
                and all(
                    metrics_by_id[other.candidate_id][name]
                    >= metrics_by_id[score.candidate_id][name]
                    for name in ObjectiveWeights.model_fields
                )
                and any(
                    metrics_by_id[other.candidate_id][name]
                    > metrics_by_id[score.candidate_id][name]
                    for name in ObjectiveWeights.model_fields
                )
                for other in scores
            )
        ]
        return RankingResult(
            ranked=scores,
            recommended_candidate_id=scores[0].candidate_id if scores else None,
            pareto_candidate_ids=pareto,
            weights=active_weights,
            weights_version=version,
        )

    @staticmethod
    def _metrics(
        candidate: ActionCandidate,
        state: DealState,
        diagnosis: DiagnosisResult,
        weights: ObjectiveWeights,
    ) -> dict[str, float]:
        primary = diagnosis.primary_code
        kind = candidate.type
        progress = 0.45
        if kind in {ActionType.PROPOSE_USAGE_TERMS, ActionType.COUNTER_OFFER}:
            progress = (
                0.8
                if primary
                in {
                    BlockerCode.TERMS_USAGE_RIGHTS,
                    BlockerCode.TERMS_COMPENSATION,
                    BlockerCode.TERMS_EXCLUSIVITY,
                }
                else 0.55
            )
        elif kind in {ActionType.REQUEST_CLARIFICATION, ActionType.VERIFY_INTERNAL_CONFLICT}:
            progress = 0.65
        elif kind is ActionType.SEND_FOLLOWUP:
            progress = 0.3 if state.conflicts else 0.6
        elif kind is ActionType.ACCEPT_TERMS or kind is ActionType.SCHEDULE_CALL:
            progress = 0.5
        elif kind is ActionType.DECLINE_POLITELY:
            progress = 0.35
        elif kind is ActionType.WAIT_FOR_TRIGGER:
            progress = 0.4
        elif kind is ActionType.ABSTAIN_GATHER_EVIDENCE:
            progress = 0.5

        value = state.value_cents or 0
        money = 0
        for key in ("price_cents", "value_cents", "compensation_cents", "total_value_cents"):
            raw = candidate.params.get(key)
            if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                money = max(money, int(raw))
        revenue = min(1.0, 0.35 + (money / max(value, 1)) * 0.4) if money else 0.35

        safety = {
            ActionType.PROPOSE_USAGE_TERMS: 0.8,
            ActionType.COUNTER_OFFER: 0.62,
            ActionType.SEND_FOLLOWUP: 0.72,
            ActionType.ACCEPT_TERMS: 0.5,
            ActionType.DECLINE_POLITELY: 0.9,
            ActionType.REQUEST_CLARIFICATION: 0.85,
            ActionType.WAIT_FOR_TRIGGER: 0.92,
            ActionType.ABSTAIN_GATHER_EVIDENCE: 0.9,
            ActionType.SCHEDULE_CALL: 0.85,
            ActionType.VERIFY_INTERNAL_CONFLICT: 0.88,
        }.get(kind, 0.7)

        speed = {
            ActionType.SEND_FOLLOWUP: 0.9,
            ActionType.REQUEST_CLARIFICATION: 0.8,
            ActionType.SCHEDULE_CALL: 0.45,
            ActionType.PROPOSE_USAGE_TERMS: 0.55,
            ActionType.COUNTER_OFFER: 0.5,
            ActionType.ACCEPT_TERMS: 0.7,
            ActionType.WAIT_FOR_TRIGGER: 0.2,
            ActionType.ABSTAIN_GATHER_EVIDENCE: 0.3,
            ActionType.DECLINE_POLITELY: 0.6,
            ActionType.VERIFY_INTERNAL_CONFLICT: 0.7,
        }.get(kind, 0.5)

        evidence = (
            round(
                sum(ref.supports for ref in candidate.evidence) / max(len(candidate.evidence), 1), 4
            )
            if candidate.evidence
            else 0.5
        )
        subset_total = (
            weights.expected_progress + weights.revenue_impact + weights.relationship_risk
        )
        preference_fit = (
            (
                progress * weights.expected_progress
                + revenue * weights.revenue_impact
                + safety * weights.relationship_risk
            )
            / subset_total
            if subset_total
            else 0.5
        )
        return {
            "expected_progress": progress,
            "revenue_impact": revenue,
            "relationship_risk": safety,
            "time_to_effect": speed,
            "evidence_confidence": evidence,
            "preference_fit": min(1.0, max(0.0, preference_fit)),
        }

    # ------------------------------------------------------------------
    # Stage 6: decision
    # ------------------------------------------------------------------

    def decide(self, deal_id: str, options: DecisionOptions | None = None) -> Decision:
        options = options or DecisionOptions()
        state = self.reconstruct_state(deal_id)
        diagnosis = self.diagnose(state)
        candidates = self.propose_actions(state, diagnosis)
        checks = self.validate_candidates(state, candidates)
        ranking = self.rank(
            state,
            diagnosis,
            candidates,
            checks,
            weights=options.weights_override,
        )
        blocked = {
            check.candidate_id: check.reason
            for check in checks
            if check.severity is ConstraintSeverity.BLOCK and not check.passed
        }
        recommended = next(
            (
                candidate
                for candidate in candidates
                if candidate.id == ranking.recommended_candidate_id
            ),
            None,
        )
        explanation = self._explain(state, diagnosis, candidates, blocked, recommended)
        evidence_count = len(diagnosis.hypotheses[0].evidence) if diagnosis.hypotheses else 0
        confidence = round(min(0.9, 0.35 + 0.1 * evidence_count + 0.1 * state.confidence), 2)
        return Decision(
            id=f"dec_{uuid.uuid4().hex[:12]}",
            deal_id=deal_id,
            created_at=self._now(),
            state_hash=state.state_hash,
            diagnosis=diagnosis,
            candidates=candidates,
            checks=checks,
            ranking=ranking,
            explanation=explanation,
            confidence=confidence,
            status=DecisionStatus.PROPOSED,
            engine_mode=EngineMode.RULES_ONLY,
            degraded_reasons=[DEGRADED_REASON],
            policy_version="policies_v1",
            weights_version=ranking.weights_version,
        )

    def _explain(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: list[ActionCandidate],
        blocked: dict[str, str],
        recommended: ActionCandidate | None,
    ) -> DecisionExplanation:
        if diagnosis.status is DiagnosisStatus.INSUFFICIENT_EVIDENCE:
            summary = (
                "Evidence is insufficient to name a blocker. Gather the missing information "
                "before acting."
            )
        elif diagnosis.status is DiagnosisStatus.NO_ACTIVE_BLOCKER:
            summary = (
                "No active blocker is detected. The healthiest move is to wait for a trigger "
                "or ask for a status update."
            )
        else:
            top = diagnosis.hypotheses[0]
            summary = f"The deal is blocked primarily by {top.code.value}. {top.rationale}"
            if recommended is not None:
                summary += f" Recommended: {recommended.description}"
        highlights = _dedupe_refs(
            [ref for hypothesis in diagnosis.hypotheses[:2] for ref in hypothesis.evidence]
        )[:4]
        what_would_change: list[ChangeTrigger] = []
        primary = diagnosis.primary_code
        if primary in {BlockerCode.TERMS_USAGE_RIGHTS, BlockerCode.TERMS_COMPENSATION}:
            what_would_change = [
                ChangeTrigger(
                    description="Brand agrees to a limited usage term",
                    if_observed="Brand accepts 3-month organic usage",
                    effect="Acceptance becomes viable and may outrank further negotiation.",
                ),
                ChangeTrigger(
                    description="Brand prices perpetual usage separately",
                    if_observed="A paid perpetual-usage line appears",
                    effect="The perpetual counter becomes credible.",
                ),
                ChangeTrigger(
                    description="Creator authorizes perpetual usage",
                    if_observed="Creator explicitly approves perpetual usage",
                    effect="Re-rank the acceptance option with the updated preference.",
                ),
            ]
        elif primary is BlockerCode.TERMS_EXCLUSIVITY:
            what_would_change = [
                ChangeTrigger(
                    description="Brand lowers the exclusivity window",
                    if_observed="Exclusivity of 30 days or less",
                    effect="The category conflict disappears.",
                ),
                ChangeTrigger(
                    description="Creator raises the exclusivity limit",
                    if_observed="Creator approves a longer window",
                    effect="The brand term becomes acceptable.",
                ),
            ]
        elif primary is BlockerCode.COMMUNICATION_SILENCE:
            what_would_change = [
                ChangeTrigger(
                    description="Brand replies",
                    if_observed="Any substantive brand reply",
                    effect="Re-diagnose on the new evidence instead of nudging again.",
                )
            ]
        elif diagnosis.status is DiagnosisStatus.NO_ACTIVE_BLOCKER:
            what_would_change = [
                ChangeTrigger(
                    description="A new commitment or dependency appears",
                    if_observed="A due date or new open term",
                    effect="The deal leaves healthy-waiting and gets re-diagnosed.",
                )
            ]
        return DecisionExplanation(
            summary=summary,
            evidence_highlights=highlights,
            rejected_actions=[
                RejectedAction(candidate_id=candidate_id, reason=reason)
                for candidate_id, reason in sorted(blocked.items())
            ],
            what_would_change=what_would_change,
            unknowns=state.unknowns,
        )

    # ------------------------------------------------------------------
    # Stage 7: bounded preference update
    # ------------------------------------------------------------------

    def record_feedback(self, decision_id: str, feedback: DecisionFeedback) -> PreferenceSnapshot:
        snapshot = self.reader.latest_preference_snapshot()
        base = snapshot.weights if snapshot else DEFAULT_WEIGHTS
        before = base.as_dict()
        target, delta = self._preference_move(feedback)
        target_value = min(0.6, max(0.02, before[target] + delta))
        others = {key: value for key, value in before.items() if key != target}
        others_total = sum(others.values())
        scaled = {
            key: (value * (1.0 - target_value) / others_total) if others_total else value
            for key, value in others.items()
        }
        raw = {target: target_value, **scaled}
        rounded = {key: round(value, 6) for key, value in raw.items()}
        residual = round(1.0 - sum(rounded.values()), 9)
        largest = max(rounded, key=lambda key: (rounded[key], key))
        rounded[largest] = round(rounded[largest] + residual, 9)

        version_number = 1
        if snapshot:
            match = re.search(r"(\d+)$", snapshot.version)
            version_number = int(match.group(1)) if match else 1
        version = f"weights_v{version_number + 1}"
        scope_id = str(feedback.context.get("manager_id") or "manager_local")
        updates: list[PreferenceUpdate] = []
        for key, after in rounded.items():
            old = before[key]
            if abs(after - old) <= 1e-9:
                continue
            if key == target:
                explanation = (
                    f"Manager feedback ({feedback.reason_code.value}) moved the {key} "
                    f"weight by one bounded step ({after - old:+.4f})."
                )
            else:
                explanation = (
                    f"Renormalized ({after - old:+.4f}) so all objective weights still sum "
                    f"to 1 after the bounded update to {target}."
                )
            updates.append(
                PreferenceUpdate(
                    id=f"update_{uuid.uuid4().hex[:10]}",
                    feedback_id=feedback.id,
                    scope=PreferenceScope.MANAGER,
                    scope_id=scope_id,
                    key=key,
                    before=old,
                    after=after,
                    bounded=abs(after - old) <= 0.05 + 1e-9,
                    explanation=explanation,
                )
            )
        updates.sort(key=lambda update: update.key)
        return PreferenceSnapshot(
            version=version,
            weights=ObjectiveWeights(**rounded),
            updates=updates,
            updated_at=self._now(),
        )

    @staticmethod
    def _preference_move(feedback: DecisionFeedback) -> tuple[str, float]:
        if feedback.verdict is FeedbackVerdict.APPROVE:
            return "preference_fit", 0.02
        if feedback.verdict is FeedbackVerdict.EDIT:
            return "preference_fit", 0.03
        mapping = {
            FeedbackReason.TOO_AGGRESSIVE: ("relationship_risk", 0.03),
            FeedbackReason.TOO_PASSIVE: ("expected_progress", 0.03),
            FeedbackReason.WRONG_BLOCKER: ("evidence_confidence", 0.03),
            FeedbackReason.WRONG_ACTION: ("preference_fit", 0.03),
            FeedbackReason.POLICY_CONCERN: ("relationship_risk", 0.03),
            FeedbackReason.INSUFFICIENT_EVIDENCE: ("evidence_confidence", 0.03),
            FeedbackReason.PREFERENCE_CHANGED: ("revenue_impact", 0.03),
            FeedbackReason.OTHER: ("preference_fit", 0.02),
        }
        return mapping[feedback.reason_code]

    # ------------------------------------------------------------------
    # Stage 8: re-evaluation (protocol completeness)
    # ------------------------------------------------------------------

    def reevaluate(self, deal_id: str, new_event: Event) -> DecisionDiff:
        """Return a diff for a new event.

        W5's orchestration persists the event, decision and diff itself, so it
        does not call this method; it exists so the double fully implements the
        W0 protocol.  The returned diff references an in-memory decision.
        """
        previous = self.reader.latest_decision(deal_id)
        if previous is None:
            raise LookupError("reevaluate requires an earlier decision for this deal")
        current = self.decide(deal_id, DecisionOptions(use_llm=False))
        from app.services.diff import build_decision_diff

        state = self.reconstruct_state(deal_id)
        return build_decision_diff(previous, current, None, state)
