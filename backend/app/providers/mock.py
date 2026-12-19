"""Deterministic mock model provider for tests and offline development."""

from __future__ import annotations

from collections import defaultdict, deque

from app.config import LLM_PROVIDER
from app.domain.base import JsonValue
from app.interfaces.llm import LLMRequest, LLMResponse, LLMRole, LLMUsage

_DEFAULT_PAYLOADS: dict[LLMRole, dict[str, JsonValue]] = {
    LLMRole.EXTRACT_CLAIMS: {"claims": []},
    LLMRole.DIAGNOSE: {"hypotheses": [], "insufficient_evidence": True},
    LLMRole.PROPOSE_ACTIONS: {"actions": []},
    LLMRole.EXPLAIN: {"summary": "Insufficient evidence for an explanation."},
}


class MockLLMClient:
    """Returns queued payloads per role, then a safe deterministic default.

    It is intentionally boring: the same request always produces the same
    parsed output, so engine tests never depend on a live model.
    """

    def __init__(
        self,
        responses: dict[LLMRole, list[dict[str, JsonValue]]] | None = None,
        model: str = "mock-structured-1",
    ) -> None:
        self._model = model
        self._queues: dict[LLMRole, deque[dict[str, JsonValue]]] = defaultdict(deque)
        for role, payloads in (responses or {}).items():
            self._queues[role].extend(payloads)
        self.calls: list[LLMRequest] = []

    @property
    def available(self) -> bool:
        return True

    @property
    def provider(self) -> str:
        return LLM_PROVIDER

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.calls.append(request)
        queue = self._queues[request.role]
        parsed = queue.popleft() if queue else dict(_DEFAULT_PAYLOADS[request.role])
        return LLMResponse(
            text="",
            parsed=parsed,
            model=self._model,
            provider=self.provider,
            latency_ms=0,
            usage=LLMUsage(prompt_tokens=0, completion_tokens=0, cost_usd=0.0),
        )
