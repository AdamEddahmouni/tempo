"""Decision retrieval, diffs and human feedback (W5-owned)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Header, Response

from app.api.contracts import (
    DecisionDiffResponse,
    DecisionResponse,
    FeedbackRequest,
    FeedbackResponse,
)
from app.api.deps import WorkflowDep
from app.domain.intelligence import DecisionFeedback

router = APIRouter(prefix="/decisions", tags=["decisions"])

IdempotencyKey = Annotated[str | None, Header(alias="Idempotency-Key", max_length=200)]


@router.get(
    "/{decision_id}",
    response_model=DecisionResponse,
    summary="Full decision card (diagnosis, candidates, checks, ranking, explanation)",
)
def get_decision(decision_id: str, workflow: WorkflowDep) -> DecisionResponse:
    return workflow.get_decision(decision_id)


@router.get(
    "/{decision_id}/diff",
    response_model=DecisionDiffResponse,
    summary="Persisted diff between this decision and its predecessor",
)
def get_decision_diff(decision_id: str, workflow: WorkflowDep) -> DecisionDiffResponse:
    return workflow.get_decision_diff(decision_id)


@router.get(
    "/{decision_id}/feedback",
    response_model=list[DecisionFeedback],
    summary="Human feedback recorded for a decision",
)
def list_feedback(decision_id: str, workflow: WorkflowDep) -> list[DecisionFeedback]:
    return workflow.get_feedback(decision_id)


@router.post(
    "/{decision_id}/feedback",
    response_model=FeedbackResponse,
    summary="Record manager feedback, update preferences and re-rank (idempotent)",
)
def submit_feedback(
    decision_id: str,
    body: FeedbackRequest,
    response: Response,
    workflow: WorkflowDep,
    idempotency_key: IdempotencyKey = None,
) -> FeedbackResponse:
    payload, headers = workflow.submit_feedback(decision_id, body, idempotency_key=idempotency_key)
    if headers.get("X-ADI-Replayed") == "true":
        response.status_code = 200
    for name, value in headers.items():
        response.headers[name] = value
    return payload
