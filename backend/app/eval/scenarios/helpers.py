"""Shared deterministic helpers for building W3 ScenarioBlueprints."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from app.domain.context import (
    ClaimModality,
    ClaimStatus,
    Deliverable,
    DeliverableStatus,
    EventKind,
    PartyRole,
    Platform,
)
from app.domain.intelligence import ActionType, ApprovalTier
from app.eval.scenarios.entities import fmt_usd
from app.eval.scenarios.types import (
    EventBlueprint,
    EvidenceAnnotation,
    FinancialAnchor,
    StakeholderClaimSpec,
)

EST = timezone(timedelta(hours=-5))
MANAGER_ID = "manager_sam"
MANAGER_EMAIL = "email:sam@talentdesk.example"


def ts(year: int, month: int, day: int, hour: int = 10, minute: int = 0) -> datetime:
    """Create a timezone-aware EST timestamp deterministically."""
    return datetime(year, month, day, hour, minute, tzinfo=EST)


def derive_seed(base_seed: int, scenario_id: str) -> int:
    """Derive a stable, platform-independent 31-bit seed from base_seed and scenario_id."""
    digest = hashlib.sha256(f"{base_seed}:{scenario_id}".encode()).digest()
    return int.from_bytes(digest[:4], "big") & 0x7FFFFFFF


def ann(
    quote: str,
    target: str,
    rationale: str,
    supports: bool = True,
) -> EvidenceAnnotation:
    """Build an EvidenceAnnotation whose event_index is populated during rendering."""
    return EvidenceAnnotation(
        event_index=0,
        quote=quote,
        supports=supports,
        target=target,
        rationale=rationale,
    )


def usd(label: str, cents: int) -> FinancialAnchor:
    """Build a FinancialAnchor whose formatted_text is guaranteed consistent with cents."""
    return FinancialAnchor(
        label=label,
        cents=cents,
        event_index=0,
        formatted_text=fmt_usd(cents),
    )


def ev(
    occurred_at: datetime,
    kind: EventKind,
    actor,
    source: str,
    text: str,
    annotations: tuple[EvidenceAnnotation, ...] = (),
    anchors: tuple[FinancialAnchor, ...] = (),
    metadata: dict | None = None,
) -> EventBlueprint:
    return EventBlueprint(
        occurred_at=occurred_at,
        kind=kind,
        actor=actor,
        source=source,
        text=text,
        metadata=dict(metadata or {}),
        annotations=annotations,
        financial_anchors=anchors,
    )


def deliverable(
    del_id: str,
    description: str,
    platform: Platform,
    due_at: datetime | None = None,
    status: DeliverableStatus = DeliverableStatus.PROPOSED,
) -> Deliverable:
    return Deliverable(
        id=del_id,
        description=description,
        platform=platform,
        due_at=due_at,
        status=status,
    )


def claim_spec(
    event_index: int,
    quote: str,
    subject: str,
    predicate: str,
    value,
    status: ClaimStatus,
    modality: ClaimModality,
    party: PartyRole,
    confidence: float,
    authority: str,
    supports: bool = True,
    note: str | None = None,
    claim_id: str | None = None,
) -> StakeholderClaimSpec:
    """Build a stakeholder-attributed claim spec compiled into a W0 Claim."""
    return StakeholderClaimSpec(
        claim_id=claim_id,
        event_index=event_index,
        quote=quote,
        supports=supports,
        subject=subject,
        predicate=predicate,
        value=value,
        status=status,
        modality=modality,
        party=party,
        confidence=confidence,
        authority=authority,
        note=note,
    )


DEFAULT_APPROVAL_TIERS: dict[ActionType, ApprovalTier] = {
    ActionType.ABSTAIN_GATHER_EVIDENCE: ApprovalTier.TIER_A_INTERNAL,
    ActionType.VERIFY_INTERNAL_CONFLICT: ApprovalTier.TIER_A_INTERNAL,
    ActionType.ESCALATE_INTERNAL: ApprovalTier.TIER_A_INTERNAL,
    ActionType.WAIT_FOR_TRIGGER: ApprovalTier.TIER_A_INTERNAL,
    ActionType.SEND_FOLLOWUP: ApprovalTier.TIER_B_EXTERNAL_INFO,
    ActionType.REQUEST_CLARIFICATION: ApprovalTier.TIER_B_EXTERNAL_INFO,
    ActionType.SCHEDULE_CALL: ApprovalTier.TIER_B_EXTERNAL_INFO,
    ActionType.INVOICE_FOLLOWUP: ApprovalTier.TIER_B_EXTERNAL_INFO,
    ActionType.PROPOSE_USAGE_TERMS: ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
    ActionType.COUNTER_OFFER: ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
    ActionType.PREPARE_REDLINE: ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
    ActionType.ACCEPT_TERMS: ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
    ActionType.DECLINE_POLITELY: ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
}


def default_tiers_for(*actions: ActionType) -> dict[str, ApprovalTier]:
    """Return canonical approval tiers for the supplied action types."""
    return {action.value: DEFAULT_APPROVAL_TIERS[action] for action in actions}
