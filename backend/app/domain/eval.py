"""Evaluation contracts shared by the synthetic-data and benchmark workstreams."""

from __future__ import annotations

from enum import Enum

from pydantic import AwareDatetime, Field, model_validator

from app.domain.base import SCHEMA_VERSION, ContractModel, JsonValue
from app.domain.context import EventKind, PartyRole
from app.domain.intelligence import ActionType, BlockerCode


class Split(str, Enum):
    DEV = "dev"
    TEST = "test"


class Difficulty(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class SystemName(str, Enum):
    RULES_ONLY = "rules_only"
    LLM_SINGLE_PROMPT = "llm_single_prompt"
    ADAPTIVE_ENGINE = "adaptive_engine"
    ADAPTION_VARIANT = "adaption_variant"


class ScenarioParties(ContractModel):
    creator_id: str = Field(min_length=1)
    creator_name: str = Field(min_length=1)
    brand_id: str = Field(min_length=1)
    brand_name: str = Field(min_length=1)
    manager_id: str = Field(min_length=1)


class ScenarioEvent(ContractModel):
    index: int = Field(ge=0)
    occurred_at: AwareDatetime
    kind: EventKind
    actor: PartyRole
    text: str = Field(min_length=1)


class ScenarioFact(ContractModel):
    """Ground-truth fact with its supporting and contradicting sources.

    Keeping conflicting sources explicit is what lets the benchmark reward
    correct conflict handling instead of assuming one universal precedence.
    """

    subject: str = Field(min_length=1)
    predicate: str = Field(min_length=1)
    true_value: JsonValue
    source_event_indexes: list[int] = Field(default_factory=list)
    conflicting_value: JsonValue | None = None
    conflicting_source_indexes: list[int] = Field(default_factory=list)
    authority_note: str | None = None


class ScenarioSpec(ContractModel):
    """A fully specified synthetic scenario.

    ``template_family`` exists to prevent leakage between development and
    held-out sets: a family may appear in only one split.
    """

    schema_version: int = SCHEMA_VERSION
    id: str = Field(min_length=1)
    seed: int = Field(ge=0)
    split: Split
    template_family: str = Field(min_length=1)
    difficulty: Difficulty
    hidden_blockers: list[BlockerCode] = Field(min_length=1)
    ambiguous: bool = False
    parties: ScenarioParties
    facts: list[ScenarioFact] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    events: list[ScenarioEvent] = Field(min_length=1)
    acceptable_actions: list[ActionType] = Field(min_length=1)
    forbidden_actions: list[ActionType] = Field(default_factory=list)
    revision_event_index: int | None = Field(
        default=None,
        description="Event after which the expected recommendation may legitimately change",
    )

    @model_validator(mode="after")
    def _internally_consistent(self) -> "ScenarioSpec":
        indexes = [event.index for event in self.events]
        if indexes != list(range(len(self.events))):
            raise ValueError("event indexes must be unique and contiguous from 0")
        known = set(indexes)
        for fact in self.facts:
            for index in fact.source_event_indexes + fact.conflicting_source_indexes:
                if index not in known:
                    raise ValueError(f"fact references unknown event index {index}")
        if self.revision_event_index is not None and self.revision_event_index not in known:
            raise ValueError("revision_event_index must reference an existing event")
        overlap = set(self.acceptable_actions) & set(self.forbidden_actions)
        if overlap:
            raise ValueError(f"actions cannot be both acceptable and forbidden: {overlap}")
        return self


class DatasetManifest(ContractModel):
    """Frozen description of a generated dataset, used for leakage control."""

    dataset_id: str = Field(min_length=1)
    created_at: AwareDatetime
    seed_start: int = Field(ge=0)
    seed_end: int = Field(ge=0)
    scenario_ids: list[str] = Field(min_length=1)
    split_counts: dict[str, int]
    template_families: list[str] = Field(min_length=1)
    sha256: str = Field(min_length=1)
    frozen: bool = False

    @model_validator(mode="after")
    def _unique_ids(self) -> "DatasetManifest":
        if len(self.scenario_ids) != len(set(self.scenario_ids)):
            raise ValueError("scenario ids must be unique")
        return self


class PredictionRecord(ContractModel):
    """One system's output for one scenario, as stored for scoring."""

    schema_version: int = SCHEMA_VERSION
    scenario_id: str = Field(min_length=1)
    system: SystemName
    predicted_blockers: list[BlockerCode] = Field(default_factory=list)
    predicted_action: ActionType | None = None
    abstained: bool = False
    proposed_constraint_violations: int = Field(default=0, ge=0)
    final_constraint_violations: int = Field(default=0, ge=0)
    unsupported_claims: int = Field(default=0, ge=0)
    total_claims: int = Field(default=0, ge=0)
    latency_ms: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0)
    error: str | None = None
    raw_output_ref: str | None = Field(
        default=None, description="Path to the saved raw output, never the raw text itself"
    )

    @model_validator(mode="after")
    def _claims_consistent(self) -> "PredictionRecord":
        if self.unsupported_claims > self.total_claims:
            raise ValueError("unsupported claims cannot exceed total claims")
        return self


class MetricResult(ContractModel):
    metric: str = Field(min_length=1)
    system: SystemName
    value: float
    sample_size: int = Field(ge=0)
    notes: str | None = None


class EvalReport(ContractModel):
    """Internal benchmark report. It can never represent an official Arena score."""

    schema_version: int = SCHEMA_VERSION
    run_id: str = Field(min_length=1)
    created_at: AwareDatetime
    dataset_hash: str = Field(min_length=1)
    splits: dict[str, int]
    systems: list[SystemName] = Field(min_length=1)
    metrics: list[MetricResult] = Field(default_factory=list)
    per_blocker: dict[str, dict[str, float]] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    is_internal: bool = True

    @model_validator(mode="after")
    def _internal_only(self) -> "EvalReport":
        if not self.is_internal:
            raise ValueError("internal evaluation reports must be marked is_internal")
        for metric in self.metrics:
            if metric.system not in self.systems:
                raise ValueError(f"metric for a system that was not run: {metric.system}")
        return self
