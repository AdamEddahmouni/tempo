"""W8: explicit inference modes and paid-call prevention.

One authoritative switch (``TEMPO_INFERENCE_MODE``) decides whether a model may
be called. These tests prove, with provider doubles only (never a network call):

- the default and every non-model-assisted mode never construct a provider,
  even when ``ADAPTION_API_KEY`` and ``ADI_LLM_PROVIDER=adaption`` are set;
- the mock mode is labelled as a test double, never as AI inference;
- model-assisted needs a deliberate opt-in, and a missing credential degrades
  to the rules-only path with an explicit reason;
- provider retries/timeouts are bounded, and usage/cost accounting keeps an
  unknown cost unknown instead of inventing a number.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

import app.providers.adaption as adaption_module
from app.context.bundles import InMemoryBundleSource
from app.inference import (
    InferenceConfigurationError,
    InferenceMode,
    configured_mode,
    parse_mode,
    provider_limits,
)
from app.integration.engine import IntegratedDealEngine
from app.integration.eval_driver import (
    build_mock_driver,
    build_model_assisted_driver,
)
from app.interfaces.llm import LLMError, LLMMessage, LLMRequest, LLMRole
from app.observability import aggregate_diagnostics_summary
from app.providers.adaption import AdaptionClient, _TransportError
from app.providers.mock import MockLLMClient
from app.services.engine import build_provider
from app.settings import ConfigurationError, Settings


class AdaptionDouble(MockLLMClient):
    """Deterministic LLM double that reports itself as the Adaption provider."""

    @property
    def provider(self) -> str:
        return "adaption"


def _settings(tmp_path: Path) -> Settings:
    return replace(
        Settings.from_env(),
        db_path=tmp_path / "w8.db",
        environment="test",
    )


def _forbid_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("the Adaption provider factory was called")

    monkeypatch.setattr(adaption_module, "build_adaption_client", explode)


def test_reused_feedback_diagnostics_are_not_counted_as_fresh_cycles() -> None:
    role = {
        "requested": True,
        "provider_attempted": True,
        "provider_succeeded": True,
        "accepted": 2,
    }
    fresh = {"roles": {"propose_actions": dict(role)}}
    reused = {
        "roles": {"propose_actions": dict(role)},
        "stage_note": "feedback_rerank_reuses_initial_model_outputs",
        "reused": True,
        "reused_from_stage": "initial",
    }
    summary = aggregate_diagnostics_summary([fresh, reused])
    assert summary["stages_with_diagnostics"] == 1
    assert summary["reused_stages"] == 1
    assert summary["roles"]["propose_actions"]["requested"] == 1
    assert summary["roles"]["propose_actions"]["provider_attempted"] == 1
    assert summary["roles"]["propose_actions"]["accepted"] == 2


def test_default_mode_is_rules_only() -> None:
    assert configured_mode({}) is InferenceMode.RULES_ONLY
    assert parse_mode(None) is InferenceMode.RULES_ONLY
    assert parse_mode(" RULES_ONLY ") is InferenceMode.RULES_ONLY


def test_invalid_mode_is_rejected() -> None:
    with pytest.raises(InferenceConfigurationError):
        parse_mode("sometimes")


@pytest.mark.parametrize("mode", [None, "rules_only"])
def test_a_credential_and_provider_alone_never_construct_a_paid_client(
    mode: str | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if mode is None:
        monkeypatch.delenv("TEMPO_INFERENCE_MODE", raising=False)
    else:
        monkeypatch.setenv("TEMPO_INFERENCE_MODE", mode)
    monkeypatch.setenv("ADAPTION_API_KEY", "pt_fake_key_for_tests_only")
    monkeypatch.setenv("ADI_LLM_PROVIDER", "adaption")
    _forbid_factory(monkeypatch)

    settings = _settings(tmp_path)
    runtime = build_provider(settings)

    assert settings.adaption_key_configured is True  # presence only, never the value
    assert runtime.client.provider == "mock"
    assert runtime.mock_mode is True
    assert any("Rules-only inference mode" in reason for reason in runtime.degraded_reasons)


def test_mock_mode_is_an_explicit_test_double(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TEMPO_INFERENCE_MODE", "mock")
    monkeypatch.setenv("ADAPTION_API_KEY", "pt_fake_key_for_tests_only")
    _forbid_factory(monkeypatch)

    settings = _settings(tmp_path)
    runtime = build_provider(settings)

    assert settings.inference.is_test_double is True
    assert settings.model_assisted_enabled is False
    assert runtime.mock_mode is True
    assert any("test double" in reason for reason in runtime.degraded_reasons)
    descriptor = build_mock_driver().descriptor()
    assert descriptor.is_mock is True
    assert descriptor.provider == "mock"


def test_model_assisted_requires_an_explicit_opt_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TEMPO_INFERENCE_MODE", raising=False)
    with pytest.raises(InferenceConfigurationError):
        build_model_assisted_driver()
    monkeypatch.setenv("TEMPO_INFERENCE_MODE", "rules_only")
    with pytest.raises(InferenceConfigurationError):
        build_model_assisted_driver()


def test_model_assisted_rejects_a_non_adaption_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TEMPO_INFERENCE_MODE", "model_assisted")
    monkeypatch.setenv("ADI_LLM_PROVIDER", "mock")
    with pytest.raises(ConfigurationError):
        Settings.from_env()


def test_model_assisted_without_a_credential_falls_back_honestly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TEMPO_INFERENCE_MODE", "model_assisted")
    monkeypatch.setenv("ADI_LLM_PROVIDER", "adaption")
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)

    settings = _settings(tmp_path)
    runtime = build_provider(settings)

    assert runtime.client.provider == "adaption"
    assert runtime.client.available is False
    assert runtime.mock_mode is True
    assert any("unavailable" in reason for reason in runtime.degraded_reasons)
    engine = IntegratedDealEngine(InMemoryBundleSource([]), llm=runtime.client)
    assert engine.llm_available is False


def test_model_assisted_with_a_provider_double_is_not_reported_as_mock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TEMPO_INFERENCE_MODE", "model_assisted")
    monkeypatch.setenv("ADAPTION_API_KEY", "pt_fake_key_for_tests_only")
    monkeypatch.setattr(adaption_module, "build_adaption_client", lambda *a, **k: AdaptionDouble())

    driver = build_model_assisted_driver()
    descriptor = driver.descriptor()

    assert descriptor.provider == "adaption"
    assert descriptor.is_mock is False
    assert "model_assisted" in descriptor.capabilities
    assert "rules_only" not in descriptor.capabilities


def test_eval_driver_passes_llm_to_action_proposals() -> None:
    from app.eval.dataset import load_w3_split
    from app.eval.records import EvalSplit
    from app.eval.stages import plan_case_stages
    from app.integration.eval_driver import IntegratedTempoDriver

    root = Path(__file__).resolve().parents[3] / "data" / "eval" / "seeds"
    dataset = load_w3_split(root, EvalSplit.SHOWCASE)
    case = dataset.case_for("scn_show_001")
    plan = plan_case_stages(case, dataset.truth_for("scn_show_001"))
    client = MockLLMClient()
    driver = IntegratedTempoDriver(
        llm_factory=lambda: client,
        use_llm=True,
        allow_mock_llm=True,
        provider="mock",
        model="mock-structured-1",
    )
    outcome = driver.decide_case(plan).outcomes[0]

    roles = [call.role for call in client.calls]
    assert LLMRole.PROPOSE_ACTIONS in roles
    assert outcome.decision is not None
    assert all("llm_unavailable" not in r for r in outcome.decision.degraded_reasons)


def test_provider_limits_are_bounded() -> None:
    assert provider_limits({}) == (60.0, 2)
    assert provider_limits({"ADAPTION_TIMEOUT_S": "5", "ADAPTION_MAX_RETRIES": "0"}) == (5.0, 0)
    with pytest.raises(InferenceConfigurationError):
        provider_limits({"ADAPTION_TIMEOUT_S": "9999"})
    with pytest.raises(InferenceConfigurationError):
        provider_limits({"ADAPTION_MAX_RETRIES": "99"})
    with pytest.raises(InferenceConfigurationError):
        provider_limits({"ADAPTION_MAX_RETRIES": "many"})


def _request() -> LLMRequest:
    return LLMRequest(
        role=LLMRole.DIAGNOSE,
        messages=[LLMMessage(role="user", content="Thread: usage rights stalled.")],
    )


def _ok_response() -> dict[str, Any]:
    return {
        "id": "resp_w8",
        "output_text": '{"hypotheses": []}',
        "model": "gemma-4-31b-it",
        "usage": {"input_tokens": 100, "output_tokens": 20, "cost": 0.001},
    }


def test_usage_and_cost_are_recorded_from_reported_values(tmp_path: Path) -> None:
    ledger = tmp_path / "usage.jsonl"
    client = AdaptionClient(
        api_key="pt_fake_key_for_tests_only",
        transport=lambda *a, **k: _ok_response(),
        sleep=lambda _s: None,
        usage_ledger=ledger,
    )
    client.complete(_request())
    entry = json.loads(ledger.read_text(encoding="utf-8").splitlines()[0])
    assert entry["outcome"] == "success"
    assert entry["cost_usd"] == 0.001
    assert entry["cost_status"] == "reported"
    assert entry["prompt_tokens"] == 100


def test_unknown_cost_stays_unknown_on_transport_failure(tmp_path: Path) -> None:
    ledger = tmp_path / "usage.jsonl"

    def failing_transport(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise _TransportError("transport: timeout")

    client = AdaptionClient(
        api_key="pt_fake_key_for_tests_only",
        transport=failing_transport,
        sleep=lambda _s: None,
        usage_ledger=ledger,
        max_retries=0,
    )
    with pytest.raises(LLMError):
        client.complete(_request())
    entry = json.loads(ledger.read_text(encoding="utf-8").splitlines()[0])
    assert entry["outcome"] == "error"
    assert entry["cost_status"] == "unknown"
    assert entry["cost_usd"] is None  # never an invented zero


def test_stage_cost_sums_only_requested_roles_and_keeps_unknown_unknown() -> None:
    from app.integration.eval_driver import _diagnostics_cost

    assert _diagnostics_cost(
        {
            "roles": {
                "extract_claims": {"requested": True, "cost_usd": 0.001},
                "diagnose": {"requested": True, "cost_usd": 0.002},
                "explain": {"requested": False, "cost_usd": None},
            }
        }
    ) == 0.003
    assert (
        _diagnostics_cost(
            {
                "roles": {
                    "extract_claims": {"requested": True, "cost_usd": 0.001},
                    "diagnose": {"requested": True, "cost_usd": None},
                }
            }
        )
        is None
    )
    assert _diagnostics_cost({}) == 0.0
