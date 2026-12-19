"""HTTP request/response contracts.

W5 implements routes against these models; W6 builds the frontend against the
same payloads. No FastAPI import lives here, so the contracts stay pure.
"""

from __future__ import annotations

from pydantic import AwareDatetime, Field

from app.domain.base import ContractModel, JsonValue
from app.domain.context import (
    Brand,
    Claim,
    Creator,
    Deal,
    DealStage,
    DealStatus,
    DealState,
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
    PreferenceSnapshot,
)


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
    source: str = Field(min_length=1)
    actor: PartyRole | None = None
    raw_text: str = Field(min_length=1)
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
    note: str | None = None
    edited_action: ActionCandidate | None = None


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
