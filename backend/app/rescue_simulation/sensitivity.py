"""One-at-a-time and pairwise sensitivity for the W17 counterfactual simulator.

Every move is derived from an evidenced value (recorded figure, creator floor,
duration maximum, named rival, budget).  The analysis reports which conditions
moved, which candidates became admissible or blocked, and which single changes
are material.  Interactions are only examined between material singles, so the
examined space stays bounded and is stated in the result.
"""

from __future__ import annotations

import itertools
import json

from pydantic import Field

from app.actions.context import EXCLUSIVITY_SUBJECTS, USAGE_SUBJECTS, StateFacts
from app.domain.base import ContractModel
from app.rescue_simulation.agreement import derive_search_axes
from app.rescue_simulation.changes import SimulationChanges, SimulationField
from app.rescue_simulation.conditions import ConditionId
from app.rescue_simulation.simulation import simulate
from app.rescue_simulation.snapshot import SimulationSnapshot

MAX_INTERACTION_PAIRS = 20

_FIELD_ORDER = {field: index for index, field in enumerate(SimulationField)}


class SensitivityMove(ContractModel):
    """One hypothetical move and its deterministic effect."""

    label: str
    changes: SimulationChanges
    changed_fields: list[SimulationField]
    derived_from: list[str] = Field(default_factory=list)
    resolved: list[ConditionId] = Field(default_factory=list)
    worsened: list[ConditionId] = Field(default_factory=list)
    newly_admissible: list[str] = Field(default_factory=list)
    newly_blocked: list[str] = Field(default_factory=list)
    material: bool = False


class SensitivityAnalysis(ContractModel):
    baseline_recommended: str | None = None
    baseline_blocked: list[str] = Field(default_factory=list)
    one_at_a_time: list[SensitivityMove] = Field(default_factory=list)
    interactions: list[SensitivityMove] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


def _key(changes: SimulationChanges) -> str:
    return json.dumps(changes.model_dump(exclude_none=True), sort_keys=True)


def _single_moves(snapshot: SimulationSnapshot) -> list[tuple[str, SimulationChanges]]:
    axes = derive_search_axes(snapshot)
    context = snapshot.context
    moves: list[tuple[str, SimulationChanges]] = []

    current_offer = context.current_offer_cents
    for value in axes["offers"]:
        if value != current_offer:
            moves.append(
                (f"Set the offer to {value} cents", SimulationChanges(brand_offer_cents=value))
            )
    current_budget = context.brand_budget_ceiling_cents
    if current_offer is not None:
        aligned = max(current_offer, context.rate_floor or 0)
        if current_budget is None or aligned > current_budget:
            moves.append(
                (
                    f"Align the budget with the offer ({aligned} cents)",
                    SimulationChanges(brand_budget_cents=aligned),
                )
            )
    recorded_exclusivity = StateFacts(snapshot.state).int_value(
        EXCLUSIVITY_SUBJECTS, ("duration_days", "days")
    )
    recorded_usage = StateFacts(snapshot.state).int_value(
        USAGE_SUBJECTS, ("duration_days", "term_days")
    )
    for value in axes["exclusivities"]:
        if value != recorded_exclusivity:
            moves.append(
                (
                    f"Set exclusivity to {value} days",
                    SimulationChanges(exclusivity_duration_days=value),
                )
            )
    for value in axes["usages"]:
        if value != recorded_usage:
            moves.append(
                (
                    f"Set usage to {value} days",
                    SimulationChanges(usage_duration_days=value),
                )
            )
    for value in axes["paid_usage"]:
        if value.value != "unchanged":
            moves.append((f"Paid usage: {value.value}", SimulationChanges(paid_usage=value)))
    for carveout in axes["carveouts"]:
        if carveout is not None and carveout.lower() not in {
            item.lower() for item in context.exclusivity_carveouts_granted
        }:
            moves.append(
                (
                    f"Carve out {carveout}",
                    SimulationChanges(existing_partner_carveout=carveout),
                )
            )
    return moves


def _evaluate(
    snapshot: SimulationSnapshot,
    evaluation_time,
    label: str,
    changes: SimulationChanges,
    derived_from: list[str] | None = None,
) -> SensitivityMove:
    result = simulate(snapshot, changes, evaluation_time)
    resolved = [
        delta.condition for delta in result.conditions_affected if delta.direction == "resolved"
    ]
    worsened = [
        delta.condition for delta in result.conditions_affected if delta.direction == "worsened"
    ]
    comparison = result.recommendation_comparison
    newly_admissible = comparison.newly_admissible if comparison else []
    newly_blocked = comparison.newly_blocked if comparison else []
    return SensitivityMove(
        label=label,
        changes=changes,
        changed_fields=list(changes.active_fields()),
        derived_from=derived_from or [],
        resolved=resolved,
        worsened=worsened,
        newly_admissible=newly_admissible,
        newly_blocked=newly_blocked,
        material=bool(resolved or worsened or newly_admissible or newly_blocked),
    )


def analyze_sensitivity(snapshot: SimulationSnapshot, evaluation_time) -> SensitivityAnalysis:
    """Evaluate every evidenced single move, then pairs of material ones."""

    baseline = simulate(snapshot, SimulationChanges(), evaluation_time)
    singles: list[SensitivityMove] = []
    seen: set[str] = set()
    for label, changes in _single_moves(snapshot):
        key = _key(changes)
        if key in seen:
            continue
        seen.add(key)
        singles.append(_evaluate(snapshot, evaluation_time, label, changes))
    singles.sort(key=lambda move: _sort_key(move))

    material = [move for move in singles if move.material][:10]
    interactions: list[SensitivityMove] = []
    for left, right in itertools.combinations(material, 2):
        merged = left.changes.model_dump(exclude_none=True) | right.changes.model_dump(
            exclude_none=True
        )
        shared = set(left.changed_fields) & set(right.changed_fields)
        if shared:
            continue
        combined = SimulationChanges.model_validate(merged)
        if _key(combined) in seen:
            continue
        seen.add(_key(combined))
        interactions.append(
            _evaluate(
                snapshot,
                evaluation_time,
                f"{left.label} + {right.label}",
                combined,
                derived_from=[left.label, right.label],
            )
        )
        if len(interactions) >= MAX_INTERACTION_PAIRS:
            break
    interactions.sort(key=lambda move: _sort_key(move))

    return SensitivityAnalysis(
        baseline_recommended=baseline.ranked_replay.recommended_candidate_id
        if baseline.ranked_replay
        else None,
        baseline_blocked=baseline.engine_result.blocked_after if baseline.engine_result else [],
        one_at_a_time=singles,
        interactions=interactions,
        notes=[
            "One-at-a-time effects are not additive; interactions are re-evaluated, not summed.",
            (
                "Interaction pairs are only examined between material single moves, up to "
                f"{MAX_INTERACTION_PAIRS} pairs."
            ),
            (
                "A material change is a changed condition or a changed admissibility set, not a "
                "probability of deal recovery."
            ),
            (
                "Every move still needs human approval and creator consent where rights are "
                "committed."
            ),
        ],
    )


def _sort_key(move: SensitivityMove) -> tuple:
    fields = tuple(_FIELD_ORDER[field] for field in move.changed_fields)
    return (len(move.changed_fields), fields, _key(move.changes))


__all__ = [
    "MAX_INTERACTION_PAIRS",
    "SensitivityAnalysis",
    "SensitivityMove",
    "analyze_sensitivity",
]
