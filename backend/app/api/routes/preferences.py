"""Preference and policy endpoints (W5-owned routes over W0/W2 contracts)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.contracts import (
    PolicyListResponse,
    PolicyUpdateRequest,
    PreferenceResponse,
)
from app.api.deps import WorkflowDep

router = APIRouter(tags=["preferences"])


@router.get(
    "/preferences",
    response_model=PreferenceResponse,
    summary="Latest learned objective weights and the updates that produced them",
)
def get_preferences(
    workflow: WorkflowDep,
    deal_id: str | None = None,
    creator_id: str | None = None,
    brand_id: str | None = None,
) -> PreferenceResponse:
    return workflow.get_preferences(deal_id=deal_id, creator_id=creator_id, brand_id=brand_id)


@router.get(
    "/policies",
    response_model=PolicyListResponse,
    summary="Configured business constraints",
)
def list_policies(workflow: WorkflowDep) -> PolicyListResponse:
    return workflow.list_policies()


@router.put(
    "/policies",
    response_model=PolicyListResponse,
    summary="Create or update one policy by id",
)
def update_policy(body: PolicyUpdateRequest, workflow: WorkflowDep) -> PolicyListResponse:
    return workflow.update_policy(body)


@router.get(
    "/policies/effective",
    summary="Supported policy types and what the engine enforces (W8, read-only)",
)
def effective_policies(workflow: WorkflowDep, deal_id: str | None = None) -> dict:
    """Additive W8 endpoint: the catalog of supported policy types, the effective
    policies for a deal (or globally), and the status of every stored row
    (applied / overridden / ignored with the reason)."""
    return workflow.effective_policies(deal_id)
