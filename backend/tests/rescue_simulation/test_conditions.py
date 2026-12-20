"""Condition-level behaviour: each assumption resolves only what it actually touches."""

from __future__ import annotations

import dataclasses

import pytest

from app.actions.context import ActionContext
from app.domain.intelligence import DiagnosisResult, DiagnosisStatus
from app.rescue_simulation import (
    ConditionId,
    ConditionStatus,
    PaidUsageChange,
    SimulationChanges,
    build_snapshot,
    simulate,
)
from app.rescue_simulation.replay import HYPOTHETICAL_ACCEPT_ID
from tests.rescue_simulation.conftest import DEAL_ID, NOW, make_snapshot
from tests.rescue_simulation.helpers import by_condition, check_for, evidence_keys


def test_no_changes_keep_every_recorded_condition(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(), NOW)
    expected = {
        ConditionId.BRAND_BUDGET: ConditionStatus.BLOCKED,
        ConditionId.CREATOR_RATE_FLOOR: ConditionStatus.BLOCKED,
        ConditionId.PAID_USAGE_COMPENSATION: ConditionStatus.BLOCKED,
        ConditionId.USAGE_DURATION_LIMIT: ConditionStatus.BLOCKED,
        ConditionId.EXCLUSIVITY_OVERLAP: ConditionStatus.BLOCKED,
        ConditionId.EXCLUSIVITY_DURATION_LIMIT: ConditionStatus.BLOCKED,
        ConditionId.CREATOR_CONSENT: ConditionStatus.BLOCKED,
        ConditionId.DISCLOSURE: ConditionStatus.SATISFIED,
        ConditionId.DEAL_TERMINAL: ConditionStatus.SATISFIED,
    }
    for condition, status in expected.items():
        assert by_condition(result.conditions, condition).status is status
    assert result.conditions_affected == []


def test_budget_increase_resolves_budget_but_not_rate_floor(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=1_300_000), NOW)
    assert by_condition(result.conditions, ConditionId.BRAND_BUDGET).status is (
        ConditionStatus.SATISFIED
    )
    assert by_condition(result.conditions, ConditionId.CREATOR_RATE_FLOOR).status is (
        ConditionStatus.BLOCKED
    )
    deltas = {delta.condition: delta for delta in result.conditions_affected}
    assert deltas[ConditionId.BRAND_BUDGET].direction == "resolved"
    assert ConditionId.CREATOR_RATE_FLOOR not in deltas


def test_budget_below_the_floor_stays_blocked(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=1_150_000), NOW)
    budget = by_condition(result.conditions, ConditionId.BRAND_BUDGET)
    assert budget.status is ConditionStatus.BLOCKED
    assert "floor" in budget.detail.lower()


def test_budget_increase_cannot_resolve_a_separate_commercial_restriction(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=2_000_000), NOW)
    assert by_condition(result.conditions, ConditionId.EXCLUSIVITY_OVERLAP).status is (
        ConditionStatus.BLOCKED
    )
    assert by_condition(result.conditions, ConditionId.EXCLUSIVITY_DURATION_LIMIT).status is (
        ConditionStatus.BLOCKED
    )
    accept_conflict = check_for(
        result.engine_result.checks_after,
        HYPOTHETICAL_ACCEPT_ID,
        "policy_exclusivity_conflict",
    )
    assert not accept_conflict.passed


def test_carveout_resolves_overlap_but_not_the_duration_limit(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(existing_partner_carveout="Nike"), NOW)
    assert by_condition(result.conditions, ConditionId.EXCLUSIVITY_OVERLAP).status is (
        ConditionStatus.SATISFIED
    )
    assert by_condition(result.conditions, ConditionId.EXCLUSIVITY_DURATION_LIMIT).status is (
        ConditionStatus.BLOCKED
    )
    assert any("duration limit" in warning for warning in result.warnings)


def test_shortening_exclusivity_resolves_the_limit_but_not_the_rival_overlap(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(exclusivity_duration_days=20), NOW)
    assert by_condition(result.conditions, ConditionId.EXCLUSIVITY_DURATION_LIMIT).status is (
        ConditionStatus.SATISFIED
    )
    assert by_condition(result.conditions, ConditionId.EXCLUSIVITY_OVERLAP).status is (
        ConditionStatus.BLOCKED
    )


def test_paid_usage_removal_is_only_hypothetical(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(paid_usage=PaidUsageChange.REMOVED), NOW)
    paid = by_condition(result.conditions, ConditionId.PAID_USAGE_COMPENSATION)
    assert paid.status is ConditionStatus.WARNING
    assert "record still grants" in paid.detail
    # The real acceptance replay still fails: the recorded terms still grant paid rights.
    accept_usage = check_for(
        result.engine_result.checks_after,
        HYPOTHETICAL_ACCEPT_ID,
        "policy_usage_compensation",
    )
    assert not accept_usage.passed


def test_paid_usage_include_without_compensation_is_blocked(clean_usage_state) -> None:
    snapshot = make_snapshot(state=clean_usage_state)
    result = simulate(snapshot, SimulationChanges(paid_usage=PaidUsageChange.INCLUDED), NOW)
    paid = by_condition(result.conditions, ConditionId.PAID_USAGE_COMPENSATION)
    assert paid.status is ConditionStatus.BLOCKED
    assert "without separate compensation" in paid.detail


def test_usage_duration_over_the_maximum_is_blocked_then_resolved(snapshot) -> None:
    blocked = by_condition(
        simulate(snapshot, SimulationChanges(), NOW).conditions,
        ConditionId.USAGE_DURATION_LIMIT,
    )
    assert blocked.status is ConditionStatus.BLOCKED
    resolved = by_condition(
        simulate(snapshot, SimulationChanges(usage_duration_days=90), NOW).conditions,
        ConditionId.USAGE_DURATION_LIMIT,
    )
    assert resolved.status is ConditionStatus.SATISFIED


def test_zero_usage_duration_is_allowed(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(usage_duration_days=0), NOW)
    assert by_condition(result.conditions, ConditionId.USAGE_DURATION_LIMIT).status is (
        ConditionStatus.SATISFIED
    )


def test_zero_exclusivity_makes_overlap_not_applicable(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(exclusivity_duration_days=0), NOW)
    assert by_condition(result.conditions, ConditionId.EXCLUSIVITY_OVERLAP).status is (
        ConditionStatus.NOT_APPLICABLE
    )
    assert by_condition(result.conditions, ConditionId.EXCLUSIVITY_DURATION_LIMIT).status is (
        ConditionStatus.SATISFIED
    )


def test_missing_consent_stays_blocked(snapshot) -> None:
    before = by_condition(
        simulate(snapshot, SimulationChanges(), NOW).conditions,
        ConditionId.CREATOR_CONSENT,
    )
    after = by_condition(
        simulate(snapshot, SimulationChanges(brand_budget_cents=2_000_000), NOW).conditions,
        ConditionId.CREATOR_CONSENT,
    )
    assert before.status is ConditionStatus.BLOCKED
    assert after.status is ConditionStatus.BLOCKED


def test_verified_consent_satisfies_the_condition(consented_state) -> None:
    result = simulate(make_snapshot(state=consented_state), SimulationChanges(), NOW)
    assert by_condition(result.conditions, ConditionId.CREATOR_CONSENT).status is (
        ConditionStatus.SATISFIED
    )


def test_terminal_rejection_is_reported_and_budget_cannot_undo_it(terminal_state) -> None:
    snapshot = make_snapshot(state=terminal_state)
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=2_000_000), NOW)
    assert by_condition(result.conditions, ConditionId.DEAL_TERMINAL).status is (
        ConditionStatus.BLOCKED
    )
    chase = [
        check
        for check in result.engine_result.checks_after
        if check.policy_id == "policy_no_post_rejection_chase"
    ]
    assert chase
    assert all(not check.passed for check in chase)


def test_condition_evidence_comes_from_the_record(snapshot) -> None:
    result = simulate(
        snapshot,
        SimulationChanges(brand_budget_cents=1_300_000, existing_partner_carveout="Nike"),
        NOW,
    )
    recorded = {
        (ref.event_id, ref.quote) for claim in snapshot.state.claims for ref in claim.evidence
    }
    for outcome in result.conditions:
        assert evidence_keys(outcome.evidence) <= recorded, outcome.id


def test_hypothetical_flag_marks_only_assumption_dependent_conditions(snapshot) -> None:
    unchanged = simulate(snapshot, SimulationChanges(), NOW)
    assert all(not outcome.hypothetical for outcome in unchanged.conditions)

    budget = simulate(snapshot, SimulationChanges(brand_budget_cents=1_300_000), NOW)
    assert by_condition(budget.conditions, ConditionId.BRAND_BUDGET).hypothetical
    assert not by_condition(budget.conditions, ConditionId.CREATOR_CONSENT).hypothetical

    carveout = simulate(snapshot, SimulationChanges(existing_partner_carveout="Nike"), NOW)
    assert by_condition(carveout.conditions, ConditionId.EXCLUSIVITY_OVERLAP).hypothetical


@pytest.mark.parametrize(
    "changes",
    [
        SimulationChanges(),
        SimulationChanges(brand_budget_cents=1_300_000),
        SimulationChanges(existing_partner_carveout="Nike"),
        SimulationChanges(paid_usage=PaidUsageChange.REMOVED),
    ],
)
def test_unresolved_lists_blocked_warning_and_unknown(snapshot, changes) -> None:
    result = simulate(snapshot, changes, NOW)
    expected = [
        outcome.id
        for outcome in result.conditions
        if outcome.status
        in {
            ConditionStatus.BLOCKED,
            ConditionStatus.WARNING,
            ConditionStatus.UNKNOWN,
        }
    ]
    assert [outcome.id for outcome in result.conditions_unresolved] == expected


def test_missing_facts_stay_unknown(sparse_state) -> None:
    result = simulate(make_snapshot(state=sparse_state), SimulationChanges(), NOW)
    for condition in (
        ConditionId.BRAND_BUDGET,
        ConditionId.CREATOR_RATE_FLOOR,
        ConditionId.USAGE_DURATION_LIMIT,
        ConditionId.EXCLUSIVITY_OVERLAP,
        ConditionId.EXCLUSIVITY_DURATION_LIMIT,
    ):
        assert by_condition(result.conditions, condition).status is ConditionStatus.UNKNOWN
    assert by_condition(result.conditions, ConditionId.PAID_USAGE_COMPENSATION).status is (
        ConditionStatus.NOT_APPLICABLE
    )


def test_budget_assumption_without_an_offer_is_only_a_warning(sparse_state) -> None:
    result = simulate(
        make_snapshot(state=sparse_state),
        SimulationChanges(brand_budget_cents=1_000_000),
        NOW,
    )
    assert by_condition(result.conditions, ConditionId.BRAND_BUDGET).status is (
        ConditionStatus.WARNING
    )


def test_conflicting_consent_is_not_verified(conflicting_consent_state) -> None:
    result = simulate(make_snapshot(state=conflicting_consent_state), SimulationChanges(), NOW)
    assert by_condition(result.conditions, ConditionId.CREATOR_CONSENT).status is (
        ConditionStatus.BLOCKED
    )


def test_insufficient_evidence_diagnosis_still_simulates(state) -> None:
    diagnosis = DiagnosisResult(deal_id=DEAL_ID, status=DiagnosisStatus.INSUFFICIENT_EVIDENCE)
    snapshot = build_snapshot(state=state, diagnosis=diagnosis, captured_at=NOW)
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=1_300_000), NOW)
    assert result.engine_result is not None
    assert result.engine_result.checks_after
    assert result.engine_result.rule_ids


def test_context_override_is_respected(state, diagnosis) -> None:
    context = dataclasses.replace(ActionContext.from_state(state, now=NOW), exclusivity_max_days=90)
    snapshot = build_snapshot(state=state, diagnosis=diagnosis, captured_at=NOW, context=context)
    result = simulate(snapshot, SimulationChanges(), NOW)
    assert by_condition(result.conditions, ConditionId.EXCLUSIVITY_DURATION_LIMIT).status is (
        ConditionStatus.SATISFIED
    )
