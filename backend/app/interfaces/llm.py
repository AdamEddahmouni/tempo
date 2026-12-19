"""Model-provider interface and request/response contracts.

Compatible with Adaption's OpenAI-style Responses API and with any alternative
provider. Provider implementations must never be a hard dependency of the core
engine: the mock client and deterministic fallbacks keep everything runnable
offline.
"""

from __future__ import annotations

from enum import Enum
from typing import Protocol, runtime_checkable

from pydantic import Field

from app.domain.base import ContractModel, JsonValue


class LLMRole(str, Enum):
    EXTRACT_CLAIMS = "extract_claims"
    DIAGNOSE = "diagnose"
    PROPOSE_ACTIONS = "propose_actions"
    EXPLAIN = "explain"


class LLMMessage(ContractModel):
    role: str = Field(pattern="^(system|user|assistant)$")
    content: str


class LLMRequest(ContractModel):
    role: LLMRole
    messages: list[LLMMessage] = Field(min_length=1)
    response_schema: dict[str, JsonValue] | None = None
    temperature: float = Field(default=0.0, ge=0, le=2)
    max_tokens: int = Field(default=1200, gt=0)
    metadata: dict[str, str] = Field(default_factory=dict)


class LLMUsage(ContractModel):
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    cost_usd: float | None = Field(default=None, ge=0)


class LLMResponse(ContractModel):
    text: str
    parsed: dict[str, JsonValue] | None = None
    model: str
    provider: str
    latency_ms: int = Field(ge=0)
    usage: LLMUsage = Field(default_factory=LLMUsage)


class LLMError(Exception):
    """Raised when a provider cannot serve a request. Callers must degrade gracefully."""


@runtime_checkable
class LLMClient(Protocol):
    @property
    def available(self) -> bool:
        """Whether this client can serve requests right now."""
        ...

    @property
    def provider(self) -> str: ...

    def complete(self, request: LLMRequest) -> LLMResponse:
        """Return a structured response or raise LLMError."""
        ...
