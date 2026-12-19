"""W5-R1 remediation regression tests for AUD-001, AUD-003, AUD-005, AUD-009, and AUD-012.

Every test exercises the real HTTP API, SQLite persistence, and real integrated W1+W2
engine (with TEMPO_INFERENCE_MODE=rules_only; zero paid calls, zero held-out data).
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.contracts import ErrorResponse, FeedbackResponse
from app.integration.showcase import ShowcaseSeed, event_request_payload, seed_showcase
from app.main import create_app
from app.settings import ENGINE_INTEGRATED, Settings
from app.store.database import Database
from app.store.repository import Repository

SHOWCASE_DIR = Path(__file__).resolve().parents[3] / "data" / "eval" / "seeds" / "showcase"


@pytest.fixture()
def showcase_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Settings, ShowcaseSeed]:
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    db_path = tmp_path / "remediation.db"
    settings = replace(
        Settings.from_env(),
        db_path=db_path,
        environment="test",
        engine=ENGINE_INTEGRATED,
        inference_mode="rules_only",
        llm_provider="mock",
    )
    database = Database(settings.db_path, busy_timeout_ms=settings.busy_timeout_ms)
    database.initialize()
    with database.transaction() as connection:
        seed = seed_showcase(Repository(connection), SHOWCASE_DIR)
    return settings, seed


@pytest.fixture()
def integrated_client(showcase_env: tuple[Settings, ShowcaseSeed]):
    settings, _seed = showcase_env
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        yield client


def _decide(client: TestClient, deal_id: str) -> dict:
    resp = client.post(f"/api/deals/{deal_id}/decisions", json={"use_llm": False})
    assert resp.status_code == 200, resp.text
    return resp.json()["decision"]


def _db_repo(settings: Settings) -> Database:
    return Database(settings.db_path)


# ---------------------------------------------------------------------------
# P0: AUD-001 — Hard-policy bypass remediation
# ---------------------------------------------------------------------------


def test_aud001_below_floor_accept_edit_is_rejected_atomically(
    integrated_client: TestClient, showcase_env: tuple[Settings, ShowcaseSeed]
) -> None:
    """Independent audit reproduction: $950 acceptance against $3,800 floor on deal_show_006."""
    settings, _ = showcase_env
    decision = _decide(integrated_client, "deal_show_006")
    db = _db_repo(settings)

    with db.connection() as conn:
        repo = Repository(conn)
        revs_before = len(repo.list_state_revisions("deal_show_006"))
        decisions_before = len(repo.list_decisions("deal_show_006"))

    bypass_candidate = {
        "id": "act_bypass_accept_low",
        "type": "accept_terms",
        "target_party": "brand",
        "params": {
            "base_fee_cents": 95_000,
            "value_cents": 95_000,
            "execution": "simulated_proposal_only",
        },
        "description": "Accept the brand's $950 offer.",
        "expected_effect": "Closes deal below creator rate floor.",
        "effort": "low",
        "source": "library",
        "approval_tier": "tier_c_commercial_legal",
        "requires_creator_consent": False,  # Client attempts to spoof consent flag
        "evidence": [],
    }
    resp = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={
            "verdict": "edit",
            "reason_code": "other",
            "note": "Attempting to accept $950 against $3,800 floor.",
            "edited_action": bypass_candidate,
            "creator_consent_confirmed": True,
        },
    )
    assert resp.status_code == 422, resp.text
    err = ErrorResponse.model_validate(resp.json())
    assert err.code == "policy_violation"
    violated_ids = {item["policy_id"] for item in err.details["violations"]}
    assert "policy_rate_floor" in violated_ids
    assert "policy_creator_consent_required" in violated_ids

    # Atomicity: zero mutations to decisions, feedback, actions, preferences, or state revisions.
    with db.connection() as conn:
        repo = Repository(conn)
        assert repo.get_decision(decision["id"]).status.value == "proposed"
        assert repo.list_feedback(decision["id"]) == []
        assert repo.list_actions("deal_show_006") == []
        assert repo.latest_preference_snapshot() is None
        assert len(repo.list_state_revisions("deal_show_006")) == revs_before
        assert len(repo.list_decisions("deal_show_006")) == decisions_before


def test_aud001_post_validation_candidate_tampering_is_blocked(
    integrated_client: TestClient,
) -> None:
    """Altering an already-validated candidate cannot bypass floor, tier, consent, or simulation."""
    decision = _decide(integrated_client, "deal_show_006")
    recommended_id = decision["ranking"]["recommended_candidate_id"]
    valid_candidate = next(c for c in decision["candidates"] if c["id"] == recommended_id)

    # 1. Lowering base_fee_cents below the $3,800 floor on an existing candidate.
    lowered = json.loads(json.dumps(valid_candidate))
    lowered["params"]["base_fee_cents"] = 95_000
    lowered["params"]["total_value_cents"] = 95_000
    r1 = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={
            "verdict": "edit",
            "reason_code": "other",
            "edited_action": lowered,
            "creator_consent_confirmed": True,
        },
    )
    assert r1.status_code == 422
    assert r1.json()["code"] == "policy_violation"

    # 2. Injecting execution / policy override params.
    send_now = json.loads(json.dumps(valid_candidate))
    send_now["params"]["send_now"] = True
    r2 = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={
            "verdict": "edit",
            "reason_code": "other",
            "edited_action": send_now,
            "creator_consent_confirmed": True,
        },
    )
    assert r2.status_code == 422
    assert r2.json()["code"] == "policy_violation"

    # 3. Stripping simulated_proposal_only marker.
    stripped = json.loads(json.dumps(valid_candidate))
    stripped["params"].pop("execution", None)
    r3 = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={
            "verdict": "edit",
            "reason_code": "other",
            "edited_action": stripped,
            "creator_consent_confirmed": True,
        },
    )
    assert r3.status_code == 422
    assert r3.json()["code"] == "policy_violation"

    # 4. Downgrading approval_tier on a commercial action.
    downgraded = json.loads(json.dumps(valid_candidate))
    downgraded["approval_tier"] = "tier_a_internal"
    r4 = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={
            "verdict": "edit",
            "reason_code": "other",
            "edited_action": downgraded,
            "creator_consent_confirmed": True,
        },
    )
    assert r4.status_code == 422
    assert r4.json()["code"] == "policy_violation"

    # 5. Flipping requires_creator_consent=False without server-side attestation.
    decision_001 = _decide(integrated_client, "deal_show_001")
    rec_001 = next(
        c
        for c in decision_001["candidates"]
        if c["id"] == decision_001["ranking"]["recommended_candidate_id"]
    )
    assert rec_001["requires_creator_consent"] is True
    spoofed_consent = json.loads(json.dumps(rec_001))
    spoofed_consent["requires_creator_consent"] = False
    r5 = integrated_client.post(
        f"/api/decisions/{decision_001['id']}/feedback",
        json={
            "verdict": "edit",
            "reason_code": "other",
            "edited_action": spoofed_consent,
        },
    )
    assert r5.status_code == 422
    assert r5.json()["code"] == "creator_consent_required"


def test_aud001_valid_edit_persists_as_simulated_and_finalizes_without_loop(
    integrated_client: TestClient, showcase_env: tuple[Settings, ShowcaseSeed]
) -> None:
    """Valid draft edit on an admissible candidate succeeds cleanly and stays simulated."""
    settings, _ = showcase_env
    decision = _decide(integrated_client, "deal_show_001")
    rec_id = decision["ranking"]["recommended_candidate_id"]
    edited = json.loads(json.dumps(next(c for c in decision["candidates"] if c["id"] == rec_id)))
    edited["params"]["draft_message"] = "Updated draft wording keeping all compliant terms intact."

    resp = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={
            "verdict": "edit",
            "reason_code": "other",
            "note": "Polished draft message.",
            "edited_action": edited,
            "creator_consent_confirmed": True,
        },
    )
    assert resp.status_code == 200, resp.text
    payload = FeedbackResponse.model_validate(resp.json())
    assert payload.next_decision is None
    assert payload.diff is None

    updated = integrated_client.get(f"/api/decisions/{decision['id']}").json()["decision"]
    assert updated["status"] == "edited"
    with _db_repo(settings).connection() as conn:
        actions = Repository(conn).list_actions("deal_show_001")
        assert len(actions) == 1
        assert actions[0].status == "edited_simulated"
        assert actions[0].params["simulated"] is True
        assert actions[0].params["execution"] == "simulated_proposal_only"
        assert actions[0].params["executed"] is False


def test_aud001_double_engine_also_blocks_below_floor_accept_edit(
    seeded_client: TestClient,
) -> None:
    """RulesOnlyEngineDouble enforces rate-floor and execution blocks on edit too."""
    decision = seeded_client.post("/api/deals/deal_001/decisions", json={"use_llm": False}).json()[
        "decision"
    ]
    bad = {
        "id": "act_double_low",
        "type": "accept_terms",
        "target_party": "brand",
        "params": {"base_fee_cents": 50_000, "compensation_cents": 10_000},
        "description": "Accept below floor.",
        "expected_effect": "Closes low.",
        "effort": "low",
        "source": "library",
        "approval_tier": "tier_c_commercial_legal",
        "requires_creator_consent": False,
        "evidence": [],
    }
    resp = seeded_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={
            "verdict": "edit",
            "reason_code": "other",
            "edited_action": bad,
            "creator_consent_confirmed": True,
        },
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "policy_violation"


# ---------------------------------------------------------------------------
# P1: AUD-003 — Approval lifecycle, staleness, consent, and immutability
# ---------------------------------------------------------------------------


def test_aud003_approval_reaches_terminal_approved_state_and_blocks_reapproval(
    integrated_client: TestClient, showcase_env: tuple[Settings, ShowcaseSeed]
) -> None:
    settings, _ = showcase_env
    decision = _decide(integrated_client, "deal_show_001")
    db = _db_repo(settings)

    with db.connection() as conn:
        raw_json_before = conn.execute(
            "SELECT decision_json FROM decisions WHERE id = ?", (decision["id"],)
        ).fetchone()[0]

    # Without creator consent attestation -> rejected 422.
    no_consent = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={"verdict": "approve", "reason_code": "other", "note": "Approve without consent"},
    )
    assert no_consent.status_code == 422
    assert no_consent.json()["code"] == "creator_consent_required"
    assert integrated_client.get(f"/api/decisions/{decision['id']}").json()["decision"]["status"] == "proposed"

    # With creator consent attestation -> terminal approved state, no duplicate proposed decision.
    approve_body = {
        "verdict": "approve",
        "reason_code": "other",
        "note": "Creator signed off on usage menu.",
        "creator_consent_confirmed": True,
    }
    approved = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json=approve_body,
        headers={"Idempotency-Key": "approve-1"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.headers["x-adi-decision-status"] == "approved"
    payload = FeedbackResponse.model_validate(approved.json())
    assert payload.next_decision is None
    assert payload.diff is None

    fetched = integrated_client.get(f"/api/decisions/{decision['id']}").json()["decision"]
    assert fetched["status"] == "approved"
    history = integrated_client.get("/api/deals/deal_show_001/decisions").json()
    assert [item["id"] for item in history] == [decision["id"]]

    # Historical decision_json payload remains byte-for-byte immutable.
    with db.connection() as conn:
        raw_json_after = conn.execute(
            "SELECT decision_json FROM decisions WHERE id = ?", (decision["id"],)
        ).fetchone()[0]
        assert raw_json_after == raw_json_before

    # Exact idempotent replay returns 200 + X-ADI-Replayed: true.
    replay = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json=approve_body,
        headers={"Idempotency-Key": "approve-1"},
    )
    assert replay.status_code == 200
    assert replay.headers["x-adi-replayed"] == "true"

    # Non-idempotent second approval attempt is rejected with 409.
    second = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json=approve_body,
        headers={"Idempotency-Key": "approve-2"},
    )
    assert second.status_code == 409
    assert second.json()["code"] == "decision_already_finalized"


def test_aud003_non_consent_action_approves_without_consent_flag(
    integrated_client: TestClient,
) -> None:
    """deal_show_005 recommends request_clarification (requires_creator_consent=False)."""
    decision = _decide(integrated_client, "deal_show_005")
    rec = next(
        c for c in decision["candidates"] if c["id"] == decision["ranking"]["recommended_candidate_id"]
    )
    assert rec["requires_creator_consent"] is False

    resp = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={"verdict": "approve", "reason_code": "other", "note": "Send clarification."},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["next_decision"] is None
    assert integrated_client.get(f"/api/decisions/{decision['id']}").json()["decision"]["status"] == "approved"


def test_aud003_stale_decisions_cannot_be_approved_after_event_or_policy_change(
    showcase_env: tuple[Settings, ShowcaseSeed],
) -> None:
    settings, seed = showcase_env
    quiet_settings = replace(settings, reanalyze_on_event=False)
    with TestClient(create_app(quiet_settings), raise_server_exceptions=False) as client:
        # Case 1: New event arrives without reanalysis -> state hash changed -> 409 decision_stale.
        dec_event = _decide(client, "deal_show_003")
        held = seed.held_back["deal_show_003"][0]
        ev = client.post("/api/deals/deal_show_003/events", json=event_request_payload(held))
        assert ev.status_code == 201
        stale_by_event = client.post(
            f"/api/decisions/{dec_event['id']}/feedback",
            json={
                "verdict": "approve",
                "reason_code": "other",
                "creator_consent_confirmed": True,
            },
        )
        assert stale_by_event.status_code == 409
        assert stale_by_event.json()["code"] == "decision_stale"
        assert stale_by_event.json()["details"]["reason"] == "state_changed"

        # Case 2: Policy tightened after decision -> policy version changed -> 409 decision_stale.
        dec_pol = _decide(client, "deal_show_001")
        pol = client.put(
            "/api/policies",
            json={
                "policy": {
                    "id": "pol_stale_check",
                    "scope": "deal",
                    "scope_id": "deal_show_001",
                    "rule_key": "policy_rate_floor",
                    "params": {"minimum_cents": 350_000},
                    "severity": "block",
                    "enabled": True,
                }
            },
        )
        assert pol.status_code == 200
        stale_by_policy = client.post(
            f"/api/decisions/{dec_pol['id']}/feedback",
            json={
                "verdict": "approve",
                "reason_code": "other",
                "creator_consent_confirmed": True,
            },
        )
        assert stale_by_policy.status_code == 409
        assert stale_by_policy.json()["code"] == "decision_stale"
        assert stale_by_policy.json()["details"]["reason"] == "policy_changed"

        # Case 3: Decision superseded by newer decision -> 409.
        dec_old = _decide(client, "deal_show_005")
        dec_new = _decide(client, "deal_show_005")
        assert dec_new["id"] != dec_old["id"]
        assert client.get(f"/api/decisions/{dec_old['id']}").json()["decision"]["status"] == "superseded"
        superseded = client.post(
            f"/api/decisions/{dec_old['id']}/feedback",
            json={"verdict": "approve", "reason_code": "other"},
        )
        assert superseded.status_code == 409
        assert superseded.json()["code"] == "decision_already_finalized"


# ---------------------------------------------------------------------------
# P1: AUD-005 — HTTP transport of preference_changed direction and scope
# ---------------------------------------------------------------------------


def test_aud005_preference_changed_direction_and_creator_scope_isolation(
    showcase_env: tuple[Settings, ShowcaseSeed],
) -> None:
    settings, _ = showcase_env
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        d1 = _decide(client, "deal_show_001")
        deal1 = client.get("/api/deals/deal_show_001").json()["deal"]
        creator1_id = deal1["creator_id"]
        deal2 = client.get("/api/deals/deal_show_002").json()["deal"]
        creator2_id = deal2["creator_id"]
        assert creator1_id != creator2_id

        # 1. Mismatched creator scope_id is rejected rather than mutating manager_default.
        bad_scope = client.post(
            f"/api/decisions/{d1['id']}/feedback",
            json={
                "verdict": "reject",
                "reason_code": "preference_changed",
                "scope": "creator",
                "scope_id": creator2_id,
                "preference_direction": {
                    "prefer": "relationship_risk",
                    "over": "revenue_impact",
                },
            },
        )
        assert bad_scope.status_code == 422
        assert bad_scope.json()["code"] == "invalid_preference_scope"
        assert client.get("/api/preferences").json()["snapshot"]["version"] == "weights_v1"

        # 2. Creator-scoped preference_changed (with scope_id resolved from deal) moves creator weights only.
        resp = client.post(
            f"/api/decisions/{d1['id']}/feedback",
            json={
                "verdict": "reject",
                "reason_code": "preference_changed",
                "note": "Prefer relationship safety over revenue for this creator.",
                "scope": "creator",
                "preference_direction": {
                    "prefer": "relationship_risk",
                    "over": "revenue_impact",
                },
            },
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["preferences"]["version"] == "weights_v2"
        updates = body["preferences"]["updates"]
        assert updates and all(u["scope"] == "creator" and u["scope_id"] == creator1_id for u in updates)
        moved = {u["key"]: (u["before"], u["after"]) for u in updates}
        assert moved["relationship_risk"] == (0.15, 0.18)
        assert moved["revenue_impact"] == (0.20, 0.17)
        assert body["diff"]["change_kind"] == "preference"

        # Global manager_default stays untouched at weights_v1.
        global_prefs = client.get("/api/preferences").json()["snapshot"]
        assert global_prefs["version"] == "weights_v1"
        assert global_prefs["weights"]["relationship_risk"] == 0.15

        # Scoped lookup for creator1 / deal_show_001 sees weights_v2; creator2 sees weights_v1.
        c1_prefs = client.get("/api/preferences", params={"creator_id": creator1_id}).json()["snapshot"]
        c2_prefs = client.get("/api/preferences", params={"creator_id": creator2_id}).json()["snapshot"]
        assert c1_prefs["version"] == "weights_v2"
        assert c2_prefs["version"] == "weights_v1"

        # Unrelated creator's decision is NOT affected by creator1's preference update.
        d2 = _decide(client, "deal_show_002")
        assert d2["weights_version"] == "weights_v1"

    # 3. Scope isolation survives an application restart (no bleed into manager_default).
    with TestClient(create_app(settings), raise_server_exceptions=False) as restarted:
        assert restarted.get("/api/preferences").json()["snapshot"]["version"] == "weights_v1"
        assert (
            restarted.get("/api/preferences", params={"deal_id": "deal_show_001"}).json()[
                "snapshot"
            ]["version"]
            == "weights_v2"
        )
        assert _decide(restarted, "deal_show_002")["weights_version"] == "weights_v1"
        assert _decide(restarted, "deal_show_001")["weights_version"] == "weights_v2"


def test_aud005_weight_deltas_transport_works_over_http(
    integrated_client: TestClient,
) -> None:
    d = _decide(integrated_client, "deal_show_004")
    resp = integrated_client.post(
        f"/api/decisions/{d['id']}/feedback",
        json={
            "verdict": "reject",
            "reason_code": "preference_changed",
            "preference_direction": {
                "weight_deltas": {"expected_progress": 0.04, "revenue_impact": -0.04}
            },
        },
    )
    assert resp.status_code == 200, resp.text
    prefs = resp.json()["preferences"]
    assert prefs["version"] == "weights_v2"
    assert prefs["weights"]["expected_progress"] == pytest.approx(0.34, abs=1e-6)
    assert prefs["weights"]["revenue_impact"] == pytest.approx(0.16, abs=1e-6)


# ---------------------------------------------------------------------------
# P1: AUD-009 — Transaction, rollback, concurrency, and idempotency integrity
# ---------------------------------------------------------------------------


def test_aud009_db_rollback_reverts_in_memory_preferences_atomically(
    showcase_env: tuple[Settings, ShowcaseSeed], monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, _ = showcase_env
    app = create_app(settings)
    with TestClient(app, raise_server_exceptions=False) as client:
        engine = app.state.services.engine_runtime.engine
        # PreferenceManager must carry a real synchronization lock.
        lock_types = (type(threading.Lock()), type(threading.RLock()))
        assert any(isinstance(v, lock_types) for v in vars(engine.actions.preferences).values())

        decision = _decide(client, "deal_show_004")
        original_insert = Repository.insert_preference_snapshot

        def fail_snapshot(self, snapshot):
            raise sqlite3.OperationalError("simulated disk full during snapshot write")

        monkeypatch.setattr(Repository, "insert_preference_snapshot", fail_snapshot)
        failed = client.post(
            f"/api/decisions/{decision['id']}/feedback",
            json={"verdict": "reject", "reason_code": "too_passive", "note": "push"},
        )
        assert failed.status_code == 500
        assert failed.json()["code"] == "database_error"

        # Zero divergence: in-memory engine AND SQLite are both still at weights_v1.
        assert engine.effective_preferences().version == "weights_v1"
        with _db_repo(settings).connection() as conn:
            repo = Repository(conn)
            assert repo.latest_preference_snapshot() is None
            assert repo.list_feedback(decision["id"]) == []
            assert repo.get_decision(decision["id"]).status.value == "proposed"

        # After storage recovers, retrying succeeds cleanly at weights_v2.
        monkeypatch.setattr(Repository, "insert_preference_snapshot", original_insert)
        recovered = client.post(
            f"/api/decisions/{decision['id']}/feedback",
            json={"verdict": "reject", "reason_code": "too_passive", "note": "push"},
        )
        assert recovered.status_code == 200, recovered.text
        assert recovered.json()["preferences"]["version"] == "weights_v2"
        assert engine.effective_preferences().version == "weights_v2"


def test_aud009_reanalyze_off_completes_idempotency_without_duplicate_revisions(
    showcase_env: tuple[Settings, ShowcaseSeed],
) -> None:
    settings, seed = showcase_env
    quiet_settings = replace(settings, reanalyze_on_event=False)
    with TestClient(create_app(quiet_settings), raise_server_exceptions=False) as client:
        _decide(client, "deal_show_003")
        payload = event_request_payload(seed.held_back["deal_show_003"][0])
        headers = {"Idempotency-Key": "quiet-event-key-1"}

        first = client.post("/api/deals/deal_show_003/events", json=payload, headers=headers)
        second = client.post("/api/deals/deal_show_003/events", json=payload, headers=headers)
        assert first.status_code == 201
        assert second.status_code == 200
        assert second.headers["x-adi-replayed"] == "true"
        assert first.json()["event"]["id"] == second.json()["event"]["id"]

        with _db_repo(quiet_settings).connection() as conn:
            revs = Repository(conn).list_state_revisions("deal_show_003")
            unanalyzed = [r for r in revs if r.trigger == "event_unanalyzed"]
            assert len(unanalyzed) == 1

        # Reusing the same key with a different payload still returns 409 conflict.
        conflict = client.post(
            "/api/deals/deal_show_003/events",
            json={**payload, "raw_text": "Different text under the same idempotency key."},
            headers=headers,
        )
        assert conflict.status_code == 409
        assert conflict.json()["code"] == "idempotency_conflict"


def test_aud009_concurrent_duplicate_feedback_and_event_retries_are_safe(
    showcase_env: tuple[Settings, ShowcaseSeed],
) -> None:
    settings, seed = showcase_env
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        decision = _decide(client, "deal_show_004")
        fb_body = {"verdict": "reject", "reason_code": "too_passive", "note": "Concurrent retry"}
        fb_headers = {"Idempotency-Key": "concurrent-fb-key"}

        def send_fb(_i: int):
            return client.post(
                f"/api/decisions/{decision['id']}/feedback",
                json=fb_body,
                headers=fb_headers,
            )

        with ThreadPoolExecutor(max_workers=6) as pool:
            fb_responses = list(pool.map(send_fb, range(6)))

        assert all(r.status_code == 200 for r in fb_responses)
        fb_ids = {r.json()["feedback"]["id"] for r in fb_responses}
        assert len(fb_ids) == 1
        assert sum(1 for r in fb_responses if r.headers.get("x-adi-replayed") == "true") == 5

        with _db_repo(settings).connection() as conn:
            repo = Repository(conn)
            assert len(repo.list_feedback(decision["id"])) == 1
            assert len(repo.list_actions("deal_show_004")) == 1
            assert repo.latest_preference_snapshot().version == "weights_v2"

        # Concurrent duplicate event retries.
        ev_payload = event_request_payload(seed.held_back["deal_show_003"][0])
        ev_headers = {"Idempotency-Key": "concurrent-ev-key"}

        def send_ev(_i: int):
            return client.post(
                "/api/deals/deal_show_003/events",
                json=ev_payload,
                headers=ev_headers,
            )

        with ThreadPoolExecutor(max_workers=6) as pool:
            ev_responses = list(pool.map(send_ev, range(6)))

        assert all(r.status_code in (200, 201) for r in ev_responses)
        ev_ids = {r.json()["event"]["id"] for r in ev_responses}
        assert len(ev_ids) == 1
        assert sum(1 for r in ev_responses if r.headers.get("x-adi-replayed") == "true") == 5


def test_aud009_engine_failure_during_feedback_leaves_db_and_memory_clean(
    showcase_env: tuple[Settings, ShowcaseSeed], monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, _ = showcase_env
    app = create_app(settings)
    with TestClient(app, raise_server_exceptions=False) as client:
        engine = app.state.services.engine_runtime.engine
        decision = _decide(client, "deal_show_004")

        def crash_after_partial_mutation(decision_id, feedback):
            # Mutate preferences, then blow up before returning.
            engine.actions.preferences.apply_feedback(
                engine._lookup_decision(decision_id), feedback
            )
            raise RuntimeError("simulated mid-cycle engine failure")

        monkeypatch.setattr(engine, "record_feedback_cycle", crash_after_partial_mutation)
        resp = client.post(
            f"/api/decisions/{decision['id']}/feedback",
            json={"verdict": "reject", "reason_code": "too_passive", "note": "boom"},
        )
        assert resp.status_code == 503
        assert resp.json()["code"] == "engine_unavailable"
        assert engine.effective_preferences().version == "weights_v1"
        with _db_repo(settings).connection() as conn:
            repo = Repository(conn)
            assert repo.list_feedback(decision["id"]) == []
            assert repo.latest_preference_snapshot() is None
            assert repo.get_decision(decision["id"]).status.value == "proposed"


# ---------------------------------------------------------------------------
# P2: AUD-012 — Request size limits (Content-Length, chunked, malformed)
# ---------------------------------------------------------------------------


def test_aud012_request_limits_enforced_for_chunked_and_content_length_and_malformed_headers(
    showcase_env: tuple[Settings, ShowcaseSeed],
) -> None:
    settings, _ = showcase_env
    limited = replace(settings, max_request_bytes=256)
    app = create_app(limited)

    # 1. Oversized Content-Length -> 413 payload_too_large.
    with TestClient(app, raise_server_exceptions=False) as client:
        r_cl = client.post(
            "/api/deals/deal_show_001/events",
            content=b"x" * 512,
            headers={"content-type": "application/json"},
        )
        assert r_cl.status_code == 413
        assert r_cl.json()["code"] == "payload_too_large"
        assert r_cl.headers.get("x-request-id")

        # 2. Malformed / negative Content-Length -> 400 bad_request.
        for bad_header in ("not-a-number", "-10", ""):
            r_bad = client.post(
                "/api/deals/deal_show_001/events",
                content=b"{}",
                headers={"content-type": "application/json", "content-length": bad_header},
            )
            assert r_bad.status_code == 400, (bad_header, r_bad.text)
            assert r_bad.json()["code"] == "bad_request"
            assert r_bad.headers.get("x-request-id")

    # 3. Oversized chunked/streamed body (no Content-Length) -> 413, zero DB persistence.
    async def run_chunked_checks() -> tuple[httpx.Response, httpx.Response]:
        oversized_payload = json.dumps(
            {
                "occurred_at": "2026-12-19T12:00:00Z",
                "kind": "email_inbound",
                "source": "email:attacker@example.com",
                "actor": "brand",
                "raw_text": "CHUNKED_OVERSIZED_" + ("A" * 1024),
                "metadata": {},
            }
        ).encode("utf-8")

        async def oversized_chunks():
            for i in range(0, len(oversized_payload), 64):
                yield oversized_payload[i : i + 64]

        valid_payload = json.dumps(
            {
                "occurred_at": "2026-12-19T12:05:00Z",
                "kind": "email_inbound",
                "source": "email:brand@example.com",
                "actor": "brand",
                "raw_text": "Valid small chunked note.",
                "metadata": {},
            }
        ).encode("utf-8")
        assert len(valid_payload) <= 256

        async def valid_chunks():
            for i in range(0, len(valid_payload), 32):
                yield valid_payload[i : i + 32]

        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as async_client:
                r_over = await async_client.post(
                    "/api/deals/deal_show_001/events",
                    content=oversized_chunks(),
                    headers={"content-type": "application/json"},
                )
                r_ok = await async_client.post(
                    "/api/deals/deal_show_001/events",
                    content=valid_chunks(),
                    headers={"content-type": "application/json"},
                )
                return r_over, r_ok

    r_over, r_ok = asyncio.run(run_chunked_checks())
    assert r_over.status_code == 413, r_over.text
    assert r_over.json()["code"] == "payload_too_large"
    assert r_over.headers.get("x-request-id")

    assert r_ok.status_code == 201, r_ok.text
    assert r_ok.headers.get("x-request-id")

    # Confirm the oversized chunked event was never persisted, while the valid one was.
    with _db_repo(limited).connection() as conn:
        texts = [e.raw_text for e in Repository(conn).list_events("deal_show_001")]
        assert not any("CHUNKED_OVERSIZED_" in text for text in texts)
        assert any("Valid small chunked note." in text for text in texts)


def test_aud012_field_max_length_bounds_reject_excessive_strings(
    integrated_client: TestClient,
) -> None:
    decision = _decide(integrated_client, "deal_show_005")
    resp = integrated_client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={"verdict": "approve", "reason_code": "other", "note": "x" * 5_000},
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "validation_error"


def test_aud009_concurrent_distinct_approvals_allow_only_one_winner(
    showcase_env: tuple[Settings, ShowcaseSeed],
) -> None:
    """Only one concurrent non-idempotent approval can finalize a decision; others get 409."""
    settings, _ = showcase_env
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        decision = _decide(client, "deal_show_005")

        def attempt(idx: int):
            return client.post(
                f"/api/decisions/{decision['id']}/feedback",
                json={"verdict": "approve", "reason_code": "other", "note": f"attempt-{idx}"},
                headers={"Idempotency-Key": f"race-approve-{idx}"},
            )

        with ThreadPoolExecutor(max_workers=6) as pool:
            responses = list(pool.map(attempt, range(6)))

        statuses = sorted(r.status_code for r in responses)
        assert statuses == [200, 409, 409, 409, 409, 409]
        assert all(
            r.json()["code"] == "decision_already_finalized"
            for r in responses
            if r.status_code == 409
        )
        with _db_repo(settings).connection() as conn:
            repo = Repository(conn)
            assert repo.get_decision(decision["id"]).status.value == "approved"
            assert len(repo.list_actions("deal_show_005")) == 1
            assert len(repo.list_feedback(decision["id"])) == 1


def test_aud009_concurrent_distinct_preference_updates_serialize_cleanly(
    showcase_env: tuple[Settings, ShowcaseSeed],
) -> None:
    """Concurrent preference updates across distinct deals serialize without version collisions."""
    settings, _ = showcase_env
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        deal_ids = ["deal_show_001", "deal_show_002", "deal_show_003", "deal_show_004"]
        decisions = [(_decide(client, did)["id"], did) for did in deal_ids]

        def send_pref(item: tuple[str, str]):
            dec_id, deal_id = item
            return client.post(
                f"/api/decisions/{dec_id}/feedback",
                json={
                    "verdict": "reject",
                    "reason_code": "too_passive",
                    "note": f"concurrent pref update on {deal_id}",
                },
            )

        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(send_pref, decisions))

        assert all(r.status_code == 200 for r in responses), [r.text for r in responses]
        versions = {r.json()["preferences"]["version"] for r in responses}
        assert versions == {"weights_v2", "weights_v3", "weights_v4", "weights_v5"}
        with _db_repo(settings).connection() as conn:
            snaps = Repository(conn).list_preference_snapshots()
            assert [s.version for s in snaps] == [
                "weights_v2",
                "weights_v3",
                "weights_v4",
                "weights_v5",
            ]


def test_aud012_conflicting_content_length_headers_rejected_with_400() -> None:
    """Duplicate conflicting Content-Length headers are rejected by RequestContextMiddleware."""
    from app.api.middleware import RequestContextMiddleware

    async def dummy_app(scope, receive, send):
        raise AssertionError("downstream app must not run for conflicting Content-Length")

    middleware = RequestContextMiddleware(dummy_app, max_request_bytes=1024)
    sent: list[dict] = []

    async def receive():
        return {"type": "http.request", "body": b"{}", "more_body": False}

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/deals/deal_show_001/events",
        "headers": [
            (b"content-length", b"2"),
            (b"content-length", b"10"),
        ],
    }
    asyncio.run(middleware(scope, receive, send))
    assert sent[0]["status"] == 400
    body = json.loads(sent[1]["body"].decode("utf-8"))
    assert body["code"] == "bad_request"

