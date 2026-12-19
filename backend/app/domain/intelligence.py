"""Decision-layer contracts: blockers, actions, constraints, ranking, decisions, feedback."""

from __future__ import annotations

from enum import Enum
from math import isclose

from pydantic import AwareDatetime, Field, model_validator

from app.domain.base import SCHEMA_VERSION, ContractModel, JsonValue
from app.domain.context import DealState, EvidenceRef, PartyRole


class BlockerCode(str, Enum):
    COMMUNICATION_SILENCE = "communication_silence"
    MISSING_INFORMATION = "missing_information"
    TERMS_USAGE_RIGHTS = "terms_usage_rights"
    TERMS_EXCLUSIVITY = "terms_exclusivity"
    TERMS_COMPENSATION = "terms_compensation"
    CONTRACT_LEGAL = "contract_legal"
    BUDGET_MISMATCH = "budget_mismatch"
    PAYMENT_ISSUE = "payment_issue"
    SCHEDULING_DEADLINE = "scheduling_deadline"
    INTERNAL_APPROVAL = "internal_approval"
    EXPLICIT_REJECTION = "explicit_rejection"
    CONFLICTING_INFORMATION = "conflicting_information"


class CausalRole(str, Enum):
    """Orthogonal to the blocker category: explains what kind of factor it is."""

    ROOT_CAUSE = "root_cause"
    INTERACTING_ROOT = "interacting_root"
    SECONDARY_CONSEQUENCE = "secondary_consequence"
    SYMPTOM = "symptom"
    CONTRIBUTING_FACTOR = "contributing_factor"
    UNKNOWN_INSUFFICIENT_EVIDENCE = "unknown_insufficient_evidence"
    TERMINAL_NON_STALL = "terminal_non_stall"


class DiagnosisStatus(str, Enum):
    DIAGNOSED = "diagnosed"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NO_ACTIVE_BLOCKER = "no_active_blocker"


class BlockerHypothesis(ContractModel):
    code: BlockerCode
    confidence: float = Field(
        ge=0,
        le=1,
        description="Heuristic confidence, not a calibrated probability",
    )
    rationale: str
    causal_role: CausalRole | None = Field(
        default=None,
        description="root_cause, interacting_root, secondary_consequence, symptom, contributing_factor, unknown_insufficient_evidence or terminal_non_stall",
    )
    sub_code: str | None = Field(
        default=None,
        description="Optional fine-grained taxonomy label, e.g. terms_usage_rights_scope",
    )
    evidence: list[EvidenceRef] = Field(default_factory=list)
    rule_signals: list[str] = Field(default_factory=list)


class DiagnosisResult(ContractModel):
    deal_id: str = Field(min_length=1)
    status: DiagnosisStatus
    hypotheses: list[BlockerHypothesis] = Field(default_factory=list)
    primary_code: BlockerCode | None = None
    unknowns: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _ranking_and_primary(self) -> "DiagnosisResult":
        confidences = [h.confidence for h in self.hypotheses]
        if confidences != sorted(confidences, reverse=True):
            raise ValueError("hypotheses must be sorted by descending confidence")
        if self.status is DiagnosisStatus.DIAGNOSED:
            if not self.hypotheses:
                raise ValueError("a diagnosed result needs at least one hypothesis")
            if self.primary_code is None:
                raise ValueError("a diagnosed result needs a primary_code")
            if self.hypotheses[0].code is not self.primary_code:
                raise ValueError("primary_code must match the top hypothesis")
        elif self.status is DiagnosisStatus.INSUFFICIENT_EVIDENCE:
            if self.primary_code is not None:
                raise ValueError("an insufficient-evidence result must not name a primary blocker")
        elif self.status is DiagnosisStatus.NO_ACTIVE_BLOCKER:
            if self.hypotheses:
                raise ValueError("a no-active-blocker result must not list blocker hypotheses")
            if self.primary_code is not None:
                raise ValueError("a no-active-blocker result must not name a primary blocker")
        return self


class ActionType(str, Enum):
    SEND_FOLLOWUP = "send_followup"
    REQUEST_CLARIFICATION = "request_clarification"
    PROPOSE_USAGE_TERMS = "propose_usage_terms"
    COUNTER_OFFER = "counter_offer"
    ACCEPT_TERMS = "accept_terms"
    ESCALATE_INTERNAL = "escalate_internal"
    SCHEDULE_CALL = "schedule_call"
    PREPARE_REDLINE = "prepare_redline"
    INVOICE_FOLLOWUP = "invoice_followup"
    WAIT_FOR_TRIGGER = "wait_for_trigger"
    DECLINE_POLITELY = "decline_politely"
    ABSTAIN_GATHER_EVIDENCE = "abstain_gather_evidence"
    VERIFY_INTERNAL_CONFLICT = "verify_internal_conflict"


class ApprovalTier(str, Enum):
    """How much human authority an action needs before it could ever be sent."""

    TIER_A_INTERNAL = "tier_a_internal"
    TIER_B_EXTERNAL_INFO = "tier_b_external_info"
    TIER_C_COMMERCIAL_LEGAL = "tier_c_commercial_legal"


class EffortLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CandidateSource(str, Enum):
    LIBRARY = "library"
    LLM = "llm"
    HYBRID = "hybrid"


class ActionCandidate(ContractModel):
    id: str = Field(min_length=1)
    type: ActionType
    target_party: PartyRole | None = None
    params: dict[str, JsonValue] = Field(default_factory=dict)
    description: str
    expected_effect: str
    effort: EffortLevel = EffortLevel.LOW
    source: CandidateSource = CandidateSource.LIBRARY
    approval_tier: ApprovalTier | None = Field(
        default=None,
        description="Human-approval tier; W6 renders it as a badge and no action is ever sent",
    )
    requires_creator_consent: bool = False
    rationale: str | None = None
    evidence: list[EvidenceRef] = Field(default_factory=list)


class ConstraintSeverity(str, Enum):
    BLOCK = "block"
    WARN = "warn"
    INFO = "info"


class ConstraintCheck(ContractModel):
    candidate_id: str = Field(min_length=1)
    policy_id: str = Field(min_length=1)
    severity: ConstraintSeverity
    passed: bool
    reason: str


class ScoreComponent(ContractModel):
    name: str = Field(min_length=1)
    raw: float
    normalized: float = Field(ge=0, le=1)
    weight: float = Field(ge=0, le=1)
    contribution: float = Field(ge=0)

    @model_validator(mode="after")
    def _contribution_is_product(self) -> "ScoreComponent":
        if not isclose(self.contribution, self.normalized * self.weight, abs_tol=1e-6):
            raise ValueError("contribution must equal normalized * weight")
        return self


class ActionScore(ContractModel):
    candidate_id: str = Field(min_length=1)
    total: float = Field(ge=0)
    components: list[ScoreComponent] = Field(default_factory=list)
    heuristic_confidence: float = Field(
        ge=0,
        le=1,
        description="Heuristic confidence, not a calibrated probability",
    )

    @model_validator(mode="after")
    def _total_reconciles(self) -> "ActionScore":
        if self.components and not isclose(
            self.total, sum(c.contribution for c in self.components), abs_tol=0.01
        ):
            raise ValueError("total must equal the sum of component contributions (±0.01)")
        return self


class ObjectiveWeights(ContractModel):
    """Weights of the adaptive multi-objective ranking. Must sum to 1."""

    expected_progress: float = Field(ge=0, le=1)
    revenue_impact: float = Field(ge=0, le=1)
    relationship_risk: float = Field(
        ge=0,
        le=1,
        description=(
            "Relationship-safety score with higher-is-safer polarity: the normalized "
            "value encodes 1 - risk (1 = collaborative and trust-preserving, 0 = "
            "bridge-burning). The v1 field name is retained for compatibility; the UI "
            "must label it 'Relationship safety (higher = safer)'."
        ),
    )
    time_to_effect: float = Field(ge=0, le=1)
    evidence_confidence: float = Field(ge=0, le=1)
    preference_fit: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def _sums_to_one(self) -> "ObjectiveWeights":
        total = sum(self.model_dump().values())
        if not isclose(total, 1.0, abs_tol=1e-6):
            raise ValueError(f"objective weights must sum to 1, got {total}")
        return self

    def as_dict(self) -> dict[str, float]:
        return self.model_dump()


class RankingResult(ContractModel):
    ranked: list[ActionScore] = Field(default_factory=list)
    recommended_candidate_id: str | None = None
    pareto_candidate_ids: list[str] = Field(default_factory=list)
    weights: ObjectiveWeights
    weights_version: str = Field(min_length=1)

    @model_validator(mode="after")
    def _ranking_consistency(self) -> "RankingResult":
        totals = [score.total for score in self.ranked]
        if totals != sorted(totals, reverse=True):
            raise ValueError("ranked scores must be sorted by descending total")
        ids = [score.candidate_id for score in self.ranked]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate candidates in ranking")
        if self.recommended_candidate_id is not None and self.recommended_candidate_id not in ids:
            raise ValueError("recommended candidate must appear in the ranking")
        if any(cid not in ids for cid in self.pareto_candidate_ids):
            raise ValueError("pareto candidates must appear in the ranking")
        return self


class DecisionStatus(str, Enum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"
    EDITED = "edited"
    SUPERSEDED = "superseded"


class EngineMode(str, Enum):
    """Honest statement of how much of the intelligence stack actually ran."""

    FULL = "full"
    RULES_ONLY = "rules_only"
    PARTIAL = "partial"


class RejectedAction(ContractModel):
    candidate_id: str = Field(min_length=1)
    reason: str


class ChangeTrigger(ContractModel):
    description: str
    if_observed: str
    effect: str


class DecisionExplanation(ContractModel):
    summary: str
    evidence_highlights: list[EvidenceRef] = Field(default_factory=list)
    rejected_actions: list[RejectedAction] = Field(default_factory=list)
    what_would_change: list[ChangeTrigger] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)


class Decision(ContractModel):
    """Auditable output of one full decision cycle."""

    schema_version: int = SCHEMA_VERSION
    id: str = Field(min_length=1)
    deal_id: str = Field(min_length=1)
    created_at: AwareDatetime
    state_hash: str | None = None
    diagnosis: DiagnosisResult
    candidates: list[ActionCandidate]
    checks: list[ConstraintCheck] = Field(default_factory=list)
    ranking: RankingResult
    explanation: DecisionExplanation
    confidence: float = Field(ge=0, le=1, description="Heuristic confidence")
    status: DecisionStatus = DecisionStatus.PROPOSED
    engine_mode: EngineMode = EngineMode.FULL
    degraded_reasons: list[str] = Field(
        default_factory=list,
        description="Why the decision was produced in a degraded mode; required when mode is not full",
    )
    policy_version: str = "policies_v1"
    weights_version: str = "weights_v1"

    @model_validator(mode="after")
    def _cross_references(self) -> "Decision":
        if self.engine_mode is not EngineMode.FULL and not self.degraded_reasons:
            raise ValueError("a degraded decision must state at least one reason")
        candidate_ids = {candidate.id for candidate in self.candidates}
        if len(candidate_ids) != len(self.candidates):
            raise ValueError("candidate ids must be unique")
        for check in self.checks:
            if check.candidate_id not in candidate_ids:
                raise ValueError(f"constraint check for unknown candidate {check.candidate_id}")
        ranked_ids = [score.candidate_id for score in self.ranking.ranked]
        if any(cid not in candidate_ids for cid in ranked_ids):
            raise ValueError("ranking references an unknown candidate")
        recommended = self.ranking.recommended_candidate_id
        if recommended is not None and recommended not in candidate_ids:
            raise ValueError("recommended candidate is not among the candidates")
        return self


class FeedbackVerdict(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"
    EDIT = "edit"


class FeedbackReason(str, Enum):
    TOO_AGGRESSIVE = "too_aggressive"
    TOO_PASSIVE = "too_passive"
    WRONG_BLOCKER = "wrong_blocker"
    WRONG_ACTION = "wrong_action"
    POLICY_CONCERN = "policy_concern"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    PREFERENCE_CHANGED = "preference_changed"
    OTHER = "other"


class DecisionFeedback(ContractModel):
    id: str = Field(min_length=1)
    decision_id: str = Field(min_length=1)
    verdict: FeedbackVerdict
    reason_code: FeedbackReason
    note: str | None = None
    edited_action: ActionCandidate | None = None
    created_at: AwareDatetime
    context: dict[str, JsonValue] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _edit_requires_action(self) -> "DecisionFeedback":
        if self.verdict is FeedbackVerdict.EDIT and self.edited_action is None:
            raise ValueError("an edit feedback must include the edited action")
        if self.verdict is not FeedbackVerdict.EDIT and self.edited_action is not None:
            raise ValueError("only edit feedback may include an edited action")
        return self


class PreferenceScope(str, Enum):
    MANAGER = "manager"
    CREATOR = "creator"
    BRAND = "brand"
    DEAL = "deal"
    AGENCY = "agency"


class PreferenceSource(str, Enum):
    STATED = "stated"
    OBSERVED = "observed"
    LEARNED = "learned"


class PreferenceUpdate(ContractModel):
    """One bounded, explainable change to a preference weight."""

    id: str = Field(min_length=1)
    feedback_id: str = Field(min_length=1)
    scope: PreferenceScope
    scope_id: str = Field(min_length=1)
    key: str = Field(min_length=1, description="ObjectiveWeights field name")
    before: float = Field(ge=0, le=1)
    after: float = Field(ge=0, le=1)
    bounded: bool = True
    explanation: str


class PreferenceSnapshot(ContractModel):
    version: str = Field(min_length=1)
    weights: ObjectiveWeights
    updates: list[PreferenceUpdate] = Field(default_factory=list)
    updated_at: AwareDatetime

    @model_validator(mode="after")
    def _updates_match_weights(self) -> "PreferenceSnapshot":
        available = self.weights.as_dict()
        for update in self.updates:
            if update.key not in available:
                raise ValueError(f"unknown weight key {update.key}")
            if not isclose(available[update.key], update.after, abs_tol=1e-6):
                raise ValueError(f"update for {update.key} does not match the snapshot weight")
        return self


class FactChangeType(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    VALUE_CHANGED = "value_changed"
    STATUS_CHANGED = "status_changed"


class DiffKind(str, Enum):
    """What triggered a re-evaluation, so factual and preference changes never blur."""

    FACTUAL = "factual"
    PREFERENCE = "preference"
    MIXED = "mixed"
    NOOP = "noop"


class FactChange(ContractModel):
    field: str = Field(min_length=1)
    change_type: FactChangeType
    before: str | None = None
    after: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)


class RankingChange(ContractModel):
    candidate_id: str = Field(min_length=1)
    before_rank: int | None = Field(default=None, ge=1)
    after_rank: int | None = Field(default=None, ge=1)
    before_score: float | None = None
    after_score: float | None = None


class DecisionDiff(ContractModel):
    """What changed between two decision cycles for the same deal."""

    deal_id: str = Field(min_length=1)
    previous_decision_id: str = Field(min_length=1)
    new_decision_id: str = Field(min_length=1)
    fact_changes: list[FactChange] = Field(default_factory=list)
    blocker_changes: list[str] = Field(default_factory=list)
    ranking_changes: list[RankingChange] = Field(default_factory=list)
    summary: str
    state_hash_before: str | None = None
    state_hash_after: str | None = None
    weights_version_before: str | None = None
    weights_version_after: str | None = None
    change_kind: DiffKind | None = Field(
        default=None,
        description=(
            "factual if the state hash changed, preference if only the weights version "
            "changed, noop if neither did. Producers should populate it explicitly."
        ),
    )


class Policy(ContractModel):
    id: str = Field(min_length=1)
    scope: PreferenceScope
    scope_id: str | None = None
    rule_key: str = Field(min_length=1)
    params: dict[str, JsonValue] = Field(default_factory=dict)
    severity: ConstraintSeverity = ConstraintSeverity.BLOCK
    enabled: bool = True


class DecisionOptions(ContractModel):
    use_llm: bool = True
    weights_override: ObjectiveWeights | None = None
