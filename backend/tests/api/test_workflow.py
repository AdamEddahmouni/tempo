"""Workflow tests over the real API: analysis, events, feedback, history."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.contracts import CreateEventResponse, DecisionDiffResponse, FeedbackResponse
from app.domain.intelligence import Decision, DiffKind

NEW_EVENT = {
    "occurred_at": "2026-12-19T09:00:00-05:00",
    "kind": "email_inbound",
    "source": "email:jordan@solara.example",
    "actor": "brand",
    "raw_text": "We can pay $6,500 total if exclusivity drops to 30 days.",
    "metadata": {},
}


def decide(client: TestClient, deal_id: str = "deal_001") -> Decision:
    response = client.post(f"/api/deals/{deal_id}/decisions", json={"use_llm": False})
    assert response.status_code == 200, response.text
    return Decision.model_validate(response.json()["decision"])


def test_latest_decision_is_null_until_analysis(
    client: TestClient, make_deal, persist_bundle, event_factory
) -> None:
    bundle = make_deal("deal_new", [event_factory("deal_new", 0, "Our budget is $2,000.")])
    persist_bundle(bundle)

    detail = client.get("/api/deals/deal_new")
    assert detail.status_code == 200
    assert detail.json()["latest_decision_id"] is None
    assert detail.headers["x-adi-decision-stale"] == "false"

    decision = decide(client, "deal_new")
    again = client.get("/api/deals/deal_new")
    assert again.json()["latest_decision_id"] == decision.id
    assert again.headers["x-adi-decision-stale"] == "false"


def test_read_endpoints_never_create_decisions(seeded_client: TestClient, repository) -> None:
    before = len(repository.list_decisions("deal_001"))
    for path in (
        "/api/deals",
        "/api/deals/deal_001",
        "/api/deals/deal_001/timeline",
        "/api/deals/deal_001/state",
        "/api/deals/deal_001/decisions",
        "/api/decisions/dec_demo_001",
    ):
        assert seeded_client.get(path).status_code == 200
    after = len(repository.list_decisions("deal_001"))
    assert after == before == 1


def test_event_ingestion_updates_state_and_produces_factual_diff(
    seeded_client: TestClient, repository
) -> None:
    first = decide(seeded_client)
    response = seeded_client.post("/api/deals/deal_001/events", json=NEW_EVENT)
    assert response.status_code == 201, response.text
    payload = CreateEventResponse.model_validate(response.json())
    assert payload.diff is not None
    assert payload.diff.change_kind is DiffKind.FACTUAL
    assert payload.diff.previous_decision_id == first.id
    assert payload.diff.new_decision_id != first.id
    assert payload.diff.fact_changes
    assert payload.diff.weights_version_before == payload.diff.weights_version_after

    # Both the previous and the new decision remain retrievable.
    assert seeded_client.get(f"/api/decisions/{first.id}").status_code == 200
    assert seeded_client.get(f"/api/decisions/{payload.diff.new_decision_id}").status_code == 200
    history = seeded_client.get("/api/deals/deal_001/decisions").json()
    assert {first.id, payload.diff.new_decision_id} <= {item["id"] for item in history}

    # State history is preserved with increasing revision numbers.
    revisions = repository.list_state_revisions("deal_001")
    assert len(revisions) >= 3
    assert [item.revision_no for item in revisions] == list(range(1, len(revisions) + 1))


def test_duplicate_event_is_idempotent(seeded_client: TestClient) -> None:
    first = seeded_client.post("/api/deals/deal_001/events", json=NEW_EVENT)
    second = seeded_client.post("/api/deals/deal_001/events", json=NEW_EVENT)
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.headers["x-adi-replayed"] == "true"
    assert first.json()["event"]["id"] == second.json()["event"]["id"]
    events = seeded_client.get("/api/deals/deal_001/timeline").json()["events"]
    assert [event["id"] for event in events].count(first.json()["event"]["id"]) == 1


def test_idempotency_key_reuse_with_different_payload_is_rejected(
    seeded_client: TestClient,
) -> None:
    headers = {"Idempotency-Key": "test-key-1"}
    first = seeded_client.post("/api/deals/deal_001/events", json=NEW_EVENT, headers=headers)
    assert first.status_code == 201
    changed = dict(NEW_EVENT, raw_text="A different message under the same key.")
    second = seeded_client.post("/api/deals/deal_001/events", json=changed, headers=headers)
    assert second.status_code == 409
    assert second.json()["code"] == "idempotency_conflict"


def test_feedback_produces_preference_only_diff(seeded_client: TestClient, repository) -> None:
    decision = decide(seeded_client)
    response = seeded_client.post(
        f"/api/decisions/{decision.id}/feedback",
        json={"verdict": "reject", "reason_code": "too_aggressive", "note": "Softer first."},
    )
    assert response.status_code == 200, response.text
    payload = FeedbackResponse.model_validate(response.json())
    assert payload.diff is not None
    assert payload.diff.change_kind is DiffKind.PREFERENCE
    assert payload.diff.fact_changes == []
    assert payload.diff.state_hash_before == payload.diff.state_hash_after
    assert payload.diff.weights_version_before != payload.diff.weights_version_after
    assert payload.next_decision is not None
    assert payload.preferences.updates
    assert all(update.bounded for update in payload.preferences.updates)
    assert all(
        abs(update.after - update.before) <= 0.05 + 1e-9 for update in payload.preferences.updates
    )

    latest = repository.latest_preference_snapshot()
    assert latest.version == payload.preferences.version
    assert latest.weights == payload.preferences.weights

    # The human disposition is recorded as simulated, never as a real send.
    actions = repository.list_actions("deal_001")
    assert [action.status for action in actions] == ["rejected"]
    assert actions[0].approved_at is None

    diff = seeded_client.get(f"/api/decisions/{payload.next_decision.id}/diff")
    assert diff.status_code == 200
    assert DecisionDiffResponse.model_validate(diff.json()).diff.change_kind is DiffKind.PREFERENCE


def test_approval_is_recorded_as_simulated(seeded_client: TestClient, repository) -> None:
    decision = decide(seeded_client)
    response = seeded_client.post(
        f"/api/decisions/{decision.id}/feedback",
        json={
            "verdict": "approve",
            "reason_code": "other",
            "note": "Looks right.",
            "creator_consent_confirmed": True,
        },
    )
    assert response.status_code == 200
    payload = FeedbackResponse.model_validate(response.json())
    assert payload.next_decision is None
    assert payload.diff is None
    updated = seeded_client.get(f"/api/decisions/{decision.id}").json()["decision"]
    assert updated["status"] == "approved"
    actions = repository.list_actions("deal_001")
    assert [action.status for action in actions] == ["approved_simulated"]
    assert actions[0].approved_at is not None
    assert actions[0].params["simulated"] is True


def test_duplicate_feedback_is_idempotent(seeded_client: TestClient) -> None:
    decision = decide(seeded_client)
    body = {"verdict": "reject", "reason_code": "too_passive", "note": "Push harder."}
    first = seeded_client.post(f"/api/decisions/{decision.id}/feedback", json=body)
    second = seeded_client.post(f"/api/decisions/{decision.id}/feedback", json=body)
    assert first.status_code == second.status_code == 200
    assert second.headers["x-adi-replayed"] == "true"
    assert first.json()["feedback"]["id"] == second.json()["feedback"]["id"]
    assert first.json()["preferences"]["version"] == second.json()["preferences"]["version"]
    stored = seeded_client.get(f"/api/decisions/{decision.id}/feedback").json()
    assert len(stored) == 1


def test_repeated_decision_without_change_is_a_noop(
    seeded_client: TestClient,
) -> None:
    first = decide(seeded_client)
    second = decide(seeded_client)
    diff_response = seeded_client.get(f"/api/decisions/{second.id}/diff")
    assert diff_response.status_code == 200
    diff = DecisionDiffResponse.model_validate(diff_response.json()).diff
    assert diff.change_kind is DiffKind.NOOP
    assert diff.previous_decision_id == first.id
    assert diff.fact_changes == []


def test_newer_state_without_analysis_is_marked_stale(
    seeded_client: TestClient, database, repository
) -> None:
    decision = decide(seeded_client)
    with database.transaction() as connection:
        from app.store.repository import Repository

        repo = Repository(connection)
        latest = repo.latest_state_revision("deal_001")
        changed = latest.state.model_copy(update={"value_cents": 123_456, "state_hash": None})
        repo.insert_state_revision(deal_id="deal_001", state=changed, trigger="test_only")

    detail = seeded_client.get("/api/deals/deal_001")
    assert detail.status_code == 200
    assert detail.headers["x-adi-decision-stale"] == "true"
    assert detail.json()["latest_decision_id"] == decision.id
    # The stale decision is still fully readable.
    assert seeded_client.get(f"/api/decisions/{decision.id}").status_code == 200
    assert len(repository.list_decisions("deal_001")) == 2
