"""Resilience: provider/engine failures, database failures, configuration."""

from __future__ import annotations

import sqlite3
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_repository
from app.domain.intelligence import Decision
from app.interfaces.llm import LLMError
from app.main import create_app
from app.services.double_engine import RulesOnlyEngineDouble
from app.services.engine import EngineRuntime, build_provider
from app.services.reader import DatabaseReader
from app.settings import ConfigurationError, Settings
from app.store.repository import Repository


class _TimeoutEngine(RulesOnlyEngineDouble):
    def decide(self, deal_id, options=None):
        raise LLMError("synthetic provider timeout")


class _InvalidOutputEngine(RulesOnlyEngineDouble):
    def decide(self, deal_id, options=None):
        return Decision.model_validate({"id": "not-a-decision"})


class _CrashingEngine(RulesOnlyEngineDouble):
    def decide(self, deal_id, options=None):
        raise RuntimeError("synthetic engine component crash")


def _runtime(engine) -> EngineRuntime:
    return EngineRuntime(
        engine=engine,
        name=engine.name,
        available=True,
        mock_mode=True,
        degraded_reasons=["test double"],
    )


def test_provider_timeout_is_classified(seeded_database, make_client) -> None:
    runtime = _runtime(_TimeoutEngine(DatabaseReader(seeded_database)))
    with make_client(engine_runtime=runtime) as client:
        response = client.post("/api/deals/deal_001/decisions", json={"use_llm": True})
    assert response.status_code == 503
    assert response.json()["code"] == "provider_unavailable"


def test_invalid_engine_output_is_classified(seeded_database, make_client) -> None:
    runtime = _runtime(_InvalidOutputEngine(DatabaseReader(seeded_database)))
    with make_client(engine_runtime=runtime) as client:
        response = client.post("/api/deals/deal_001/decisions", json={"use_llm": False})
    assert response.status_code == 502
    assert response.json()["code"] == "invalid_engine_output"


def test_partial_engine_failure_is_classified(seeded_database, make_client) -> None:
    runtime = _runtime(_CrashingEngine(DatabaseReader(seeded_database)))
    with make_client(engine_runtime=runtime) as client:
        response = client.post("/api/deals/deal_001/decisions", json={"use_llm": False})
    assert response.status_code == 503
    assert response.json()["code"] == "engine_unavailable"
    assert response.json()["details"]["reason"] == "RuntimeError"


def test_event_is_kept_when_reanalysis_fails(seeded_database, make_client, repository) -> None:
    runtime = _runtime(_CrashingEngine(DatabaseReader(seeded_database)))
    payload = {
        "occurred_at": "2026-12-19T09:00:00-05:00",
        "kind": "email_inbound",
        "source": "email:jordan@solara.example",
        "actor": "brand",
        "raw_text": "One more thing: can you confirm the shoot date?",
        "metadata": {},
    }
    decisions_before = len(repository.list_decisions("deal_001"))
    with make_client(engine_runtime=runtime) as client:
        response = client.post("/api/deals/deal_001/events", json=payload)
        timeline = client.get("/api/deals/deal_001/timeline").json()
    assert response.status_code == 503
    details = response.json()["details"]
    assert details["event_persisted"] is True
    assert any(event["id"] == details["event_id"] for event in timeline["events"])
    assert len(repository.list_decisions("deal_001")) == decisions_before


def test_database_failure_is_operational_not_a_diagnosis(settings: Settings) -> None:
    application = create_app(settings)

    def broken_repository():
        connection = sqlite3.connect(settings.db_path)
        repository = Repository(connection)
        connection.close()
        yield repository

    application.dependency_overrides[get_repository] = broken_repository
    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/api/deals")
    assert response.status_code == 500
    assert response.json()["code"] == "database_error"


def test_invalid_configuration_is_rejected(settings: Settings) -> None:
    with pytest.raises(ConfigurationError):
        replace(settings, engine="external", engine_factory=None).validate()
    with pytest.raises(ConfigurationError):
        replace(settings, cors_origins=("*",), environment="production").validate()
    with pytest.raises(ConfigurationError):
        replace(settings, max_request_bytes=0).validate()
    with pytest.raises(ConfigurationError):
        replace(settings, engine="not-an-engine").validate()
    with pytest.raises(ConfigurationError):
        replace(settings, environment="staging").validate()


def test_missing_provider_credentials_degrade_without_leaking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ADI_LLM_PROVIDER", "adaption")
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    settings = Settings.from_env()
    runtime = build_provider(settings)
    assert runtime.mock_mode is True
    assert runtime.client.available is True
    assert runtime.client.provider == "mock"
    assert runtime.degraded_reasons


def test_external_engine_load_failure_is_reported(seeded_database, settings: Settings) -> None:
    broken = replace(
        settings, engine="external", engine_factory="module_that_does_not_exist:factory"
    )
    with TestClient(create_app(broken), raise_server_exceptions=False) as client:
        meta = client.get("/api/meta").json()
        response = client.post("/api/deals/deal_001/decisions", json={"use_llm": False})
    assert meta["engine"]["available"] is False
    assert response.status_code == 503
    assert response.json()["code"] == "engine_unavailable"


def test_validation_error_from_engine_is_not_hidden(seeded_database, make_client) -> None:
    class _ValidatingEngine(RulesOnlyEngineDouble):
        def decide(self, deal_id, options=None):
            return Decision.model_validate({})

    runtime = _runtime(_ValidatingEngine(DatabaseReader(seeded_database)))
    with make_client(engine_runtime=runtime) as client:
        response = client.post("/api/deals/deal_001/decisions", json={"use_llm": False})
    assert response.status_code == 502
    assert response.json()["code"] == "invalid_engine_output"
