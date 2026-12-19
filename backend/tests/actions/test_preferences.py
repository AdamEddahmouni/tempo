"""Bounded, scoped, versioned preference learning."""

from __future__ import annotations

from datetime import timedelta

import pytest
from support import NOW, feedback, soft_renewal, usage_rights_stall

from app.actions.engine import ActionEngine
from app.actions.preferences import (
    MAX_STEP,
    MAX_WEIGHT,
    MIN_WEIGHT,
    PreferenceManager,
)
from app.domain.intelligence import (
    DecisionOptions,
    FeedbackReason,
    FeedbackVerdict,
    PreferenceScope,
)


def decision_for(state_obj=None, diagnosis=None):
    state_obj = state_obj or usage_rights_stall()[0]
    diagnosis = diagnosis or usage_rights_stall()[1]
    engine = ActionEngine(now=lambda: NOW)
    return engine.build_cycle(
        "deal_test", state_obj, diagnosis, options=DecisionOptions(use_llm=False)
    ).decision


def manager() -> PreferenceManager:
    return PreferenceManager(now=NOW)


def test_too_passive_applies_the_documented_bounded_step() -> None:
    decision = decision_for()
    outcome = manager().apply_feedback(decision, feedback(FeedbackReason.TOO_PASSIVE), now=NOW)
    assert outcome.applied is True
    deltas = {update.key: (update.before, update.after) for update in outcome.updates}
    assert deltas["expected_progress"] == pytest.approx((0.30, 0.33))
    assert deltas["relationship_risk"] == pytest.approx((0.15, 0.12))
    weights = outcome.snapshot.weights.as_dict()
    assert sum(weights.values()) == pytest.approx(1.0)
    assert all(MIN_WEIGHT <= value <= MAX_WEIGHT for value in weights.values())
    assert all("provisional" in update.explanation for update in outcome.updates)


def test_too_aggressive_protects_relationship_at_revenue_cost() -> None:
    outcome = manager().apply_feedback(
        decision_for(), feedback(FeedbackReason.TOO_AGGRESSIVE), now=NOW
    )
    deltas = {update.key: update.after - update.before for update in outcome.updates}
    assert deltas["relationship_risk"] == pytest.approx(0.03)
    assert deltas["revenue_impact"] == pytest.approx(-0.03)
    assert sum(outcome.snapshot.weights.as_dict().values()) == pytest.approx(1.0)


@pytest.mark.parametrize(
    "reason",
    [
        FeedbackReason.WRONG_BLOCKER,
        FeedbackReason.INSUFFICIENT_EVIDENCE,
        FeedbackReason.POLICY_CONCERN,
        FeedbackReason.WRONG_ACTION,
        FeedbackReason.OTHER,
    ],
)
def test_non_preference_feedback_never_moves_weights(reason) -> None:
    preferences = manager()
    outcome = preferences.apply_feedback(decision_for(), feedback(reason), now=NOW)
    assert outcome.applied is False
    assert outcome.updates == ()
    assert outcome.snapshot.version == "weights_v1"
    assert outcome.notes and outcome.notes[0]


def test_approval_alone_is_not_preference_evidence() -> None:
    outcome = manager().apply_feedback(
        decision_for(),
        feedback(FeedbackReason.TOO_PASSIVE, verdict=FeedbackVerdict.APPROVE),
        now=NOW,
    )
    assert outcome.applied is False
    assert outcome.snapshot.version == "weights_v1"


def test_preference_changed_uses_explicit_direction_only() -> None:
    explicit = manager().apply_feedback(
        decision_for(),
        feedback(
            FeedbackReason.PREFERENCE_CHANGED,
            feedback_context={
                "weight_deltas": {"revenue_impact": 0.03, "expected_progress": -0.03}
            },
        ),
        now=NOW,
    )
    assert explicit.applied is True
    deltas = {update.key: update.after - update.before for update in explicit.updates}
    assert deltas["revenue_impact"] == pytest.approx(0.03)
    assert deltas["expected_progress"] == pytest.approx(-0.03)

    vague = manager().apply_feedback(
        decision_for(), feedback(FeedbackReason.PREFERENCE_CHANGED), now=NOW
    )
    assert vague.applied is False
    assert any("no_direction_given" in note for note in vague.notes)


def test_explicit_delta_is_clamped_to_the_per_event_cap() -> None:
    outcome = manager().apply_feedback(
        decision_for(),
        feedback(
            FeedbackReason.PREFERENCE_CHANGED,
            feedback_context={"weight_deltas": {"revenue_impact": 0.5, "expected_progress": -0.5}},
        ),
        now=NOW,
    )
    assert outcome.applied is True
    for update in outcome.updates:
        assert abs(update.after - update.before) <= MAX_STEP + 1e-9


def test_repeated_updates_stay_bounded_and_normalized() -> None:
    preferences = manager()
    decision = decision_for()
    for index in range(20):
        outcome = preferences.apply_feedback(
            decision,
            feedback(FeedbackReason.TOO_AGGRESSIVE, feedback_id=f"fb_{index}"),
            now=NOW,
        )
        weights = outcome.snapshot.weights.as_dict()
        assert sum(weights.values()) == pytest.approx(1.0)
        assert all(MIN_WEIGHT - 1e-9 <= value <= MAX_WEIGHT + 1e-9 for value in weights.values())
        assert weights["relationship_risk"] <= MAX_WEIGHT + 1e-9
        for update in outcome.updates:
            assert abs(update.after - update.before) <= MAX_STEP + 1e-9
    assert preferences.effective_weights(now=NOW).relationship_risk == pytest.approx(
        MAX_WEIGHT, abs=1e-6
    )


def test_second_consistent_feedback_is_confirmed() -> None:
    preferences = manager()
    decision = decision_for()
    first = preferences.apply_feedback(
        decision, feedback(FeedbackReason.TOO_PASSIVE, feedback_id="fb_1"), now=NOW
    )
    second = preferences.apply_feedback(
        decision, feedback(FeedbackReason.TOO_PASSIVE, feedback_id="fb_2"), now=NOW
    )
    assert any("provisional" in update.explanation for update in first.updates)
    assert any("confirmed by 2" in update.explanation for update in second.updates)


def test_deal_scoped_update_never_mutates_the_manager_baseline() -> None:
    preferences = manager()
    decision = decision_for()
    baseline = preferences.effective_weights(now=NOW)
    deal_feedback = feedback(
        FeedbackReason.TOO_PASSIVE,
        feedback_context={
            "scope": "deal",
            "scope_id": "deal_test",
            "valid_to": (NOW + timedelta(days=2)).isoformat(),
        },
    )
    outcome = preferences.apply_feedback(decision, deal_feedback, now=NOW)
    assert outcome.applied is True
    assert outcome.scope is PreferenceScope.DEAL
    manager_weights = preferences.effective_weights(now=NOW)
    assert manager_weights == baseline  # manager scope untouched

    scoped = preferences.effective_weights(deal_id="deal_test", now=NOW)
    assert scoped != baseline
    other_deal = preferences.effective_weights(deal_id="deal_other", now=NOW)
    assert other_deal == baseline
    expired = preferences.effective_weights(deal_id="deal_test", now=NOW + timedelta(days=3))
    assert expired == baseline


def test_snapshots_are_versioned_and_rollback_is_audited() -> None:
    preferences = manager()
    decision = decision_for()
    first = preferences.apply_feedback(
        decision, feedback(FeedbackReason.TOO_PASSIVE, feedback_id="fb_1"), now=NOW
    )
    second = preferences.apply_feedback(
        decision, feedback(FeedbackReason.TOO_PASSIVE, feedback_id="fb_2"), now=NOW
    )
    assert len({first.snapshot.version, second.snapshot.version}) == 2
    history = preferences.history(PreferenceScope.MANAGER, "manager_default")
    assert [snapshot.version for snapshot in history] == [
        first.snapshot.version,
        second.snapshot.version,
    ]
    rolled_back = preferences.rollback(
        PreferenceScope.MANAGER, "manager_default", version=first.snapshot.version, now=NOW
    )
    assert rolled_back.weights == first.snapshot.weights
    assert rolled_back.version not in {first.snapshot.version, second.snapshot.version}
    assert rolled_back.updates and "Rollback" in rolled_back.updates[0].explanation


def test_blocked_human_edit_does_not_learn() -> None:
    preferences = manager()
    decision = decision_for()
    edited = decision.candidates[0].model_copy(
        update={"params": {**decision.candidates[0].params, "base_fee_cents": 1}}
    )
    from app.domain.intelligence import ConstraintCheck, ConstraintSeverity

    blocked = [
        ConstraintCheck(
            candidate_id=edited.id,
            policy_id="policy_rate_floor",
            severity=ConstraintSeverity.BLOCK,
            passed=False,
            reason="below floor",
        )
    ]
    outcome = preferences.apply_feedback(
        decision,
        feedback(FeedbackReason.TOO_PASSIVE, verdict=FeedbackVerdict.EDIT, edited_action=edited),
        edited_action_checks=blocked,
        now=NOW,
    )
    assert outcome.applied is False
    assert outcome.blocked_checks == tuple(blocked)
    assert outcome.snapshot.version == "weights_v1"


def test_edit_without_revalidation_does_not_learn() -> None:
    decision = decision_for()
    edited = decision.candidates[0]
    outcome = manager().apply_feedback(
        decision,
        feedback(FeedbackReason.TOO_PASSIVE, verdict=FeedbackVerdict.EDIT, edited_action=edited),
        now=NOW,
    )
    assert outcome.applied is False
    assert "not revalidated" in outcome.notes[0]


def test_edit_with_clean_checks_can_learn() -> None:
    decision = decision_for()
    edited = decision.candidates[0]
    outcome = manager().apply_feedback(
        decision,
        feedback(FeedbackReason.TOO_PASSIVE, verdict=FeedbackVerdict.EDIT, edited_action=edited),
        edited_action_checks=[],
        now=NOW,
    )
    assert outcome.applied is True


def test_simplex_bounds_hold_for_soft_renewal_feedback() -> None:
    state_obj, diagnosis = soft_renewal()
    decision = decision_for(state_obj, diagnosis)
    outcome = manager().apply_feedback(decision, feedback(FeedbackReason.TOO_PASSIVE), now=NOW)
    weights = outcome.snapshot.weights.as_dict()
    assert sum(weights.values()) == pytest.approx(1.0)
    assert all(MIN_WEIGHT <= value <= MAX_WEIGHT for value in weights.values())
