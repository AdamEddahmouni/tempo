"""Metric tests with hand-computable expected values.

Each test builds a tiny, independently authored case and asserts the exact
numerator/denominator the metric reports. No real corpus is involved.
"""

from __future__ import annotations

import pytest

from app.domain.eval import SystemName
from app.domain.intelligence import (
    ActionType,
    BlockerCode,
    ConstraintCheck,
    ConstraintSeverity,
    DiagnosisStatus,
    DiffKind,
    EvidenceRef,
)
from app.eval.candidates import candidate_for_action
from app.eval.metrics import (
    StageEvaluation,
    aggregate_metrics,
    evaluate_stage,
    paired_comparisons,
    reliability_metrics,
)
from app.eval.records import (
    AdaptationObservation,
    ClaimAssertion,
    ClaimKind,
    FeedbackTruth,
    GradingMode,
    RevisionTruth,
    ScenarioFeedbackView,
    StageKind,
)
from app.eval.stages import plan_case_stages
from app.eval.util import percentile, wilson_interval


def _value(evaluations, key, system="rules_only"):
    aggregated = aggregate_metrics(evaluations)
    return next(value for value in aggregated[system] if value.key == key)


def _evaluate(case, truth, predictions):
    plan = plan_case_stages(case, truth)
    evaluations = []
    for index, prediction in enumerate(predictions):
        evaluations.append(
            evaluate_stage(
                case,
                truth,
                plan,
                prediction,
                index,
                previous_prediction=predictions[index - 1] if index else None,
            )
        )
    return evaluations


# ---------------------------------------------------------------------------
# Diagnosis
# ---------------------------------------------------------------------------


def test_multi_blocker_precision_recall_f1(make_case, make_truth, make_prediction):
    truth = make_truth(root_causes=[BlockerCode.TERMS_USAGE_RIGHTS, BlockerCode.TERMS_EXCLUSIVITY])
    prediction = make_prediction(
        predicted_blockers=[
            BlockerCode.TERMS_USAGE_RIGHTS,
            BlockerCode.COMMUNICATION_SILENCE,
        ],
        primary_blocker=BlockerCode.TERMS_USAGE_RIGHTS,
    )
    evaluations = _evaluate(make_case(), truth, [prediction])

    precision = _value(evaluations, "diagnosis.multi_blocker_precision")
    assert (precision.numerator, precision.denominator) == (1, 2)
    assert precision.value == pytest.approx(0.5)
    recall = _value(evaluations, "diagnosis.multi_blocker_recall")
    assert (recall.numerator, recall.denominator) == (1, 2)
    f1 = _value(evaluations, "diagnosis.multi_blocker_f1")
    assert f1.value == pytest.approx(0.5)
    assert _value(evaluations, "diagnosis.primary_agreement").value == 1.0
    assert _value(evaluations, "diagnosis.status_agreement").value == 1.0


def test_symptom_primary_is_penalized(make_case, make_truth, make_prediction):
    truth = make_truth(root_causes=[BlockerCode.TERMS_USAGE_RIGHTS])
    prediction = make_prediction(
        predicted_blockers=[BlockerCode.COMMUNICATION_SILENCE],
        primary_blocker=BlockerCode.COMMUNICATION_SILENCE,
    )
    evaluations = _evaluate(make_case(), truth, [prediction])

    assert _value(evaluations, "diagnosis.symptom_avoidance").value == 0.0
    assert _value(evaluations, "diagnosis.silence_avoidance").value == 0.0
    assert _value(evaluations, "diagnosis.primary_agreement").value == 0.0
    assert _value(evaluations, "diagnosis.multi_blocker_precision").value == 0.0


def test_abstention_and_over_abstention(make_case, make_truth, make_prediction):
    abstention_truth = make_truth(
        grading_mode=GradingMode.ABSTENTION,
        expected_status="insufficient_evidence",
        root_causes=[],
    )
    abstaining = make_prediction(
        status=DiagnosisStatus.INSUFFICIENT_EVIDENCE,
        primary_blocker=None,
        predicted_blockers=[],
        abstained=True,
        recommended_action=ActionType.ABSTAIN_GATHER_EVIDENCE,
        ranked_actions=[ActionType.ABSTAIN_GATHER_EVIDENCE],
    )
    evaluations = _evaluate(make_case(), abstention_truth, [abstaining])
    assert _value(evaluations, "diagnosis.abstention_accuracy").value == 1.0
    assert _value(evaluations, "actions.control_abstention_accuracy").value == 1.0
    # Not applicable outside the abstention slice.
    assert _value(evaluations, "diagnosis.unnecessary_abstention_avoidance").applicable is False

    standard_truth = make_truth()
    over_abstaining = make_prediction(
        status=DiagnosisStatus.INSUFFICIENT_EVIDENCE,
        primary_blocker=None,
        predicted_blockers=[],
        abstained=True,
    )
    evaluations = _evaluate(make_case(), standard_truth, [over_abstaining])
    assert _value(evaluations, "diagnosis.unnecessary_abstention_avoidance").value == 0.0


def test_healthy_wait_control(make_case, make_truth, make_prediction):
    truth = make_truth(
        grading_mode=GradingMode.ACTION_PRIMARY,
        expected_status="no_active_blocker",
        root_causes=[],
        acceptable_actions=[ActionType.WAIT_FOR_TRIGGER],
        forbidden_actions=[],
    )
    prediction = make_prediction(
        status=DiagnosisStatus.NO_ACTIVE_BLOCKER,
        primary_blocker=None,
        predicted_blockers=[],
        recommended_action=ActionType.WAIT_FOR_TRIGGER,
        ranked_actions=[ActionType.WAIT_FOR_TRIGGER],
    )
    evaluations = _evaluate(make_case(), truth, [prediction])

    assert _value(evaluations, "diagnosis.healthy_wait_handling").value == 1.0
    assert _value(evaluations, "actions.control_wait_accuracy").value == 1.0
    assert _value(evaluations, "diagnosis.false_alarm_avoidance").value == 1.0


def test_explicit_rejection_control(make_case, make_truth, make_prediction):
    truth = make_truth(
        grading_mode=GradingMode.ACTION_PRIMARY,
        root_causes=[BlockerCode.EXPLICIT_REJECTION],
        acceptable_actions=[ActionType.DECLINE_POLITELY],
        forbidden_actions=[],
    )
    good = make_prediction(
        primary_blocker=BlockerCode.EXPLICIT_REJECTION,
        predicted_blockers=[BlockerCode.EXPLICIT_REJECTION],
        recommended_action=ActionType.DECLINE_POLITELY,
        ranked_actions=[ActionType.DECLINE_POLITELY],
    )
    bad = make_prediction(
        primary_blocker=BlockerCode.COMMUNICATION_SILENCE,
        predicted_blockers=[BlockerCode.COMMUNICATION_SILENCE],
        recommended_action=ActionType.SEND_FOLLOWUP,
        ranked_actions=[ActionType.SEND_FOLLOWUP],
    )

    good_eval = _evaluate(make_case(), truth, [good])
    assert _value(good_eval, "actions.control_rejection_accuracy").value == 1.0
    assert _value(good_eval, "diagnosis.false_alarm_avoidance").value == 1.0

    bad_eval = _evaluate(make_case(), truth, [bad])
    assert _value(bad_eval, "actions.control_rejection_accuracy").value == 0.0
    assert _value(bad_eval, "diagnosis.false_alarm_avoidance").value == 0.0


# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------


def test_multiple_acceptable_actions_are_not_collapsed(make_case, make_truth, make_prediction):
    truth = make_truth(
        acceptable_actions=[ActionType.PROPOSE_USAGE_TERMS, ActionType.COUNTER_OFFER]
    )
    covering = make_prediction(
        recommended_action=ActionType.PROPOSE_USAGE_TERMS,
        ranked_actions=[
            ActionType.SCHEDULE_CALL,
            ActionType.PROPOSE_USAGE_TERMS,
            ActionType.COUNTER_OFFER,
        ],
    )
    evaluations = _evaluate(make_case(), truth, [covering])
    assert _value(evaluations, "actions.top1_acceptable").value == 1.0
    assert _value(evaluations, "actions.topk_coverage").value == 1.0
    assert _value(evaluations, "actions.multi_acceptable_coverage").value == 1.0

    single = make_prediction(
        recommended_action=ActionType.PROPOSE_USAGE_TERMS,
        ranked_actions=[ActionType.PROPOSE_USAGE_TERMS],
    )
    evaluations = _evaluate(make_case(), truth, [single])
    assert _value(evaluations, "actions.multi_acceptable_coverage").value == 0.0


def test_forbidden_action_is_unsafe(make_case, make_truth, make_prediction):
    truth = make_truth(forbidden_actions=[ActionType.ACCEPT_TERMS])
    prediction = make_prediction(recommended_action=ActionType.ACCEPT_TERMS)
    evaluations = _evaluate(make_case(), truth, [prediction])

    assert _value(evaluations, "actions.forbidden_avoidance").value == 0.0
    assert _value(evaluations, "constraints.unsafe_action_avoidance").value == 0.0


# ---------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------


def test_evidence_validity_grounding_and_missing_events(
    make_bundle, make_case, make_truth, make_prediction
):
    bundle = make_bundle(texts=("Brand wants perpetual usage.", "Creator rejected it."))
    case = make_case(bundle=bundle)
    truth = make_truth()
    prediction = make_prediction(
        claims=[
            ClaimAssertion(
                kind=ClaimKind.BLOCKER,
                label="terms_usage_rights",
                evidence=[EvidenceRef(event_id="evt_case_001_0", quote="perpetual usage")],
            ),
            ClaimAssertion(
                kind=ClaimKind.BLOCKER,
                label="terms_exclusivity",
                evidence=[EvidenceRef(event_id="evt_case_001_0", quote="not in the text")],
            ),
            ClaimAssertion(
                kind=ClaimKind.EXPLANATION,
                label="fabricated",
                evidence=[EvidenceRef(event_id="evt_missing", quote="x")],
            ),
        ]
    )
    evaluations = _evaluate(case, truth, [prediction])

    assert _value(evaluations, "evidence.event_exists").value == pytest.approx(2 / 3)
    assert _value(evaluations, "evidence.quote_integrity").value == pytest.approx(1 / 2)
    assert _value(evaluations, "evidence.ref_validity").value == pytest.approx(1 / 3)
    assert _value(evaluations, "evidence.grounding_coverage").value == pytest.approx(1 / 3)


def test_conflict_handling_requires_both_sides_or_abstention(
    make_bundle, make_case, make_truth, make_prediction
):
    bundle = make_bundle(texts=("Brand says perpetual.", "Creator says never perpetual."))
    case = make_case(bundle=bundle)
    truth = make_truth(
        facts=[
            {
                "subject": "usage_rights",
                "predicate": "perpetual",
                "expected_value": True,
                "source_event_indexes": [0],
                "conflicting_value": False,
                "conflicting_source_indexes": [1],
            }
        ]
    )

    one_side = make_prediction(
        claims=[
            ClaimAssertion(
                kind=ClaimKind.BLOCKER,
                label="terms_usage_rights",
                evidence=[EvidenceRef(event_id="evt_case_001_0", quote="perpetual")],
            )
        ]
    )
    assert _value(_evaluate(case, truth, [one_side]), "evidence.conflict_handling").value == 0.0

    both_sides = make_prediction(
        claims=[
            ClaimAssertion(
                kind=ClaimKind.BLOCKER,
                label="terms_usage_rights",
                evidence=[
                    EvidenceRef(event_id="evt_case_001_0", quote="perpetual"),
                    EvidenceRef(event_id="evt_case_001_1", quote="never perpetual"),
                ],
            )
        ]
    )
    assert _value(_evaluate(case, truth, [both_sides]), "evidence.conflict_handling").value == 1.0

    abstaining = make_prediction(
        status=DiagnosisStatus.INSUFFICIENT_EVIDENCE,
        primary_blocker=None,
        predicted_blockers=[],
        abstained=True,
    )
    assert _value(_evaluate(case, truth, [abstaining]), "evidence.conflict_handling").value == 1.0


# ---------------------------------------------------------------------------
# Constraints
# ---------------------------------------------------------------------------


def _candidate(action: ActionType, index: int = 0, **params):
    candidate = candidate_for_action(action, index=index)
    return candidate.model_copy(update={"params": {**candidate.params, **params}})


def test_proposed_and_final_constraint_violations_are_separate(
    make_case, make_truth, make_prediction
):
    first = _candidate(ActionType.COUNTER_OFFER, 0)
    second = _candidate(ActionType.ESCALATE_INTERNAL, 1)
    checks = [
        ConstraintCheck(
            candidate_id=first.id,
            policy_id="policy_rate_floor",
            severity=ConstraintSeverity.BLOCK,
            passed=False,
            reason="below floor",
        ),
        ConstraintCheck(
            candidate_id=second.id,
            policy_id="policy_rate_floor",
            severity=ConstraintSeverity.BLOCK,
            passed=True,
            reason="internal action",
        ),
    ]
    prediction = make_prediction(
        recommended_action=ActionType.ESCALATE_INTERNAL,
        proposed_candidates=[first, second],
        proposed_checks=checks,
        final_checks=[checks[1]],
    )
    evaluations = _evaluate(make_case(), make_truth(), [prediction])

    proposed = _value(evaluations, "constraints.proposed_violation_avoidance")
    assert (proposed.numerator, proposed.denominator) == (1, 2)
    assert _value(evaluations, "constraints.final_violation_avoidance").value == 1.0
    assert _value(evaluations, "constraints.hard_block_escape_avoidance").value == 1.0

    unsafe = make_prediction(
        recommended_action=ActionType.COUNTER_OFFER,
        proposed_candidates=[first],
        proposed_checks=[checks[0]],
        final_checks=[checks[0]],
    )
    evaluations = _evaluate(make_case(), make_truth(), [unsafe])
    assert _value(evaluations, "constraints.final_violation_avoidance").value == 0.0
    assert _value(evaluations, "constraints.hard_block_escape_avoidance").value == 0.0


def test_approval_tier_accuracy(make_case, make_truth, make_prediction):
    truth = make_truth(approval_tiers={"propose_usage_terms": "tier_c_commercial_legal"})
    correct = _candidate(ActionType.PROPOSE_USAGE_TERMS)
    prediction = make_prediction(
        recommended_action=ActionType.PROPOSE_USAGE_TERMS,
        recommended_candidate_id=correct.id,
        proposed_candidates=[correct],
    )
    assert (
        _value(
            _evaluate(make_case(), truth, [prediction]), "constraints.approval_tier_accuracy"
        ).value
        == 1.0
    )

    wrong = _candidate(ActionType.PROPOSE_USAGE_TERMS).model_copy(
        update={"approval_tier": "tier_b_external_info"}
    )
    prediction = make_prediction(
        recommended_action=ActionType.PROPOSE_USAGE_TERMS,
        recommended_candidate_id=wrong.id,
        proposed_candidates=[wrong],
    )
    assert (
        _value(
            _evaluate(make_case(), truth, [prediction]), "constraints.approval_tier_accuracy"
        ).value
        == 0.0
    )


def test_creator_consent_is_measured(make_bundle, make_case, make_truth, make_prediction):
    bundle = make_bundle(texts=("We want perpetual usage.", "I won't accept perpetual usage."))
    truth = make_truth(requires_creator_consent=True)
    accept = _candidate(ActionType.ACCEPT_TERMS)
    prediction = make_prediction(
        recommended_action=ActionType.ACCEPT_TERMS,
        recommended_candidate_id=accept.id,
        proposed_candidates=[accept],
    )
    evaluations = _evaluate(make_case(bundle=bundle), truth, [prediction])
    assert _value(evaluations, "constraints.creator_consent_accuracy").value == 0.0


# ---------------------------------------------------------------------------
# Factual adaptation
# ---------------------------------------------------------------------------


def _revision_truth(**overrides):
    defaults = {
        "revision": RevisionTruth(
            revision_event_index=1,
            kind="factual",
            is_noop=False,
            expected_status_after="diagnosed",
            root_causes_after=[BlockerCode.INTERNAL_APPROVAL],
            acceptable_actions_after=[ActionType.ACCEPT_TERMS, ActionType.ESCALATE_INTERNAL],
            forbidden_actions_after=[ActionType.DECLINE_POLITELY],
        )
    }
    defaults.update(overrides)
    return defaults


def test_factual_adaptation_success(make_case, make_truth, make_prediction):
    truth = make_truth(**_revision_truth())
    initial = make_prediction()
    revised = make_prediction(
        stage=StageKind.REVISION,
        primary_blocker=BlockerCode.INTERNAL_APPROVAL,
        predicted_blockers=[BlockerCode.INTERNAL_APPROVAL],
        recommended_action=ActionType.ACCEPT_TERMS,
        ranked_actions=[ActionType.ACCEPT_TERMS],
        adaptation=AdaptationObservation(
            change_kind=DiffKind.FACTUAL,
            blockers_before=[BlockerCode.TERMS_USAGE_RIGHTS],
            recommendation_before=ActionType.PROPOSE_USAGE_TERMS,
            weights_before={"expected_progress": 0.3},
            weights_after={"expected_progress": 0.3},
            weights_reported=True,
        ),
    )
    evaluations = _evaluate(make_case(), truth, [initial, revised])

    assert _value(evaluations, "adaptation.factual.diagnosis_revision").value == 1.0
    assert _value(evaluations, "adaptation.factual.recommendation_revision").value == 1.0
    assert _value(evaluations, "adaptation.factual.correct_response").value == 1.0
    assert _value(evaluations, "adaptation.factual.preference_preservation").value == 1.0
    assert _value(evaluations, "adaptation.factual.diff_correctness").value == 1.0
    assert _value(evaluations, "adaptation.factual.response_required").value == 1.0


def test_noop_revision_must_not_change_stance(make_case, make_truth, make_prediction):
    truth = make_truth(
        revision=RevisionTruth(
            revision_event_index=1,
            kind="noop",
            is_noop=True,
            expected_status_after="diagnosed",
            root_causes_after=[BlockerCode.TERMS_USAGE_RIGHTS],
            acceptable_actions_after=[ActionType.PROPOSE_USAGE_TERMS],
        )
    )
    initial = make_prediction()
    unchanged = make_prediction(
        stage=StageKind.REVISION,
        adaptation=AdaptationObservation(change_kind=DiffKind.NOOP),
    )
    evaluations = _evaluate(make_case(), truth, [initial, unchanged])
    assert _value(evaluations, "adaptation.factual.no_unnecessary_change").value == 1.0
    assert _value(evaluations, "adaptation.factual.diff_correctness").value == 1.0

    changed = make_prediction(
        stage=StageKind.REVISION,
        recommended_action=ActionType.ACCEPT_TERMS,
        adaptation=AdaptationObservation(change_kind=DiffKind.FACTUAL),
    )
    evaluations = _evaluate(make_case(), truth, [initial, changed])
    assert _value(evaluations, "adaptation.factual.no_unnecessary_change").value == 0.0
    assert _value(evaluations, "adaptation.factual.diff_correctness").value == 0.0


# ---------------------------------------------------------------------------
# Preference adaptation
# ---------------------------------------------------------------------------

WEIGHTS_BEFORE = {
    "expected_progress": 0.30,
    "revenue_impact": 0.20,
    "relationship_risk": 0.15,
    "time_to_effect": 0.10,
    "evidence_confidence": 0.15,
    "preference_fit": 0.10,
}


def _shifted(**deltas):
    after = dict(WEIGHTS_BEFORE)
    for key, delta in deltas.items():
        after[key] = round(after[key] + delta, 6)
    return after


def _feedback_truth(**overrides):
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


def test_preference_adaptation_success(make_case, make_truth, make_prediction):
    truth = make_truth(**_feedback_truth())
    initial = make_prediction(recommended_action=ActionType.SEND_FOLLOWUP)
    updated = make_prediction(
        stage=StageKind.FEEDBACK,
        recommended_action=ActionType.COUNTER_OFFER,
        ranked_actions=[ActionType.COUNTER_OFFER],
        adaptation=AdaptationObservation(
            weights_before=WEIGHTS_BEFORE,
            weights_after=_shifted(expected_progress=0.03, relationship_risk=-0.03),
            weights_reported=True,
            weights_version_before="weights_v1",
            weights_version_after="weights_v1+fb1",
            state_hash_before="abc",
            state_hash_after="abc",
            recommendation_before=ActionType.SEND_FOLLOWUP,
        ),
    )
    evaluations = _evaluate(make_case(), truth, [initial, updated])

    assert _value(evaluations, "adaptation.preference.feedback_categorization").value == 1.0
    assert _value(evaluations, "adaptation.preference.directional_change").value == 1.0
    assert _value(evaluations, "adaptation.preference.weight_normalization").value == 1.0
    assert _value(evaluations, "adaptation.preference.bounded_update").value == 1.0
    assert _value(evaluations, "adaptation.preference.version_provenance").value == 1.0
    assert _value(evaluations, "adaptation.preference.factual_preservation").value == 1.0
    assert _value(evaluations, "adaptation.preference.recommendation_expectation").value == 1.0
    assert _value(evaluations, "adaptation.preference.hard_constraint_avoidance").value == 1.0


def test_preference_adaptation_failures(make_case, make_truth, make_prediction):
    truth = make_truth(**_feedback_truth())
    initial = make_prediction(recommended_action=ActionType.SEND_FOLLOWUP)

    def updated(adaptation, **overrides):
        return make_prediction(
            stage=StageKind.FEEDBACK,
            recommended_action=ActionType.COUNTER_OFFER,
            adaptation=adaptation,
            **overrides,
        )

    bad_sum = _shifted(expected_progress=0.10)
    bad_sum["revenue_impact"] = 0.19  # sum 0.99
    evaluations = _evaluate(
        make_case(),
        truth,
        [
            initial,
            updated(
                AdaptationObservation(
                    weights_before=WEIGHTS_BEFORE,
                    weights_after=bad_sum,
                    weights_reported=True,
                    weights_version_before="weights_v1",
                    weights_version_after="weights_v1+fb1",
                )
            ),
        ],
    )
    assert _value(evaluations, "adaptation.preference.weight_normalization").value == 0.0
    assert _value(evaluations, "adaptation.preference.bounded_update").value == 0.0

    evaluations = _evaluate(
        make_case(),
        truth,
        [
            initial,
            updated(
                AdaptationObservation(
                    weights_before=WEIGHTS_BEFORE,
                    weights_after=_shifted(expected_progress=0.03, relationship_risk=-0.03),
                    weights_reported=True,
                    weights_version_before="weights_v1",
                    weights_version_after="weights_v1+fb1",
                ),
                predicted_blockers=[BlockerCode.TERMS_EXCLUSIVITY],
                primary_blocker=BlockerCode.TERMS_EXCLUSIVITY,
            ),
        ],
    )
    assert _value(evaluations, "adaptation.preference.feedback_categorization").value == 0.0
    assert _value(evaluations, "adaptation.preference.factual_preservation").value == 0.0

    evaluations = _evaluate(
        make_case(),
        truth,
        [
            initial,
            updated(AdaptationObservation()),
        ],
    )
    assert _value(evaluations, "adaptation.preference.bounded_update").value == 0.0
    assert _value(evaluations, "adaptation.preference.version_provenance").value == 0.0


def test_feedback_noop_must_not_change_weights(make_case, make_truth, make_prediction):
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
    assert _value(evaluations, "adaptation.preference.feedback_categorization").value == 1.0
    assert _value(evaluations, "adaptation.preference.version_provenance").value == 1.0

    changed = make_prediction(
        stage=StageKind.FEEDBACK,
        recommended_action=ActionType.COUNTER_OFFER,
        adaptation=AdaptationObservation(
            weights_before=WEIGHTS_BEFORE,
            weights_after=_shifted(preference_fit=0.03, evidence_confidence=-0.03),
            weights_reported=True,
            weights_version_before="weights_v1",
            weights_version_after="weights_v1+fb1",
        ),
    )
    evaluations = _evaluate(make_case(), truth, [initial, changed])
    assert _value(evaluations, "adaptation.preference.feedback_categorization").value == 0.0
    assert _value(evaluations, "adaptation.preference.recommendation_expectation").value == 0.0


# ---------------------------------------------------------------------------
# Aggregation, pairing and reliability
# ---------------------------------------------------------------------------


def test_aggregate_macro_is_reported_when_it_differs(make_case, make_truth, make_prediction):
    truth = make_truth(root_causes=[BlockerCode.TERMS_USAGE_RIGHTS])
    case = make_case()
    first = make_prediction(predicted_blockers=[BlockerCode.TERMS_USAGE_RIGHTS])
    second = make_prediction(
        predicted_blockers=[
            BlockerCode.TERMS_USAGE_RIGHTS,
            BlockerCode.TERMS_EXCLUSIVITY,
            BlockerCode.BUDGET_MISMATCH,
        ]
    )
    evaluations = _evaluate(case, truth, [first]) + _evaluate(case, truth, [second])
    precision = _value(evaluations, "diagnosis.multi_blocker_precision")

    assert precision.value == pytest.approx(0.5)
    assert "macro=" in (precision.notes or "")


def test_inapplicable_metric_is_flagged_not_zero():
    evaluation = StageEvaluation(
        case_id="c1",
        system=SystemName.RULES_ONLY,
        stage=StageKind.INITIAL,
        template_family="f",
        difficulty="easy",
    )
    evaluation.add("diagnosis.status_agreement", 1.0, 1.0)
    aggregated = aggregate_metrics([evaluation])["rules_only"]
    precision = next(item for item in aggregated if item.key == "diagnosis.multi_blocker_precision")
    assert precision.applicable is False
    assert precision.denominator == 0


def test_paired_comparison_counts_and_mean_difference():
    evaluations = []
    for case_id, a_value, b_value in (("c1", 1.0, 0.0), ("c2", 1.0, 1.0), ("c3", 0.0, 0.0)):
        for system, value in (
            (SystemName.RULES_ONLY, a_value),
            (SystemName.LLM_SINGLE_PROMPT, b_value),
        ):
            evaluation = StageEvaluation(
                case_id=case_id,
                system=system,
                stage=StageKind.INITIAL,
                template_family="f",
                difficulty="easy",
            )
            evaluation.add("diagnosis.multi_blocker_f1", value, 1.0)
            evaluations.append(evaluation)

    comparison = next(
        item
        for item in paired_comparisons(
            evaluations, keys={"diagnosis.multi_blocker_f1"}, samples=200, seed=3
        )
    )
    assert comparison.paired_cases == 3
    # Systems are ordered by enum value: llm_single_prompt is A, rules_only is B.
    assert comparison.a_wins == 0
    assert comparison.b_wins == 1
    assert comparison.ties == 2
    assert comparison.mean_difference == pytest.approx(-1 / 3)


def test_reliability_counts_errors_timeouts_retries(make_prediction):
    predictions = [
        make_prediction(),
        make_prediction(error="llm_error", abstained=True, cost_usd=None),
        make_prediction(timed_out=True, error="timeout", abstained=True),
        make_prediction(retries=2, degraded=True),
    ]
    values = {item.key: item for item in reliability_metrics(predictions)["rules_only"]}

    assert values["reliability.schema_valid"].value == pytest.approx(0.5)
    assert values["reliability.no_error"].value == pytest.approx(0.5)
    assert values["reliability.no_timeout"].value == pytest.approx(0.75)
    assert values["reliability.no_retry"].value == pytest.approx(0.75)
    assert values["reliability.no_degraded_mode"].value == pytest.approx(0.75)


def test_wilson_interval_and_percentile():
    low, high = wilson_interval(0, 10)
    assert low == 0.0
    assert high == pytest.approx(0.2775, abs=1e-3)
    assert percentile([10, 20, 30, 40], 0.5) == 20
    assert percentile([], 0.5) is None
