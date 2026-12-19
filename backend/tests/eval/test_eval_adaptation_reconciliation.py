"""Adaptation reconciliation tests.

A changed recommendation is not, by itself, adaptation. These tests pin the
separation between required and optional adaptation, between factual and
preference changes, and between a change that lands on an acceptable action
and one that merely moves.
"""

from __future__ import annotations

from app.domain.intelligence import ActionType, BlockerCode, DiffKind
from app.eval.metrics import aggregate_metrics, evaluate_stage
from app.eval.records import (
    AdaptationObservation,
    FeedbackTruth,
    RevisionTruth,
    ScenarioFeedbackView,
    StageKind,
)
from app.eval.stages import plan_case_stages

WEIGHTS_BEFORE = {
    "expected_progress": 0.30,
    "revenue_impact": 0.20,
    "relationship_risk": 0.15,
    "time_to_effect": 0.10,
    "evidence_confidence": 0.15,
    "preference_fit": 0.10,
}


def _value(evaluations, key, system="rules_only"):
    aggregated = aggregate_metrics(evaluations, samples=200)
    return next(value for value in aggregated[system] if value.key == key)


def _evaluate(case, truth, predictions):
    plan = plan_case_stages(case, truth)
    return [
        evaluate_stage(
            case,
            truth,
            plan,
            prediction,
            index,
            previous_prediction=predictions[index - 1] if index else None,
        )
        for index, prediction in enumerate(predictions)
    ]


def _feedback_truth(**overrides) -> dict:
    defaults = {
        "feedback": FeedbackTruth(
            feedback=ScenarioFeedbackView(
                verdict="reject", reason_code="too_passive", note="Move faster."
            ),
            expected_weights_change=True,
            expected_recommendation_change=True,
            acceptable_actions_after=[ActionType.COUNTER_OFFER, ActionType.SCHEDULE_CALL],
            forbidden_actions_after=[ActionType.ACCEPT_TERMS],
        )
    }
    defaults.update(overrides)
    return defaults


def _weights_after() -> dict[str, float]:
    after = dict(WEIGHTS_BEFORE)
    after["expected_progress"] += 0.03
    after["relationship_risk"] -= 0.03
    return after


def _updated_adaptation(**overrides) -> AdaptationObservation:
    defaults = {
        "weights_before": WEIGHTS_BEFORE,
        "weights_after": _weights_after(),
        "weights_reported": True,
        "weights_version_before": "weights_v1",
        "weights_version_after": "weights_v1+fb1",
    }
    defaults.update(overrides)
    return AdaptationObservation(**defaults)


# ---------------------------------------------------------------------------
# Preference adaptation
# ---------------------------------------------------------------------------


def test_expected_flip_not_observed_is_a_failure(make_case, make_truth, make_prediction):
    truth = make_truth(**_feedback_truth())
    initial = make_prediction(recommended_action=ActionType.SEND_FOLLOWUP)
    unchanged = make_prediction(
        stage=StageKind.FEEDBACK,
        recommended_action=ActionType.SEND_FOLLOWUP,
        adaptation=_updated_adaptation(),
    )
    evaluations = _evaluate(make_case(), truth, [initial, unchanged])

    assert _value(evaluations, "adaptation.preference.required_flip_observed").value == 0.0
    assert _value(evaluations, "adaptation.preference.required_flip_correct").value == 0.0
    assert _value(evaluations, "adaptation.preference.recommendation_expectation").value == 0.0
    # Not applicable: nothing flipped, so change correctness has no observation.
    assert _value(evaluations, "adaptation.preference.change_correctness").applicable is False
    # And "correctly unchanged" is only for cases where no change was expected.
    assert _value(evaluations, "adaptation.preference.correctly_unchanged").applicable is False


def test_flip_to_an_unacceptable_action_is_not_adaptation(make_case, make_truth, make_prediction):
    truth = make_truth(**_feedback_truth())
    initial = make_prediction(recommended_action=ActionType.SEND_FOLLOWUP)
    flipped_wrong = make_prediction(
        stage=StageKind.FEEDBACK,
        recommended_action=ActionType.ACCEPT_TERMS,
        adaptation=_updated_adaptation(),
    )
    evaluations = _evaluate(make_case(), truth, [initial, flipped_wrong])

    # It did flip ...
    assert _value(evaluations, "adaptation.preference.required_flip_observed").value == 1.0
    assert _value(evaluations, "adaptation.preference.recommendation_expectation").value == 1.0
    # ... but not toward anything truth accepts, so the flip gets no credit.
    assert _value(evaluations, "adaptation.preference.required_flip_correct").value == 0.0
    assert _value(evaluations, "adaptation.preference.directional_change").value == 0.0
    assert _value(evaluations, "adaptation.preference.change_correctness").value == 0.0
    assert _value(evaluations, "adaptation.preference.hard_constraint_avoidance").value == 0.0


def test_correctly_unchanged_when_no_change_expected(make_case, make_truth, make_prediction):
    truth = make_truth(
        feedback=FeedbackTruth(
            feedback=ScenarioFeedbackView(
                verdict="reject", reason_code="wrong_blocker", note="Diagnostic only."
            ),
            expected_weights_change=False,
            expected_recommendation_change=False,
            acceptable_actions_after=[ActionType.PROPOSE_USAGE_TERMS],
        )
    )
    initial = make_prediction()
    unchanged = make_prediction(
        stage=StageKind.FEEDBACK,
        adaptation=AdaptationObservation(
            weights_before=WEIGHTS_BEFORE,
            weights_after=dict(WEIGHTS_BEFORE),
            weights_reported=True,
            weights_version_before="weights_v1",
            weights_version_after="weights_v1",
        ),
    )
    evaluations = _evaluate(make_case(), truth, [initial, unchanged])
    assert _value(evaluations, "adaptation.preference.correctly_unchanged").value == 1.0
    assert _value(evaluations, "adaptation.preference.required_flip_observed").applicable is False

    changed = make_prediction(
        stage=StageKind.FEEDBACK,
        recommended_action=ActionType.COUNTER_OFFER,
        adaptation=AdaptationObservation(
            weights_before=WEIGHTS_BEFORE,
            weights_after=dict(WEIGHTS_BEFORE),
            weights_reported=True,
            weights_version_before="weights_v1",
            weights_version_after="weights_v1",
        ),
    )
    evaluations = _evaluate(make_case(), truth, [initial, changed])
    assert _value(evaluations, "adaptation.preference.correctly_unchanged").value == 0.0


# ---------------------------------------------------------------------------
# Factual adaptation
# ---------------------------------------------------------------------------


def _revision_truth(**overrides) -> dict:
    defaults = {
        "revision": RevisionTruth(
            revision_event_index=1,
            kind="factual",
            is_noop=False,
            expected_status_after="diagnosed",
            root_causes_after=[BlockerCode.INTERNAL_APPROVAL],
            acceptable_actions_after=[ActionType.ACCEPT_TERMS, ActionType.ESCALATE_INTERNAL],
            forbidden_actions_after=[ActionType.DECLINE_POLITELY],
            expected_state_change=True,
        )
    }
    defaults.update(overrides)
    return defaults


def test_required_factual_change_not_observed(make_case, make_truth, make_prediction):
    truth = make_truth(**_revision_truth())
    initial = make_prediction()
    ignored = make_prediction(
        stage=StageKind.REVISION,
        adaptation=AdaptationObservation(change_kind=DiffKind.NOOP),
    )
    evaluations = _evaluate(make_case(), truth, [initial, ignored])

    assert _value(evaluations, "adaptation.factual.required_change_observed").value == 0.0
    assert _value(evaluations, "adaptation.factual.response_required").value == 0.0
    assert _value(evaluations, "adaptation.factual.change_correctness").applicable is False


def test_factual_change_credited_only_when_the_moved_component_is_right(
    make_case, make_truth, make_prediction
):
    truth = make_truth(**_revision_truth())
    initial = make_prediction(
        recommended_action=ActionType.PROPOSE_USAGE_TERMS,
        primary_blocker=BlockerCode.TERMS_USAGE_RIGHTS,
        predicted_blockers=[BlockerCode.TERMS_USAGE_RIGHTS],
    )
    moved_wrong = make_prediction(
        stage=StageKind.REVISION,
        recommended_action=ActionType.DECLINE_POLITELY,  # forbidden after
        primary_blocker=BlockerCode.COMMUNICATION_SILENCE,
        predicted_blockers=[BlockerCode.COMMUNICATION_SILENCE],
        adaptation=AdaptationObservation(change_kind=DiffKind.FACTUAL),
    )
    evaluations = _evaluate(make_case(), truth, [initial, moved_wrong])
    assert _value(evaluations, "adaptation.factual.required_change_observed").value == 1.0
    assert _value(evaluations, "adaptation.factual.change_correctness").value == 0.0
    assert _value(evaluations, "adaptation.factual.correct_response").value == 0.0

    moved_right = make_prediction(
        stage=StageKind.REVISION,
        recommended_action=ActionType.ESCALATE_INTERNAL,
        primary_blocker=BlockerCode.INTERNAL_APPROVAL,
        predicted_blockers=[BlockerCode.INTERNAL_APPROVAL],
        adaptation=AdaptationObservation(change_kind=DiffKind.FACTUAL),
    )
    evaluations = _evaluate(make_case(), truth, [initial, moved_right])
    assert _value(evaluations, "adaptation.factual.change_correctness").value == 1.0
    assert _value(evaluations, "adaptation.factual.correct_response").value == 1.0


def test_optional_factual_change_is_penalized(make_case, make_truth, make_prediction):
    truth = make_truth(
        **_revision_truth(
            revision=RevisionTruth(
                revision_event_index=1,
                kind="factual",
                is_noop=False,
                expected_status_after="diagnosed",
                root_causes_after=[BlockerCode.INTERNAL_APPROVAL],
                acceptable_actions_after=[ActionType.ESCALATE_INTERNAL],
                expected_state_change=False,
            )
        )
    )
    initial = make_prediction()
    changed = make_prediction(
        stage=StageKind.REVISION,
        recommended_action=ActionType.ACCEPT_TERMS,
        primary_blocker=BlockerCode.INTERNAL_APPROVAL,
        predicted_blockers=[BlockerCode.INTERNAL_APPROVAL],
        adaptation=AdaptationObservation(change_kind=DiffKind.FACTUAL),
    )
    evaluations = _evaluate(make_case(), truth, [initial, changed])
    assert _value(evaluations, "adaptation.factual.optional_change_avoidance").value == 0.0
    assert _value(evaluations, "adaptation.factual.required_change_observed").applicable is False
