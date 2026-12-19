"""Internal evaluation summary (W5-owned integration point for W4)."""

from __future__ import annotations

from fastapi import APIRouter, Response

from app.api.contracts import EvalSummaryResponse
from app.api.deps import WorkflowDep

router = APIRouter(prefix="/eval", tags=["evaluation"])


@router.get(
    "/summary",
    response_model=EvalSummaryResponse,
    summary="Latest internal evaluation report, or null when none is available",
)
def eval_summary(response: Response, workflow: WorkflowDep) -> EvalSummaryResponse:
    payload, headers = workflow.eval_summary()
    for name, value in headers.items():
        response.headers[name] = value
    return payload
