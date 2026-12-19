"""Deal management, event ingestion and decision creation (W5-owned)."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Header, Query, Response

from app.api.contracts import (
    CreateDecisionRequest,
    CreateEventRequest,
    CreateEventResponse,
    DealDetailResponse,
    DecisionResponse,
    OperationsQueueResponse,
    TimelineResponse,
)
from app.api.deps import WorkflowDep
from app.domain.context import DealStage, DealState, DealStatus
from app.domain.intelligence import Decision

router = APIRouter(prefix="/deals", tags=["deals"])

IdempotencyKey = Annotated[str | None, Header(alias="Idempotency-Key", max_length=200)]


def _apply_headers(response: Response, headers: dict[str, str]) -> None:
    for name, value in headers.items():
        response.headers[name] = value


@router.get(
    "",
    response_model=OperationsQueueResponse,
    summary="Operations queue (attention view by default)",
)
def list_deals(
    response: Response,
    workflow: WorkflowDep,
    view: Annotated[Literal["attention", "all"], Query()] = "attention",
    stage: Annotated[DealStage | None, Query()] = None,
    status: Annotated[DealStatus | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> OperationsQueueResponse:
    payload, headers = workflow.list_queue(
        view=view,
        stage=stage.value if stage else None,
        status=status.value if status else None,
        limit=limit,
        offset=offset,
    )
    _apply_headers(response, headers)
    return payload


@router.get(
    "/{deal_id}",
    response_model=DealDetailResponse,
    summary="Deal, parties, current state and latest decision id",
)
def get_deal(deal_id: str, response: Response, workflow: WorkflowDep) -> DealDetailResponse:
    payload, headers = workflow.get_deal(deal_id)
    _apply_headers(response, headers)
    return payload


@router.get(
    "/{deal_id}/timeline",
    response_model=TimelineResponse,
    summary="Event history with the current claim projection",
)
def get_timeline(deal_id: str, workflow: WorkflowDep) -> TimelineResponse:
    return workflow.get_timeline(deal_id)


@router.get(
    "/{deal_id}/state",
    response_model=DealState,
    summary="Latest reconstructed state (read-only; never recomputes a decision)",
)
def get_state(deal_id: str, workflow: WorkflowDep) -> DealState:
    return workflow.get_state(deal_id)


@router.get(
    "/{deal_id}/decisions",
    response_model=list[Decision],
    summary="Decision history for a deal, newest first",
)
def list_decisions(deal_id: str, workflow: WorkflowDep) -> list[Decision]:
    return workflow.list_decisions(deal_id)


@router.post(
    "/{deal_id}/decisions",
    response_model=DecisionResponse,
    summary="Run the decision cycle for a deal",
)
def create_decision(
    deal_id: str,
    body: CreateDecisionRequest,
    response: Response,
    workflow: WorkflowDep,
    idempotency_key: IdempotencyKey = None,
) -> DecisionResponse:
    payload, headers = workflow.create_decision(deal_id, body, idempotency_key=idempotency_key)
    _apply_headers(response, headers)
    return payload


@router.post(
    "/{deal_id}/events",
    response_model=CreateEventResponse,
    status_code=201,
    summary="Ingest a simulated deal event and re-analyze (idempotent)",
)
def create_event(
    deal_id: str,
    body: CreateEventRequest,
    response: Response,
    workflow: WorkflowDep,
    idempotency_key: IdempotencyKey = None,
) -> CreateEventResponse:
    payload, headers = workflow.create_event(deal_id, body, idempotency_key=idempotency_key)
    if headers.get("X-ADI-Replayed") == "true":
        response.status_code = 200
    _apply_headers(response, headers)
    return payload
