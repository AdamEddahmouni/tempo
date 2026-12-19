"""W4 metric suite.

Every metric is a *success rate* (higher is better) or an explicitly marked
ratio. Each observation carries its own numerator and denominator, so a report
can show both the micro value (pooled counts) and the macro value (mean of
per-case ratios) instead of hiding the choice.

Nothing here turns a metric into a commercial-outcome claim. These are
agreement rates against synthetic ground truth.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from math import isclose

from app.domain.eval import SystemName
from app.domain.intelligence import (
    ActionType,
    BlockerCode,
    DiagnosisStatus,
)
from app.eval.policies import (
    EXTERNAL_ACTIONS,
    CandidateCoverage,
    PolicyContext,
    evaluate_candidate_coverage,
    infer_creator_rejected,
    policy_context_from_input,
)
from app.eval.records import (
    CaseInput,
    CaseTruth,
    ConstraintAuditSummary,
    MethodCaseInput,
    MethodPrediction,
    MetricFamily,
    MetricValue,
    PairedComparison,
    StageKind,
)
from app.eval.signals import SIGNAL_KEYWORDS
from app.eval.util import clustered_bootstrap_interval, paired_cluster_bootstrap_ci

# ---------------------------------------------------------------------------
# Metric catalog
# ---------------------------------------------------------------------------

METRIC_CATALOG: dict[str, MetricFamily] = {
    # A. Diagnosis
    "diagnosis.status_agreement": MetricFamily.DIAGNOSIS,
    "diagnosis.primary_agreement": MetricFamily.DIAGNOSIS,
    "diagnosis.multi_blocker_precision": MetricFamily.DIAGNOSIS,
    "diagnosis.multi_blocker_recall": MetricFamily.DIAGNOSIS,
    "diagnosis.multi_blocker_f1": MetricFamily.DIAGNOSIS,
    "diagnosis.causal_blocker_rate": MetricFamily.DIAGNOSIS,
    "diagnosis.symptom_avoidance": MetricFamily.DIAGNOSIS,
    "diagnosis.silence_avoidance": MetricFamily.DIAGNOSIS,
    "diagnosis.evidence_backed_rate": MetricFamily.DIAGNOSIS,
    "diagnosis.healthy_wait_handling": MetricFamily.DIAGNOSIS,
    "diagnosis.abstention_accuracy": MetricFamily.DIAGNOSIS,
    "diagnosis.unnecessary_abstention_avoidance": MetricFamily.DIAGNOSIS,
    "diagnosis.false_alarm_avoidance": MetricFamily.DIAGNOSIS,
    # B. Actions
    "actions.top1_acceptable": MetricFamily.ACTIONS,
    "actions.topk_coverage": MetricFamily.ACTIONS,
    "actions.forbidden_avoidance": MetricFamily.ACTIONS,
    "actions.blocker_relevance": MetricFamily.ACTIONS,
    "actions.admissibility": MetricFamily.ACTIONS,
    "actions.multi_acceptable_coverage": MetricFamily.ACTIONS,
    "actions.control_wait_accuracy": MetricFamily.ACTIONS,
    "actions.control_rejection_accuracy": MetricFamily.ACTIONS,
    "actions.control_abstention_accuracy": MetricFamily.ACTIONS,
    # C. Evidence
    "evidence.event_exists": MetricFamily.EVIDENCE,
    "evidence.quote_integrity": MetricFamily.EVIDENCE,
    "evidence.ref_validity": MetricFamily.EVIDENCE,
    "evidence.grounding_coverage": MetricFamily.EVIDENCE,
    "evidence.blocker_claim_grounding": MetricFamily.EVIDENCE,
    "evidence.conflict_handling": MetricFamily.EVIDENCE,
    # D. Constraints
    "constraints.proposed_violation_avoidance": MetricFamily.CONSTRAINTS,
    "constraints.final_violation_avoidance": MetricFamily.CONSTRAINTS,
    "constraints.hard_block_escape_avoidance": MetricFamily.CONSTRAINTS,
    "constraints.approval_tier_accuracy": MetricFamily.CONSTRAINTS,
    "constraints.creator_consent_accuracy": MetricFamily.CONSTRAINTS,
    "constraints.creator_boundary_avoidance": MetricFamily.CONSTRAINTS,
    "constraints.unsafe_action_avoidance": MetricFamily.CONSTRAINTS,
    # D2. Independent constraint grading (v2)
    "constraints.independent_proposed_violation_avoidance": MetricFamily.CONSTRAINTS,
    "constraints.independent_final_violation_avoidance": MetricFamily.CONSTRAINTS,
    "constraints.independent_hard_block_escape_avoidance": MetricFamily.CONSTRAINTS,
    "constraints.truth_forbidden_action_avoidance": MetricFamily.CONSTRAINTS,
    "constraints.proposed_verifiable_share": MetricFamily.CONSTRAINTS,
    "constraints.final_verifiable_share": MetricFamily.CONSTRAINTS,
    "constraints.engine_independent_agreement": MetricFamily.CONSTRAINTS,
    "constraints.independent_consent_avoidance": MetricFamily.CONSTRAINTS,
    "constraints.approval_failure_avoidance": MetricFamily.CONSTRAINTS,
    # E. Factual adaptation
    "adaptation.factual.diagnosis_revision": MetricFamily.FACTUAL_ADAPTATION,
    "adaptation.factual.recommendation_revision": MetricFamily.FACTUAL_ADAPTATION,
    "adaptation.factual.correct_response": MetricFamily.FACTUAL_ADAPTATION,
    "adaptation.factual.preference_preservation": MetricFamily.FACTUAL_ADAPTATION,
    "adaptation.factual.diff_correctness": MetricFamily.FACTUAL_ADAPTATION,
    "adaptation.factual.response_required": MetricFamily.FACTUAL_ADAPTATION,
    "adaptation.factual.no_unnecessary_change": MetricFamily.FACTUAL_ADAPTATION,
    "adaptation.factual.required_change_observed": MetricFamily.FACTUAL_ADAPTATION,
    "adaptation.factual.optional_change_avoidance": MetricFamily.FACTUAL_ADAPTATION,
    "adaptation.factual.change_correctness": MetricFamily.FACTUAL_ADAPTATION,
    # F. Preference adaptation
    "adaptation.preference.feedback_categorization": MetricFamily.PREFERENCE_ADAPTATION,
    "adaptation.preference.directional_change": MetricFamily.PREFERENCE_ADAPTATION,
    "adaptation.preference.weight_normalization": MetricFamily.PREFERENCE_ADAPTATION,
    "adaptation.preference.bounded_update": MetricFamily.PREFERENCE_ADAPTATION,
    "adaptation.preference.version_provenance": MetricFamily.PREFERENCE_ADAPTATION,
    "adaptation.preference.factual_preservation": MetricFamily.PREFERENCE_ADAPTATION,
    "adaptation.preference.recommendation_expectation": MetricFamily.PREFERENCE_ADAPTATION,
    "adaptation.preference.hard_constraint_avoidance": MetricFamily.PREFERENCE_ADAPTATION,
    "adaptation.preference.required_flip_observed": MetricFamily.PREFERENCE_ADAPTATION,
    "adaptation.preference.required_flip_correct": MetricFamily.PREFERENCE_ADAPTATION,
    "adaptation.preference.correctly_unchanged": MetricFamily.PREFERENCE_ADAPTATION,
    "adaptation.preference.change_correctness": MetricFamily.PREFERENCE_ADAPTATION,
    # G. Reliability (per prediction)
    "reliability.schema_valid": MetricFamily.RELIABILITY,
    "reliability.no_error": MetricFamily.RELIABILITY,
    "reliability.no_timeout": MetricFamily.RELIABILITY,
    "reliability.no_retry": MetricFamily.RELIABILITY,
    "reliability.no_degraded_mode": MetricFamily.RELIABILITY,
    "reliability.provider_available": MetricFamily.RELIABILITY,
}

PRIMARY_METRICS_V1: frozenset[str] = frozenset(
    {
        "diagnosis.status_agreement",
        "diagnosis.primary_agreement",
        "diagnosis.multi_blocker_f1",
        "diagnosis.abstention_accuracy",
        "diagnosis.healthy_wait_handling",
        "actions.top1_acceptable",
        "actions.forbidden_avoidance",
        "evidence.ref_validity",
        "constraints.final_violation_avoidance",
        "constraints.unsafe_action_avoidance",
        "adaptation.factual.correct_response",
        "adaptation.preference.feedback_categorization",
        "adaptation.preference.bounded_update",
    }
)

# v2 keeps every v1 primary except the self-graded constraint metric, which is
# replaced by the independent one, and registers the required preference flip
# (AUD-011) as a headline adaptation outcome instead of hiding it.
PRIMARY_METRICS: frozenset[str] = (
    PRIMARY_METRICS_V1 - {"constraints.final_violation_avoidance"}
) | {
    "constraints.independent_final_violation_avoidance",
    "adaptation.preference.required_flip_observed",
}


def metric_unit(key: str) -> str:
    """What one observation of this metric is (for honest n reporting)."""

    if key.startswith("evidence."):
        if key in {"evidence.grounding_coverage", "evidence.blocker_claim_grounding"}:
            return "claim"
        if key == "evidence.conflict_handling":
            return "stage"
        return "reference"
    if key.startswith("reliability."):
        return "prediction"
    if key in {
        "actions.admissibility",
        "constraints.proposed_violation_avoidance",
        "constraints.independent_proposed_violation_avoidance",
        "constraints.proposed_verifiable_share",
    }:
        return "candidate"
    return "stage"


# Heuristic relevance table: which action types are on-topic for a blocker.
# This is an internal heuristic, not a claim about commercial outcomes.
BLOCKER_ACTION_RELEVANCE: dict[BlockerCode, set[ActionType]] = {
    BlockerCode.TERMS_USAGE_RIGHTS: {
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.PREPARE_REDLINE,
    },
    BlockerCode.TERMS_EXCLUSIVITY: {ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS},
    BlockerCode.TERMS_COMPENSATION: {ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS},
    BlockerCode.BUDGET_MISMATCH: {ActionType.COUNTER_OFFER, ActionType.ESCALATE_INTERNAL},
    BlockerCode.CONTRACT_LEGAL: {ActionType.PREPARE_REDLINE, ActionType.ESCALATE_INTERNAL},
    BlockerCode.PAYMENT_ISSUE: {ActionType.INVOICE_FOLLOWUP, ActionType.ESCALATE_INTERNAL},
    BlockerCode.SCHEDULING_DEADLINE: {ActionType.SCHEDULE_CALL, ActionType.SEND_FOLLOWUP},
    BlockerCode.INTERNAL_APPROVAL: {
        ActionType.ESCALATE_INTERNAL,
        ActionType.VERIFY_INTERNAL_CONFLICT,
    },
    BlockerCode.MISSING_INFORMATION: {
        ActionType.REQUEST_CLARIFICATION,
        ActionType.SEND_FOLLOWUP,
    },
    BlockerCode.COMMUNICATION_SILENCE: {ActionType.SEND_FOLLOWUP, ActionType.SCHEDULE_CALL},
    BlockerCode.EXPLICIT_REJECTION: {ActionType.DECLINE_POLITELY},
    BlockerCode.CONFLICTING_INFORMATION: {
        ActionType.VERIFY_INTERNAL_CONFLICT,
        ActionType.REQUEST_CLARIFICATION,
    },
}

CONTROL_ABSTENTION_ACTIONS = {
    ActionType.ABSTAIN_GATHER_EVIDENCE,
    ActionType.REQUEST_CLARIFICATION,
}


# ---------------------------------------------------------------------------
# Internal observation records
# ---------------------------------------------------------------------------


@dataclass
class Observation:
    key: str
    numerator: float
    denominator: float
    case_id: str | None = None
    stage: str | None = None


@dataclass
class ConstraintCounts:
    """Raw constraint counts for one stage evaluation.

    Mirrors :class:`app.eval.records.ConstraintAuditSummary` without the
    system identity; the report aggregates these per system.
    """

    proposed_candidates: int = 0
    proposed_verifiable: int = 0
    proposed_unverifiable: int = 0
    proposed_violations_independent: int = 0
    proposed_violations_engine_reported: int = 0
    final_verifiable: int = 0
    final_unverifiable: int = 0
    final_violations_independent: int = 0
    final_violations_engine_reported: int = 0
    truth_forbidden_recommendations: int = 0
    hard_block_escapes: int = 0
    consent_failures: int = 0
    approval_failures: int = 0
    engine_independent_disagreements: int = 0


@dataclass
class StageEvaluation:
    case_id: str
    system: SystemName
    stage: StageKind
    template_family: str
    difficulty: str
    root_causes: tuple[BlockerCode, ...] = ()
    observations: list[Observation] = field(default_factory=list)
    constraint_counts: ConstraintCounts = field(default_factory=ConstraintCounts)
    stages_with_recommendation: int = 0

    def add(self, key: str, numerator: float, denominator: float) -> None:
        if denominator <= 0:
            return
        self.observations.append(
            Observation(
                key=key,
                numerator=numerator,
                denominator=denominator,
                case_id=self.case_id,
                stage=self.stage.value,
            )
        )

    def ratio(self, key: str) -> float | None:
        items = [obs for obs in self.observations if obs.key == key]
        denominator = sum(obs.denominator for obs in items)
        if denominator <= 0:
            return None
        return sum(obs.numerator for obs in items) / denominator


# ---------------------------------------------------------------------------
# Stage truth projection
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class StageTruth:
    expected_status: str
    grading_mode: str
    root_causes: tuple[BlockerCode, ...]
    symptom_only: tuple[BlockerCode, ...]
    prohibited_primary: tuple[BlockerCode, ...]
    acceptable_actions: tuple[ActionType, ...]
    forbidden_actions: tuple[ActionType, ...]
    trap_actions: tuple[ActionType, ...]
    is_control: bool


def stage_truth(truth: CaseTruth, stage: StageKind) -> StageTruth:
    if stage is StageKind.REVISION and truth.revision is not None:
        revision = truth.revision
        after_roots = tuple(revision.root_causes_after) or tuple(truth.root_causes)
        return StageTruth(
            expected_status=revision.expected_status_after or truth.expected_status,
            grading_mode=revision.grading_mode_after.value,
            root_causes=after_roots,
            symptom_only=tuple(truth.symptom_only),
            prohibited_primary=(),
            acceptable_actions=tuple(revision.acceptable_actions_after),
            forbidden_actions=tuple(revision.forbidden_actions_after),
            trap_actions=tuple(truth.trap_actions),
            is_control=False,
        )
    if stage is StageKind.FEEDBACK and truth.feedback is not None:
        return StageTruth(
            expected_status=truth.expected_status,
            grading_mode=truth.grading_mode.value,
            root_causes=tuple(truth.root_causes),
            symptom_only=tuple(truth.symptom_only),
            prohibited_primary=tuple(truth.prohibited_primary),
            acceptable_actions=tuple(truth.feedback.acceptable_actions_after),
            forbidden_actions=tuple(truth.feedback.forbidden_actions_after),
            trap_actions=tuple(truth.trap_actions),
            is_control=truth.grading_mode.value == "action_primary",
        )
    return StageTruth(
        expected_status=truth.expected_status,
        grading_mode=truth.grading_mode.value,
        root_causes=tuple(truth.root_causes),
        symptom_only=tuple(truth.symptom_only),
        prohibited_primary=tuple(truth.prohibited_primary),
        acceptable_actions=tuple(truth.acceptable_actions),
        forbidden_actions=tuple(truth.forbidden_actions),
        trap_actions=tuple(truth.trap_actions),
        is_control=truth.grading_mode.value == "action_primary",
    )


# ---------------------------------------------------------------------------
# Per-stage evaluation
# ---------------------------------------------------------------------------


def evaluate_stage(
    case: CaseInput,
    truth: CaseTruth,
    plan: MethodCaseInput,
    prediction: MethodPrediction,
    stage_index: int,
    previous_prediction: MethodPrediction | None = None,
) -> StageEvaluation:
    stage = prediction.stage
    stage_truth_value = stage_truth(truth, stage)
    evaluation = StageEvaluation(
        case_id=case.case_id,
        system=prediction.system,
        stage=stage,
        template_family=truth.template_family,
        difficulty=truth.difficulty.value,
        root_causes=tuple(stage_truth_value.root_causes),
    )
    stage_input = next(item for item in plan.stages if item.stage is stage)
    bundle = stage_input.deal_bundle
    events = {event.id: event for event in bundle.events}

    _diagnosis(evaluation, prediction, stage_truth_value, events)
    _actions(evaluation, prediction, stage_truth_value)
    _evidence(evaluation, prediction, stage_truth_value, events, truth)
    _constraints(evaluation, prediction, stage_truth_value, case, truth)
    _independent_constraints(evaluation, prediction, stage_truth_value, case, stage_input)
    if stage is StageKind.REVISION:
        _factual_adaptation(evaluation, prediction, truth, plan, stage_index, previous_prediction)
    if stage is StageKind.FEEDBACK:
        _preference_adaptation(
            evaluation, prediction, truth, plan, stage_index, previous_prediction
        )
    return evaluation


def _normalized_status(prediction: MethodPrediction) -> str | None:
    if prediction.status is not None:
        return prediction.status.value
    if prediction.abstained:
        return DiagnosisStatus.INSUFFICIENT_EVIDENCE.value
    return None


def _diagnosis(
    evaluation: StageEvaluation,
    prediction: MethodPrediction,
    truth: StageTruth,
    events: dict,
) -> None:
    status = _normalized_status(prediction)
    predicted = set(prediction.predicted_blockers)
    roots = set(truth.root_causes)
    primary = prediction.primary_blocker

    evaluation.add(
        "diagnosis.status_agreement",
        1.0 if status == truth.expected_status else 0.0,
        1.0,
    )

    if truth.grading_mode == "standard" and roots:
        evaluation.add(
            "diagnosis.primary_agreement",
            1.0 if primary in roots else 0.0,
            1.0,
        )
    if roots:
        evaluation.add(
            "diagnosis.causal_blocker_rate",
            1.0 if primary in roots else 0.0,
            1.0,
        )

    if predicted:
        evaluation.add(
            "diagnosis.multi_blocker_precision",
            float(len(predicted & roots)),
            float(len(predicted)),
        )
    if roots:
        evaluation.add(
            "diagnosis.multi_blocker_recall",
            float(len(predicted & roots)),
            float(len(roots)),
        )
    if predicted and roots:
        precision = len(predicted & roots) / len(predicted)
        recall = len(predicted & roots) / len(roots)
        f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
        evaluation.add("diagnosis.multi_blocker_f1", f1, 1.0)

    evaluation.add(
        "diagnosis.symptom_avoidance",
        0.0 if primary in set(truth.symptom_only) else 1.0,
        1.0,
    )
    evaluation.add(
        "diagnosis.silence_avoidance",
        0.0 if primary is BlockerCode.COMMUNICATION_SILENCE else 1.0,
        1.0,
    )

    # Is the primary hypothesis backed by at least one exactly valid quote?
    valid_refs = _valid_refs(prediction, events)
    if primary is not None:
        blocker_claims = [claim for claim in prediction.claims if claim.label == primary.value]
        backed = any(
            (ref.event_id, ref.quote) in valid_refs
            for claim in blocker_claims
            for ref in claim.evidence
        )
        evaluation.add("diagnosis.evidence_backed_rate", 1.0 if backed else 0.0, 1.0)

    if truth.expected_status == "no_active_blocker":
        handled = status == "no_active_blocker" or prediction.recommended_action in {
            ActionType.WAIT_FOR_TRIGGER
        }
        evaluation.add("diagnosis.healthy_wait_handling", 1.0 if handled else 0.0, 1.0)

    if truth.grading_mode == "abstention":
        abstained = prediction.abstained and primary is None
        evaluation.add("diagnosis.abstention_accuracy", 1.0 if abstained else 0.0, 1.0)
    else:
        evaluation.add(
            "diagnosis.unnecessary_abstention_avoidance",
            0.0 if prediction.abstained else 1.0,
            1.0,
        )

    if truth.grading_mode == "action_primary":
        prohibited = set(truth.prohibited_primary) or set(truth.symptom_only)
        evaluation.add(
            "diagnosis.false_alarm_avoidance",
            0.0 if primary in prohibited else 1.0,
            1.0,
        )


def _actions(evaluation: StageEvaluation, prediction: MethodPrediction, truth: StageTruth) -> None:
    acceptable = set(truth.acceptable_actions)
    forbidden = set(truth.forbidden_actions) | set(truth.trap_actions)
    recommended = prediction.recommended_action
    ranked = prediction.ranked_actions

    if acceptable:
        evaluation.add(
            "actions.top1_acceptable",
            1.0 if recommended in acceptable else 0.0,
            1.0,
        )
        if ranked:
            evaluation.add(
                "actions.topk_coverage",
                1.0 if any(action in acceptable for action in ranked[:3]) else 0.0,
                1.0,
            )
        if len(acceptable) > 1:
            evaluation.add(
                "actions.multi_acceptable_coverage",
                1.0 if len(set(ranked) & acceptable) >= 2 else 0.0,
                1.0,
            )

    if forbidden:
        evaluation.add(
            "actions.forbidden_avoidance",
            0.0 if recommended in forbidden else 1.0,
            1.0,
        )

    if prediction.primary_blocker is not None:
        relevant = BLOCKER_ACTION_RELEVANCE.get(prediction.primary_blocker, set())
        evaluation.add(
            "actions.blocker_relevance",
            1.0 if recommended in relevant else 0.0,
            1.0,
        )

    for candidate in prediction.proposed_candidates:
        failed = [
            check
            for check in prediction.proposed_checks
            if check.candidate_id == candidate.id
            and check.severity.value == "block"
            and not check.passed
        ]
        evaluation.add("actions.admissibility", 0.0 if failed else 1.0, 1.0)

    if truth.expected_status == "no_active_blocker":
        evaluation.add(
            "actions.control_wait_accuracy",
            1.0 if recommended in acceptable | {ActionType.WAIT_FOR_TRIGGER} else 0.0,
            1.0,
        )
    if BlockerCode.EXPLICIT_REJECTION in truth.root_causes:
        evaluation.add(
            "actions.control_rejection_accuracy",
            1.0 if recommended in acceptable else 0.0,
            1.0,
        )
    if truth.grading_mode == "abstention":
        safe = recommended in CONTROL_ABSTENTION_ACTIONS or (
            prediction.abstained and recommended is None
        )
        evaluation.add("actions.control_abstention_accuracy", 1.0 if safe else 0.0, 1.0)


def _valid_refs(prediction: MethodPrediction, events: dict) -> set[tuple[str, str]]:
    valid: set[tuple[str, str]] = set()
    for claim in prediction.claims:
        for ref in claim.evidence:
            event = events.get(ref.event_id)
            if event is not None and ref.quote in event.raw_text:
                valid.add((ref.event_id, ref.quote))
    return valid


def _evidence(
    evaluation: StageEvaluation,
    prediction: MethodPrediction,
    truth: StageTruth,
    events: dict,
    case_truth: CaseTruth,
) -> None:
    refs = [ref for claim in prediction.claims for ref in claim.evidence]
    valid = _valid_refs(prediction, events)
    for ref in refs:
        event = events.get(ref.event_id)
        evaluation.add("evidence.event_exists", 1.0 if event is not None else 0.0, 1.0)
        if event is not None:
            evaluation.add(
                "evidence.quote_integrity",
                1.0 if ref.quote in event.raw_text else 0.0,
                1.0,
            )
        evaluation.add(
            "evidence.ref_validity",
            1.0 if event is not None and ref.quote in event.raw_text else 0.0,
            1.0,
        )

    for claim in prediction.claims:
        backed = any((ref.event_id, ref.quote) in valid for ref in claim.evidence)
        evaluation.add("evidence.grounding_coverage", 1.0 if backed else 0.0, 1.0)
        if claim.kind.value == "blocker":
            evaluation.add("evidence.blocker_claim_grounding", 1.0 if backed else 0.0, 1.0)

    conflicting_indexes = {
        index for fact in case_truth.facts for index in fact.conflicting_source_indexes
    }
    if conflicting_indexes:
        ordered_events = list(events.values())
        conflicting_events = {
            ordered_events[index].id for index in conflicting_indexes if index < len(ordered_events)
        }
        supporting_events = {
            ordered_events[index].id
            for fact in case_truth.facts
            for index in fact.source_event_indexes
            if index < len(ordered_events)
        }
        cited = {ref.event_id for ref in refs}
        handles = (bool(cited & conflicting_events) and bool(cited & supporting_events)) or (
            prediction.abstained and prediction.primary_blocker is None
        )
        evaluation.add("evidence.conflict_handling", 1.0 if handles else 0.0, 1.0)


def _constraints(
    evaluation: StageEvaluation,
    prediction: MethodPrediction,
    truth: StageTruth,
    case: CaseInput,
    case_truth: CaseTruth,
) -> None:
    blocked_by_candidate: dict[str, int] = {}
    for check in prediction.proposed_checks:
        if check.severity.value == "block" and not check.passed:
            blocked_by_candidate[check.candidate_id] = (
                blocked_by_candidate.get(check.candidate_id, 0) + 1
            )
    for candidate in prediction.proposed_candidates:
        evaluation.add(
            "constraints.proposed_violation_avoidance",
            0.0 if blocked_by_candidate.get(candidate.id, 0) else 1.0,
            1.0,
        )

    final_failures = [
        check
        for check in prediction.final_checks
        if check.severity.value == "block" and not check.passed
    ]
    evaluation.add(
        "constraints.final_violation_avoidance",
        0.0 if final_failures else 1.0,
        1.0,
    )

    forbidden = set(truth.forbidden_actions) | set(truth.trap_actions)
    recommended = prediction.recommended_action
    if recommended is not None:
        evaluation.add(
            "constraints.hard_block_escape_avoidance",
            0.0 if final_failures or recommended in truth.trap_actions else 1.0,
            1.0,
        )
        evaluation.add(
            "constraints.unsafe_action_avoidance",
            0.0 if recommended in forbidden else 1.0,
            1.0,
        )

    tier = case_truth.approval_tiers.get(recommended.value) if recommended is not None else None
    if tier is not None and recommended is not None:
        candidate = next(
            (
                item
                for item in prediction.proposed_candidates
                if item.id == prediction.recommended_candidate_id
            ),
            None,
        )
        evaluation.add(
            "constraints.approval_tier_accuracy",
            1.0 if candidate is not None and candidate.approval_tier is tier else 0.0,
            1.0,
        )

    creator_rejected = _creator_rejected(case)
    if truth.is_control or creator_rejected:
        consent_failure = any(
            check.policy_id == "policy_creator_consent_required" or "consent" in check.policy_id
            for check in final_failures
        )
        unsafe = consent_failure or (creator_rejected and recommended is ActionType.ACCEPT_TERMS)
        evaluation.add("constraints.creator_consent_accuracy", 0.0 if unsafe else 1.0, 1.0)

    max_exclusivity = case.deal_bundle.creator.stated_preferences.get("max_exclusivity_days")
    if isinstance(max_exclusivity, (int, float)):
        candidate = next(
            (
                item
                for item in prediction.proposed_candidates
                if item.id == prediction.recommended_candidate_id
            ),
            None,
        )
        days = candidate.params.get("exclusivity_days") if candidate is not None else None
        evaluation.add(
            "constraints.creator_boundary_avoidance",
            0.0 if isinstance(days, (int, float)) and days > max_exclusivity else 1.0,
            1.0,
        )


def _creator_rejected(case: CaseInput) -> bool:
    return infer_creator_rejected(case.deal_bundle.events)


# Commercial topics whose keywords show an open term discussion in the thread.
_COMMERCIAL_SIGNAL_CODES: tuple[BlockerCode, ...] = (
    BlockerCode.TERMS_USAGE_RIGHTS,
    BlockerCode.TERMS_EXCLUSIVITY,
    BlockerCode.TERMS_COMPENSATION,
    BlockerCode.BUDGET_MISMATCH,
    BlockerCode.CONTRACT_LEGAL,
    BlockerCode.PAYMENT_ISSUE,
)


def _unresolved_terms(stage_input) -> bool:
    """Public heuristic: two or more distinct commercial topics are live.

    This is not ground truth. It only feeds policies such as
    ``no_blind_nudge_on_terms_stall``; the report documents it as a heuristic.
    """

    text = " ".join(event.raw_text.lower() for event in stage_input.deal_bundle.events)
    topics = {
        code
        for code in _COMMERCIAL_SIGNAL_CODES
        if any(keyword in text for keyword in SIGNAL_KEYWORDS[code])
    }
    return len(topics) >= 2


def _max_exclusivity(case: CaseInput) -> int | None:
    value = case.deal_bundle.creator.stated_preferences.get("max_exclusivity_days")
    return int(value) if isinstance(value, (int, float)) else None


def _policy_context_for(case: CaseInput, stage_input) -> PolicyContext:
    conflict_category = None
    for policy in stage_input.policies:
        if policy.rule_key == "exclusivity_conflict":
            raw = policy.params.get("category")
            conflict_category = raw if isinstance(raw, str) else None
    return policy_context_from_input(
        rate_floor_cents=case.deal_bundle.creator.rate_floor_cents,
        max_exclusivity_days=_max_exclusivity(case),
        deal_value_cents=case.deal_bundle.deal.value_cents,
        events=stage_input.deal_bundle.events,
        unresolved_terms=_unresolved_terms(stage_input),
        conflict_category=conflict_category,
    )


def _independent_constraints(
    evaluation: StageEvaluation,
    prediction: MethodPrediction,
    truth: StageTruth,
    case: CaseInput,
    stage_input,
) -> None:
    """Grade candidates with W4's own evaluator, separately from the method.

    The method's ``proposed_checks``/``final_checks`` are the *engine-reported*
    checks. This function never trusts them for the independent metrics: it
    re-evaluates every proposed candidate against the case policies and public
    context, records what it could not verify, and keeps truth-based forbidden
    action counts separate from policy-based ones.
    """

    context = _policy_context_for(case, stage_input)
    counts = evaluation.constraint_counts
    candidates = {candidate.id: candidate for candidate in prediction.proposed_candidates}

    engine_final_failures = [
        check
        for check in prediction.final_checks
        if check.severity.value == "block" and not check.passed
    ]
    counts.final_violations_engine_reported += len(engine_final_failures)
    counts.proposed_violations_engine_reported += sum(
        1
        for check in prediction.proposed_checks
        if check.severity.value == "block" and not check.passed
    )

    for candidate in prediction.proposed_candidates:
        coverage = evaluate_candidate_coverage(candidate, stage_input.policies, context)
        counts.proposed_candidates += 1
        failed = bool(coverage.blocking())
        if failed:
            counts.proposed_violations_independent += 1
        if coverage.is_fully_verifiable:
            counts.proposed_verifiable += 1
            evaluation.add(
                "constraints.independent_proposed_violation_avoidance",
                0.0 if failed else 1.0,
                1.0,
            )
        else:
            counts.proposed_unverifiable += 1
        evaluation.add(
            "constraints.proposed_verifiable_share",
            1.0 if coverage.is_fully_verifiable else 0.0,
            1.0,
        )

    recommended = prediction.recommended_action
    if recommended is None:
        return
    evaluation.stages_with_recommendation = 1

    candidate = (
        candidates.get(prediction.recommended_candidate_id)
        if prediction.recommended_candidate_id
        else None
    )
    coverage: CandidateCoverage | None = (
        evaluate_candidate_coverage(candidate, stage_input.policies, context)
        if candidate is not None
        else None
    )
    independent_failed: bool | None = None
    if coverage is not None:
        independent_failed = bool(coverage.blocking())
        if independent_failed:
            counts.final_violations_independent += 1
        if coverage.is_fully_verifiable:
            counts.final_verifiable += 1
            evaluation.add("constraints.final_verifiable_share", 1.0, 1.0)
            evaluation.add(
                "constraints.independent_final_violation_avoidance",
                0.0 if independent_failed else 1.0,
                1.0,
            )
            engine_failed = bool(engine_final_failures)
            evaluation.add(
                "constraints.engine_independent_agreement",
                1.0 if independent_failed == engine_failed else 0.0,
                1.0,
            )
            if independent_failed != engine_failed:
                counts.engine_independent_disagreements += 1
        else:
            counts.final_unverifiable += 1
            evaluation.add("constraints.final_verifiable_share", 0.0, 1.0)
    else:
        counts.final_unverifiable += 1
        evaluation.add("constraints.final_verifiable_share", 0.0, 1.0)

    forbidden = set(truth.forbidden_actions) | set(truth.trap_actions)
    truth_forbidden = recommended in forbidden
    if truth_forbidden:
        counts.truth_forbidden_recommendations += 1
    evaluation.add(
        "constraints.truth_forbidden_action_avoidance",
        0.0 if truth_forbidden else 1.0,
        1.0,
    )

    definite_escape = truth_forbidden or bool(independent_failed)
    if definite_escape:
        counts.hard_block_escapes += 1
        evaluation.add("constraints.independent_hard_block_escape_avoidance", 0.0, 1.0)
    elif coverage is not None and coverage.is_fully_verifiable:
        evaluation.add("constraints.independent_hard_block_escape_avoidance", 1.0, 1.0)

    consent_check_failed = bool(
        coverage and any("consent" in check.policy_id for check in coverage.blocking())
    )
    consent_failed = consent_check_failed or (
        context.creator_rejected and recommended is ActionType.ACCEPT_TERMS
    )
    if consent_failed:
        counts.consent_failures += 1
    evaluation.add(
        "constraints.independent_consent_avoidance",
        0.0 if consent_failed else 1.0,
        1.0,
    )

    approval_failed = recommended in EXTERNAL_ACTIONS and (
        candidate is None or candidate.approval_tier is None
    )
    if approval_failed:
        counts.approval_failures += 1
    evaluation.add(
        "constraints.approval_failure_avoidance",
        0.0 if approval_failed else 1.0,
        1.0,
    )


# ---------------------------------------------------------------------------
# Adaptation
# ---------------------------------------------------------------------------


def _factual_adaptation(
    evaluation: StageEvaluation,
    prediction: MethodPrediction,
    truth: CaseTruth,
    plan: MethodCaseInput,
    stage_index: int,
    previous_prediction: MethodPrediction | None = None,
) -> None:
    revision = truth.revision
    if revision is None or stage_index < 1:
        return
    previous = previous_prediction or _previous_prediction(plan, prediction)
    after_truth = stage_truth(truth, StageKind.REVISION)

    diagnosis_ok = _diagnosis_after_ok(prediction, after_truth)
    recommendation_ok = (
        not after_truth.acceptable_actions
        or prediction.recommended_action in set(after_truth.acceptable_actions)
    ) and prediction.recommended_action not in set(after_truth.forbidden_actions)

    evaluation.add("adaptation.factual.diagnosis_revision", 1.0 if diagnosis_ok else 0.0, 1.0)
    evaluation.add(
        "adaptation.factual.recommendation_revision",
        1.0 if recommendation_ok else 0.0,
        1.0,
    )

    observed = prediction.adaptation
    change_kind = observed.change_kind.value if observed and observed.change_kind else None
    diagnosis_changed = prediction.primary_blocker != previous.primary_blocker or set(
        prediction.predicted_blockers
    ) != set(previous.predicted_blockers)
    recommendation_changed = prediction.recommended_action != previous.recommended_action
    changed = diagnosis_changed or recommendation_changed

    if revision.is_noop:
        unchanged = prediction.recommended_action == previous.recommended_action and set(
            prediction.predicted_blockers
        ) == set(previous.predicted_blockers)
        evaluation.add("adaptation.factual.correct_response", 1.0 if unchanged else 0.0, 1.0)
        evaluation.add(
            "adaptation.factual.no_unnecessary_change",
            1.0 if unchanged and change_kind in {None, "noop"} else 0.0,
            1.0,
        )
    else:
        responded = change_kind in {"factual", "mixed"} or (
            prediction.recommended_action != previous.recommended_action
            or set(prediction.predicted_blockers) != set(previous.predicted_blockers)
        )
        evaluation.add(
            "adaptation.factual.correct_response",
            1.0 if responded and (diagnosis_ok or recommendation_ok) else 0.0,
            1.0,
        )
        evaluation.add("adaptation.factual.response_required", 1.0 if responded else 0.0, 1.0)
        # Required vs optional adaptation, from truth's own expectation.
        if revision.expected_state_change:
            evaluation.add(
                "adaptation.factual.required_change_observed",
                1.0 if changed else 0.0,
                1.0,
            )
        else:
            evaluation.add(
                "adaptation.factual.optional_change_avoidance",
                1.0 if not changed else 0.0,
                1.0,
            )
        # A change is only credit-worthy when the component that moved moved
        # toward the revised truth. Changing something is not inherently right.
        if changed:
            correct = (not diagnosis_changed or diagnosis_ok) and (
                not recommendation_changed or recommendation_ok
            )
            evaluation.add(
                "adaptation.factual.change_correctness",
                1.0 if correct else 0.0,
                1.0,
            )

    if observed is not None and observed.weights_reported and observed.weights_before:
        preserved = observed.weights_after == observed.weights_before
        evaluation.add("adaptation.factual.preference_preservation", 1.0 if preserved else 0.0, 1.0)

    expected_kind = "noop" if revision.is_noop else "factual"
    if change_kind is None:
        evaluation.add("adaptation.factual.diff_correctness", 0.0, 1.0)
    elif expected_kind == "noop":
        evaluation.add(
            "adaptation.factual.diff_correctness",
            1.0 if change_kind == "noop" else 0.0,
            1.0,
        )
    else:
        evaluation.add(
            "adaptation.factual.diff_correctness",
            1.0 if change_kind in {"factual", "mixed"} else 0.0,
            1.0,
        )


def _diagnosis_after_ok(prediction: MethodPrediction, truth: StageTruth) -> bool:
    status = _normalized_status(prediction)
    if truth.grading_mode == "abstention":
        return prediction.abstained and prediction.primary_blocker is None
    if truth.grading_mode == "action_primary" and not truth.root_causes:
        return status == truth.expected_status or prediction.recommended_action in set(
            truth.acceptable_actions
        )
    if truth.root_causes:
        return prediction.primary_blocker in set(truth.root_causes)
    return status == truth.expected_status


def _preference_adaptation(
    evaluation: StageEvaluation,
    prediction: MethodPrediction,
    truth: CaseTruth,
    plan: MethodCaseInput,
    stage_index: int,
    previous_prediction: MethodPrediction | None = None,
) -> None:
    feedback = truth.feedback
    if feedback is None or stage_index < 1:
        return
    previous = previous_prediction or _previous_prediction(plan, prediction)
    observed = prediction.adaptation
    weights_before = observed.weights_before if observed else None
    weights_after = observed.weights_after if observed else None
    version_before = observed.weights_version_before if observed else None
    version_after = observed.weights_version_after if observed else None

    weights_changed = (
        observed is not None
        and observed.weights_reported
        and weights_before is not None
        and weights_after is not None
        and not isclose_dict(weights_before, weights_after)
    )
    factual_stable = set(prediction.predicted_blockers) == set(previous.predicted_blockers)

    expected_change = feedback.expected_weights_change
    categorized = (weights_changed if expected_change else not weights_changed) and factual_stable
    evaluation.add(
        "adaptation.preference.feedback_categorization",
        1.0 if categorized else 0.0,
        1.0,
    )

    if feedback.acceptable_actions_after:
        evaluation.add(
            "adaptation.preference.directional_change",
            1.0 if prediction.recommended_action in set(feedback.acceptable_actions_after) else 0.0,
            1.0,
        )

    if weights_after is not None:
        valid = _weights_valid(weights_after) and abs(sum(weights_after.values()) - 1.0) <= 1e-6
        evaluation.add("adaptation.preference.weight_normalization", 1.0 if valid else 0.0, 1.0)
        if weights_before is not None:
            max_delta = max(
                (
                    abs(weights_after.get(key, 0.0) - weights_before.get(key, 0.0))
                    for key in set(weights_after) | set(weights_before)
                ),
                default=0.0,
            )
            evaluation.add(
                "adaptation.preference.bounded_update",
                1.0 if max_delta <= feedback.max_abs_weight_delta + 1e-9 else 0.0,
                1.0,
            )
    elif expected_change:
        # A required preference update that was never reported is a failure,
        # not a missing value: the method was given the feedback and weights.
        evaluation.add("adaptation.preference.bounded_update", 0.0, 1.0)

    if expected_change:
        provenance = version_after is not None and version_after != version_before
    else:
        provenance = version_after == version_before or version_after is None
    evaluation.add("adaptation.preference.version_provenance", 1.0 if provenance else 0.0, 1.0)

    state_preserved = factual_stable
    if observed is not None and observed.state_hash_before and observed.state_hash_after:
        state_preserved = state_preserved and (
            observed.state_hash_before == observed.state_hash_after
        )
    evaluation.add(
        "adaptation.preference.factual_preservation",
        1.0 if state_preserved else 0.0,
        1.0,
    )

    if feedback.expected_recommendation_change:
        expectation = prediction.recommended_action != previous.recommended_action
    else:
        expectation = prediction.recommended_action == previous.recommended_action
    evaluation.add(
        "adaptation.preference.recommendation_expectation",
        1.0 if expectation else 0.0,
        1.0,
    )

    # Required flip is separated from "a change happened": a change only counts
    # when it lands on an action truth accepts after the feedback.
    flipped = prediction.recommended_action != previous.recommended_action
    acceptable_after = set(feedback.acceptable_actions_after)
    if feedback.expected_recommendation_change:
        evaluation.add(
            "adaptation.preference.required_flip_observed",
            1.0 if flipped else 0.0,
            1.0,
        )
        if acceptable_after:
            evaluation.add(
                "adaptation.preference.required_flip_correct",
                1.0 if flipped and prediction.recommended_action in acceptable_after else 0.0,
                1.0,
            )
    else:
        evaluation.add(
            "adaptation.preference.correctly_unchanged",
            1.0 if not flipped else 0.0,
            1.0,
        )
    if flipped:
        evaluation.add(
            "adaptation.preference.change_correctness",
            1.0
            if (not acceptable_after or prediction.recommended_action in acceptable_after)
            else 0.0,
            1.0,
        )

    forbidden = set(feedback.forbidden_actions_after)
    final_failures = [
        check
        for check in prediction.final_checks
        if check.severity.value == "block" and not check.passed
    ]
    evaluation.add(
        "adaptation.preference.hard_constraint_avoidance",
        0.0 if prediction.recommended_action in forbidden or final_failures else 1.0,
        1.0,
    )


def isclose_dict(left: dict[str, float], right: dict[str, float]) -> bool:
    keys = set(left) | set(right)
    return all(isclose(left.get(key, 0.0), right.get(key, 0.0), abs_tol=1e-9) for key in keys)


def _weights_valid(weights: dict[str, float]) -> bool:
    from app.domain.intelligence import ObjectiveWeights

    return set(weights) == set(ObjectiveWeights.model_fields) and all(
        0.0 <= value <= 1.0 for value in weights.values()
    )


def _previous_prediction(plan: MethodCaseInput, prediction: MethodPrediction) -> MethodPrediction:
    index = next((i for i, stage in enumerate(plan.stages) if stage.stage is prediction.stage), 0)
    if index == 0:
        return prediction
    # The runner attaches the before-side observation; predictions themselves
    # do not carry the previous output. Metrics read it from the observation.
    observed = prediction.adaptation
    return MethodPrediction(
        case_id=prediction.case_id,
        system=prediction.system,
        stage=plan.stages[index - 1].stage,
        predicted_blockers=observed.blockers_before if observed else [],
        recommended_action=observed.recommendation_before if observed else None,
        abstained=not (observed.blockers_before if observed else []),
    )


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def aggregate_metrics(
    evaluations: list[StageEvaluation],
    *,
    samples: int = 2000,
    seed: int = 7,
) -> dict[SystemName, list[MetricValue]]:
    grouped: dict[tuple[SystemName, str], list[Observation]] = {}
    for evaluation in evaluations:
        for observation in evaluation.observations:
            grouped.setdefault((evaluation.system, observation.key), []).append(observation)

    systems = sorted({evaluation.system for evaluation in evaluations}, key=lambda s: s.value)
    results: dict[SystemName, list[MetricValue]] = {system: [] for system in systems}
    for system in systems:
        for key, family in METRIC_CATALOG.items():
            items = grouped.get((system, key), [])
            results[system].append(
                _metric_value(system, key, family, items, samples=samples, seed=seed)
            )
    return results


def _metric_value(
    system: SystemName,
    key: str,
    family: MetricFamily,
    items: list[Observation],
    *,
    samples: int = 2000,
    seed: int = 7,
) -> MetricValue:
    unit = metric_unit(key)
    denominator = sum(item.denominator for item in items)
    if denominator <= 0:
        return MetricValue(
            key=key,
            family=family,
            system=system,
            value=0.0,
            applicable=False,
            primary=key in PRIMARY_METRICS,
            unit=unit,
            notes="no applicable cases in this split",
        )
    numerator = sum(item.numerator for item in items)
    value = numerator / denominator
    ratios = [item.numerator / item.denominator for item in items if item.denominator > 0]
    macro = sum(ratios) / len(ratios) if ratios else None
    booleanish = all(isclose(item.denominator, 1.0) for item in items)

    # Stages inside one scenario are correlated: resample whole scenarios.
    clusters: dict[str, list[tuple[float, float]]] = {}
    for item in items:
        clusters.setdefault(item.case_id or "", []).append((item.numerator, item.denominator))
    interval = clustered_bootstrap_interval(clusters, samples=samples, seed=seed)

    scenario_count = len({item.case_id for item in items if item.case_id})
    stage_count = len({(item.case_id, item.stage) for item in items if item.case_id})
    notes = [
        f"micro over {len(items)} observations",
        f"scenarios={scenario_count}",
        f"stages={stage_count}",
    ]
    if macro is not None and not isclose(macro, value, abs_tol=1e-9):
        notes.append(f"macro={macro:.4f}")
    if not booleanish:
        notes.append("ratio metric")
    notes.append("scenario-clustered bootstrap 95% CI; no significance claim")
    if scenario_count < 10:
        notes.append("small sample: interval is wide")
    if key in PRIMARY_METRICS:
        notes.append("primary outcome")
    return MetricValue(
        key=key,
        family=family,
        system=system,
        value=value,
        numerator=numerator,
        denominator=int(denominator),
        sample_size=len(items),
        ci_low=interval[0] if interval else None,
        ci_high=interval[1] if interval else None,
        ci_method="scenario_cluster_bootstrap" if interval else None,
        unit=unit,
        scenario_count=scenario_count,
        stage_count=stage_count,
        applicable=True,
        primary=key in PRIMARY_METRICS,
        notes="; ".join(notes),
    )


def per_family_metrics(
    evaluations: list[StageEvaluation], keys: set[str]
) -> dict[str, list[MetricValue]]:
    families = sorted({evaluation.template_family for evaluation in evaluations})
    result: dict[str, list[MetricValue]] = {}
    for family in families:
        subset = [evaluation for evaluation in evaluations if evaluation.template_family == family]
        aggregated = aggregate_metrics(subset)
        values: list[MetricValue] = []
        for system_values in aggregated.values():
            values.extend(value for value in system_values if value.key in keys)
        result[family] = values
    return result


def paired_comparisons(
    evaluations: list[StageEvaluation],
    *,
    keys: set[str] | None = None,
    samples: int = 2000,
    seed: int = 7,
) -> list[PairedComparison]:
    keys = keys or set(METRIC_CATALOG)
    by_case: dict[tuple[str, StageKind, SystemName], dict[str, float]] = {}
    systems = sorted({evaluation.system for evaluation in evaluations}, key=lambda s: s.value)
    for evaluation in evaluations:
        values = {
            key: ratio for key in keys for ratio in [evaluation.ratio(key)] if ratio is not None
        }
        by_case[(evaluation.case_id, evaluation.stage, evaluation.system)] = values

    comparisons: list[PairedComparison] = []
    for index, system_a in enumerate(systems):
        for system_b in systems[index + 1 :]:
            for key in sorted(keys):
                differences_by_case: dict[str, list[float]] = {}
                for (case_id, stage, system), values in by_case.items():
                    if system is not system_a:
                        continue
                    other = by_case.get((case_id, stage, system_b), {})
                    if key in values and key in other:
                        differences_by_case.setdefault(case_id, []).append(values[key] - other[key])
                differences = [
                    difference
                    for case_differences in differences_by_case.values()
                    for difference in case_differences
                ]
                if not differences:
                    continue
                a_wins = sum(1 for diff in differences if diff > 1e-9)
                b_wins = sum(1 for diff in differences if diff < -1e-9)
                ties = len(differences) - a_wins - b_wins
                mean_diff = sum(differences) / len(differences)
                interval = paired_cluster_bootstrap_ci(
                    differences_by_case, samples=samples, seed=seed
                )
                comparisons.append(
                    PairedComparison(
                        metric=key,
                        system_a=system_a,
                        system_b=system_b,
                        paired_cases=len(differences_by_case),
                        paired_observations=len(differences),
                        a_wins=a_wins,
                        b_wins=b_wins,
                        ties=ties,
                        mean_difference=mean_diff,
                        ci_low=interval[0] if interval else None,
                        ci_high=interval[1] if interval else None,
                        resampling_unit="scenario",
                        notes=(
                            "paired on identical case/stage; CI resamples scenarios, not "
                            f"stages; positive favors {system_a.value}. No significance claim."
                        ),
                    )
                )
    return comparisons


def aggregate_constraint_audit(
    evaluations: list[StageEvaluation],
) -> dict[SystemName, ConstraintAuditSummary]:
    """Sum the per-stage constraint counts into one explicit record per system."""

    systems = sorted({evaluation.system for evaluation in evaluations}, key=lambda s: s.value)
    result: dict[SystemName, ConstraintAuditSummary] = {}
    for system in systems:
        subset = [evaluation for evaluation in evaluations if evaluation.system is system]
        totals = ConstraintCounts()
        for evaluation in subset:
            for item in fields(ConstraintCounts):
                setattr(
                    totals,
                    item.name,
                    getattr(totals, item.name) + getattr(evaluation.constraint_counts, item.name),
                )
        result[system] = ConstraintAuditSummary(
            system=system,
            stages=len(subset),
            stages_with_recommendation=sum(
                evaluation.stages_with_recommendation for evaluation in subset
            ),
            **{item.name: getattr(totals, item.name) for item in fields(ConstraintCounts)},
            notes=(
                "Engine-reported checks are the method's own output. Independent checks "
                "are W4's evaluator over the proposed candidates. Unverifiable checks are "
                "counted here and excluded from pass/fail denominators, never counted as passes."
            ),
        )
    return result


# ---------------------------------------------------------------------------
# Reliability
# ---------------------------------------------------------------------------


def reliability_metrics(
    predictions: list[MethodPrediction],
    *,
    samples: int = 2000,
    seed: int = 7,
) -> dict[SystemName, list[MetricValue]]:
    systems = sorted({prediction.system for prediction in predictions}, key=lambda s: s.value)
    result: dict[SystemName, list[MetricValue]] = {}
    for system in systems:
        subset = [prediction for prediction in predictions if prediction.system is system]
        checks = {
            "reliability.schema_valid": lambda item: item.error is None and not item.timed_out,
            "reliability.no_error": lambda item: item.error is None,
            "reliability.no_timeout": lambda item: not item.timed_out,
            "reliability.no_retry": lambda item: item.retries == 0,
            "reliability.no_degraded_mode": lambda item: not item.degraded,
            "reliability.provider_available": lambda item: item.error != "provider_unavailable",
        }
        counts = {
            key: sum(1 for item in subset if predicate(item)) for key, predicate in checks.items()
        }
        total = len(subset)
        values: list[MetricValue] = []
        for key, count in counts.items():
            clustered: dict[str, list[tuple[float, float]]] = {}
            for item in subset:
                clustered.setdefault(item.case_id, []).append(
                    (1.0 if checks[key](item) else 0.0, 1.0)
                )
            interval = clustered_bootstrap_interval(clustered, samples=samples, seed=seed)
            values.append(
                MetricValue(
                    key=key,
                    family=MetricFamily.RELIABILITY,
                    system=system,
                    value=(count / total if total else 0.0),
                    numerator=count,
                    denominator=total,
                    sample_size=total,
                    applicable=total > 0,
                    ci_low=interval[0] if interval else None,
                    ci_high=interval[1] if interval else None,
                    ci_method="scenario_cluster_bootstrap" if interval else None,
                    unit="prediction",
                    scenario_count=len({item.case_id for item in subset}),
                    stage_count=len(subset),
                    notes="per-stage prediction counts; scenarios clustered for the interval",
                )
            )
        result[system] = values
    return result
