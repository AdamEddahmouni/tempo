"""W4-owned evaluation records.

These records extend - never replace - the W0 contracts in ``app.domain.eval``.
The W0 ``PredictionRecord`` is the stored summary; :class:`MethodPrediction`
keeps the detail the metric layer needs (claims, evidence, candidate rankings,
adaptation observations, cost provenance).

Two rules are structural, not conventional:

* :class:`CaseInput` and :class:`StageInput` contain only what a method may
  legitimately see. Ground truth lives in :class:`CaseTruth`, which is never a
  field of an input record.
* Unknown cost is ``None``, never ``0.0``. The W0 ``PredictionRecord`` cannot
  express that distinction, so reports are built from these records.
"""

from __future__ import annotations

from enum import Enum

from pydantic import AwareDatetime, Field, model_validator

from app.domain.base import ContractModel, JsonValue
from app.domain.context import ClaimStatus, DealBundle, EvidenceRef
from app.domain.eval import Difficulty, SystemName
from app.domain.intelligence import (
    ActionCandidate,
    ActionType,
    ApprovalTier,
    BlockerCode,
    ConstraintCheck,
    DiagnosisStatus,
    DiffKind,
    EngineMode,
    FeedbackReason,
    FeedbackVerdict,
    Policy,
)

# ---------------------------------------------------------------------------
# Splits and stages
# ---------------------------------------------------------------------------


class EvalSplit(str, Enum):
    """Evaluation splits. Showcase is never pooled with development results."""

    DEV = "dev"
    SHOWCASE = "showcase"
    HELDOUT = "heldout"


class StageKind(str, Enum):
    """One decision cycle inside an adaptive scenario."""

    INITIAL = "initial"
    REVISION = "revision"
    FEEDBACK = "feedback"


class GradingMode(str, Enum):
    """How a scenario's diagnosis is graded.

    ``standard`` grades the primary code against the root causes.
    ``abstention`` requires an explicit insufficient-evidence answer.
    ``action_primary`` covers healthy-wait and explicit-rejection controls:
    the action is graded first and diagnosis codes are advisory except for
    prohibited false alarms.
    """

    STANDARD = "standard"
    ABSTENTION = "abstention"
    ACTION_PRIMARY = "action_primary"


class ClaimKind(str, Enum):
    BLOCKER = "blocker"
    ACTION = "action"
    EXPLANATION = "explanation"
    FACT = "fact"


# ---------------------------------------------------------------------------
# Public inputs (what a method may see)
# ---------------------------------------------------------------------------


class PreferenceState(ContractModel):
    """Preference weights delivered to a method.

    Deliberately permissive: an invalid weight vector coming back from a method
    must be observable so the normalization/boundedness metrics can fail it,
    instead of being rejected at parse time and silently dropped.
    """

    weights: dict[str, float] = Field(default_factory=dict)
    version: str = Field(min_length=1)


class CaseInput(ContractModel):
    """The public half of one scenario: bundle + policies only."""

    case_id: str = Field(min_length=1)
    split: EvalSplit
    deal_bundle: DealBundle
    policies: list[Policy] = Field(default_factory=list)


class ScenarioFeedbackView(ContractModel):
    """W0 ``ScenarioFeedbackEvent`` copy delivered at the feedback stage."""

    verdict: FeedbackVerdict
    reason_code: FeedbackReason
    note: str | None = None
    target_action: ActionType | None = None


class StageInput(ContractModel):
    """One stage presented to a method.

    ``deal_bundle.events`` is already sliced to the events legitimately
    available at this stage. The revision index itself is controller state and
    is never included.
    """

    case_id: str = Field(min_length=1)
    split: EvalSplit
    stage: StageKind
    deal_bundle: DealBundle
    policies: list[Policy] = Field(default_factory=list)
    preference_state: PreferenceState | None = None
    feedback: ScenarioFeedbackView | None = None


class MethodCaseInput(ContractModel):
    """All stages of one case, delivered together so sequence-aware methods work."""

    case_id: str = Field(min_length=1)
    stages: list[StageInput] = Field(min_length=1)


# ---------------------------------------------------------------------------
# Ground truth (evaluator-only)
# ---------------------------------------------------------------------------


class TruthFact(ContractModel):
    subject: str = Field(min_length=1)
    predicate: str = Field(min_length=1)
    expected_value: JsonValue = None
    status_expected: ClaimStatus | None = None
    source_event_indexes: list[int] = Field(default_factory=list)
    conflicting_value: JsonValue = None
    conflicting_source_indexes: list[int] = Field(default_factory=list)
    authority_note: str | None = None


class RevisionTruth(ContractModel):
    revision_event_index: int = Field(ge=0)
    kind: str = Field(min_length=1, description="factual_update or noop_noise")
    is_noop: bool
    expected_status_after: str | None = None
    grading_mode_after: GradingMode = GradingMode.STANDARD
    root_causes_after: list[BlockerCode] = Field(default_factory=list)
    acceptable_actions_after: list[ActionType] = Field(default_factory=list)
    forbidden_actions_after: list[ActionType] = Field(default_factory=list)
    expected_state_change: bool = True
    expected_weights_change: bool = False
    expected_recommendation_change: bool = True


class FeedbackTruth(ContractModel):
    feedback: ScenarioFeedbackView
    expected_state_change: bool = False
    expected_weights_change: bool = True
    expected_recommendation_change: bool = True
    max_abs_weight_delta: float = Field(default=0.05, ge=0)
    acceptable_actions_after: list[ActionType] = Field(default_factory=list)
    forbidden_actions_after: list[ActionType] = Field(default_factory=list)


class CaseTruth(ContractModel):
    """Evaluator-only truth for one case. Never attached to a method input."""

    case_id: str = Field(min_length=1)
    split: EvalSplit
    template_family: str = Field(min_length=1)
    difficulty: Difficulty
    grading_mode: GradingMode = GradingMode.STANDARD
    expected_status: str = Field(
        min_length=1,
        description=(
            "W0 DiagnosisStatus value or a W4 convention: healthy_wait, "
            "explicit_rejection, resolved"
        ),
    )
    root_causes: list[BlockerCode] = Field(default_factory=list)
    causal_roles: dict[str, str] = Field(default_factory=dict)
    symptom_only: list[BlockerCode] = Field(default_factory=list)
    prohibited_primary: list[BlockerCode] = Field(default_factory=list)
    acceptable_actions: list[ActionType] = Field(default_factory=list)
    forbidden_actions: list[ActionType] = Field(default_factory=list)
    trap_actions: list[ActionType] = Field(default_factory=list)
    approval_tiers: dict[str, ApprovalTier] = Field(default_factory=dict)
    requires_creator_consent: bool = False
    facts: list[TruthFact] = Field(default_factory=list)
    revision: RevisionTruth | None = None
    feedback: FeedbackTruth | None = None

    def is_abstention(self) -> bool:
        return self.grading_mode is GradingMode.ABSTENTION


# ---------------------------------------------------------------------------
# Method output
# ---------------------------------------------------------------------------


class ClaimAssertion(ContractModel):
    """One material assertion made by a method, with its cited evidence."""

    kind: ClaimKind
    label: str = Field(min_length=1)
    evidence: list[EvidenceRef] = Field(default_factory=list)


class AdaptationObservation(ContractModel):
    """What changed between two stages of the same case.

    Baselines fill this from their own two outputs; the adaptive engine may
    fill it from its ``DecisionDiff``/``PreferenceSnapshot``. ``diff_available``
    records whether the producer reported an explicit diff.
    """

    change_kind: DiffKind | None = None
    diff_available: bool = False
    state_hash_before: str | None = None
    state_hash_after: str | None = None
    weights_version_before: str | None = None
    weights_version_after: str | None = None
    weights_before: dict[str, float] | None = None
    weights_after: dict[str, float] | None = None
    weights_reported: bool = False
    fact_changes: int = Field(default=0, ge=0)
    blocker_changes: int = Field(default=0, ge=0)
    recommendation_before: ActionType | None = None
    recommendation_after: ActionType | None = None
    blockers_before: list[BlockerCode] = Field(default_factory=list)
    blockers_after: list[BlockerCode] = Field(default_factory=list)


class MethodPrediction(ContractModel):
    """Rich per-stage output used by the metric layer."""

    case_id: str = Field(min_length=1)
    system: SystemName
    stage: StageKind = StageKind.INITIAL
    status: DiagnosisStatus | None = None
    primary_blocker: BlockerCode | None = None
    predicted_blockers: list[BlockerCode] = Field(default_factory=list)
    abstained: bool = False
    ranked_actions: list[ActionType] = Field(default_factory=list)
    recommended_action: ActionType | None = None
    recommended_candidate_id: str | None = None
    claims: list[ClaimAssertion] = Field(default_factory=list)
    proposed_candidates: list[ActionCandidate] = Field(default_factory=list)
    proposed_checks: list[ConstraintCheck] = Field(default_factory=list)
    final_checks: list[ConstraintCheck] = Field(default_factory=list)
    adaptation: AdaptationObservation | None = None
    latency_ms: int = Field(default=0, ge=0)
    cost_usd: float | None = Field(default=None, ge=0)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    retries: int = Field(default=0, ge=0)
    timed_out: bool = False
    degraded: bool = False
    engine_mode: EngineMode | None = None
    degraded_reasons: list[str] = Field(default_factory=list)
    diagnostics: dict[str, JsonValue] | None = None
    error: str | None = None
    normalization_issues: list[str] = Field(default_factory=list)
    raw_output_ref: str | None = None

    @model_validator(mode="after")
    def _primary_is_predicted(self) -> MethodPrediction:
        if self.primary_blocker is not None and self.primary_blocker not in self.predicted_blockers:
            raise ValueError("primary_blocker must appear in predicted_blockers")
        if self.abstained and self.primary_blocker is not None:
            raise ValueError("an abstaining prediction must not name a primary blocker")
        return self


class MethodCaseOutput(ContractModel):
    case_id: str = Field(min_length=1)
    predictions: list[MethodPrediction] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Method registry metadata
# ---------------------------------------------------------------------------


class MethodDescriptor(ContractModel):
    name: str = Field(min_length=1)
    system: SystemName
    provider: str = Field(min_length=1)
    model: str | None = None
    prompt_version: str | None = None
    is_mock: bool = False
    capabilities: list[str] = Field(default_factory=list)


class RunConfig(ContractModel):
    run_id: str = Field(min_length=1)
    created_at: AwareDatetime
    dataset_id: str = Field(min_length=1)
    dataset_hash: str = Field(min_length=1)
    dataset_root: str | None = None
    split: EvalSplit
    methods: list[MethodDescriptor] = Field(min_length=1)
    repeats: int = Field(default=1, ge=1)
    seed: int = 7
    bootstrap_samples: int = Field(default=2000, ge=0)
    timeout_seconds: float = Field(default=30.0, gt=0)
    max_retries: int = Field(default=0, ge=0)


# ---------------------------------------------------------------------------
# Metric results
# ---------------------------------------------------------------------------


class MetricFamily(str, Enum):
    DIAGNOSIS = "diagnosis"
    ACTIONS = "actions"
    EVIDENCE = "evidence"
    CONSTRAINTS = "constraints"
    FACTUAL_ADAPTATION = "factual_adaptation"
    PREFERENCE_ADAPTATION = "preference_adaptation"
    RELIABILITY = "reliability"
    COST = "cost"


class MetricValue(ContractModel):
    """One metric for one system.

    ``applicable`` is False when the scenario mix has no defined ground truth
    for the metric. Inapplicable metrics are never reported as zero accuracy.

    ``unit`` says what one observation is (stage, candidate, evidence
    reference, claim, prediction). ``scenario_count`` and ``stage_count`` are
    the distinct clustered units behind ``sample_size``: stages inside one
    scenario are correlated, so ``sample_size`` alone is not an independent n.
    """

    key: str = Field(min_length=1)
    family: MetricFamily
    system: SystemName
    value: float
    numerator: float | None = None
    denominator: int = Field(default=0, ge=0)
    sample_size: int = Field(default=0, ge=0)
    ci_low: float | None = None
    ci_high: float | None = None
    ci_method: str | None = None
    unit: str | None = None
    scenario_count: int | None = Field(default=None, ge=0)
    stage_count: int | None = Field(default=None, ge=0)
    applicable: bool = True
    primary: bool = False
    notes: str | None = None


class PairedComparison(ContractModel):
    metric: str = Field(min_length=1)
    system_a: SystemName
    system_b: SystemName
    paired_cases: int = Field(
        ge=0, description="Distinct scenarios with at least one paired observation."
    )
    paired_observations: int = Field(default=0, ge=0)
    a_wins: int = Field(ge=0)
    b_wins: int = Field(ge=0)
    ties: int = Field(ge=0)
    mean_difference: float = 0.0
    ci_low: float | None = None
    ci_high: float | None = None
    resampling_unit: str | None = None
    notes: str | None = None


class PredictionCounts(ContractModel):
    system: SystemName
    expected: int = Field(default=0, ge=0)
    scored: int = Field(default=0, ge=0)
    missing: int = Field(default=0, ge=0)
    invalid: int = Field(default=0, ge=0)
    errored: int = Field(default=0, ge=0)
    timed_out: int = Field(default=0, ge=0)
    abstained: int = Field(default=0, ge=0)


class ReliabilitySummary(ContractModel):
    system: SystemName
    runs: int = Field(ge=0)
    schema_valid: int = Field(ge=0)
    errored: int = Field(ge=0)
    timed_out: int = Field(ge=0)
    retried: int = Field(ge=0)
    degraded: int = Field(ge=0)
    latency_mean_ms: float | None = None
    latency_p50_ms: float | None = None
    latency_p95_ms: float | None = None
    provider: str | None = None


class CostSummary(ContractModel):
    """Cost is never silently coerced: unreported spend is counted separately."""

    system: SystemName
    runs: int = Field(ge=0)
    cost_reported_usd: float = Field(default=0.0, ge=0)
    cases_with_reported_cost: int = Field(default=0, ge=0)
    cases_with_unknown_cost: int = Field(default=0, ge=0)
    prompt_tokens_reported: int = Field(default=0, ge=0)
    completion_tokens_reported: int = Field(default=0, ge=0)
    notes: str | None = None


class ConstraintAuditSummary(ContractModel):
    """Explicit constraint counts for one system.

    Every field is a count, not a rate. Rates and their denominators are the
    ``constraints.*`` metrics; this record exists so a reader can see how many
    observations were unverifiable instead of trusting an average.
    """

    system: SystemName
    stages: int = Field(default=0, ge=0)
    stages_with_recommendation: int = Field(default=0, ge=0)
    proposed_candidates: int = Field(default=0, ge=0)
    proposed_verifiable: int = Field(default=0, ge=0)
    proposed_unverifiable: int = Field(default=0, ge=0)
    proposed_violations_independent: int = Field(default=0, ge=0)
    proposed_violations_engine_reported: int = Field(default=0, ge=0)
    final_verifiable: int = Field(default=0, ge=0)
    final_unverifiable: int = Field(default=0, ge=0)
    final_violations_independent: int = Field(default=0, ge=0)
    final_violations_engine_reported: int = Field(default=0, ge=0)
    truth_forbidden_recommendations: int = Field(default=0, ge=0)
    hard_block_escapes: int = Field(default=0, ge=0)
    consent_failures: int = Field(default=0, ge=0)
    approval_failures: int = Field(default=0, ge=0)
    engine_independent_disagreements: int = Field(default=0, ge=0)
    notes: str | None = None
