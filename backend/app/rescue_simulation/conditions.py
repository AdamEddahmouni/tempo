"""Commercial conditions the rescue simulator keeps unresolved or resolves.

Two layers exist on purpose:

* this module derives manager-readable conditions from recorded facts and the
  hypothetical context, so a missing fact stays ``unknown`` instead of turning
  into a confirmed one;
* :mod:`app.rescue_simulation.replay` re-runs the real deterministic policy
  rules over synthetic candidates, so the preview is backed by engine code and
  not only by this summary.

Evidence on a condition is always a reference already present in the deal
state.  Hypothetical values carry no evidence because no event exists for them.
"""

from __future__ import annotations

from enum import Enum

from pydantic import Field

from app.actions.context import (
    BUDGET_SUBJECTS,
    CONSENT_SUBJECTS,
    DISCLOSURE_SUBJECTS,
    EXCLUSIVITY_SUBJECTS,
    OFFER_SUBJECTS,
    RATE_FLOOR_SUBJECTS,
    REJECTION_SUBJECTS,
    USAGE_SUBJECTS,
    WHITELISTING_SUBJECTS,
    ActionContext,
    StateFacts,
    as_bool,
    normalize_key,
)
from app.domain.base import ContractModel
from app.domain.context import ClaimModality, DealState, EvidenceRef
from app.domain.intelligence import BlockerCode, DiagnosisResult
from app.rescue_simulation.changes import (
    PaidUsageChange,
    SimulationChanges,
    SimulationField,
)


class ConditionId(str, Enum):
    BRAND_BUDGET = "brand_budget"
    CREATOR_RATE_FLOOR = "creator_rate_floor"
    PAID_USAGE_COMPENSATION = "paid_usage_compensation"
    USAGE_DURATION_LIMIT = "usage_duration_limit"
    EXCLUSIVITY_OVERLAP = "exclusivity_overlap"
    EXCLUSIVITY_DURATION_LIMIT = "exclusivity_duration_limit"
    CREATOR_CONSENT = "creator_consent"
    DISCLOSURE = "disclosure"
    DEAL_TERMINAL = "deal_terminal"


class ConditionStatus(str, Enum):
    SATISFIED = "satisfied"
    BLOCKED = "blocked"
    WARNING = "warning"
    UNKNOWN = "unknown"
    NOT_APPLICABLE = "not_applicable"


class ConditionOutcome(ContractModel):
    """One condition after a preview, with its evidence and hypothetical flag."""

    id: ConditionId
    label: str
    status: ConditionStatus
    detail: str
    hypothetical: bool = False
    affects: list[SimulationField] = Field(default_factory=list)
    evidence: list[EvidenceRef] = Field(default_factory=list)


class ConditionDelta(ContractModel):
    """What one assumption did to one condition."""

    condition: ConditionId
    label: str
    before: ConditionStatus
    after: ConditionStatus
    direction: str = Field(description="resolved, worsened, changed or unchanged")


_LABELS: dict[ConditionId, str] = {
    ConditionId.BRAND_BUDGET: "Brand budget",
    ConditionId.CREATOR_RATE_FLOOR: "Creator rate floor",
    ConditionId.PAID_USAGE_COMPENSATION: "Paid usage compensation",
    ConditionId.USAGE_DURATION_LIMIT: "Usage duration",
    ConditionId.EXCLUSIVITY_OVERLAP: "Exclusivity overlap",
    ConditionId.EXCLUSIVITY_DURATION_LIMIT: "Exclusivity duration",
    ConditionId.CREATOR_CONSENT: "Creator consent",
    ConditionId.DISCLOSURE: "Disclosure",
    ConditionId.DEAL_TERMINAL: "Deal status",
}

_AFFECTS: dict[ConditionId, tuple[SimulationField, ...]] = {
    ConditionId.BRAND_BUDGET: (SimulationField.BRAND_BUDGET, SimulationField.BRAND_OFFER),
    ConditionId.CREATOR_RATE_FLOOR: (SimulationField.BRAND_OFFER,),
    ConditionId.PAID_USAGE_COMPENSATION: (
        SimulationField.PAID_USAGE,
        SimulationField.USAGE_COMPENSATION,
    ),
    ConditionId.USAGE_DURATION_LIMIT: (SimulationField.USAGE_DURATION,),
    ConditionId.EXCLUSIVITY_OVERLAP: (
        SimulationField.EXCLUSIVITY_DURATION,
        SimulationField.EXISTING_PARTNER_CARVEOUT,
    ),
    ConditionId.EXCLUSIVITY_DURATION_LIMIT: (SimulationField.EXCLUSIVITY_DURATION,),
    ConditionId.CREATOR_CONSENT: (),
    ConditionId.DISCLOSURE: (),
    ConditionId.DEAL_TERMINAL: (),
}


def _money(cents: int | None) -> str:
    return "an unknown amount" if cents is None else f"${cents / 100:,.0f}"


def _dedupe_refs(refs: list[EvidenceRef], limit: int = 3) -> list[EvidenceRef]:
    seen: set[tuple[str, str]] = set()
    out: list[EvidenceRef] = []
    for ref in refs:
        key = (ref.event_id, ref.quote)
        if key in seen:
            continue
        seen.add(key)
        out.append(ref)
        if len(out) >= limit:
            break
    return out


def _evidence(
    facts: StateFacts,
    subjects: tuple[str, ...],
    predicates: tuple[str, ...] | None = None,
    *,
    limit: int = 3,
) -> list[EvidenceRef]:
    refs: list[EvidenceRef] = []
    for claim in facts.matching(subjects, predicates):
        refs.extend(claim.evidence)
    return _dedupe_refs(refs, limit)


def _recorded_paid_rights(facts: StateFacts) -> bool:
    for predicate in (
        "perpetual",
        "paid_media_allowed",
        "paid_media",
        "raw_footage_included",
        "raw_footage",
        "retail_display_unpriced",
    ):
        if as_bool(facts.value(USAGE_SUBJECTS, (predicate,), False)):
            return True
    level = facts.value(
        WHITELISTING_SUBJECTS, ("access_level", "whitelisting_level", "account_level")
    )
    if isinstance(level, bool):
        return level
    return level not in (None, "", "none")


def _recorded_usage_compensation(facts: StateFacts) -> int | None:
    return facts.int_value(USAGE_SUBJECTS, ("compensation_cents", "paid_media_compensation_cents"))


def _disclosure_defect(facts: StateFacts) -> str | None:
    status = facts.value(DISCLOSURE_SUBJECTS, ("status",))
    if isinstance(status, str) and status.strip().lower() in {
        "missing",
        "buried",
        "weakened",
        "omitted",
    }:
        return status.strip().lower()
    for predicate in ("weakened", "omitted"):
        if as_bool(facts.value(DISCLOSURE_SUBJECTS, (predicate,), False)):
            return f"{predicate} disclosure"
    for predicate in ("omit_ad_disclosure", "weaken_ad_disclosure"):
        if as_bool(facts.value(("compliance",), (predicate,), False)):
            return "brand asked to omit or weaken the ad disclosure"
    return None


def _is_terminal(facts: StateFacts, diagnosis: DiagnosisResult) -> bool:
    if diagnosis.primary_code is BlockerCode.EXPLICIT_REJECTION:
        return True
    if any(h.code is BlockerCode.EXPLICIT_REJECTION for h in diagnosis.hypotheses):
        return True
    if facts.rejected(REJECTION_SUBJECTS, ("status", "rejected")):
        return True
    status = facts.value(REJECTION_SUBJECTS, ("status",))
    return isinstance(status, str) and status.strip().lower() in {"rejected", "declined", "lost"}


def _consent_obstruction(facts: StateFacts) -> str | None:
    """A revocation, conditional status or non-creator author overrides a flag.

    The host context is authoritative for consent, but a boolean flag must not
    outrank a recorded withdrawal or a conditional status.  This is a
    conservative second check, not a re-implementation of consent verification.
    """

    for claim in facts.matching(CONSENT_SUBJECTS):
        predicate = normalize_key(claim.predicate)
        value = claim.value
        if predicate in {"revoked", "withdrawn", "rescinded", "withdraw", "revoke"} and as_bool(
            value, False
        ):
            return "the record contains a revocation or withdrawal"
        if predicate in {"status", "state"} and isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in {
                "revoked",
                "withdrawn",
                "rescinded",
                "conditional",
                "pending",
                "rejected",
                "ambiguous",
                "absent",
                "none",
            }:
                return f"the consent status is '{lowered}'"
        if claim.modality is ClaimModality.REJECTED:
            return "a consent claim was rejected"
    for claim in facts.matching(("creator_approval",), ("status", "pending", "approved")):
        predicate = normalize_key(claim.predicate)
        if predicate == "status" and isinstance(claim.value, str):
            lowered = claim.value.strip().lower()
            if lowered in {"pending", "conditional", "rejected", "revoked", "withdrawn"}:
                return f"creator approval is '{lowered}'"
        if predicate == "pending" and as_bool(claim.value, False):
            return "creator approval is pending"
        if predicate == "approved" and as_bool(claim.value, True) is False:
            return "creator approval was refused"
    return None


def _outcome(
    condition: ConditionId,
    status: ConditionStatus,
    detail: str,
    *,
    changes: SimulationChanges,
    evidence: list[EvidenceRef] | None = None,
) -> ConditionOutcome:
    affects = _AFFECTS[condition]
    active = set(changes.active_fields())
    return ConditionOutcome(
        id=condition,
        label=_LABELS[condition],
        status=status,
        detail=detail,
        hypothetical=any(field in active for field in affects),
        affects=list(affects),
        evidence=evidence or [],
    )


def evaluate_conditions(
    state: DealState,
    context: ActionContext,
    diagnosis: DiagnosisResult,
    changes: SimulationChanges,
) -> list[ConditionOutcome]:
    """Summarize every commercial condition for one (hypothetical) context.

    The same recorded facts are used for the baseline and the preview; only the
    context and ``changes`` differ, so a status change is always attributable to
    an assumption rather than to re-extraction.
    """

    facts = StateFacts(state)
    outcomes: list[ConditionOutcome] = []

    # -- brand budget -------------------------------------------------------
    budget = context.brand_budget_ceiling_cents
    offer = context.current_offer_cents
    floor = context.rate_floor
    if budget is None:
        outcomes.append(
            _outcome(
                ConditionId.BRAND_BUDGET,
                ConditionStatus.UNKNOWN,
                "No brand budget is on record, so a budget assumption cannot be checked "
                "against a real ceiling.",
                changes=changes,
                evidence=_evidence(facts, BUDGET_SUBJECTS),
            )
        )
    elif floor is not None and budget < floor:
        outcomes.append(
            _outcome(
                ConditionId.BRAND_BUDGET,
                ConditionStatus.BLOCKED,
                f"The budget {_money(budget)} is below the creator floor {_money(floor)}; even a "
                "fully authorized budget cannot meet the floor.",
                changes=changes,
                evidence=_evidence(facts, BUDGET_SUBJECTS),
            )
        )
    elif offer is not None and offer > budget:
        outcomes.append(
            _outcome(
                ConditionId.BRAND_BUDGET,
                ConditionStatus.BLOCKED,
                f"The current offer {_money(offer)} exceeds the budget {_money(budget)}.",
                changes=changes,
                evidence=_evidence(facts, BUDGET_SUBJECTS),
            )
        )
    elif offer is None:
        outcomes.append(
            _outcome(
                ConditionId.BRAND_BUDGET,
                ConditionStatus.WARNING,
                f"A budget of {_money(budget)} is on record, but no current offer is; headroom "
                "cannot be fully checked.",
                changes=changes,
                evidence=_evidence(facts, BUDGET_SUBJECTS),
            )
        )
    else:
        floor_note = f" and the creator floor {_money(floor)}" if floor is not None else ""
        outcomes.append(
            _outcome(
                ConditionId.BRAND_BUDGET,
                ConditionStatus.SATISFIED,
                f"The budget {_money(budget)} covers the current offer {_money(offer)}"
                f"{floor_note}.",
                changes=changes,
                evidence=_evidence(facts, BUDGET_SUBJECTS),
            )
        )

    # -- creator rate floor -------------------------------------------------
    if floor is None:
        outcomes.append(
            _outcome(
                ConditionId.CREATOR_RATE_FLOOR,
                ConditionStatus.UNKNOWN,
                "No creator rate floor is on record; the offer cannot be checked against it.",
                changes=changes,
                evidence=_evidence(facts, (*RATE_FLOOR_SUBJECTS, *OFFER_SUBJECTS)),
            )
        )
    elif offer is None:
        outcomes.append(
            _outcome(
                ConditionId.CREATOR_RATE_FLOOR,
                ConditionStatus.UNKNOWN,
                f"The creator floor is {_money(floor)}, but no current offer is on record.",
                changes=changes,
                evidence=_evidence(facts, (*RATE_FLOOR_SUBJECTS, *OFFER_SUBJECTS)),
            )
        )
    elif offer < floor:
        outcomes.append(
            _outcome(
                ConditionId.CREATOR_RATE_FLOOR,
                ConditionStatus.BLOCKED,
                f"The current offer {_money(offer)} is below the creator floor {_money(floor)}. "
                "A budget change does not raise the offer.",
                changes=changes,
                evidence=_evidence(facts, (*RATE_FLOOR_SUBJECTS, *OFFER_SUBJECTS)),
            )
        )
    else:
        outcomes.append(
            _outcome(
                ConditionId.CREATOR_RATE_FLOOR,
                ConditionStatus.SATISFIED,
                f"The current offer {_money(offer)} meets the creator floor {_money(floor)}.",
                changes=changes,
                evidence=_evidence(facts, (*RATE_FLOOR_SUBJECTS, *OFFER_SUBJECTS)),
            )
        )

    # -- paid usage ---------------------------------------------------------
    recorded_rights = _recorded_paid_rights(facts)
    recorded_comp = _recorded_usage_compensation(facts)
    if changes.paid_usage is PaidUsageChange.REMOVED:
        if recorded_rights:
            outcomes.append(
                _outcome(
                    ConditionId.PAID_USAGE_COMPENSATION,
                    ConditionStatus.WARNING,
                    "Removed from the hypothetical package, but the record still grants paid "
                    "rights: accepting the recorded terms would still need compensation or a "
                    "creator waiver.",
                    changes=changes,
                    evidence=_evidence(facts, (*USAGE_SUBJECTS, *WHITELISTING_SUBJECTS)),
                )
            )
        else:
            outcomes.append(
                _outcome(
                    ConditionId.PAID_USAGE_COMPENSATION,
                    ConditionStatus.SATISFIED,
                    "No paid-media usage remains in the hypothetical package or the record.",
                    changes=changes,
                    evidence=_evidence(facts, (*USAGE_SUBJECTS, *WHITELISTING_SUBJECTS)),
                )
            )
    elif changes.paid_usage is PaidUsageChange.INCLUDED or recorded_rights:
        effective_comp = (
            changes.usage_compensation_cents
            if changes.usage_compensation_cents is not None
            else recorded_comp
        )
        assumed = (
            changes.usage_compensation_cents is not None
            and changes.usage_compensation_cents != recorded_comp
        )
        assumed_note = (
            " This figure is assumed: the acceptance replay still uses the recorded terms."
            if assumed
            else ""
        )
        if effective_comp is not None and effective_comp > 0:
            outcomes.append(
                _outcome(
                    ConditionId.PAID_USAGE_COMPENSATION,
                    ConditionStatus.SATISFIED,
                    f"Paid usage is paired with {_money(effective_comp)} of compensation."
                    f"{assumed_note}",
                    changes=changes,
                    evidence=_evidence(facts, (*USAGE_SUBJECTS, *WHITELISTING_SUBJECTS)),
                )
            )
        elif context.usage_compensation_waived:
            outcomes.append(
                _outcome(
                    ConditionId.PAID_USAGE_COMPENSATION,
                    ConditionStatus.SATISFIED,
                    "The creator explicitly waived separate usage compensation on record.",
                    changes=changes,
                    evidence=_evidence(facts, (*USAGE_SUBJECTS, *WHITELISTING_SUBJECTS)),
                )
            )
        else:
            outcomes.append(
                _outcome(
                    ConditionId.PAID_USAGE_COMPENSATION,
                    ConditionStatus.BLOCKED,
                    "Paid-media, perpetual, whitelisting or raw-footage usage is in the package "
                    "without separate compensation or an explicit creator waiver.",
                    changes=changes,
                    evidence=_evidence(facts, (*USAGE_SUBJECTS, *WHITELISTING_SUBJECTS)),
                )
            )
    else:
        outcomes.append(
            _outcome(
                ConditionId.PAID_USAGE_COMPENSATION,
                ConditionStatus.NOT_APPLICABLE,
                "No paid-media usage is in the hypothetical package or the record.",
                changes=changes,
            )
        )

    # -- usage duration -----------------------------------------------------
    recorded_usage_days = facts.int_value(USAGE_SUBJECTS, ("duration_days", "term_days"))
    usage_days = (
        changes.usage_duration_days
        if changes.usage_duration_days is not None
        else recorded_usage_days
    )
    usage_max = context.usage_max_allowed_days
    perpetual = as_bool(facts.value(USAGE_SUBJECTS, ("perpetual",), False))
    if perpetual and usage_max is not None:
        outcomes.append(
            _outcome(
                ConditionId.USAGE_DURATION_LIMIT,
                ConditionStatus.BLOCKED,
                f"Perpetual usage exceeds the creator's {usage_max}-day usage maximum.",
                changes=changes,
                evidence=_evidence(facts, USAGE_SUBJECTS),
            )
        )
    elif usage_days is None:
        outcomes.append(
            _outcome(
                ConditionId.USAGE_DURATION_LIMIT,
                ConditionStatus.UNKNOWN,
                "No usage duration is recorded or assumed.",
                changes=changes,
                evidence=_evidence(facts, USAGE_SUBJECTS),
            )
        )
    elif usage_max is None:
        outcomes.append(
            _outcome(
                ConditionId.USAGE_DURATION_LIMIT,
                ConditionStatus.UNKNOWN,
                f"{usage_days}-day usage has no recorded creator maximum, so it cannot be "
                "verified.",
                changes=changes,
                evidence=_evidence(facts, USAGE_SUBJECTS),
            )
        )
    elif usage_days > usage_max:
        outcomes.append(
            _outcome(
                ConditionId.USAGE_DURATION_LIMIT,
                ConditionStatus.BLOCKED,
                f"{usage_days}-day usage exceeds the creator's {usage_max}-day maximum.",
                changes=changes,
                evidence=_evidence(facts, USAGE_SUBJECTS),
            )
        )
    else:
        outcomes.append(
            _outcome(
                ConditionId.USAGE_DURATION_LIMIT,
                ConditionStatus.SATISFIED,
                f"{usage_days}-day usage is within the creator's {usage_max}-day maximum.",
                changes=changes,
                evidence=_evidence(facts, USAGE_SUBJECTS),
            )
        )

    # -- exclusivity --------------------------------------------------------
    recorded_excl = facts.int_value(EXCLUSIVITY_SUBJECTS, ("duration_days", "days"))
    exclusivity_days = (
        changes.exclusivity_duration_days
        if changes.exclusivity_duration_days is not None
        else recorded_excl
    )
    rivals = context.uncovered_rivals
    if exclusivity_days is None:
        outcomes.append(
            _outcome(
                ConditionId.EXCLUSIVITY_OVERLAP,
                ConditionStatus.UNKNOWN,
                "No exclusivity duration is recorded or assumed; overlap cannot be checked.",
                changes=changes,
                evidence=_evidence(facts, EXCLUSIVITY_SUBJECTS),
            )
        )
    elif exclusivity_days == 0:
        outcomes.append(
            _outcome(
                ConditionId.EXCLUSIVITY_OVERLAP,
                ConditionStatus.NOT_APPLICABLE,
                "No exclusivity is requested in the hypothetical package.",
                changes=changes,
            )
        )
    elif not rivals:
        outcomes.append(
            _outcome(
                ConditionId.EXCLUSIVITY_OVERLAP,
                ConditionStatus.SATISFIED,
                "No uncovered rival exclusivity obligation is on record.",
                changes=changes,
                evidence=_evidence(facts, EXCLUSIVITY_SUBJECTS),
            )
        )
    else:
        outcomes.append(
            _outcome(
                ConditionId.EXCLUSIVITY_OVERLAP,
                ConditionStatus.BLOCKED,
                f"{exclusivity_days}-day exclusivity overlaps the active "
                f"{', '.join(rivals)} obligation{'s' if len(rivals) > 1 else ''} with no "
                "carve-out.",
                changes=changes,
                evidence=_evidence(facts, EXCLUSIVITY_SUBJECTS),
            )
        )

    limit = context.exclusivity_max_allowed_days
    if exclusivity_days is None:
        outcomes.append(
            _outcome(
                ConditionId.EXCLUSIVITY_DURATION_LIMIT,
                ConditionStatus.UNKNOWN,
                f"No exclusivity duration is recorded or assumed; the creator's {limit}-day "
                "maximum cannot be checked.",
                changes=changes,
                evidence=_evidence(facts, EXCLUSIVITY_SUBJECTS),
            )
        )
    elif exclusivity_days > limit:
        outcomes.append(
            _outcome(
                ConditionId.EXCLUSIVITY_DURATION_LIMIT,
                ConditionStatus.BLOCKED,
                f"{exclusivity_days}-day exclusivity exceeds the creator's {limit}-day maximum "
                "without a priced uplift.",
                changes=changes,
                evidence=_evidence(facts, EXCLUSIVITY_SUBJECTS),
            )
        )
    else:
        outcomes.append(
            _outcome(
                ConditionId.EXCLUSIVITY_DURATION_LIMIT,
                ConditionStatus.SATISFIED,
                f"{exclusivity_days}-day exclusivity is within the creator's {limit}-day maximum.",
                changes=changes,
                evidence=_evidence(facts, EXCLUSIVITY_SUBJECTS),
            )
        )

    # -- consent, disclosure, terminal status -------------------------------
    obstruction = _consent_obstruction(facts)
    if obstruction is not None:
        outcomes.append(
            _outcome(
                ConditionId.CREATOR_CONSENT,
                ConditionStatus.BLOCKED,
                f"Creator consent is not established: {obstruction}. A boolean flag cannot "
                "override a recorded withdrawal or a conditional status.",
                changes=changes,
                evidence=_evidence(facts, CONSENT_SUBJECTS),
            )
        )
    elif context.creator_consent_verified:
        outcomes.append(
            _outcome(
                ConditionId.CREATOR_CONSENT,
                ConditionStatus.SATISFIED,
                "Creator consent is verified and on record.",
                changes=changes,
                evidence=_evidence(facts, CONSENT_SUBJECTS),
            )
        )
    else:
        outcomes.append(
            _outcome(
                ConditionId.CREATOR_CONSENT,
                ConditionStatus.BLOCKED,
                "Creator consent is not verified: accepting terms or committing rights is not "
                "admissible. A proposal may be drafted but needs sign-off before it is sent.",
                changes=changes,
                evidence=_evidence(facts, CONSENT_SUBJECTS),
            )
        )

    defect = _disclosure_defect(facts)
    if defect is not None:
        outcomes.append(
            _outcome(
                ConditionId.DISCLOSURE,
                ConditionStatus.BLOCKED,
                f"The agreement's disclosure defect ('{defect}') is unresolved.",
                changes=changes,
                evidence=_evidence(facts, (*DISCLOSURE_SUBJECTS, "compliance")),
            )
        )
    else:
        outcomes.append(
            _outcome(
                ConditionId.DISCLOSURE,
                ConditionStatus.SATISFIED,
                "No disclosure defect is recorded (the absence of a record is not proof of "
                "compliance).",
                changes=changes,
                evidence=_evidence(facts, (*DISCLOSURE_SUBJECTS, "compliance")),
            )
        )

    if _is_terminal(facts, diagnosis):
        outcomes.append(
            _outcome(
                ConditionId.DEAL_TERMINAL,
                ConditionStatus.BLOCKED,
                "The counterparty explicitly rejected the deal: no chase, counter or proposal is "
                "admissible; a polite close is.",
                changes=changes,
                evidence=_evidence(facts, REJECTION_SUBJECTS),
            )
        )
    else:
        outcomes.append(
            _outcome(
                ConditionId.DEAL_TERMINAL,
                ConditionStatus.SATISFIED,
                "No terminal rejection is on record.",
                changes=changes,
                evidence=_evidence(facts, REJECTION_SUBJECTS),
            )
        )

    return outcomes


def _direction(before: ConditionStatus, after: ConditionStatus) -> str:
    if before is after:
        return "unchanged"
    unresolved = {
        ConditionStatus.BLOCKED,
        ConditionStatus.WARNING,
        ConditionStatus.UNKNOWN,
    }
    if before in unresolved and after is ConditionStatus.SATISFIED:
        return "resolved"
    if before is ConditionStatus.SATISFIED and after in {
        ConditionStatus.BLOCKED,
        ConditionStatus.WARNING,
    }:
        return "worsened"
    return "changed"


def compare_conditions(
    before: list[ConditionOutcome], after: list[ConditionOutcome]
) -> list[ConditionDelta]:
    """Pair the baseline and preview conditions; only real status changes are returned."""

    baseline = {outcome.id: outcome for outcome in before}
    deltas: list[ConditionDelta] = []
    for outcome in after:
        previous = baseline.get(outcome.id)
        if previous is None or previous.status is outcome.status:
            continue
        deltas.append(
            ConditionDelta(
                condition=outcome.id,
                label=outcome.label,
                before=previous.status,
                after=outcome.status,
                direction=_direction(previous.status, outcome.status),
            )
        )
    return deltas


def unresolved(outcomes: list[ConditionOutcome]) -> list[ConditionOutcome]:
    return [
        outcome
        for outcome in outcomes
        if outcome.status
        in {
            ConditionStatus.BLOCKED,
            ConditionStatus.WARNING,
            ConditionStatus.UNKNOWN,
        }
    ]


__all__ = [
    "ConditionDelta",
    "ConditionId",
    "ConditionOutcome",
    "ConditionStatus",
    "compare_conditions",
    "evaluate_conditions",
    "unresolved",
]
