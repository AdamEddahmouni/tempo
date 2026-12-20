"""The recalculated engine result: real rule verdicts, honestly compared."""

from __future__ import annotations

from app.actions.policies import PolicySet
from app.domain.intelligence import ConstraintCheck, ConstraintSeverity
from app.rescue_simulation import (
    SimulationChanges,
    build_snapshot,
    hypothetical_candidates,
    simulate,
)
from app.rescue_simulation.replay import (
    HYPOTHETICAL_ACCEPT_ID,
    HYPOTHETICAL_PROPOSAL_ID,
)
from tests.rescue_simulation.conftest import NOW, make_snapshot
from tests.rescue_simulation.helpers import check_for


def test_replay_uses_the_real_rule_set(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(), NOW)
    replay = result.engine_result
    assert replay is not None
    known = set(PolicySet().rule_ids())
    assert set(replay.rule_ids) == known
    assert {check.policy_id for check in replay.checks_after} <= known
    assert {check.policy_id for check in replay.checks_before} <= known


def test_no_change_replay_is_identical_before_and_after(snapshot) -> None:
    replay = simulate(snapshot, SimulationChanges(), NOW).engine_result
    assert [check.model_dump() for check in replay.checks_before] == [
        check.model_dump() for check in replay.checks_after
    ]
    assert replay.newly_blocked == []
    assert replay.newly_unblocked == []


def test_budget_increase_clears_the_accept_budget_block(snapshot) -> None:
    before = simulate(snapshot, SimulationChanges(), NOW).engine_result
    after = simulate(snapshot, SimulationChanges(brand_budget_cents=1_300_000), NOW).engine_result
    blocked = check_for(before.checks_after, HYPOTHETICAL_ACCEPT_ID, "policy_brand_budget_limit")
    cleared = check_for(after.checks_after, HYPOTHETICAL_ACCEPT_ID, "policy_brand_budget_limit")
    assert not blocked.passed
    assert cleared.passed


def test_carveout_clears_conflict_but_not_the_duration_limit(snapshot) -> None:
    replay = simulate(
        snapshot, SimulationChanges(existing_partner_carveout="Nike"), NOW
    ).engine_result
    conflict = check_for(replay.checks_after, HYPOTHETICAL_ACCEPT_ID, "policy_exclusivity_conflict")
    limit = check_for(replay.checks_after, HYPOTHETICAL_ACCEPT_ID, "policy_exclusivity_limit")
    assert conflict.passed
    assert not limit.passed


def test_usage_duration_clears_the_creator_boundary_check(snapshot) -> None:
    before = simulate(snapshot, SimulationChanges(), NOW).engine_result
    after = simulate(snapshot, SimulationChanges(usage_duration_days=90), NOW).engine_result
    assert not check_for(
        before.checks_after, HYPOTHETICAL_ACCEPT_ID, "policy_creator_boundaries"
    ).passed
    remaining = [
        check
        for check in after.checks_after
        if check.candidate_id == HYPOTHETICAL_ACCEPT_ID
        and check.policy_id == "policy_creator_boundaries"
    ]
    assert not any(not check.passed for check in remaining)


def test_carveout_unblocks_a_fully_rescuable_accept_candidate(rescuable_state) -> None:
    snapshot = make_snapshot(state=rescuable_state)
    baseline = simulate(snapshot, SimulationChanges(), NOW).engine_result
    rescuable = simulate(
        snapshot, SimulationChanges(existing_partner_carveout="Nike"), NOW
    ).engine_result
    assert HYPOTHETICAL_ACCEPT_ID in baseline.blocked_before
    assert HYPOTHETICAL_ACCEPT_ID not in rescuable.blocked_after
    assert HYPOTHETICAL_ACCEPT_ID in rescuable.newly_unblocked
    assert HYPOTHETICAL_PROPOSAL_ID in rescuable.newly_unblocked


def test_lowering_the_budget_newly_blocks_the_accept_budget_check(rescuable_state) -> None:
    snapshot = make_snapshot(state=rescuable_state)
    before = simulate(snapshot, SimulationChanges(), NOW).engine_result
    after = simulate(snapshot, SimulationChanges(brand_budget_cents=1_000_000), NOW).engine_result
    assert check_for(
        before.checks_after, HYPOTHETICAL_ACCEPT_ID, "policy_brand_budget_limit"
    ).passed
    lowered = check_for(after.checks_after, HYPOTHETICAL_ACCEPT_ID, "policy_brand_budget_limit")
    assert not lowered.passed
    assert lowered.severity is ConstraintSeverity.BLOCK


def test_matching_submitted_checks_are_confirmed(state, diagnosis, real_candidate) -> None:
    submitted = ConstraintCheck(
        candidate_id=real_candidate.id,
        policy_id="policy_creator_consent_required",
        severity=ConstraintSeverity.BLOCK,
        passed=False,
        reason="reported by the submitted decision",
    )
    snapshot = build_snapshot(
        state=state,
        diagnosis=diagnosis,
        captured_at=NOW,
        candidates=[real_candidate],
        submitted_checks=[submitted],
    )
    replay = simulate(snapshot, SimulationChanges(), NOW).engine_result
    assert replay.baseline_matches_submitted is True
    assert real_candidate.id in replay.blocked_before


def test_mismatched_submitted_checks_are_flagged(state, diagnosis, real_candidate) -> None:
    submitted = ConstraintCheck(
        candidate_id=real_candidate.id,
        policy_id="policy_creator_consent_required",
        severity=ConstraintSeverity.BLOCK,
        passed=True,
        reason="claims consent was fine",
    )
    snapshot = build_snapshot(
        state=state,
        diagnosis=diagnosis,
        captured_at=NOW,
        candidates=[real_candidate],
        submitted_checks=[submitted],
    )
    result = simulate(snapshot, SimulationChanges(), NOW)
    assert result.engine_result.baseline_matches_submitted is False
    assert any("differ" in warning for warning in result.warnings)


def test_synthetic_candidates_are_proposals_only(state, context) -> None:
    accept, proposal = hypothetical_candidates(state, context, SimulationChanges())
    for candidate in (accept, proposal):
        assert candidate.approval_tier is not None
        assert candidate.params["execution"] == "simulated_proposal_only"
        assert candidate.requires_creator_consent is True
        assert "hypothetical" in candidate.description.lower()


def test_recommendation_genuinely_changes_with_a_carveout(rescuable_state) -> None:
    snapshot = make_snapshot(state=rescuable_state)
    before = simulate(snapshot, SimulationChanges(), NOW)
    after = simulate(snapshot, SimulationChanges(existing_partner_carveout="Nike"), NOW)
    comparison = after.recommendation_comparison
    assert comparison.recommendation_changed
    assert (
        comparison.baseline_recommended_candidate_id
        != comparison.hypothetical_recommended_candidate_id
    )
    assert (
        comparison.hypothetical_recommended_candidate_id
        == after.ranked_replay.recommended_candidate_id
    )
    assert comparison.newly_admissible
    assert (
        before.ranked_replay.recommended_candidate_id
        != after.ranked_replay.recommended_candidate_id
    )
