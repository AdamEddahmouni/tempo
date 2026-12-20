"""Bounded minimum-viable-agreement search for the W17 counterfactual simulator.

The search only uses values the record already supports: recorded figures,
the creator's evidenced floor, the budget ceiling, the creator's duration
maxima, named rival obligations and the manager's own target.  It never invents
a rate, an arbitary step or a monetary value for a right.

Every combination is evaluated with the same isolated engine replay as a
single preview.  The result distinguishes what is commercially feasible from
what merely needs human approval, what lacks evidence, and what is infeasible.
A subset-based dominance rule keeps the alternatives minimal; it deliberately
does not trade money against days or rights.
"""

from __future__ import annotations

import itertools
import json
from enum import Enum

from pydantic import Field

from app.actions.context import EXCLUSIVITY_SUBJECTS, USAGE_SUBJECTS, StateFacts
from app.domain.base import ContractModel
from app.domain.intelligence import ConstraintSeverity
from app.rescue_simulation.changes import (
    PaidUsageChange,
    SimulationChanges,
    SimulationField,
)
from app.rescue_simulation.conditions import ConditionId, ConditionStatus
from app.rescue_simulation.replay import HYPOTHETICAL_ACCEPT_ID
from app.rescue_simulation.simulation import simulate
from app.rescue_simulation.snapshot import SimulationSnapshot

MAX_AGREEMENT_COMBINATIONS = 192
MAX_ALTERNATIVES = 8
MAX_INFEASIBLE_EXAMPLES = 3

_CONSENT_POLICIES = frozenset(
    {"policy_creator_consent_required", "policy_account_level_whitelisting"}
)


class AgreementOutcome(str, Enum):
    FEASIBLE = "commercially_feasible"
    NEEDS_APPROVAL = "requires_human_approval"
    INCOMPLETE_EVIDENCE = "incomplete_evidence"
    INFEASIBLE = "infeasible"
    UNSUPPORTED = "unsupported"


_OUTCOME_RANK = {
    AgreementOutcome.FEASIBLE: 0,
    AgreementOutcome.NEEDS_APPROVAL: 1,
    AgreementOutcome.INCOMPLETE_EVIDENCE: 2,
    AgreementOutcome.INFEASIBLE: 3,
    AgreementOutcome.UNSUPPORTED: 4,
}


class AgreementAlternative(ContractModel):
    """One bounded package and what the replay said about it."""

    changes: SimulationChanges
    changed_fields: list[SimulationField]
    outcome: AgreementOutcome
    blocked_policies: list[str] = Field(default_factory=list)
    unresolved_conditions: list[ConditionId] = Field(default_factory=list)
    detail: str = ""


class AgreementAnalysis(ContractModel):
    """The examined space, the minimal alternatives and an honest recommendation."""

    examined: int
    generated: int
    bounded_by: int = MAX_AGREEMENT_COMBINATIONS
    truncated: bool = False
    alternatives: list[AgreementAlternative] = Field(default_factory=list)
    infeasible_examples: list[AgreementAlternative] = Field(default_factory=list)
    recommendation: str = "decline_or_clarify"
    no_solution_reason: str | None = None
    search_basis: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


def _unique(values: list[int | None], *, cap: int) -> list[int]:
    seen: set[int] = set()
    out: list[int] = []
    for value in values:
        if value is None or value < 0 or value in seen:
            continue
        seen.add(value)
        out.append(value)
        if len(out) >= cap:
            break
    return out


def derive_search_axes(snapshot: SimulationSnapshot) -> dict[str, list]:
    """Values an evidenced alternative may take, with the reason kept separately."""

    facts = StateFacts(snapshot.state)
    context = snapshot.context
    offer = context.current_offer_cents
    floor = context.rate_floor
    budget = context.brand_budget_ceiling_cents
    exclusivity_max = context.exclusivity_max_allowed_days
    usage_max = context.usage_max_allowed_days
    recorded_exclusivity = facts.int_value(EXCLUSIVITY_SUBJECTS, ("duration_days", "days"))
    recorded_usage = facts.int_value(USAGE_SUBJECTS, ("duration_days", "term_days"))
    rivals = list(context.rival_obligations)

    offers = _unique(
        [offer, floor, snapshot.manager_target_cents, budget if budget is not None else None],
        cap=4,
    )
    exclusivities = _unique(
        [
            recorded_exclusivity,
            min(recorded_exclusivity, exclusivity_max)
            if recorded_exclusivity is not None
            else exclusivity_max,
            0,
        ],
        cap=3,
    )
    usages = _unique([recorded_usage, usage_max], cap=2)
    paid_usage = (
        [PaidUsageChange.UNCHANGED, PaidUsageChange.REMOVED]
        if facts.has(USAGE_SUBJECTS, ("paid_media_allowed", "paid_media"))
        else [PaidUsageChange.UNCHANGED]
    )
    carveouts: list[str | None] = [None, *rivals[:3]]
    if len(rivals) > 1:
        carveouts.append(", ".join(rivals))
    carveouts = list(dict.fromkeys(carveouts))[:4]

    return {
        "offers": offers,
        "exclusivities": exclusivities,
        "usages": usages,
        "paid_usage": paid_usage,
        "carveouts": carveouts,
    }


def _changes(
    *,
    offer: int | None,
    exclusivity: int | None,
    usage: int | None,
    paid: PaidUsageChange,
    carveout: str | None,
) -> SimulationChanges:
    return SimulationChanges(
        brand_offer_cents=offer,
        exclusivity_duration_days=exclusivity,
        usage_duration_days=usage,
        paid_usage=paid,
        existing_partner_carveout=carveout,
    )


def _meaningful(changes: SimulationChanges, snapshot: SimulationSnapshot) -> SimulationChanges:
    """Drop assumptions that restate the recorded position (they are not changes)."""

    facts = StateFacts(snapshot.state)
    data = changes.model_dump(exclude_none=True)
    if data.get("brand_offer_cents") == snapshot.context.current_offer_cents:
        data.pop("brand_offer_cents", None)
    if data.get("exclusivity_duration_days") == facts.int_value(
        EXCLUSIVITY_SUBJECTS, ("duration_days", "days")
    ):
        data.pop("exclusivity_duration_days", None)
    if data.get("usage_duration_days") == facts.int_value(
        USAGE_SUBJECTS, ("duration_days", "term_days")
    ):
        data.pop("usage_duration_days", None)
    carveout = data.get("existing_partner_carveout")
    if isinstance(carveout, str) and carveout.lower() in {
        value.lower() for value in snapshot.context.exclusivity_carveouts_granted
    }:
        data.pop("existing_partner_carveout", None)
    if data.get("paid_usage") == PaidUsageChange.UNCHANGED.value:
        data.pop("paid_usage", None)
    return SimulationChanges.model_validate(data)


def _key(changes: SimulationChanges) -> str:
    return json.dumps(changes.model_dump(exclude_none=True), sort_keys=True)


def _classify(result) -> AgreementOutcome:
    blocks = {
        check.policy_id
        for check in (result.engine_result.checks_after if result.engine_result else ())
        if check.candidate_id == HYPOTHETICAL_ACCEPT_ID
        and not check.passed
        and check.severity is ConstraintSeverity.BLOCK
    }
    if "policy_no_post_rejection_chase" in blocks:
        return AgreementOutcome.INFEASIBLE
    if blocks - _CONSENT_POLICIES:
        return AgreementOutcome.INFEASIBLE
    if any(condition.status is ConditionStatus.UNKNOWN for condition in result.conditions):
        return AgreementOutcome.INCOMPLETE_EVIDENCE
    if blocks & _CONSENT_POLICIES or any(
        condition.id is ConditionId.CREATOR_CONSENT and condition.status is ConditionStatus.BLOCKED
        for condition in result.conditions
    ):
        return AgreementOutcome.NEEDS_APPROVAL
    return AgreementOutcome.FEASIBLE


def _subset_of(smaller: SimulationChanges, larger: SimulationChanges) -> bool:
    left = smaller.model_dump(exclude_none=True)
    right = larger.model_dump(exclude_none=True)
    return all(key in right and right[key] == value for key, value in left.items())


def find_minimum_agreements(
    snapshot: SimulationSnapshot, evaluation_time, *, max_alternatives: int = MAX_ALTERNATIVES
) -> AgreementAnalysis:
    """Enumerate the bounded evidenced grid and return minimal alternatives."""

    axes = derive_search_axes(snapshot)
    combinations = list(
        itertools.product(
            axes["offers"],
            axes["exclusivities"],
            axes["usages"],
            axes["paid_usage"],
            axes["carveouts"],
        )
    )
    truncated = len(combinations) > MAX_AGREEMENT_COMBINATIONS
    if truncated:
        combinations = combinations[:MAX_AGREEMENT_COMBINATIONS]

    seen: set[str] = set()
    evaluated: list[AgreementAlternative] = []
    for offer, exclusivity, usage, paid, carveout in combinations:
        changes = _meaningful(
            _changes(
                offer=offer,
                exclusivity=exclusivity,
                usage=usage,
                paid=paid,
                carveout=carveout,
            ),
            snapshot,
        )
        key = _key(changes)
        if key in seen:
            continue
        seen.add(key)
        result = simulate(snapshot, changes, evaluation_time, enable_ranked_replay=False)
        outcome = _classify(result)
        evaluated.append(
            AgreementAlternative(
                changes=changes,
                changed_fields=list(changes.active_fields()),
                outcome=outcome,
                blocked_policies=sorted(
                    {
                        check.policy_id
                        for check in (
                            result.engine_result.checks_after if result.engine_result else ()
                        )
                        if check.candidate_id == HYPOTHETICAL_ACCEPT_ID
                        and not check.passed
                        and check.severity is ConstraintSeverity.BLOCK
                    }
                ),
                unresolved_conditions=[c.id for c in result.conditions_unresolved],
                detail=(
                    "No hard block remains on the hypothetical acceptance."
                    if outcome is AgreementOutcome.FEASIBLE
                    else "Only human approval remains."
                    if outcome is AgreementOutcome.NEEDS_APPROVAL
                    else "Some requirement cannot be verified from the record."
                    if outcome is AgreementOutcome.INCOMPLETE_EVIDENCE
                    else "A hard requirement stays violated."
                ),
            )
        )

    # Subset-based minimality: never trade money against days or rights.
    minimal: list[AgreementAlternative] = []
    for candidate in evaluated:
        dominated = any(
            other is not candidate
            and _OUTCOME_RANK[other.outcome] <= _OUTCOME_RANK[candidate.outcome]
            and _subset_of(other.changes, candidate.changes)
            and _key(other.changes) != _key(candidate.changes)
            for other in evaluated
        )
        if not dominated:
            minimal.append(candidate)

    unique: dict[str, AgreementAlternative] = {}
    for candidate in minimal:
        unique.setdefault(_key(candidate.changes), candidate)
    ordered = sorted(
        unique.values(),
        key=lambda row: (
            _OUTCOME_RANK[row.outcome],
            len(row.changed_fields),
            _key(row.changes),
        ),
    )
    alternatives = ordered[:max_alternatives]
    infeasible = [row for row in ordered if row.outcome is AgreementOutcome.INFEASIBLE][
        :MAX_INFEASIBLE_EXAMPLES
    ]

    if any(row.outcome is AgreementOutcome.FEASIBLE for row in alternatives):
        recommendation = "pursue_minimal_package"
        reason = None
    elif any(row.outcome is AgreementOutcome.NEEDS_APPROVAL for row in alternatives):
        recommendation = "pursue_with_creator_signoff"
        reason = (
            "The commercial requirements can clear, but creator consent remains unverified "
            "and must come from the creator, not from the simulator."
        )
    elif any(row.outcome is AgreementOutcome.INCOMPLETE_EVIDENCE for row in alternatives):
        recommendation = "gather_evidence"
        reason = "Some requirement cannot be checked until the missing facts are supplied."
    else:
        recommendation = "decline_or_clarify"
        reason = (
            "No package in the examined space clears the hard requirements. Declining, "
            "waiting or asking for clarification is a legitimate next step."
        )

    basis = [
        f"offer values: {axes['offers']} (recorded offer, creator floor, manager target, budget)",
        f"exclusivity days: {axes['exclusivities']} (recorded, creator maximum, zero)",
        f"usage days: {axes['usages']} (recorded, creator maximum)",
        f"paid usage: {[value.value for value in axes['paid_usage']]}",
        f"carve-outs: {axes['carveouts']} (none, each named rival, all rivals)",
    ]
    notes = [
        "The grid is bounded and finite; a result is minimal within it, not globally optimal.",
        "Subset dominance treats money, days and rights as incomparable: no exchange rate is assumed.",
        "Usage compensation is not varied: the search never invents a fee for a right.",
        "Every package still needs human approval; a feasible label is not consent or authorization.",
    ]
    if truncated:
        notes.append(
            f"The grid exceeded {MAX_AGREEMENT_COMBINATIONS} combinations; only the deterministic "
            "prefix was examined."
        )

    return AgreementAnalysis(
        examined=len(seen),
        generated=len(combinations),
        bounded_by=MAX_AGREEMENT_COMBINATIONS,
        truncated=truncated,
        alternatives=alternatives,
        infeasible_examples=infeasible,
        recommendation=recommendation,
        no_solution_reason=reason,
        search_basis=basis,
        notes=notes,
    )


__all__ = [
    "MAX_AGREEMENT_COMBINATIONS",
    "AgreementAlternative",
    "AgreementAnalysis",
    "AgreementOutcome",
    "derive_search_axes",
    "find_minimum_agreements",
]
