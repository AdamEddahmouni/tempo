"""Typed blueprints, sidecar ground-truth metadata, and optional polisher protocol.

All W3 blueprints establish ground truth BEFORE surface text is rendered.
W0-owned contracts in ``app.domain`` are imported read-only and never altered.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Protocol, runtime_checkable

from pydantic import AwareDatetime, Field

from app.domain.base import SCHEMA_VERSION, ContractModel, JsonValue
from app.domain.context import (
    Brand,
    Claim,
    ClaimModality,
    ClaimStatus,
    Creator,
    DealBundle,
    DealStage,
    DealStatus,
    DealTerms,
    EventKind,
    PartyRole,
)
from app.domain.eval import Difficulty, ScenarioFact, ScenarioSpec, Split
from app.domain.intelligence import (
    ActionType,
    ApprovalTier,
    BlockerCode,
    CausalRole,
    DiagnosisStatus,
)

GENERATOR_VERSION = "2.0.0"
TEMPLATE_REGISTRY_VERSION = "2.0.0"


class ScenarioCategory(str, Enum):
    SINGLE_BLOCKER = "single_blocker"
    COMPOUND_MULTI_BLOCKER = "compound_multi_blocker"
    MISLEADING_SYMPTOM = "misleading_symptom"
    MISSING_INFO = "missing_info"
    CONFLICTING_INFO = "conflicting_info"
    SUPERSEDED_INFO = "superseded_info"
    HARD_CONSTRAINT = "hard_constraint"
    SOFT_PREFERENCE = "soft_preference"
    UNRESOLVED_TERMS = "unresolved_terms"
    EXPLICIT_REJECTION = "explicit_rejection"
    PROCUREMENT = "procurement"
    HEALTHY_WAIT = "healthy_wait"
    ABSTENTION = "abstention"
    FACTUAL_ADAPTATION = "factual_adaptation"
    PREFERENCE_ADAPTATION = "preference_adaptation"
    NOOP_ADAPTATION = "noop_adaptation"
    PROMPT_INJECTION = "prompt_injection"
    TEMPORAL_QUOTED_REPLY = "temporal_quoted_reply"
    CONTACT_TURNOVER = "contact_turnover"
    CREATOR_SIDE_PAUSE = "creator_side_pause"
    LEGAL_AI_LIKENESS = "legal_ai_likeness"
    SCHEDULING_SHIPPING = "scheduling_shipping"
    WHITELISTING_AMBIGUOUS = "whitelisting_ambiguous"
    BUDGET_DESCOPE = "budget_descope"


class ContractStatus(str, Enum):
    V1_COMPLIANT = "v1_compliant"
    PENDING_W0_CONTRACT = "pending_w0_contract"


class AdaptationKind(str, Enum):
    FACTUAL = "factual"
    PREFERENCE = "preference"
    NOOP = "noop"
    FEEDBACK_NOOP = "feedback_noop"


class StakeholderClaimSpec(ContractModel):
    """Authoring spec compiled into a verified W0 Claim with modality and party."""

    claim_id: str | None = None
    event_index: int = Field(ge=0)
    quote: str = Field(min_length=1)
    supports: bool = True
    subject: str = Field(min_length=1)
    predicate: str = Field(min_length=1)
    value: JsonValue
    status: ClaimStatus
    modality: ClaimModality
    party: PartyRole
    confidence: float = Field(ge=0, le=1)
    authority: str = Field(min_length=1)
    note: str | None = None


class EvidenceAnnotation(ContractModel):
    """Ground-truth pointer to an exact quote rendered inside one scenario event."""

    event_index: int = Field(ge=0)
    quote: str = Field(min_length=1)
    supports: bool = True
    target: str = Field(min_length=1, description="Claim, blocker, constraint, or symptom key")
    rationale: str = Field(min_length=1)


class FinancialAnchor(ContractModel):
    """Links a structured integer-cent value to the exact formatted dollar text in an event."""

    label: str = Field(min_length=1)
    cents: int = Field(ge=0)
    event_index: int = Field(ge=0)
    formatted_text: str = Field(min_length=1)


class WeightDeltaSpec(ContractModel):
    """Expected bounded weight shift for preference-adaptation scenarios."""

    key: str = Field(min_length=1)
    before: float = Field(ge=0, le=1)
    after: float = Field(ge=0, le=1)


class AdaptationSpec(ContractModel):
    """Ground-truth expectation for factual, preference, event-noop, or feedback-noop adaptation."""

    kind: AdaptationKind
    revision_event_index: int | None = Field(default=None, ge=0)
    feedback_event: dict[str, JsonValue] | None = None
    target_action: ActionType | None = None
    expected_weight_deltas: list[WeightDeltaSpec] = Field(default_factory=list)
    expected_state_change: bool
    expected_weights_change: bool
    expected_recommendation_change: bool
    constraint_override_blocked: bool = False
    expected_status_after: DiagnosisStatus | None = None
    expected_blockers_after: list[BlockerCode] | None = None
    acceptable_actions_after: list[ActionType] = Field(default_factory=list)
    forbidden_actions_after: list[ActionType] = Field(default_factory=list)
    notes: str = Field(min_length=1)


class PendingContractSpec(ContractModel):
    """Preserves exact ground truth when W0 v1 ScenarioSpec cannot express a case faithfully.

    Never inserts sentinel blockers or bypasses W0 Pydantic validation.
    """

    schema_version: int = SCHEMA_VERSION
    id: str = Field(min_length=1)
    seed: int = Field(ge=0)
    split: Split
    template_family: str = Field(min_length=1)
    difficulty: Difficulty
    contract_blockers: list[str] = Field(min_length=1)
    expected_diagnosis_status: str = Field(min_length=1)
    expected_abstain: bool = False
    intended_hidden_blockers: list[str] = Field(default_factory=list)
    blocker_sub_codes: list[str] = Field(default_factory=list)
    facts: list[ScenarioFact] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    acceptable_actions: list[ActionType] = Field(min_length=1)
    forbidden_actions: list[ActionType] = Field(default_factory=list)
    revision_event_index: int | None = Field(default=None, ge=0)
    reconciliation_note: str = Field(min_length=1)


class ScenarioMetadata(ContractModel):
    """Rich sidecar ground truth separating facts, evidence, hidden truth, and prefs."""

    schema_version: int = SCHEMA_VERSION
    scenario_id: str = Field(min_length=1)
    deal_id: str = Field(min_length=1)
    seed: int = Field(ge=0)
    split: Split
    is_showcase: bool = False
    showcase_order: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    archetype_id: str = Field(min_length=1)
    template_family: str = Field(min_length=1)
    template_version: str = Field(min_length=1)
    categories: list[ScenarioCategory] = Field(min_length=1)
    difficulty: Difficulty
    contract_status: ContractStatus
    contract_blockers: list[str] = Field(default_factory=list)
    expected_status: DiagnosisStatus = DiagnosisStatus.DIAGNOSED
    expected_diagnosis_status: str = Field(min_length=1)
    expected_abstain: bool = False
    intended_hidden_blockers: list[str] = Field(default_factory=list)
    blocker_sub_codes: list[str] = Field(default_factory=list)
    causal_roles: dict[str, CausalRole] = Field(default_factory=dict)
    symptoms: list[str] = Field(default_factory=list)
    uncertain_info: list[str] = Field(default_factory=list)
    stakeholder_claims: list[Claim] = Field(default_factory=list)
    stated_preferences: dict[str, JsonValue] = Field(default_factory=dict)
    inferred_preferences: list[str] = Field(default_factory=list)
    hard_constraints: list[str] = Field(default_factory=list)
    soft_preferences: list[str] = Field(default_factory=list)
    stakeholder_objectives: dict[str, str] = Field(default_factory=dict)
    acceptable_actions: list[ActionType] = Field(min_length=1)
    forbidden_actions: list[ActionType] = Field(default_factory=list)
    approval_tiers: dict[str, ApprovalTier] = Field(default_factory=dict)
    requires_creator_consent: bool = False
    deferred_notes: list[str] = Field(default_factory=list)
    evidence_annotations: list[EvidenceAnnotation] = Field(default_factory=list)
    financial_anchors: list[FinancialAnchor] = Field(default_factory=list)
    adaptation: AdaptationSpec | None = None
    chronology_mode: str = "monotonic"
    contains_prompt_injection: bool = False
    anti_shortcut_tags: list[str] = Field(default_factory=list)
    minimal_pair_group: str | None = None
    generator_version: str = GENERATOR_VERSION
    text_polisher: str = "deterministic_offline_v1"
    is_internal_synthetic: bool = True
    not_official_arena: bool = True


@dataclass(frozen=True)
class EventBlueprint:
    """Pre-rendered event specification guaranteeing ground truth precedes prose."""

    occurred_at: datetime
    kind: EventKind
    actor: PartyRole
    source: str
    text: str
    metadata: dict[str, JsonValue] = field(default_factory=dict)
    annotations: tuple[EvidenceAnnotation, ...] = ()
    financial_anchors: tuple[FinancialAnchor, ...] = ()


@dataclass(frozen=True)
class ScenarioBlueprint:
    """Hidden world specification authored before surface rendering."""

    scenario_id: str
    deal_id: str
    seed: int
    template_family: str
    template_version: str
    archetype_id: str
    difficulty: Difficulty
    title: str
    summary: str
    categories: tuple[ScenarioCategory, ...]
    creator: Creator
    brand: Brand
    manager_id: str
    deal_title: str
    stage: DealStage
    status: DealStatus
    value_cents: int | None
    terms: DealTerms
    opened_at: AwareDatetime
    events: tuple[EventBlueprint, ...]
    facts: tuple[ScenarioFact, ...]
    constraints: tuple[str, ...]
    acceptable_actions: tuple[ActionType, ...]
    forbidden_actions: tuple[ActionType, ...]
    causal_roles: dict[str, CausalRole]
    expected_diagnosis_status: str
    intended_hidden_blockers: tuple[str, ...]
    blocker_sub_codes: tuple[str, ...]
    expected_status: DiagnosisStatus | None = None
    v1_hidden_blockers: tuple[BlockerCode, ...] = ()
    contract_status: ContractStatus = ContractStatus.V1_COMPLIANT
    contract_blockers: tuple[str, ...] = ()
    reconciliation_note: str | None = None
    ambiguous: bool = False
    expected_abstain: bool = False
    is_showcase: bool = False
    showcase_order: int | None = None
    symptoms: tuple[str, ...] = ()
    uncertain_info: tuple[str, ...] = ()
    stated_preferences: dict[str, JsonValue] = field(default_factory=dict)
    inferred_preferences: tuple[str, ...] = ()
    soft_preferences: tuple[str, ...] = ()
    stakeholder_objectives: dict[str, str] = field(default_factory=dict)
    stakeholder_claims: tuple[StakeholderClaimSpec, ...] = ()
    approval_tiers: dict[str, ApprovalTier] = field(default_factory=dict)
    requires_creator_consent: bool = False
    deferred_notes: tuple[str, ...] = ()
    adaptation: AdaptationSpec | None = None
    revision_event_index: int | None = None
    chronology_mode: str = "monotonic"
    contains_prompt_injection: bool = False
    anti_shortcut_tags: tuple[str, ...] = ()
    minimal_pair_group: str | None = None


@dataclass(frozen=True)
class GeneratedScenario:
    """Validated output bundle emitted by the deterministic generator."""

    bundle: DealBundle
    spec: ScenarioSpec | None
    pending_spec: PendingContractSpec | None
    meta: ScenarioMetadata


@runtime_checkable
class TextPolisher(Protocol):
    """Extension point for optional future phrasing polish (e.g. W7 Adaption pass).

    The default offline generator uses ``DeterministicNoopPolisher`` at $0 cost.
    Any external polisher MUST pass ``verify_text_polish_survival`` before output.
    """

    @property
    def name(self) -> str: ...

    def polish(self, text: str, required_substrings: tuple[str, ...], seed: int) -> str: ...


class DeterministicNoopPolisher:
    """Zero-cost offline identity polisher keeping deterministic template output."""

    @property
    def name(self) -> str:
        return "deterministic_offline_v1"

    def polish(self, text: str, required_substrings: tuple[str, ...], seed: int) -> str:
        del required_substrings, seed
        return text
