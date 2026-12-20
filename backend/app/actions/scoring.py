"""Multi-objective scoring with fixed, absolute anchors.

Why fixed anchors: normalizing each objective against *only the current
candidate set* makes an irrelevant or blocked candidate shift the scale and can
flip the winner between two good options (rank reversal).  Every objective here
maps a candidate onto a fixed ``[0, 1]`` scale defined by domain anchors, so
adding or removing candidates never changes another candidate's score.

Polarity: all six objectives are benefit-oriented.  ``relationship_risk`` is
relationship *safety* (``1 - risk``): 1.0 is collaborative and trust-preserving,
0.0 is bridge-burning.  The v1 contract keeps the field name; the UI must label
it "Relationship safety (higher = safer)".

These are transparent heuristic scores, not calibrated probabilities and not
financial forecasts.  The anchors are qualitative by design.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.actions.context import ActionContext, StateFacts, as_bool, uncovered_rivals
from app.domain.context import DealState
from app.domain.intelligence import (
    ActionCandidate,
    ActionScore,
    ActionType,
    BlockerCode,
    CandidateSource,
    DiagnosisResult,
    DiagnosisStatus,
    ObjectiveWeights,
    ScoreComponent,
)

WEIGHT_KEYS: tuple[str, ...] = (
    "expected_progress",
    "revenue_impact",
    "relationship_risk",
    "time_to_effect",
    "evidence_confidence",
    "preference_fit",
)

ANCHOR_DESCRIPTIONS: dict[str, dict[str, str]] = {
    "expected_progress": {
        "0.0": "No effect on the root cause (or addresses an unrelated symptom).",
        "0.5": "Clarifies or advances a secondary factor without resolving the blocker.",
        "1.0": "Directly resolves the diagnosed root blocker.",
    },
    "revenue_impact": {
        "0.0": "Loses the deal value (and protected renewal value).",
        "0.5": "Preserves the base deal.",
        "1.0": "Preserves the base deal and captures properly priced add-ons or protects a higher-value renewal.",
    },
    "relationship_risk": {
        "0.0": "Burns the bridge or violates trust; severe fatigue.",
        "0.5": "Neutral or firm.",
        "1.0": "Collaborative, respectful, zero fatigue (safety = 1 - risk).",
    },
    "time_to_effect": {
        "0.0": "More than 14 days or indefinite.",
        "0.5": "Three to seven days.",
        "1.0": "Immediate, under 24 hours.",
    },
    "evidence_confidence": {
        "0.0": "Guesswork; no grounded evidence for the action's preconditions.",
        "0.5": "Indirect evidence supports the action's preconditions.",
        "1.0": "Direct verified quotes support every precondition.",
    },
    "preference_fit": {
        "0.0": "Conflicts with the stated soft preferences.",
        "0.5": "Neutral.",
        "1.0": "Aligns with all known soft preferences.",
    },
}

# Static progress tables per blocker: how directly an action type resolves it.
_DEFAULT_PROGRESS = 0.25
_PROGRESS: dict[BlockerCode, dict[ActionType, float]] = {
    BlockerCode.TERMS_USAGE_RIGHTS: {
        ActionType.PROPOSE_USAGE_TERMS: 0.90,
        ActionType.COUNTER_OFFER: 0.75,
        ActionType.PREPARE_REDLINE: 0.72,
        ActionType.ACCEPT_TERMS: 0.68,
        ActionType.SCHEDULE_CALL: 0.50,
        ActionType.ESCALATE_INTERNAL: 0.45,
        ActionType.REQUEST_CLARIFICATION: 0.42,
        ActionType.VERIFY_INTERNAL_CONFLICT: 0.40,
        ActionType.SEND_FOLLOWUP: 0.15,
        ActionType.WAIT_FOR_TRIGGER: 0.05,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        ActionType.DECLINE_POLITELY: 0.10,
    },
    BlockerCode.TERMS_EXCLUSIVITY: {
        ActionType.PREPARE_REDLINE: 0.85,
        ActionType.COUNTER_OFFER: 0.72,
        ActionType.PROPOSE_USAGE_TERMS: 0.70,
        ActionType.ESCALATE_INTERNAL: 0.60,
        ActionType.SCHEDULE_CALL: 0.55,
        ActionType.ACCEPT_TERMS: 0.55,
        ActionType.REQUEST_CLARIFICATION: 0.45,
        ActionType.VERIFY_INTERNAL_CONFLICT: 0.50,
        ActionType.SEND_FOLLOWUP: 0.15,
        ActionType.WAIT_FOR_TRIGGER: 0.05,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        ActionType.DECLINE_POLITELY: 0.15,
    },
    BlockerCode.TERMS_COMPENSATION: {
        ActionType.COUNTER_OFFER: 0.90,
        ActionType.PROPOSE_USAGE_TERMS: 0.72,
        ActionType.ACCEPT_TERMS: 0.65,
        ActionType.SCHEDULE_CALL: 0.55,
        ActionType.REQUEST_CLARIFICATION: 0.50,
        ActionType.PREPARE_REDLINE: 0.45,
        ActionType.ESCALATE_INTERNAL: 0.40,
        ActionType.SEND_FOLLOWUP: 0.18,
        ActionType.WAIT_FOR_TRIGGER: 0.05,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        ActionType.DECLINE_POLITELY: 0.25,
    },
    BlockerCode.BUDGET_MISMATCH: {
        ActionType.COUNTER_OFFER: 0.78,
        ActionType.PROPOSE_USAGE_TERMS: 0.80,
        ActionType.SCHEDULE_CALL: 0.60,
        ActionType.ESCALATE_INTERNAL: 0.50,
        ActionType.REQUEST_CLARIFICATION: 0.55,
        ActionType.PREPARE_REDLINE: 0.40,
        ActionType.ACCEPT_TERMS: 0.40,
        ActionType.SEND_FOLLOWUP: 0.15,
        ActionType.WAIT_FOR_TRIGGER: 0.05,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        ActionType.DECLINE_POLITELY: 0.45,
    },
    BlockerCode.CONTRACT_LEGAL: {
        ActionType.PREPARE_REDLINE: 0.90,
        ActionType.ESCALATE_INTERNAL: 0.70,
        ActionType.REQUEST_CLARIFICATION: 0.55,
        ActionType.SCHEDULE_CALL: 0.55,
        ActionType.COUNTER_OFFER: 0.40,
        ActionType.PROPOSE_USAGE_TERMS: 0.35,
        ActionType.ACCEPT_TERMS: 0.30,
        ActionType.SEND_FOLLOWUP: 0.15,
        ActionType.WAIT_FOR_TRIGGER: 0.05,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        ActionType.DECLINE_POLITELY: 0.25,
    },
    BlockerCode.INTERNAL_APPROVAL: {
        ActionType.ESCALATE_INTERNAL: 0.90,
        ActionType.VERIFY_INTERNAL_CONFLICT: 0.65,
        ActionType.REQUEST_CLARIFICATION: 0.50,
        ActionType.WAIT_FOR_TRIGGER: 0.25,
        ActionType.SEND_FOLLOWUP: 0.20,
        ActionType.PROPOSE_USAGE_TERMS: 0.35,
        ActionType.COUNTER_OFFER: 0.35,
        ActionType.ACCEPT_TERMS: 0.30,
        ActionType.PREPARE_REDLINE: 0.45,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        ActionType.DECLINE_POLITELY: 0.15,
    },
    BlockerCode.MISSING_INFORMATION: {
        ActionType.REQUEST_CLARIFICATION: 0.90,
        ActionType.VERIFY_INTERNAL_CONFLICT: 0.55,
        ActionType.SCHEDULE_CALL: 0.50,
        ActionType.SEND_FOLLOWUP: 0.45,
        ActionType.ESCALATE_INTERNAL: 0.35,
        ActionType.PROPOSE_USAGE_TERMS: 0.25,
        ActionType.COUNTER_OFFER: 0.25,
        ActionType.ACCEPT_TERMS: 0.20,
        ActionType.PREPARE_REDLINE: 0.30,
        ActionType.WAIT_FOR_TRIGGER: 0.10,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.55,
        ActionType.DECLINE_POLITELY: 0.10,
    },
    BlockerCode.COMMUNICATION_SILENCE: {
        ActionType.SEND_FOLLOWUP: 0.80,
        ActionType.SCHEDULE_CALL: 0.60,
        ActionType.REQUEST_CLARIFICATION: 0.55,
        ActionType.WAIT_FOR_TRIGGER: 0.30,
        ActionType.ESCALATE_INTERNAL: 0.30,
        ActionType.VERIFY_INTERNAL_CONFLICT: 0.25,
        ActionType.PROPOSE_USAGE_TERMS: 0.25,
        ActionType.COUNTER_OFFER: 0.25,
        ActionType.ACCEPT_TERMS: 0.20,
        ActionType.PREPARE_REDLINE: 0.20,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.15,
        ActionType.DECLINE_POLITELY: 0.35,
    },
    BlockerCode.PAYMENT_ISSUE: {
        ActionType.INVOICE_FOLLOWUP: 0.90,
        ActionType.ESCALATE_INTERNAL: 0.45,
        ActionType.REQUEST_CLARIFICATION: 0.50,
        ActionType.COUNTER_OFFER: 0.40,
        ActionType.SEND_FOLLOWUP: 0.30,
        ActionType.WAIT_FOR_TRIGGER: 0.15,
        ActionType.PREPARE_REDLINE: 0.30,
        ActionType.ACCEPT_TERMS: 0.20,
        ActionType.PROPOSE_USAGE_TERMS: 0.20,
        ActionType.VERIFY_INTERNAL_CONFLICT: 0.30,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        ActionType.DECLINE_POLITELY: 0.15,
    },
    BlockerCode.SCHEDULING_DEADLINE: {
        ActionType.COUNTER_OFFER: 0.65,
        ActionType.SCHEDULE_CALL: 0.70,
        ActionType.SEND_FOLLOWUP: 0.55,
        ActionType.REQUEST_CLARIFICATION: 0.50,
        ActionType.ESCALATE_INTERNAL: 0.40,
        ActionType.WAIT_FOR_TRIGGER: 0.20,
        ActionType.PREPARE_REDLINE: 0.35,
        ActionType.PROPOSE_USAGE_TERMS: 0.30,
        ActionType.ACCEPT_TERMS: 0.25,
        ActionType.VERIFY_INTERNAL_CONFLICT: 0.30,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        ActionType.DECLINE_POLITELY: 0.15,
    },
    BlockerCode.EXPLICIT_REJECTION: {
        ActionType.DECLINE_POLITELY: 0.90,
        ActionType.WAIT_FOR_TRIGGER: 0.45,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.25,
        ActionType.ESCALATE_INTERNAL: 0.30,
        ActionType.SEND_FOLLOWUP: 0.05,
        ActionType.COUNTER_OFFER: 0.05,
        ActionType.PROPOSE_USAGE_TERMS: 0.05,
        ActionType.SCHEDULE_CALL: 0.05,
        ActionType.ACCEPT_TERMS: 0.10,
        ActionType.PREPARE_REDLINE: 0.10,
        ActionType.REQUEST_CLARIFICATION: 0.20,
        ActionType.VERIFY_INTERNAL_CONFLICT: 0.10,
        ActionType.INVOICE_FOLLOWUP: 0.10,
    },
    BlockerCode.CONFLICTING_INFORMATION: {
        ActionType.VERIFY_INTERNAL_CONFLICT: 0.80,
        ActionType.REQUEST_CLARIFICATION: 0.80,
        ActionType.SCHEDULE_CALL: 0.60,
        ActionType.ABSTAIN_GATHER_EVIDENCE: 0.55,
        ActionType.ESCALATE_INTERNAL: 0.45,
        ActionType.PREPARE_REDLINE: 0.35,
        ActionType.PROPOSE_USAGE_TERMS: 0.25,
        ActionType.COUNTER_OFFER: 0.25,
        ActionType.SEND_FOLLOWUP: 0.15,
        ActionType.ACCEPT_TERMS: 0.10,
        ActionType.WAIT_FOR_TRIGGER: 0.10,
        ActionType.DECLINE_POLITELY: 0.10,
        ActionType.INVOICE_FOLLOWUP: 0.10,
    },
}

_REVENUE_BASE: dict[ActionType, float] = {
    ActionType.ACCEPT_TERMS: 0.55,
    ActionType.PROPOSE_USAGE_TERMS: 0.55,
    ActionType.COUNTER_OFFER: 0.55,
    ActionType.PREPARE_REDLINE: 0.55,
    ActionType.ESCALATE_INTERNAL: 0.45,
    ActionType.VERIFY_INTERNAL_CONFLICT: 0.45,
    ActionType.REQUEST_CLARIFICATION: 0.45,
    ActionType.SCHEDULE_CALL: 0.45,
    ActionType.WAIT_FOR_TRIGGER: 0.45,
    ActionType.SEND_FOLLOWUP: 0.40,
    ActionType.ABSTAIN_GATHER_EVIDENCE: 0.35,
    ActionType.INVOICE_FOLLOWUP: 0.65,
    ActionType.DECLINE_POLITELY: 0.10,
}

_SAFETY_BASE: dict[ActionType, float] = {
    ActionType.WAIT_FOR_TRIGGER: 0.90,
    ActionType.ABSTAIN_GATHER_EVIDENCE: 0.88,
    ActionType.VERIFY_INTERNAL_CONFLICT: 0.88,
    ActionType.REQUEST_CLARIFICATION: 0.85,
    ActionType.SCHEDULE_CALL: 0.80,
    ActionType.SEND_FOLLOWUP: 0.75,
    ActionType.ACCEPT_TERMS: 0.75,
    ActionType.INVOICE_FOLLOWUP: 0.70,
    ActionType.PROPOSE_USAGE_TERMS: 0.65,
    ActionType.COUNTER_OFFER: 0.60,
    ActionType.PREPARE_REDLINE: 0.60,
    ActionType.ESCALATE_INTERNAL: 0.60,
    ActionType.DECLINE_POLITELY: 0.55,
}

_TIME_BASE: dict[ActionType, float] = {
    ActionType.SEND_FOLLOWUP: 0.90,
    ActionType.ACCEPT_TERMS: 0.85,
    ActionType.DECLINE_POLITELY: 0.80,
    ActionType.INVOICE_FOLLOWUP: 0.60,
    ActionType.REQUEST_CLARIFICATION: 0.60,
    ActionType.SCHEDULE_CALL: 0.80,
    ActionType.ESCALATE_INTERNAL: 0.50,
    ActionType.VERIFY_INTERNAL_CONFLICT: 0.40,
    ActionType.COUNTER_OFFER: 0.40,
    ActionType.PROPOSE_USAGE_TERMS: 0.40,
    ActionType.PREPARE_REDLINE: 0.35,
    ActionType.ABSTAIN_GATHER_EVIDENCE: 0.20,
    ActionType.WAIT_FOR_TRIGGER: 0.10,
}

_SUBSTANTIVE = frozenset(
    {
        BlockerCode.TERMS_USAGE_RIGHTS,
        BlockerCode.TERMS_EXCLUSIVITY,
        BlockerCode.TERMS_COMPENSATION,
        BlockerCode.CONTRACT_LEGAL,
        BlockerCode.BUDGET_MISMATCH,
        BlockerCode.PAYMENT_ISSUE,
        BlockerCode.INTERNAL_APPROVAL,
        BlockerCode.CONFLICTING_INFORMATION,
    }
)


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _primary(diagnosis: DiagnosisResult) -> BlockerCode | None:
    return diagnosis.primary_code if diagnosis.status is DiagnosisStatus.DIAGNOSED else None


def _num(params: Mapping[str, object], *keys: str) -> int | None:
    for key in keys:
        value = params.get(key)
        if isinstance(value, bool):
            continue
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            return int(value)
    return None


def _acceptance_clears_blockers(candidate: ActionCandidate, context: ActionContext) -> bool:
    """Whether accepting the offered terms actually resolves the open terms."""

    value = _num(candidate.params, "value_cents", "total_value_cents")
    floor = context.rate_floor
    if floor is not None and (value is None or value < floor):
        return False
    grants_media = as_bool(candidate.params.get("perpetual"), False) or as_bool(
        candidate.params.get("paid_media"), False
    )
    if grants_media and not (_num(candidate.params, "usage_compensation_cents") or 0) > 0:
        return False
    days = _num(candidate.params, "exclusivity_days")
    if days and days > context.exclusivity_max_allowed_days:
        return False
    carveouts = [
        str(c) for c in (candidate.params.get("exclusivity_carveouts") or []) if isinstance(c, str)
    ]
    open_rivals = uncovered_rivals(context.uncovered_rivals, carveouts, unnamed_grant=False)
    return not (days and open_rivals)


def expected_progress(
    candidate: ActionCandidate,
    diagnosis: DiagnosisResult,
    context: ActionContext | None = None,
) -> float:
    primary = _primary(diagnosis)
    if diagnosis.status is DiagnosisStatus.INSUFFICIENT_EVIDENCE:
        # Below the evidence threshold, gathering evidence internally comes
        # before any client-facing ask (AUD-014): an external question is a
        # position too, so it ranks just below abstention, never above it.
        table = {
            ActionType.ABSTAIN_GATHER_EVIDENCE: 1.00,
            ActionType.REQUEST_CLARIFICATION: 0.30,
            ActionType.VERIFY_INTERNAL_CONFLICT: 0.55,
            ActionType.WAIT_FOR_TRIGGER: 0.20,
        }
        return table.get(candidate.type, 0.25)
    if diagnosis.status is DiagnosisStatus.NO_ACTIVE_BLOCKER:
        if candidate.id == "act_escalate_creator_countersign":
            return 0.92
        table = {
            ActionType.WAIT_FOR_TRIGGER: 0.85,
            ActionType.SEND_FOLLOWUP: 0.45,
            ActionType.ACCEPT_TERMS: 0.55,
            ActionType.PROPOSE_USAGE_TERMS: 0.40,
            ActionType.DECLINE_POLITELY: 0.35,
        }
        return table.get(candidate.type, 0.30)
    if primary is None:
        return 0.30
    score = _PROGRESS.get(primary, {}).get(candidate.type, _DEFAULT_PROGRESS)

    gate = next(
        (h.sub_code for h in diagnosis.hypotheses if h.code is primary and h.sub_code), None
    )
    hypothesis_codes = [
        h.code
        for h in diagnosis.hypotheses
        if h.causal_role is not None
        and h.causal_role.value in {"root_cause", "interacting_root"}
    ]
    # A candidate that resolves any open root blocker deserves the progress of
    # the blocker it resolves best, not only the primary code's table row.
    for other in hypothesis_codes:
        if other is primary or other is BlockerCode.INTERNAL_APPROVAL:
            continue
        other_progress = _PROGRESS.get(other, {}).get(candidate.type, 0.0)
        score = max(score, other_progress)
    soft_usage_gate = (
        primary is BlockerCode.TERMS_USAGE_RIGHTS
        and gate
        in {"usage_confirmation_pending", "usage_duration", "usage_scope"}
        and len(set(hypothesis_codes)) == 1
    )
    park_primary = primary in {
        BlockerCode.TERMS_COMPENSATION,
        BlockerCode.TERMS_USAGE_RIGHTS,
    }
    if candidate.id == "act_decline_partial_offer":
        score = 1.0
        return _clamp(score)
    if (
        candidate.id == "act_park_no_zopa"
        and park_primary
        and context is not None
        and context.rate_floor is not None
        and context.brand_budget_ceiling_cents is not None
        and context.rate_floor > context.brand_budget_ceiling_cents
    ):
        score = max(score, 0.98)
    if primary is BlockerCode.SCHEDULING_DEADLINE and gate == "scheduling_preference":
        score = {
            ActionType.REQUEST_CLARIFICATION: 0.68,
            ActionType.SCHEDULE_CALL: 0.68,
            ActionType.PROPOSE_USAGE_TERMS: 0.45,
            ActionType.ESCALATE_INTERNAL: 0.45,
            ActionType.SEND_FOLLOWUP: 0.45,
            ActionType.WAIT_FOR_TRIGGER: 0.20,
            ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        }.get(candidate.type, 0.25)
    elif primary is BlockerCode.SCHEDULING_DEADLINE:
        score = {
            ActionType.REQUEST_CLARIFICATION: 0.74,
            ActionType.SEND_FOLLOWUP: 0.58,
            ActionType.SCHEDULE_CALL: 0.62,
            ActionType.ESCALATE_INTERNAL: 0.42,
            ActionType.PREPARE_REDLINE: 0.32,
            ActionType.COUNTER_OFFER: 0.50,
            ActionType.PROPOSE_USAGE_TERMS: 0.45,
            ActionType.ACCEPT_TERMS: 0.20,
            ActionType.WAIT_FOR_TRIGGER: 0.20,
            ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        }.get(candidate.type, 0.25)
        if candidate.id == "act_confirm_revised_timeline":
            score = 0.78
    elif soft_usage_gate:
        score = {
            ActionType.PROPOSE_USAGE_TERMS: 0.70,
            ActionType.SEND_FOLLOWUP: 0.66,
            ActionType.SCHEDULE_CALL: 0.55,
            ActionType.COUNTER_OFFER: 0.50,
            ActionType.ACCEPT_TERMS: 0.58,
            ActionType.REQUEST_CLARIFICATION: 0.48,
            ActionType.PREPARE_REDLINE: 0.45,
            ActionType.WAIT_FOR_TRIGGER: 0.10,
            ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        }.get(candidate.type, 0.25)
    elif primary is BlockerCode.TERMS_COMPENSATION and gate == "noncash_compensation":
        score = {
            ActionType.COUNTER_OFFER: 0.60,
            ActionType.REQUEST_CLARIFICATION: 0.57,
            ActionType.SEND_FOLLOWUP: 0.55,
            ActionType.SCHEDULE_CALL: 0.48,
            ActionType.PROPOSE_USAGE_TERMS: 0.45,
            ActionType.ACCEPT_TERMS: 0.48,
            ActionType.PREPARE_REDLINE: 0.35,
            ActionType.ESCALATE_INTERNAL: 0.35,
            ActionType.DECLINE_POLITELY: 0.30,
            ActionType.WAIT_FOR_TRIGGER: 0.08,
            ActionType.ABSTAIN_GATHER_EVIDENCE: 0.10,
        }.get(candidate.type, 0.25)
    if (
        BlockerCode.CONTRACT_LEGAL in hypothesis_codes
        and candidate.type
        in {ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS, ActionType.ACCEPT_TERMS}
        and not candidate.params.get("disclosure_required")
        and not candidate.params.get("disclosure_remediation")
    ):
        score -= 0.20
    if (
        BlockerCode.CONFLICTING_INFORMATION in hypothesis_codes
        and candidate.type
        in {ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS, ActionType.ACCEPT_TERMS}
    ):
        score -= 0.20
    if primary is BlockerCode.INTERNAL_APPROVAL and gate == "approval_in_window":
        # The approver committed to a window that has not elapsed: waiting is
        # the progress-maximizing move; pushing or escalating early is not.
        if candidate.type is ActionType.WAIT_FOR_TRIGGER:
            return 0.90
        if candidate.type in {ActionType.ESCALATE_INTERNAL, ActionType.SEND_FOLLOWUP}:
            return min(score, 0.35)
    if candidate.type is ActionType.ESCALATE_INTERNAL and primary is BlockerCode.INTERNAL_APPROVAL:
        # Escalate to whoever actually holds the gate: the creator when their
        # sign-off is pending, otherwise the internal approver path.
        to_creator = candidate.params.get("to") == "creator"
        score += 0.05 if (gate == "creator_signoff") == to_creator else -0.05

    kind = candidate.params.get("kind")
    if kind == "scope_adjustment" and primary in {
        BlockerCode.BUDGET_MISMATCH,
        BlockerCode.TERMS_COMPENSATION,
    }:
        score += 0.08
    if kind == "compensation_structure" and primary in {
        BlockerCode.TERMS_COMPENSATION,
        BlockerCode.PAYMENT_ISSUE,
    }:
        score += 0.05
    if candidate.params.get("unbundled_line_items"):
        score += 0.03
    if (
        candidate.type is ActionType.SEND_FOLLOWUP
        and primary in _SUBSTANTIVE
        and not soft_usage_gate
    ):
        score -= 0.10
    if candidate.type is ActionType.ACCEPT_TERMS and primary in _SUBSTANTIVE:
        if context is not None and _acceptance_clears_blockers(candidate, context):
            score += 0.20
        else:
            score -= 0.05
    below_floor_park = (
        candidate.id == "act_park_no_zopa"
        and park_primary
        and context is not None
        and context.rate_floor is not None
        and context.brand_budget_ceiling_cents is not None
        and context.rate_floor > context.brand_budget_ceiling_cents
    )
    if (
        candidate.type is ActionType.DECLINE_POLITELY
        and candidate.id != "act_decline_partial_offer"
        and not below_floor_park
        and primary
        not in {
            BlockerCode.EXPLICIT_REJECTION,
            BlockerCode.BUDGET_MISMATCH,
        }
    ):
        score -= 0.15
    if candidate.type is ActionType.WAIT_FOR_TRIGGER and primary in _SUBSTANTIVE:
        score -= 0.05
    return _clamp(score)


def revenue_impact(candidate: ActionCandidate, context: ActionContext) -> float:
    base = _REVENUE_BASE.get(candidate.type, 0.45)
    value = context.deal_value_cents or context.current_offer_cents or 0
    addon = 0
    addon += _num(candidate.params, "usage_compensation_cents", "compensation_cents") or 0
    addon += _num(candidate.params, "exclusivity_uplift_cents") or 0
    if addon > 0:
        # Captured add-on value relative to the existing deal, capped: a
        # qualitative band, not a financial forecast.
        base += min(0.25, 0.5 * addon / max(value, addon, 1))
    if candidate.params.get("kind") == "scope_adjustment":
        base = 0.60
    if candidate.type is ActionType.ACCEPT_TERMS:
        price = _num(candidate.params, "value_cents", "total_value_cents")
        if context.rate_floor is not None and price is not None and price < context.rate_floor:
            base -= 0.25
        else:
            base += 0.05
    return _clamp(base)


def relationship_safety(candidate: ActionCandidate, context: ActionContext) -> float:
    base = _SAFETY_BASE.get(candidate.type, 0.6)
    if candidate.id in {"act_park_no_zopa", "act_decline_partial_offer"}:
        base = max(base, 0.75)
    if context.preference_bool("relationship_first"):
        base += 0.03
    if (
        candidate.params.get("exclusivity_carveouts")
        and candidate.type is not ActionType.PREPARE_REDLINE
    ):
        # An offer that already honors the creator's carve-outs is the safer
        # message; a redline carries the carve-out as its subject, not a concession.
        base += 0.05
    if candidate.params.get("tone") == "concise":
        base += 0.02
    if candidate.type is ActionType.SEND_FOLLOWUP and (
        context.followups_in_window() >= context.max_followups_per_window
    ):
        base -= 0.12
    if as_bool(candidate.params.get("account_level_access"), False):
        base -= 0.015
    if as_bool(candidate.params.get("pressure"), False):
        base -= 0.015
    term_days = _num(candidate.params, "term_days")
    if term_days is not None and term_days >= 365:
        # A multi-year lock-in is a bigger ask on the relationship than a
        # short, renegotiable window.
        base -= 0.015
    return _clamp(base)


def time_to_effect(candidate: ActionCandidate, context: ActionContext) -> float:
    base = _TIME_BASE.get(candidate.type, 0.4)
    if candidate.type is ActionType.WAIT_FOR_TRIGGER and context.next_trigger_at is not None:
        days = max(0.0, (context.next_trigger_at - context.now).total_seconds() / 86400.0)
        base = 0.6 if days <= 2 else (0.3 if days <= 7 else 0.1)
    if as_bool(candidate.params.get("requires_external_round"), False):
        base -= 0.10
    return _clamp(base)


def evidence_confidence(
    candidate: ActionCandidate,
    diagnosis: DiagnosisResult,
    facts: StateFacts,
) -> float:
    score = 0.25
    references = candidate.evidence
    if references:
        score += min(0.30, 0.15 * len(references))
        known = facts.evidence_event_ids()
        if all(reference.event_id in known for reference in references):
            score += 0.15
        else:
            score -= 0.10
    primary = _primary(diagnosis)
    if primary is not None and candidate.type in _PROGRESS.get(primary, {}):
        score += 0.15
    if diagnosis.hypotheses and diagnosis.hypotheses[0].confidence >= 0.7:
        score += 0.10
    if candidate.source is CandidateSource.LLM:
        score -= 0.05
    return _clamp(score)


def preference_fit(candidate: ActionCandidate, context: ActionContext) -> float:
    score = 0.5
    if context.preference_bool("prefers_async_email"):
        if candidate.type is ActionType.SCHEDULE_CALL:
            score -= 0.10
        elif candidate.type in {
            ActionType.SEND_FOLLOWUP,
            ActionType.REQUEST_CLARIFICATION,
            ActionType.PROPOSE_USAGE_TERMS,
            ActionType.COUNTER_OFFER,
        }:
            score += 0.05
    if context.preference_bool("requires_paid_media_compensation"):
        grants_media = as_bool(candidate.params.get("paid_media"), False)
        if grants_media and not _num(
            candidate.params, "compensation_cents", "usage_compensation_cents"
        ):
            score -= 0.30
    if context.preference_bool("relationship_first"):
        score += (_SAFETY_BASE.get(candidate.type, 0.6) - 0.5) * 0.30
    if context.preference_bool("speed_first"):
        score += (_TIME_BASE.get(candidate.type, 0.4) - 0.5) * 0.30
    if context.preference_bool("prefers_concise") and len(candidate.description) > 180:
        score -= 0.05
    if context.boundary("account_level_whitelisting") is False and as_bool(
        candidate.params.get("account_level_access"), False
    ):
        score -= 0.30
    return _clamp(score)


def heuristic_confidence(score: ActionScore, diagnosis: DiagnosisResult) -> float:
    """Transparent heuristic, explicitly not a calibrated probability."""

    evidence_component = next(
        (
            component.normalized
            for component in score.components
            if component.name == "evidence_confidence"
        ),
        0.3,
    )
    diagnosis_confidence = diagnosis.hypotheses[0].confidence if diagnosis.hypotheses else 0.3
    return round(_clamp(0.4 * evidence_component + 0.4 * diagnosis_confidence + 0.2), 3)


@dataclass(frozen=True)
class ScoringDetail:
    score: ActionScore
    notes: Mapping[str, str]


def score_candidate(
    candidate: ActionCandidate,
    state: DealState,
    diagnosis: DiagnosisResult,
    context: ActionContext,
    weights: ObjectiveWeights,
) -> ScoringDetail:
    facts = StateFacts(state)
    values: dict[str, float] = {
        "expected_progress": expected_progress(candidate, diagnosis, context),
        "revenue_impact": revenue_impact(candidate, context),
        "relationship_risk": relationship_safety(candidate, context),
        "time_to_effect": time_to_effect(candidate, context),
        "evidence_confidence": evidence_confidence(candidate, diagnosis, facts),
        "preference_fit": preference_fit(candidate, context),
    }
    components = [
        ScoreComponent(
            name=name,
            raw=values[name],
            normalized=values[name],
            weight=getattr(weights, name),
            contribution=round(values[name] * getattr(weights, name), 6),
        )
        for name in WEIGHT_KEYS
    ]
    score = ActionScore(
        candidate_id=candidate.id,
        total=round(sum(component.contribution for component in components), 6),
        components=components,
        heuristic_confidence=0.0,
    )
    score = score.model_copy(
        update={"heuristic_confidence": heuristic_confidence(score, diagnosis)}
    )
    notes = {
        name: (
            f"anchored {values[name]:.2f}: "
            f"{ANCHOR_DESCRIPTIONS[name]['0.0'] if values[name] < 0.34 else ANCHOR_DESCRIPTIONS[name]['0.5'] if values[name] < 0.67 else ANCHOR_DESCRIPTIONS[name]['1.0']}"
        )
        for name in WEIGHT_KEYS
    }
    return ScoringDetail(score=score, notes=notes)


def component_values(score: ActionScore) -> dict[str, float]:
    """Objective vector used for Pareto dominance (all objectives maximize)."""

    return {component.name: component.normalized for component in score.components}
