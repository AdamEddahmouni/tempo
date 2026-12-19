"""W8 end-to-end qualification: scenarios A-G through the real API.

Real W1+W2 engine, real W5 workflow and SQLite persistence, public W3 showcase
data. Every assertion is on measured behavior; nothing is stubbed except the
model provider, which is pinned to the deterministic mock (rules-only).
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.integration.showcase import ShowcaseSeed, event_request_payload
from app.main import create_app
from tests.integration.helpers import blocked_ids, decide, recommended


def _feedback(client: TestClient, decision_id: str, reason: str, verdict: str = "reject") -> dict:
    response = client.post(
        f"/api/decisions/{decision_id}/feedback",
        json={"verdict": verdict, "reason_code": reason, "note": "W8 qualification"},
    )
    assert response.status_code == 200, response.text
    return response.json()


# -- A: initial stalled deal ---------------------------------------------------
def test_a_initial_stalled_deal_is_diagnosed_with_a_grounded_admissible_action(client):
    decision = decide(client, "deal_show_001")

    assert decision["diagnosis"]["status"] == "diagnosed"
    assert decision["diagnosis"]["primary_code"] == "terms_usage_rights"
    top = recommended(decision)
    assert top is not None and top not in blocked_ids(decision)
    assert decision["engine_mode"] == "rules_only"
    assert any("llm_disabled_by_options" in r for r in decision["degraded_reasons"])
    assert "not a probability" in decision["explanation"]["summary"]
    for candidate in decision["candidates"]:
        assert candidate["params"].get("executed") in (None, False)
        assert candidate["params"].get("execution") == "simulated_proposal_only"


def test_a_engine_identity_is_reported_honestly(client):
    meta = client.get("/api/meta").json()
    assert meta["engine"]["name"] == "tempo-integrated-w1w2"
    assert meta["engine"]["available"] is True
    assert meta["engine"]["mock_mode"] is True
    assert meta["engine"]["degraded_reasons"]


# -- B: factual adaptation -----------------------------------------------------
def test_b_new_event_triggers_a_factual_diff_with_weights_fixed(client, showcase: ShowcaseSeed):
    before = decide(client, "deal_show_003")
    held = showcase.held_back["deal_show_003"][0]

    response = client.post("/api/deals/deal_show_003/events", json=event_request_payload(held))

    assert response.status_code == 201, response.text
    assert response.headers["X-ADI-Reanalysis"] == "complete"
    diff = response.json()["diff"]
    assert diff["change_kind"] == "factual"
    assert diff["weights_version_before"] == diff["weights_version_after"] == "weights_v1"
    assert diff["state_hash_before"] != diff["state_hash_after"]
    fields = {change["field"] for change in diff["fact_changes"]}
    assert "budget.cents[brand]" in fields
    after = client.get(f"/api/decisions/{diff['new_decision_id']}").json()["decision"]
    assert after["weights_version"] == before["weights_version"]
    # W3 designed this case to flip the recommendation on the new facts. Measured:
    # it flips between two usage proposals that were a near-tie (see W8 risk register).
    assert recommended(after) != recommended(before)
    assert "Recommendation changed" in diff["summary"]


# -- C: preference adaptation --------------------------------------------------
def test_c_too_passive_feedback_moves_weights_by_one_bounded_step(client):
    decision = decide(client, "deal_show_004")

    body = _feedback(client, decision["id"], "too_passive")

    prefs = body["preferences"]
    assert prefs["version"] == "weights_v2"
    moved = {u["key"]: (u["before"], u["after"]) for u in prefs["updates"]}
    assert moved["expected_progress"] == (0.30, 0.33)
    assert moved["relationship_risk"] == (0.15, 0.12)
    assert abs(sum(prefs["weights"].values()) - 1.0) < 1e-6
    diff = body["diff"]
    assert diff["change_kind"] == "preference"
    assert diff["state_hash_before"] == diff["state_hash_after"]
    assert diff["weights_version_before"] == "weights_v1"
    assert diff["weights_version_after"] == "weights_v2"
    assert body["next_decision"]["weights_version"] == "weights_v2"


def test_c_preference_feedback_can_reorder_a_near_tie(client):
    decision = decide(client, "deal_show_003")
    assert recommended(decision) == "act_usage_renewal_instead_of_perpetual"

    body = _feedback(client, decision["id"], "too_aggressive")

    assert body["diff"]["change_kind"] == "preference"
    assert recommended(body["next_decision"]) == "act_usage_menu_60d"


def test_c_non_preference_feedback_is_recorded_without_moving_weights(client):
    decision = decide(client, "deal_show_004")
    latest = _feedback(client, decision["id"], "too_passive")["next_decision"]

    body = _feedback(client, latest["id"], "wrong_blocker")

    assert body["preferences"]["version"] == "weights_v2"
    assert body["diff"]["change_kind"] in ("noop", "preference")
    assert body["diff"]["weights_version_before"] == body["diff"]["weights_version_after"]


# -- D: constraints and consent -----------------------------------------------
def test_d_hard_constraints_block_and_are_never_recommended(client):
    for deal_id in (
        "deal_show_001",
        "deal_show_002",
        "deal_show_003",
        "deal_show_004",
        "deal_show_006",
    ):
        decision = decide(client, deal_id)
        blocked = blocked_ids(decision)
        assert recommended(decision) not in blocked, deal_id
        ranked = {item["candidate_id"] for item in decision["ranking"]["ranked"]}
        assert not ranked & blocked, deal_id


def test_d_acceptance_requires_creator_consent(client):
    decision = decide(client, "deal_show_001")
    failing = {
        (check["candidate_id"], check["policy_id"])
        for check in decision["checks"]
        if not check["passed"]
    }
    assert ("act_accept_terms_as_offered", "policy_creator_consent_required") in failing


def test_d_rate_floor_and_disclosure_rules_fire_on_real_w1_state(client):
    # Regression for the W1->W2 vocabulary gap: these rules were inert before W8.
    decision = decide(client, "deal_show_006")
    failing = {check["policy_id"] for check in decision["checks"] if not check["passed"]}
    assert {"policy_rate_floor", "policy_disclosure_compliance"} <= failing
    assert decision["diagnosis"]["primary_code"] == "terms_compensation"


# -- E: insufficient evidence / healthy wait -----------------------------------
def test_e_ambiguous_pause_abstains_without_inventing_a_blocker(client):
    decision = decide(client, "deal_show_005")

    assert decision["diagnosis"]["status"] == "insufficient_evidence"
    assert decision["diagnosis"]["primary_code"] is None
    assert "No blocker is invented" in decision["explanation"]["summary"]
    top = next(c for c in decision["candidates"] if c["id"] == recommended(decision))
    # W12 (AUD-014): with no hypothesis to ground it, a budget question is a
    # speculative negotiation move; gathering evidence internally comes first.
    assert top["type"] == "abstain_gather_evidence"
    assert decision["explanation"]["what_would_change"]


# -- F: provider degradation ---------------------------------------------------
def test_f_requesting_a_model_in_rules_only_mode_cannot_opt_in(client):
    # W8: TEMPO_INFERENCE_MODE=rules_only is authoritative; a request flag cannot
    # activate a provider (and none is constructed).
    decision = decide(client, "deal_show_001", use_llm=True)

    assert decision["engine_mode"] == "rules_only"
    assert any("llm_disabled_by_options" in r for r in decision["degraded_reasons"])


def test_f_model_assisted_request_without_a_provider_degrades_honestly(showcase, settings):
    from dataclasses import replace

    from app.main import create_app

    assisted = replace(settings, inference_mode="model_assisted", llm_provider="adaption")
    with TestClient(create_app(assisted)) as client:
        decision = decide(client, "deal_show_001", use_llm=True)

    assert decision["engine_mode"] == "rules_only"
    assert any("llm_not_configured" in r for r in decision["degraded_reasons"])


# -- G: persistence across restart ---------------------------------------------
def test_g_decisions_feedback_and_preferences_survive_a_restart(showcase, settings):
    with TestClient(create_app(settings)) as first:
        decision = decide(first, "deal_show_004")
        body = _feedback(first, decision["id"], "too_passive")
        next_id = body["next_decision"]["id"]
        assert body["preferences"]["version"] == "weights_v2"

    with TestClient(create_app(settings)) as second:
        assert second.get(f"/api/decisions/{decision['id']}").status_code == 200
        assert second.get(f"/api/decisions/{next_id}").status_code == 200
        assert second.get("/api/preferences").json()["snapshot"]["version"] == "weights_v2"
        detail = second.get("/api/deals/deal_show_004")
        assert detail.json()["latest_decision_id"] == next_id
        assert detail.headers["X-ADI-Decision-Stale"] == "false"

        again = _feedback(second, next_id, "too_passive")
        assert again["preferences"]["version"] == "weights_v3"
        assert again["next_decision"]["weights_version"] == "weights_v3"


def test_g_decision_ids_are_unique_across_repeated_identical_runs(client):
    ids = {decide(client, "deal_show_002")["id"] for _ in range(3)}
    assert len(ids) == 3


# -- API reliability -----------------------------------------------------------
def test_event_replay_with_the_same_idempotency_key_is_not_applied_twice(client, showcase):
    decide(client, "deal_show_003")
    payload = event_request_payload(showcase.held_back["deal_show_003"][0])
    headers = {"Idempotency-Key": "w8-replay-1"}

    first = client.post("/api/deals/deal_show_003/events", json=payload, headers=headers)
    second = client.post("/api/deals/deal_show_003/events", json=payload, headers=headers)

    assert first.status_code == 201
    assert second.headers.get("X-ADI-Replayed") == "true"
    assert second.json()["event"]["id"] == first.json()["event"]["id"]
    timeline = client.get("/api/deals/deal_show_003/timeline").json()
    assert sum(1 for e in timeline["events"] if e["raw_text"] == payload["raw_text"]) == 1


def test_decision_is_marked_stale_when_reanalysis_is_off(showcase, settings):
    from dataclasses import replace

    quiet = replace(settings, reanalyze_on_event=False)
    with TestClient(create_app(quiet)) as client:
        decide(client, "deal_show_003")
        payload = event_request_payload(showcase.held_back["deal_show_003"][0])
        assert client.post("/api/deals/deal_show_003/events", json=payload).status_code == 201
        detail = client.get("/api/deals/deal_show_003")
        assert detail.headers["X-ADI-Decision-Stale"] == "true"


def test_preferences_before_any_feedback_report_the_effective_defaults(client):
    # W6 reads preferences before submitting feedback; a 404 here blocked the
    # first feedback on every fresh database.
    response = client.get("/api/preferences")

    assert response.status_code == 200
    snapshot = response.json()["snapshot"]
    assert snapshot["version"] == "weights_v1"
    assert snapshot["updates"] == []
    decision = decide(client, "deal_show_004")
    assert decision["weights_version"] == snapshot["version"]
    assert (
        _feedback(client, decision["id"], "too_passive")["preferences"]["version"] == "weights_v2"
    )
