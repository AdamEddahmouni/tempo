"""Genuine adaptation: factual vs preference, plus no-op invariance.

The preference case is not asserted by fiat: the two competing admissible
structures are scored by the real anchor functions and the reversal is the
computed consequence of two bounded updates.
"""

from __future__ import annotations

from support import (
    NOW,
    budget_flip_after,
    budget_flip_before,
    feedback,
    preference_tradeoff,
    usage_rights_stall,
)

from app.actions.diff import build_decision_diff
from app.actions.engine import ActionEngine
from app.domain.intelligence import (
    ActionType,
    ConstraintSeverity,
    DecisionOptions,
    DiffKind,
    FeedbackReason,
    FeedbackVerdict,
)


def engine() -> ActionEngine:
    return ActionEngine(now=lambda: NOW)


def cycle_for(state_obj, diagnosis, engine_obj: ActionEngine | None = None):
    engine_obj = engine_obj or engine()
    return engine_obj.build_cycle(
        "deal_test", state_obj, diagnosis, options=DecisionOptions(use_llm=False)
    )


def blocked_ids(decision) -> set[str]:
    return {
        check.candidate_id
        for check in decision.checks
        if not check.passed and check.severity is ConstraintSeverity.BLOCK
    }


def test_bounded_preference_updates_reverse_the_recommendation() -> None:
    state_obj, diagnosis = preference_tradeoff()
    engine_obj = engine()
    first = cycle_for(state_obj, diagnosis, engine_obj).decision
    assert first.ranking.recommended_candidate_id == "act_usage_renewal_instead_of_perpetual"
    assert first.state_hash == "state_hash_v1"
    blocked_before = blocked_ids(first)

    outcome_one = engine_obj.record_feedback(
        first,
        feedback(FeedbackReason.TOO_AGGRESSIVE, feedback_id="fb_tradeoff_1"),
        state=state_obj,
        diagnosis=diagnosis,
    )
    assert outcome_one.outcome.applied is True
    assert outcome_one.diff is not None
    assert outcome_one.diff.change_kind is DiffKind.PREFERENCE
    assert outcome_one.diff.state_hash_before == outcome_one.diff.state_hash_after
    assert outcome_one.diff.weights_version_before != outcome_one.diff.weights_version_after
    second = outcome_one.decision_after
    assert second.ranking.recommended_candidate_id == "act_usage_menu_60d"
    assert blocked_ids(second) == blocked_before

    margin_one = second.ranking.ranked[0].total - second.ranking.ranked[1].total
    assert margin_one > 0

    outcome_two = engine_obj.record_feedback(
        second,
        feedback(FeedbackReason.TOO_AGGRESSIVE, feedback_id="fb_tradeoff_2"),
        state=state_obj,
        diagnosis=diagnosis,
    )
    third = outcome_two.decision_after
    margin_two = third.ranking.ranked[0].total - third.ranking.ranked[1].total
    assert third.ranking.recommended_candidate_id == "act_usage_menu_60d"
    assert margin_two > margin_one  # the confirmed preference strengthens the flip
    assert outcome_two.outcome.updates
    assert any("confirmed" in update.explanation for update in outcome_two.outcome.updates)


def test_factual_adaptation_changes_recommendation_with_fixed_weights() -> None:
    before_state, before_diagnosis = budget_flip_before()
    after_state, after_diagnosis = budget_flip_after()
    engine_obj = engine()
    first = cycle_for(before_state, before_diagnosis, engine_obj).decision
    assert first.ranking.recommended_candidate_id is not None
    reevaluation = engine_obj.reevaluate(
        first,
        before_state,
        after_state,
        after_diagnosis,
        options=DecisionOptions(use_llm=False),
    )
    assert reevaluation.diff.change_kind is DiffKind.FACTUAL
    assert reevaluation.diff.fact_changes
    assert reevaluation.diff.weights_version_before == reevaluation.diff.weights_version_after
    assert (
        reevaluation.decision.ranking.recommended_candidate_id
        != first.ranking.recommended_candidate_id
    )
    # The finance email plus creator conditions make acceptance viable; it is
    # the intended post-revision outcome of the W3 scenario family.
    assert reevaluation.decision.ranking.recommended_candidate_id == "act_accept_terms_as_offered"
    assert "Recommendation changed" in reevaluation.diff.summary


def test_immaterial_factual_noise_is_a_noop() -> None:
    state_obj, diagnosis = usage_rights_stall()
    engine_obj = engine()
    first = cycle_for(state_obj, diagnosis, engine_obj).decision
    # A friendly, immaterial email changes no claim, dependency or consent.
    reevaluation = engine_obj.reevaluate(
        first,
        state_obj,
        state_obj,
        diagnosis,
        options=DecisionOptions(use_llm=False),
    )
    assert reevaluation.diff.change_kind is DiffKind.NOOP
    assert reevaluation.diff.fact_changes == []
    assert (
        reevaluation.decision.ranking.recommended_candidate_id
        == first.ranking.recommended_candidate_id
    )


def test_wrong_blocker_feedback_is_a_noop_for_weights_and_ranking() -> None:
    state_obj, diagnosis = usage_rights_stall()
    engine_obj = engine()
    first = cycle_for(state_obj, diagnosis, engine_obj).decision
    outcome = engine_obj.record_feedback(
        first,
        feedback(FeedbackReason.WRONG_BLOCKER, note="The real issue is the budget"),
        state=state_obj,
        diagnosis=diagnosis,
    )
    assert outcome.outcome.applied is False
    assert outcome.outcome.snapshot.version == first.ranking.weights_version
    assert outcome.decision_after is None
    assert outcome.diff is None
    assert any("unchanged" in note for note in outcome.outcome.notes)


def test_insufficient_evidence_feedback_is_a_noop_for_weights() -> None:
    state_obj, diagnosis = usage_rights_stall()
    engine_obj = engine()
    first = cycle_for(state_obj, diagnosis, engine_obj).decision
    outcome = engine_obj.record_feedback(
        first,
        feedback(FeedbackReason.INSUFFICIENT_EVIDENCE),
        state=state_obj,
        diagnosis=diagnosis,
    )
    assert outcome.outcome.applied is False
    assert outcome.decision_after is None


def test_edited_action_is_revalidated_before_learning() -> None:
    state_obj, diagnosis = usage_rights_stall()
    engine_obj = engine()
    first = cycle_for(state_obj, diagnosis, engine_obj).decision
    edited = next(c for c in first.candidates if c.type is ActionType.COUNTER_OFFER).model_copy(
        update={"params": {"execution": "simulated_proposal_only", "base_fee_cents": 1}}
    )
    outcome = engine_obj.record_feedback(
        first,
        feedback(
            FeedbackReason.TOO_PASSIVE,
            verdict=FeedbackVerdict.EDIT,
            edited_action=edited,
        ),
        state=state_obj,
        diagnosis=diagnosis,
    )
    assert outcome.outcome.applied is False
    assert outcome.outcome.blocked_checks
    assert outcome.decision_after is None


def test_mixed_diff_is_reported_as_mixed() -> None:
    engine_obj = engine()
    before_state, before_diagnosis = budget_flip_before()
    after_state, after_diagnosis = budget_flip_after()
    first = cycle_for(before_state, before_diagnosis, engine_obj).decision
    factual = engine_obj.reevaluate(
        first,
        before_state,
        after_state,
        after_diagnosis,
        options=DecisionOptions(use_llm=False),
    )
    preference = engine_obj.record_feedback(
        factual.decision,
        feedback(FeedbackReason.TOO_PASSIVE),
        state=after_state,
        diagnosis=after_diagnosis,
    )
    # Preference diff on its own stays PREFERENCE even after a factual change.
    assert preference.diff.change_kind is DiffKind.PREFERENCE

    mixed = build_decision_diff(
        first,
        preference.decision_after,
        state_before=before_state,
        state_after=after_state,
    )
    assert mixed.change_kind is DiffKind.MIXED
