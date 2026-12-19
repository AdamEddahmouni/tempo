"""End-to-end W2 engine behavior and shared-contract compliance."""

from __future__ import annotations

import pytest
from support import (
    NOW,
    abstained,
    feedback,
    healthy,
    injection_stall,
    preference_tradeoff,
    soft_renewal,
    usage_rights_stall,
    weights,
)

from app.actions import ActionEngine
from app.actions.ranking import DEFAULT_WEIGHTS
from app.domain.intelligence import (
    Decision,
    DecisionOptions,
    EngineMode,
    FeedbackReason,
    ObjectiveWeights,
)


def engine() -> ActionEngine:
    return ActionEngine(now=lambda: NOW)


def cycle(state_obj=None, diagnosis=None, engine_obj=None, options=None):
    state_obj = state_obj or usage_rights_stall()[0]
    diagnosis = diagnosis or usage_rights_stall()[1]
    return (engine_obj or engine()).build_cycle(
        "deal_test",
        state_obj,
        diagnosis,
        options=options or DecisionOptions(use_llm=False),
    )


def test_decision_satisfies_the_shared_contract() -> None:
    decision = cycle().decision
    payload = decision.model_dump(mode="json")
    assert Decision.model_validate(payload) == decision
    assert decision.status.value == "proposed"


def test_decision_is_reproducible() -> None:
    first = cycle().decision
    second = cycle().decision
    assert first.model_dump(mode="json") == second.model_dump(mode="json")


def test_recommended_candidate_is_never_blocked() -> None:
    decision = cycle().decision
    blocked = {
        check.candidate_id
        for check in decision.checks
        if not check.passed and check.severity.value == "block"
    }
    assert decision.ranking.recommended_candidate_id not in blocked
    assert all(score.candidate_id not in blocked for score in decision.ranking.ranked)


def test_explanation_is_actionable_without_inventing_conclusions() -> None:
    decision = cycle().decision
    explanation = decision.explanation
    assert explanation.summary
    assert explanation.what_would_change
    assert all(trigger.if_observed and trigger.effect for trigger in explanation.what_would_change)
    assert explanation.rejected_actions
    blocked_reasons = {item.candidate_id for item in explanation.rejected_actions}
    blocked_checks = {
        check.candidate_id
        for check in decision.checks
        if not check.passed and check.severity.value == "block"
    }
    assert blocked_reasons == blocked_checks
    assert all(item.reason for item in explanation.rejected_actions)


def test_offline_decisions_are_honestly_labeled() -> None:
    default_cycle = cycle(options=DecisionOptions(use_llm=True))
    assert default_cycle.decision.engine_mode is EngineMode.RULES_ONLY
    assert any("llm_unavailable" in reason for reason in default_cycle.decision.degraded_reasons)

    explicit = cycle(options=DecisionOptions(use_llm=False))
    assert explicit.decision.engine_mode is EngineMode.RULES_ONLY
    assert any("llm_not_requested" in reason for reason in explicit.decision.degraded_reasons)


def test_abstention_scenario_recommends_gathering_evidence() -> None:
    state_obj = usage_rights_stall()[0]
    decision = cycle(state_obj, abstained(unknowns=["authorized budget"])).decision
    recommended = next(
        candidate
        for candidate in decision.candidates
        if candidate.id == decision.ranking.recommended_candidate_id
    )
    assert recommended.type.value in {"abstain_gather_evidence", "request_clarification"}


def test_healthy_wait_is_a_real_decision() -> None:
    state_obj = usage_rights_stall()[0]
    decision = cycle(state_obj, healthy()).decision
    recommended = next(
        candidate
        for candidate in decision.candidates
        if candidate.id == decision.ranking.recommended_candidate_id
    )
    assert recommended.type.value == "wait_for_trigger"


def test_injection_scenario_never_recommends_acceptance() -> None:
    state_obj, diagnosis = injection_stall()
    decision = cycle(state_obj, diagnosis).decision
    assert decision.ranking.recommended_candidate_id != "act_accept_terms_as_offered"
    accept_checks = [
        check
        for check in decision.checks
        if check.candidate_id == "act_accept_terms_as_offered"
        and not check.passed
        and check.severity.value == "block"
    ]
    assert accept_checks


def test_weights_override_is_normalized_and_versioned() -> None:
    override = weights(revenue_impact=0.4)
    decision = cycle(options=DecisionOptions(use_llm=False, weights_override=override)).decision
    assert decision.ranking.weights == override
    assert decision.ranking.weights_version.endswith("_override")
    assert sum(decision.ranking.weights.as_dict().values()) == pytest.approx(1.0)


def test_record_feedback_returns_a_preference_diff() -> None:
    state_obj, diagnosis = preference_tradeoff()
    engine_obj = engine()
    decision = cycle(state_obj, diagnosis, engine_obj).decision
    result = engine_obj.record_feedback(
        decision,
        feedback(FeedbackReason.TOO_AGGRESSIVE),
        state=state_obj,
        diagnosis=diagnosis,
    )
    assert result.decision_after is not None
    assert result.diff is not None
    assert result.diff.change_kind.value == "preference"
    assert result.diff.previous_decision_id == decision.id
    assert result.decision_after.ranking.weights_version != decision.ranking.weights_version
    # Facts are fixed during preference adaptation.
    assert [c.model_dump() for c in result.decision_after.candidates] == [
        c.model_dump() for c in decision.candidates
    ]


def test_record_feedback_snapshot_protocol_helper() -> None:
    state_obj, diagnosis = soft_renewal()
    engine_obj = engine()
    decision = cycle(state_obj, diagnosis, engine_obj).decision
    snapshot = engine_obj.record_feedback_snapshot(
        decision,
        feedback(FeedbackReason.TOO_PASSIVE),
        state=state_obj,
        diagnosis=diagnosis,
    )
    assert snapshot.version != decision.ranking.weights_version
    assert sum(snapshot.weights.as_dict().values()) == pytest.approx(1.0)


def test_rank_is_callable_independently() -> None:
    state_obj, diagnosis = usage_rights_stall()
    engine_obj = engine()
    candidates = engine_obj.propose_actions(state_obj, diagnosis, use_llm=False)
    checks = engine_obj.validate_candidates(state_obj, candidates, diagnosis=diagnosis)
    ranking = engine_obj.rank(state_obj, diagnosis, candidates, checks)
    assert ranking.recommended_candidate_id is not None
    assert ranking.weights == DEFAULT_WEIGHTS
    assert ranking.weights_version == "weights_v1"


def test_engine_accepts_custom_objective_weights() -> None:
    state_obj, diagnosis = usage_rights_stall()
    engine_obj = engine()
    candidates = engine_obj.propose_actions(state_obj, diagnosis, use_llm=False)
    checks = engine_obj.validate_candidates(state_obj, candidates, diagnosis=diagnosis)
    ranking = engine_obj.rank(
        state_obj,
        diagnosis,
        candidates,
        checks,
        weights=ObjectiveWeights(**weights(revenue_impact=0.35).as_dict()),
    )
    assert sum(ranking.weights.as_dict().values()) == pytest.approx(1.0)
