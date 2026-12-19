"""HTTP request/response contracts.

W5 implements routes against these models; W6 builds the frontend against the
same payloads. No FastAPI import lives here, so the contracts stay pure.
"""

from __future__ import annotations

from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from app.domain.base import ContractModel, JsonValue
from app.domain.context import (
    Brand,
    Claim,
    Creator,
    Deal,
    DealStage,
    DealState,
    DealStatus,
    Event,
    EventKind,
    PartyRole,
)
from app.domain.eval import EvalReport
from app.domain.intelligence import (
    ActionCandidate,
    ActionType,
    BlockerCode,
    Decision,
    DecisionDiff,
    DecisionFeedback,
    FeedbackReason,
    FeedbackVerdict,
    ObjectiveWeights,
    Policy,
    PreferenceScope,
    PreferenceSnapshot,
)

ObjectiveWeightKey = Literal[
    "expected_progress",
    "revenue_impact",
    "relationship_risk",
    "time_to_effect",
    "evidence_confidence",
    "preference_fit",
]


class PreferenceDirection(ContractModel):
    """Explicit directional preference intent for preference_changed feedback."""

    prefer: ObjectiveWeightKey | None = None
    over: ObjectiveWeightKey | None = None
    weight_deltas: dict[ObjectiveWeightKey, float] | None = None
    step: float | None = Field(default=None, gt=0, le=0.05)

    @model_validator(mode="after")
    def _validate_direction(self) -> PreferenceDirection:
        has_pair = self.prefer is not None or self.over is not None
        has_deltas = self.weight_deltas is not None
        if has_pair and has_deltas:
            raise ValueError("Specify either prefer/over or weight_deltas, not both.")
        if has_pair:
            if self.prefer is None or self.over is None:
                raise ValueError("Both 'prefer' and 'over' must be specified together.")
            if self.prefer == self.over:
                raise ValueError("'prefer' and 'over' must be distinct objective weight keys.")
        elif has_deltas:
            if not self.weight_deltas:
                raise ValueError(
                    "'weight_deltas' must contain at least one objective weight delta."
                )
        else:
            raise ValueError("Specify either prefer/over or weight_deltas.")
        return self


class DealSummary(ContractModel):
    id: str = Field(min_length=1)
    creator_name: str
    brand_name: str
    stage: DealStage
    status: DealStatus
    value_cents: int | None = Field(default=None, ge=0)
    attention_reason: str
    primary_blocker: BlockerCode | None = None
    next_action: ActionType | None = None
    next_due_at: AwareDatetime | None = None
    changed_since_review: bool = False
    urgency: float = Field(
        ge=0, le=1, description="Heuristic priority, not a calibrated probability"
    )
    confidence: float = Field(ge=0, le=1, description="Heuristic confidence")


class OperationsQueueResponse(ContractModel):
    deals: list[DealSummary]
    generated_at: AwareDatetime


class DealDetailResponse(ContractModel):
    deal: Deal
    creator: Creator
    brand: Brand
    state: DealState
    latest_decision_id: str | None = Field(
        default=None,
        description="Current decision for read-only retrieval via GET /api/decisions/{id}",
    )


class TimelineResponse(ContractModel):
    deal_id: str
    events: list[Event]
    claims: list[Claim]


class CreateEventRequest(ContractModel):
    occurred_at: AwareDatetime
    kind: EventKind
    source: str = Field(min_length=1, max_length=512)
    actor: PartyRole | None = None
    raw_text: str = Field(min_length=1, max_length=65_536)
    metadata: dict[str, JsonValue] = Field(default_factory=dict)


class CreateEventResponse(ContractModel):
    event: Event
    state: DealState
    diff: DecisionDiff | None = None


class CreateDecisionRequest(ContractModel):
    use_llm: bool = True
    weights_override: ObjectiveWeights | None = None


class DecisionResponse(ContractModel):
    decision: Decision


class DecisionDiffResponse(ContractModel):
    diff: DecisionDiff


class FeedbackRequest(ContractModel):
    verdict: FeedbackVerdict
    reason_code: FeedbackReason
    note: str | None = Field(default=None, max_length=4_000)
    edited_action: ActionCandidate | None = None
    creator_consent_confirmed: bool = Field(
        default=False,
        description=(
            "Explicit manager attestation that creator consent has been obtained for an action "
            "whose governance requires creator sign-off."
        ),
    )
    scope: PreferenceScope | None = Field(
        default=None,
        description="Optional preference scope for bounded learning (agency, manager, creator, brand, deal).",
    )
    scope_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
        description="Optional identifier matching the requested preference scope.",
    )
    preference_direction: PreferenceDirection | None = Field(
        default=None,
        description="Directional preference update transported to W2 when reason_code='preference_changed'.",
    )
    valid_to: AwareDatetime | None = Field(
        default=None,
        description="Optional expiry timestamp for temporary scoped preference adjustments.",
    )


class FeedbackResponse(ContractModel):
    feedback: DecisionFeedback
    preferences: PreferenceSnapshot
    next_decision: Decision | None = None
    diff: DecisionDiff | None = Field(
        default=None,
        description="Preference-driven diff (state hash fixed, weights version changed)",
    )


class PolicyListResponse(ContractModel):
    policies: list[Policy]


class PolicyUpdateRequest(ContractModel):
    policy: Policy


class PreferenceResponse(ContractModel):
    snapshot: PreferenceSnapshot


class EvalSummaryResponse(ContractModel):
    report: EvalReport | None = None


class ErrorResponse(ContractModel):
    code: str
    message: str
    details: dict[str, JsonValue] = Field(default_factory=dict)
