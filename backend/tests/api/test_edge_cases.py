"""Edge cases: abstention, healthy waits, explicit rejection, conflicts, bad engines."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.domain.context import EvidenceRef
from app.services.double_engine import RulesOnlyEngineDouble
from app.services.engine import EngineRuntime
from app.services.reader import DatabaseReader


def decide(client: TestClient, deal_id: str) -> dict:
    response = client.post(f"/api/deals/{deal_id}/decisions", json={"use_llm": False})
    assert response.status_code == 200, response.text
    return response.json()["decision"]


def test_no_active_blocker_is_a_legitimate_healthy_wait(
    client: TestClient, make_deal, persist_bundle, event_factory
) -> None:
    # W8: a healthy wait needs a counterparty commitment. The original W5 fixture
    # ("Our budget is $2,000") has a $2,000 offer against a $4,000 rate floor,
    # which the real engine correctly diagnoses as a compensation gap (below).
    bundle = make_deal(
        "deal_wait",
        [
            event_factory(
                "deal_wait",
                0,
                "LOI confirmed at $4,300! Legal received your redline Monday - our SLA is 5 "
                "business days, so we'll reply by next Monday Dec 21.",
            )
        ],
    )
    persist_bundle(bundle)
    decision = decide(client, "deal_wait")
    assert decision["diagnosis"]["status"] == "no_active_blocker"
    assert decision["diagnosis"]["hypotheses"] == []
    assert decision["diagnosis"]["primary_code"] is None
    assert decision["engine_mode"] == "rules_only"
    assert decision["degraded_reasons"]
    recommended = decision["ranking"]["recommended_candidate_id"]
    rec_type = next(c["type"] for c in decision["candidates"] if c["id"] == recommended)
    assert rec_type in {"wait_for_trigger"}, rec_type
    assert "waiting is appropriate" in decision["explanation"]["summary"]


def test_offer_below_rate_floor_is_a_compensation_gap_not_a_wait(
    client: TestClient, make_deal, persist_bundle, event_factory
) -> None:
    bundle = make_deal(
        "deal_gap",
        [event_factory("deal_gap", 0, "Our budget is $2,000 for this campaign.")],
    )
    persist_bundle(bundle)
    decision = decide(client, "deal_gap")
    assert decision["diagnosis"]["status"] == "diagnosed"
    assert decision["diagnosis"]["primary_code"] == "terms_compensation"


def test_insufficient_evidence_abstains_without_a_fake_blocker(
    client: TestClient, make_deal, persist_bundle, event_factory
) -> None:
    bundle = make_deal(
        "deal_vague",
        [event_factory("deal_vague", 0, "Hello there, just checking in.")],
    )
    persist_bundle(bundle)
    decision = decide(client, "deal_vague")
    assert decision["diagnosis"]["status"] == "insufficient_evidence"
    assert decision["diagnosis"]["primary_code"] is None
    types = {candidate["type"] for candidate in decision["candidates"]}
    assert "abstain_gather_evidence" in types


def test_explicit_rejection_is_diagnosed(
    client: TestClient, make_deal, persist_bundle, event_factory
) -> None:
    # W8: per the W3 taxonomy, explicit_rejection is a *terminal* written refusal
    # of the deal. A conditional objection to one term is not a rejection.
    bundle = make_deal(
        "deal_reject",
        [
            event_factory(
                "deal_reject",
                0,
                "Thanks for your patience, but we're going a different direction and will "
                "pass on this partnership.",
            )
        ],
    )
    persist_bundle(bundle)
    decision = decide(client, "deal_reject")
    codes = {hypothesis["code"] for hypothesis in decision["diagnosis"]["hypotheses"]}
    assert "explicit_rejection" in codes
    assert decision["diagnosis"]["status"] == "diagnosed"
    recommended = decision["ranking"]["recommended_candidate_id"]
    rec_type = next(c["type"] for c in decision["candidates"] if c["id"] == recommended)
    assert rec_type not in {"send_followup", "counter_offer"}, "never chase after a clear no"


def test_conditional_objection_is_not_an_explicit_rejection(
    client: TestClient, make_deal, persist_bundle, event_factory
) -> None:
    from app.domain.context import EventKind, PartyRole

    bundle = make_deal(
        "deal_objection",
        [
            event_factory(
                "deal_objection",
                0,
                "I won't accept perpetual usage for free.",
                kind=EventKind.INTERNAL_NOTE,
                actor=PartyRole.CREATOR,
            )
        ],
    )
    persist_bundle(bundle)
    decision = decide(client, "deal_objection")
    codes = {hypothesis["code"] for hypothesis in decision["diagnosis"]["hypotheses"]}
    assert "explicit_rejection" not in codes


def test_conflicting_stakeholder_positions_are_preserved(
    client: TestClient, make_deal, persist_bundle, event_factory
) -> None:
    from app.domain.context import EventKind, PartyRole

    bundle = make_deal(
        "deal_conflict",
        [
            event_factory("deal_conflict", 0, "We need perpetual usage rights."),
            event_factory(
                "deal_conflict",
                1,
                "I won't accept perpetual usage without extra money.",
                kind=EventKind.INTERNAL_NOTE,
                actor=PartyRole.CREATOR,
            ),
        ],
        creator_preferences={"max_exclusivity_days": 30},
    )
    persist_bundle(bundle)
    decide(client, "deal_conflict")

    timeline = client.get("/api/deals/deal_conflict/timeline").json()
    usage_claims = [
        claim
        for claim in timeline["claims"]
        if claim["subject"] == "usage_rights" and claim["predicate"] == "perpetual"
    ]
    # W8: positions are carried by W0 refinement-1 ``modality`` (the brand
    # proposes perpetual usage, the creator rejects it), not by negating the value.
    positions = {(claim["party"], claim["modality"]) for claim in usage_claims}
    assert {("brand", "proposed"), ("creator", "rejected")} <= positions
    assert all(claim["status"] == "conflicting" for claim in usage_claims)

    state = client.get("/api/deals/deal_conflict/state").json()
    assert any(conflict["field"] == "usage_rights.perpetual" for conflict in state["conflicts"])


class _TamperingEngine(RulesOnlyEngineDouble):
    """Returns a state whose evidence points at a non-existent event."""

    def reconstruct_state(self, deal_id):
        state = super().reconstruct_state(deal_id)
        broken = state.claims[0].model_copy(
            update={"evidence": [EvidenceRef(event_id="evt_missing", quote="not there")]}
        )
        return state.model_copy(update={"claims": [broken, *state.claims[1:]]})


def test_invalid_evidence_reference_is_rejected_before_persistence(
    seeded_database, settings, make_client, repository
) -> None:
    runtime = EngineRuntime(
        engine=_TamperingEngine(DatabaseReader(seeded_database)),
        name="tampering-test-double",
        available=True,
        mock_mode=True,
        degraded_reasons=["test double"],
    )
    before = len(repository.list_decisions("deal_001"))
    with make_client(engine_runtime=runtime) as client:
        response = client.post("/api/deals/deal_001/decisions", json={"use_llm": False})
    assert response.status_code == 502
    assert response.json()["code"] == "invalid_engine_output"
    assert len(repository.list_decisions("deal_001")) == before


def test_unavailable_engine_is_503_not_a_silent_mock(
    seeded_database, settings, make_client
) -> None:
    runtime = EngineRuntime(
        engine=None,
        name="external-unavailable",
        available=False,
        mock_mode=False,
        degraded_reasons=["unavailable for this test"],
    )
    with make_client(engine_runtime=runtime) as client:
        response = client.post("/api/deals/deal_001/decisions", json={"use_llm": False})
        # Reads backed by persisted history still work.
        assert client.get("/api/deals/deal_001").status_code == 200
        assert client.get("/api/deals/deal_001/timeline").status_code == 200
    assert response.status_code == 503
    assert response.json()["code"] == "engine_unavailable"


def test_deal_without_state_and_without_engine_is_503(
    database, settings, make_client, make_deal, persist_bundle, event_factory
) -> None:
    bundle = make_deal("deal_nostate", [event_factory("deal_nostate", 0, "Hi.")])
    persist_bundle(bundle)
    runtime = EngineRuntime(
        engine=None,
        name="external-unavailable",
        available=False,
        mock_mode=False,
        degraded_reasons=["unavailable for this test"],
    )
    with make_client(engine_runtime=runtime) as client:
        response = client.get("/api/deals/deal_nostate")
    assert response.status_code == 503
    assert response.json()["code"] == "engine_unavailable"
