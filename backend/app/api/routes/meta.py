"""Runtime meta endpoint: capabilities, mock-mode disclosure and versions.

W5-owned additive surface.  No secret or credential value is ever included.
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.api.deps import WorkflowDep

router = APIRouter(tags=["system"])


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProductMeta(_Model):
    name: str
    short_name: str
    tagline: str


class EngineMeta(_Model):
    name: str
    available: bool
    mock_mode: bool
    degraded_reasons: list[str]


class ProviderMeta(_Model):
    name: str
    requested: str
    mock_mode: bool
    available: bool


class CapabilitiesMeta(_Model):
    deal_history: bool
    decision_history: bool
    decision_diff: bool
    state_revisions: bool
    feedback_adaptation: bool
    evaluation_summary: bool
    approval_simulation: bool
    real_outbound_actions: bool
    authentication: bool


class SimulationMeta(_Model):
    outbound_actions: str
    auth_model: str


class MetaResponse(_Model):
    product: ProductMeta
    api_version: str
    schema_version: int
    environment: str
    engine: EngineMeta
    provider: ProviderMeta
    capabilities: CapabilitiesMeta
    simulation: SimulationMeta


@router.get(
    "/meta",
    response_model=MetaResponse,
    summary="Capabilities, engine/provider mode and mock-mode disclosure",
)
def meta(workflow: WorkflowDep) -> MetaResponse:
    return MetaResponse.model_validate(workflow.meta())
