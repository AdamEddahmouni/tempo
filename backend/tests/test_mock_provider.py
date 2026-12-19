"""Mock provider behavior: deterministic, offline, never a hard dependency."""

from __future__ import annotations

from app.interfaces.llm import LLMMessage, LLMRequest, LLMRole
from app.providers.mock import MockLLMClient


def make_request(role: LLMRole) -> LLMRequest:
    return LLMRequest(role=role, messages=[LLMMessage(role="user", content="test input")])


def test_default_payloads_are_safe_for_every_role() -> None:
    client = MockLLMClient()
    assert client.available is True
    assert client.provider
    for role in LLMRole:
        response = client.complete(make_request(role))
        assert response.parsed is not None
        assert response.provider == client.provider
    assert len(client.calls) == len(list(LLMRole))


def test_queued_payloads_come_first_then_defaults() -> None:
    queued = {"hypotheses": [], "insufficient_evidence": False}
    client = MockLLMClient(responses={LLMRole.DIAGNOSE: [queued]})
    first = client.complete(make_request(LLMRole.DIAGNOSE))
    second = client.complete(make_request(LLMRole.DIAGNOSE))
    assert first.parsed == queued
    assert second.parsed == {"hypotheses": [], "insufficient_evidence": True}


def test_mock_is_deterministic_across_instances() -> None:
    request = make_request(LLMRole.EXPLAIN)
    assert MockLLMClient().complete(request).parsed == MockLLMClient().complete(request).parsed
