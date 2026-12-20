"""Phase 2C/2D: bounded agreement search and deterministic sensitivity.

Independent fictional situations, different amounts and conditions from the
other test files.
"""

from __future__ import annotations

import itertools

from app.rescue_simulation import (
    SimulationChanges,
    SimulationField,
    canonical_state_hash,
    simulate,
)
from app.rescue_simulation.agreement import (
    AgreementOutcome,
    derive_search_axes,
    find_minimum_agreements,
)
from app.rescue_simulation.sensitivity import analyze_sensitivity
from tests.rescue_simulation.conftest import NOW, make_snapshot


def _values(axis: list) -> set:
    return set(axis)


def test_search_is_bounded_and_deterministic(rescuable_state) -> None:
    snapshot = make_snapshot(state=rescuable_state)
    first = find_minimum_agreements(snapshot, NOW)
    second = find_minimum_agreements(snapshot, NOW)
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert first.generated <= first.bounded_by
    assert first.examined <= first.generated


def test_rescuable_deal_has_a_feasible_minimal_package(rescuable_state) -> None:
    snapshot = make_snapshot(state=rescuable_state)
    analysis = find_minimum_agreements(snapshot, NOW)
    assert analysis.recommendation == "pursue_minimal_package"
    feasible = [row for row in analysis.alternatives if row.outcome is AgreementOutcome.FEASIBLE]
    assert feasible
    # A carve-out alone clears the remaining acceptance block.
    carveout = simulate(snapshot, SimulationChanges(existing_partner_carveout="Nike"), NOW)
    accept_blocks = {
        check.policy_id
        for check in carveout.engine_result.checks_after
        if check.candidate_id == "sim_accept_hypothetical"
        and not check.passed
        and check.severity == "block"
    }
    assert not accept_blocks


def test_budget_below_floor_has_no_feasible_solution(snapshot) -> None:
    analysis = find_minimum_agreements(snapshot, NOW)
    assert not any(row.outcome is AgreementOutcome.FEASIBLE for row in analysis.alternatives)
    assert analysis.recommendation in {"decline_or_clarify", "gather_evidence"}
    assert analysis.no_solution_reason


def test_terminal_deal_returns_no_feasible_solution(terminal_state) -> None:
    analysis = find_minimum_agreements(make_snapshot(state=terminal_state), NOW)
    assert not any(row.outcome is AgreementOutcome.FEASIBLE for row in analysis.alternatives)
    assert analysis.recommendation == "decline_or_clarify"
    assert any(
        "policy_no_post_rejection_chase" in row.blocked_policies
        for row in analysis.infeasible_examples
    )


def test_search_never_invents_values(rescuable_state) -> None:
    snapshot = make_snapshot(state=rescuable_state)
    axes = derive_search_axes(snapshot)
    analysis = find_minimum_agreements(snapshot, NOW)
    for row in analysis.alternatives:
        changes = row.changes
        if changes.brand_offer_cents is not None:
            assert changes.brand_offer_cents in _values(axes["offers"])
        if changes.exclusivity_duration_days is not None:
            assert changes.exclusivity_duration_days in _values(axes["exclusivities"])
        if changes.usage_duration_days is not None:
            assert changes.usage_duration_days in _values(axes["usages"])
        if changes.existing_partner_carveout is not None:
            assert changes.existing_partner_carveout in _values(axes["carveouts"])


def _subset(smaller: SimulationChanges, larger: SimulationChanges) -> bool:
    left = smaller.model_dump(exclude_none=True)
    right = larger.model_dump(exclude_none=True)
    return all(key in right and right[key] == value for key, value in left.items())


def test_alternatives_are_not_dominated_by_a_smaller_package(rescuable_state) -> None:
    analysis = find_minimum_agreements(make_snapshot(state=rescuable_state), NOW)
    rank = {
        AgreementOutcome.FEASIBLE: 0,
        AgreementOutcome.NEEDS_APPROVAL: 1,
        AgreementOutcome.INCOMPLETE_EVIDENCE: 2,
        AgreementOutcome.INFEASIBLE: 3,
        AgreementOutcome.UNSUPPORTED: 4,
    }
    for left, right in itertools.permutations(analysis.alternatives, 2):
        if _subset(left.changes, right.changes) and left.changes != right.changes:
            assert rank[left.outcome] > rank[right.outcome]


def test_search_does_not_mutate_the_snapshot(rescuable_state) -> None:
    snapshot = make_snapshot(state=rescuable_state)
    before = snapshot.state.model_dump(mode="json")
    digest = canonical_state_hash(snapshot.state)
    find_minimum_agreements(snapshot, NOW)
    assert snapshot.state.model_dump(mode="json") == before
    assert canonical_state_hash(snapshot.state) == digest


def _move(moves, field: SimulationField, value):
    return next(
        move
        for move in moves
        if move.changes.model_dump(exclude_none=True).get(field.value) == value
    )


def test_budget_move_does_not_raise_the_offer(snapshot) -> None:
    analysis = analyze_sensitivity(snapshot, NOW)
    budget_moves = [
        move
        for move in analysis.one_at_a_time
        if move.changed_fields == [SimulationField.BRAND_BUDGET]
    ]
    assert budget_moves
    move = budget_moves[0]
    result = simulate(snapshot, move.changes, NOW)
    assert result.compensation.brand_offer_cents == 1_100_000
    assert "creator_rate_floor" not in [
        delta.condition.value for delta in result.conditions_affected
    ]


def test_offer_to_floor_resolves_compensation_only(snapshot) -> None:
    analysis = analyze_sensitivity(snapshot, NOW)
    move = _move(analysis.one_at_a_time, SimulationField.BRAND_OFFER, snapshot.context.rate_floor)
    assert "creator_rate_floor" in [condition.value for condition in move.resolved]
    assert "exclusivity_overlap" not in [condition.value for condition in move.resolved]


def test_interactions_combine_disjoint_single_moves(snapshot) -> None:
    analysis = analyze_sensitivity(snapshot, NOW)
    labels = {move.label for move in analysis.one_at_a_time}
    assert analysis.interactions
    for interaction in analysis.interactions:
        assert len(interaction.derived_from) == 2
        assert all(label in labels for label in interaction.derived_from)
        merged: dict[str, object] = {}
        for label in interaction.derived_from:
            part = next(move for move in analysis.one_at_a_time if move.label == label)
            merged |= part.changes.model_dump(exclude_none=True)
        assert interaction.changes.model_dump(exclude_none=True) == merged


def test_sensitivity_is_deterministic(snapshot) -> None:
    first = analyze_sensitivity(snapshot, NOW)
    second = analyze_sensitivity(snapshot, NOW)
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    for move in first.one_at_a_time:
        assert move.material == bool(
            move.resolved or move.worsened or move.newly_admissible or move.newly_blocked
        )
