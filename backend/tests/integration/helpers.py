"""Assertion helpers shared by the W8 integration tests."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient


def decide(client: TestClient, deal_id: str, **body: Any) -> dict:
    response = client.post(f"/api/deals/{deal_id}/decisions", json={"use_llm": False, **body})
    assert response.status_code in (200, 201), response.text
    return response.json()["decision"]


def recommended(decision: dict) -> str | None:
    return decision["ranking"]["recommended_candidate_id"]


def blocked_ids(decision: dict) -> set[str]:
    return {
        check["candidate_id"]
        for check in decision["checks"]
        if not check["passed"] and check["severity"] == "block"
    }


def evidence_refs(payload: Any) -> list[dict]:
    """Every ``{event_id, quote}`` object anywhere in a JSON payload."""

    found: list[dict] = []
    if isinstance(payload, dict):
        if isinstance(payload.get("event_id"), str) and isinstance(payload.get("quote"), str):
            found.append(payload)
        for value in payload.values():
            found.extend(evidence_refs(value))
    elif isinstance(payload, list):
        for item in payload:
            found.extend(evidence_refs(item))
    return found
