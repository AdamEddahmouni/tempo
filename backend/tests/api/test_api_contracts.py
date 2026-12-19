"""API contract tests: payloads validate against the W0 models and errors are stable."""

from __future__ import annotations

from dataclasses import replace

from fastapi.testclient import TestClient

from app.api import contracts as api
from app.domain.context import DealState
from app.domain.intelligence import Decision, DecisionFeedback, PreferenceSnapshot
from app.main import create_app
from app.settings import Settings


def test_health_is_liveness_only(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_checks_database(client: TestClient) -> None:
    response = client.get("/api/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["schema_version"] == 1
    assert body["checks"]["foreign_keys"] == "on"


def test_meta_discloses_modes_and_capabilities(client: TestClient) -> None:
    response = client.get("/api/meta")
    assert response.status_code == 200
    body = response.json()
    assert body["api_version"] == "v1"
    assert body["schema_version"] == 1
    # In this worktree W1/W2 and Adaption are not integrated: the API must say so.
    assert body["engine"]["mock_mode"] is True
    assert body["provider"]["mock_mode"] is True
    assert body["engine"]["degraded_reasons"]
    assert body["capabilities"]["real_outbound_actions"] is False
    assert body["capabilities"]["authentication"] is False
    assert "API_KEY" not in response.text
    assert "api_key" not in response.text


def test_operations_queue_matches_contract(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/deals")
    assert response.status_code == 200
    payload = api.OperationsQueueResponse.model_validate(response.json())
    assert len(payload.deals) == 1
    assert payload.deals[0].id == "deal_001"
    assert response.headers["x-total-count"] == "1"


def test_queue_pagination_and_filters(seeded_client: TestClient) -> None:
    first = seeded_client.get("/api/deals", params={"limit": 1, "offset": 0})
    second = seeded_client.get("/api/deals", params={"limit": 1, "offset": 1})
    assert first.status_code == second.status_code == 200
    assert first.headers["x-total-count"] == "1"
    assert second.json()["deals"] == []
    filtered = seeded_client.get("/api/deals", params={"stage": "contract"})
    assert filtered.status_code == 200
    assert filtered.json()["deals"] == []
    invalid = seeded_client.get("/api/deals", params={"stage": "not-a-stage"})
    assert invalid.status_code == 422
    assert invalid.json()["code"] == "validation_error"


def test_deal_detail_matches_contract_and_exposes_latest_decision(
    seeded_client: TestClient,
) -> None:
    response = seeded_client.get("/api/deals/deal_001")
    assert response.status_code == 200
    detail = api.DealDetailResponse.model_validate(response.json())
    assert detail.deal.id == "deal_001"
    assert detail.latest_decision_id == "dec_demo_001"
    assert detail.state.deal_id == "deal_001"
    # The fixture decision has a null state hash, so staleness cannot be proven.
    assert response.headers["x-adi-decision-stale"] == "unknown"


def test_timeline_matches_contract(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/deals/deal_001/timeline")
    assert response.status_code == 200
    timeline = api.TimelineResponse.model_validate(response.json())
    assert [event.id for event in timeline.events][:2] == ["evt_001", "evt_002"]
    assert timeline.claims
    assert all(claim.deal_id == "deal_001" for claim in timeline.claims)


def test_state_matches_contract(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/deals/deal_001/state")
    assert response.status_code == 200
    state = DealState.model_validate(response.json())
    assert state.deal_id == "deal_001"
    assert state.conflicts


def test_decision_and_history_match_contracts(seeded_client: TestClient) -> None:
    single = seeded_client.get("/api/decisions/dec_demo_001")
    assert single.status_code == 200
    decision = api.DecisionResponse.model_validate(single.json()).decision
    assert isinstance(decision, Decision)

    history = seeded_client.get("/api/deals/deal_001/decisions")
    assert history.status_code == 200
    decisions = [Decision.model_validate(item) for item in history.json()]
    assert [item.id for item in decisions] == ["dec_demo_001"]


def test_preferences_and_policies_match_contracts(seeded_client: TestClient) -> None:
    preferences = seeded_client.get("/api/preferences")
    assert preferences.status_code == 200
    snapshot = api.PreferenceResponse.model_validate(preferences.json()).snapshot
    assert isinstance(snapshot, PreferenceSnapshot)
    assert snapshot.version == "weights_v2"

    policies = seeded_client.get("/api/policies")
    assert policies.status_code == 200
    assert api.PolicyListResponse.model_validate(policies.json()).policies == []


def test_eval_summary_is_honestly_empty_without_w4_data(seeded_client: TestClient) -> None:
    response = seeded_client.get("/api/eval/summary")
    assert response.status_code == 200
    assert api.EvalSummaryResponse.model_validate(response.json()).report is None
    assert response.headers["x-adi-eval-source"] == "unavailable"


def test_missing_resources_return_structured_404(seeded_client: TestClient) -> None:
    for path, code in (
        ("/api/deals/deal_missing", "deal_not_found"),
        ("/api/decisions/dec_missing", "decision_not_found"),
        ("/api/decisions/dec_demo_001/diff", "diff_not_found"),
    ):
        response = seeded_client.get(path)
        assert response.status_code == 404, path
        error = api.ErrorResponse.model_validate(response.json())
        assert error.code == code


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/api/nope")
    assert response.status_code == 404
    error = api.ErrorResponse.model_validate(response.json())
    assert error.code == "not_found"


def test_invalid_body_returns_validation_envelope(seeded_client: TestClient) -> None:
    response = seeded_client.post("/api/deals/deal_001/events", json={})
    assert response.status_code == 422
    error = api.ErrorResponse.model_validate(response.json())
    assert error.code == "validation_error"
    assert error.details["errors"]


def test_naive_timestamp_is_rejected(seeded_client: TestClient) -> None:
    response = seeded_client.post(
        "/api/deals/deal_001/events",
        json={
            "occurred_at": "2026-12-18T20:00:00",
            "kind": "email_inbound",
            "source": "email:jordan@solara.example",
            "raw_text": "Hello",
        },
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_request_size_limit_returns_413(settings: Settings) -> None:
    limited = replace(settings, max_request_bytes=100)
    with TestClient(create_app(limited), raise_server_exceptions=False) as client:
        response = client.post(
            "/api/deals/deal_001/events",
            content=b"x" * 500,
            headers={"content-type": "application/json"},
        )
    assert response.status_code == 413
    assert response.json()["code"] == "payload_too_large"


def test_feedback_contract_round_trip(seeded_client: TestClient) -> None:
    decision = seeded_client.post("/api/deals/deal_001/decisions", json={"use_llm": False}).json()[
        "decision"
    ]
    response = seeded_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={"verdict": "reject", "reason_code": "too_aggressive", "note": "Softer first."},
    )
    assert response.status_code == 200
    payload = api.FeedbackResponse.model_validate(response.json())
    assert isinstance(payload.feedback, DecisionFeedback)
    assert payload.preferences.updates
    assert payload.next_decision is not None
    assert payload.diff is not None

    stored = seeded_client.get(f"/api/decisions/{decision['id']}/feedback")
    assert stored.status_code == 200
    assert [item["id"] for item in stored.json()] == [payload.feedback.id]
