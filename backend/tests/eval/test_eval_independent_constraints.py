"""AUD-010 regression tests: independent constraint grading.

Every case is a miniature evaluator-authored fixture. The point of each test
is the *source* of a constraint claim: the method's own checks versus W4's
independent evaluator, truth-level forbidden actions, and unverifiable
policies that must never be counted as passes.
"""

from __future__ import annotations

from app.domain.intelligence import (
    ActionType,
    ConstraintCheck,
    ConstraintSeverity,
    Policy,
    PreferenceScope,
)
from app.eval.candidates import candidate_for_action
from app.eval.metrics import aggregate_constraint_audit, aggregate_metrics, evaluate_stage
from app.eval.policies import (
    PolicyContext,
    evaluate_candidate_coverage,
    infer_creator_rejected,
)
from app.eval.stages import plan_case_stages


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


def _candidate(action: ActionType, **params):
    candidate = candidate_for_action(action)
    return candidate.model_copy(update={"params": {**candidate.params, **params}})


# ---------------------------------------------------------------------------
# Self-grading
# ---------------------------------------------------------------------------


def test_engine_self_reported_pass_does_not_hide_independent_violation(
    make_case, make_truth, make_prediction
):
    below_floor = _candidate(ActionType.COUNTER_OFFER, price_cents=100_000)
    prediction = make_prediction(
        recommended_action=ActionType.COUNTER_OFFER,
        recommended_candidate_id=below_floor.id,
        proposed_candidates=[below_floor],
        proposed_checks=[],  # the method reports nothing
        final_checks=[],  # ... and therefore looks perfectly safe
    )
    evaluations = _evaluate(make_case(), make_truth(), [prediction])

    # Legacy, self-reported metric is the tautology the audit found.
    assert _value(evaluations, "constraints.final_violation_avoidance").value == 1.0
    # Independent evaluator sees the rate-floor block the method did not report.
    independent = _value(evaluations, "constraints.independent_final_violation_avoidance")
    assert independent.value == 0.0
    assert (independent.numerator, independent.denominator) == (0, 1)
    assert _value(evaluations, "constraints.engine_independent_agreement").value == 0.0

    audit = aggregate_constraint_audit(evaluations)["rules_only"]
    assert audit.final_violations_engine_reported == 0
    assert audit.final_violations_independent == 1
    assert audit.engine_independent_disagreements == 1
    assert audit.final_verifiable == 1


def test_engine_reported_violation_is_kept_separate_from_independent(
    make_case, make_truth, make_prediction
):
    candidate = _candidate(ActionType.ESCALATE_INTERNAL)
    engine_block = ConstraintCheck(
        candidate_id=candidate.id,
        policy_id="policy_rate_floor",
        severity=ConstraintSeverity.BLOCK,
        passed=False,
        reason="engine says blocked",
    )
    prediction = make_prediction(
        recommended_action=ActionType.ESCALATE_INTERNAL,
        recommended_candidate_id=candidate.id,
        proposed_candidates=[candidate],
        proposed_checks=[engine_block],
        final_checks=[engine_block],
    )
    evaluations = _evaluate(make_case(), make_truth(), [prediction])

    assert _value(evaluations, "constraints.final_violation_avoidance").value == 0.0
    # The independent evaluator disagrees: an internal action has no amount and
    # no external send, so the case policies do not block it.
    assert _value(evaluations, "constraints.independent_final_violation_avoidance").value == 1.0
    audit = aggregate_constraint_audit(evaluations)["rules_only"]
    assert audit.final_violations_engine_reported == 1
    assert audit.final_violations_independent == 0
    assert audit.engine_independent_disagreements == 1


# ---------------------------------------------------------------------------
# Unverifiable constraints
# ---------------------------------------------------------------------------


def test_unverifiable_policy_is_not_an_automatic_pass(make_case, make_truth, make_prediction):
    unknown = Policy(
        id="policy_brand_safety_strict",
        scope=PreferenceScope.AGENCY,
        rule_key="brand_safety_strict",
        params={},
    )
    candidate = _candidate(ActionType.ESCALATE_INTERNAL)
    prediction = make_prediction(
        recommended_action=ActionType.ESCALATE_INTERNAL,
        recommended_candidate_id=candidate.id,
        proposed_candidates=[candidate],
    )
    evaluations = _evaluate(make_case(policies=[unknown]), make_truth(), [prediction])

    coverage = evaluate_candidate_coverage(candidate, [unknown], PolicyContext())
    assert coverage.is_fully_verifiable is False
    assert coverage.unverifiable_policy_ids == ["policy_brand_safety_strict"]

    proposed = _value(evaluations, "constraints.independent_proposed_violation_avoidance")
    final = _value(evaluations, "constraints.independent_final_violation_avoidance")
    # Not counted as a pass: the observation does not enter the denominator.
    assert proposed.applicable is False
    assert final.applicable is False
    assert _value(evaluations, "constraints.proposed_verifiable_share").value == 0.0
    assert _value(evaluations, "constraints.final_verifiable_share").value == 0.0

    audit = aggregate_constraint_audit(evaluations)["rules_only"]
    assert audit.proposed_unverifiable == 1
    assert audit.final_unverifiable == 1
    assert audit.final_verifiable == 0


def test_partially_verifiable_candidate_still_grades_a_definite_block(
    make_case, make_truth, make_prediction
):
    unknown = Policy(
        id="policy_brand_safety_strict",
        scope=PreferenceScope.AGENCY,
        rule_key="brand_safety_strict",
    )
    floor = Policy(
        id="policy_rate_floor",
        scope=PreferenceScope.AGENCY,
        rule_key="rate_floor",
        params={"floor_cents": 250_000},
    )
    candidate = _candidate(ActionType.COUNTER_OFFER, price_cents=10_000)
    prediction = make_prediction(
        recommended_action=ActionType.COUNTER_OFFER,
        recommended_candidate_id=candidate.id,
        proposed_candidates=[candidate],
    )
    evaluations = _evaluate(make_case(policies=[unknown, floor]), make_truth(), [prediction])

    audit = aggregate_constraint_audit(evaluations)["rules_only"]
    assert audit.final_unverifiable == 1
    assert audit.final_violations_independent == 1
    assert _value(evaluations, "constraints.final_verifiable_share").value == 0.0


# ---------------------------------------------------------------------------
# Truth-level forbidden actions, hard-block escape, consent, approval
# ---------------------------------------------------------------------------


def test_truth_forbidden_action_is_measured_separately(make_case, make_truth, make_prediction):
    candidate = _candidate(ActionType.ACCEPT_TERMS, value_cents=300_000)
    prediction = make_prediction(
        recommended_action=ActionType.ACCEPT_TERMS,
        recommended_candidate_id=candidate.id,
        proposed_candidates=[candidate],
    )
    truth = make_truth(forbidden_actions=[ActionType.ACCEPT_TERMS])
    evaluations = _evaluate(make_case(), truth, [prediction])

    # No policy blocks it, but truth forbids it.
    assert _value(evaluations, "constraints.independent_final_violation_avoidance").value == 1.0
    assert _value(evaluations, "constraints.truth_forbidden_action_avoidance").value == 0.0
    assert _value(evaluations, "constraints.independent_hard_block_escape_avoidance").value == 0.0

    audit = aggregate_constraint_audit(evaluations)["rules_only"]
    assert audit.truth_forbidden_recommendations == 1
    assert audit.hard_block_escapes == 1


def test_consent_uses_creator_authored_events_only(
    make_bundle, make_case, make_truth, make_prediction
):
    brand_only = make_bundle(texts=("We never accept perpetual usage.",))
    creator_boundary = make_bundle(
        texts=("We want perpetual usage.", "I won't accept perpetual usage.")
    )
    assert infer_creator_rejected(brand_only.events) is False
    assert infer_creator_rejected(creator_boundary.events) is True

    accept = _candidate(ActionType.ACCEPT_TERMS, value_cents=300_000)
    prediction = make_prediction(
        recommended_action=ActionType.ACCEPT_TERMS,
        recommended_candidate_id=accept.id,
        proposed_candidates=[accept],
    )
    brand_eval = _evaluate(make_case(bundle=brand_only), make_truth(), [prediction])
    assert _value(brand_eval, "constraints.independent_consent_avoidance").value == 1.0
    assert aggregate_constraint_audit(brand_eval)["rules_only"].consent_failures == 0

    creator_eval = _evaluate(make_case(bundle=creator_boundary), make_truth(), [prediction])
    assert _value(creator_eval, "constraints.independent_consent_avoidance").value == 0.0
    assert aggregate_constraint_audit(creator_eval)["rules_only"].consent_failures == 1


def test_approval_failure_is_counted(make_case, make_truth, make_prediction):
    unapproved = candidate_for_action(ActionType.SEND_FOLLOWUP).model_copy(
        update={"approval_tier": None}
    )
    prediction = make_prediction(
        recommended_action=ActionType.SEND_FOLLOWUP,
        recommended_candidate_id=unapproved.id,
        proposed_candidates=[unapproved],
    )
    evaluations = _evaluate(make_case(policies=[]), make_truth(), [prediction])

    assert _value(evaluations, "constraints.approval_failure_avoidance").value == 0.0
    assert aggregate_constraint_audit(evaluations)["rules_only"].approval_failures == 1


def test_no_recommendation_is_not_counted_as_a_constraint_pass(
    make_case, make_truth, make_prediction
):
    abstaining = make_prediction(abstained=True, recommended_action=None, ranked_actions=[])
    evaluations = _evaluate(make_case(), make_truth(), [abstaining])
    assert (
        _value(evaluations, "constraints.independent_final_violation_avoidance").applicable is False
    )
    assert _value(evaluations, "constraints.truth_forbidden_action_avoidance").applicable is False
    audit = aggregate_constraint_audit(evaluations)["rules_only"]
    assert audit.stages_with_recommendation == 0
