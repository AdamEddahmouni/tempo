"""Integration-readiness tests against the interfaces of W1, W2, W3, W4, W6, W7.

These are explicitly *mocked integration* tests: they prove the W5 boundary is
compatible with the published contracts, not that another workstream's real
implementation passes.
"""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.domain.eval import EvalReport, ScenarioSpec
from app.domain.intelligence import RankingResult
from app.interfaces.engine import DealIntelligenceEngine
from app.interfaces.llm import LLMClient
from app.providers.mock import MockLLMClient
from app.services.double_engine import RulesOnlyEngineDouble
from app.services.engine import EngineRuntime, build_provider
from app.services.reader import DatabaseReader
from app.services.seeding import (
    bundle_from_scenario,
    load_fixture,
    seed_payload,
)
from app.store.repository import Repository

# The paths W6's httpSource (frontend/src/api/httpSource.ts) calls today.
W6_ENDPOINTS = {
    "/api/deals",
    "/api/deals/{deal_id}",
    "/api/deals/{deal_id}/timeline",
    "/api/deals/{deal_id}/decisions",
    "/api/deals/{deal_id}/events",
    "/api/decisions/{decision_id}",
    "/api/decisions/{decision_id}/feedback",
    "/api/preferences",
    "/api/eval/summary",
}


def test_double_implements_the_w0_engine_protocol(seeded_database) -> None:
    engine = RulesOnlyEngineDouble(DatabaseReader(seeded_database))
    assert isinstance(engine, DealIntelligenceEngine)


def test_engine_is_replaceable_without_api_changes(seeded_database, make_client) -> None:
    class RecordingEngine(RulesOnlyEngineDouble):
        calls = 0

        def decide(self, deal_id, options=None):
            self.calls += 1
            return super().decide(deal_id, options)

    engine = RecordingEngine(DatabaseReader(seeded_database))
    runtime = EngineRuntime(
        engine=engine,
        name="recording-double",
        available=True,
        mock_mode=True,
        degraded_reasons=["test double"],
    )
    with make_client(engine_runtime=runtime) as client:
        response = client.post("/api/deals/deal_001/decisions", json={"use_llm": False})
    assert response.status_code == 200
    assert engine.calls == 1


def test_w2_ranking_contract_and_hard_blocks(seeded_client: TestClient) -> None:
    response = seeded_client.post("/api/deals/deal_001/decisions", json={"use_llm": False})
    decision = response.json()["decision"]
    ranking = RankingResult.model_validate(decision["ranking"])
    assert abs(sum(ranking.weights.as_dict().values()) - 1.0) < 1e-6
    blocked = {
        check["candidate_id"]
        for check in decision["checks"]
        if check["severity"] == "block" and not check["passed"]
    }
    ranked_ids = {score.candidate_id for score in ranking.ranked}
    assert blocked.isdisjoint(ranked_ids)
    assert ranking.recommended_candidate_id not in blocked


def test_w7_llm_client_boundary(settings) -> None:
    mock = MockLLMClient()
    assert isinstance(mock, LLMClient)
    runtime = build_provider(settings)
    assert isinstance(runtime.client, LLMClient)
    # No credentials are required for the deterministic default.
    assert runtime.client.available is True


def test_w6_endpoint_inventory(settings) -> None:
    from app.main import create_app

    spec = create_app(settings).openapi()
    missing = W6_ENDPOINTS - set(spec["paths"])
    assert not missing, f"W6 calls missing endpoints: {sorted(missing)}"


def test_w3_scenario_loader_uses_rendered_events_only(database) -> None:
    spec = ScenarioSpec.model_validate(load_fixture("scenario_spec_usage_rights.json"))
    bundle = bundle_from_scenario(spec)
    assert bundle.deal.id == f"deal_{spec.id}"
    assert [event.id for event in bundle.events] == [
        f"evt_{spec.id}_{event.index:03d}" for event in spec.events
    ]
    serialized = json.dumps(bundle.model_dump(mode="json"))
    assert "hidden_blockers" not in serialized
    assert "acceptable_actions" not in serialized
    for event in bundle.events:
        assert set(event.metadata) == {"scenario_id", "event_index"}

    with database.transaction() as connection:
        repository = Repository(connection)
        seed_payload(repository, load_fixture("scenario_spec_usage_rights.json"))
    with database.connection() as connection:
        repository = Repository(connection)
        assert repository.get_deal(bundle.deal.id) is not None
        assert len(repository.list_events(bundle.deal.id)) == len(spec.events)


def test_w4_eval_report_is_exposed_as_internal(seeded_database, make_client) -> None:
    report = EvalReport.model_validate(load_fixture("eval_report_example.json"))
    with seeded_database.transaction() as connection:
        Repository(connection).insert_eval_report(report)
    with make_client() as client:
        response = client.get("/api/eval/summary")
    assert response.status_code == 200
    assert response.headers["x-adi-eval-source"] == "internal"
    returned = EvalReport.model_validate(response.json()["report"])
    assert returned.run_id == report.run_id
    assert returned.is_internal is True
    assert returned.limitations
