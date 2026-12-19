"""W8: the integrated W1+W2 engine against the W0 protocol and the public corpora."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.context.bundles import DirectoryBundleSource
from app.domain.intelligence import DecisionOptions, EngineMode
from app.integration import IntegratedDealEngine
from app.interfaces.engine import DealIntelligenceEngine
from app.interfaces.llm import LLMError, LLMRequest, LLMResponse
from tests.integration.conftest import DEV_BUNDLES, SHOWCASE
from tests.integration.helpers import evidence_refs

RULES = DecisionOptions(use_llm=False)


@pytest.fixture(scope="module")
def showcase_source() -> DirectoryBundleSource:
    return DirectoryBundleSource(SHOWCASE / "bundles")


def test_engine_satisfies_the_w0_protocol(showcase_source):
    engine = IntegratedDealEngine(showcase_source)
    assert isinstance(engine, DealIntelligenceEngine)

    state = engine.reconstruct_state("deal_show_001")
    diagnosis = engine.diagnose(state)
    candidates = engine.propose_actions(state, diagnosis)
    checks = engine.validate_candidates(state, candidates)
    ranking = engine.rank(state, diagnosis, candidates, checks)

    assert diagnosis.primary_code is not None
    assert candidates and checks
    blocked = {c.candidate_id for c in checks if not c.passed and c.severity.value == "block"}
    assert ranking.recommended_candidate_id not in blocked


def test_rules_only_decisions_are_deterministic_apart_from_identity(showcase_source):
    first = IntegratedDealEngine(showcase_source).decide("deal_show_002", RULES)
    second = IntegratedDealEngine(showcase_source).decide("deal_show_002", RULES)

    assert first.id != second.id
    assert first.state_hash == second.state_hash
    assert first.ranking.model_dump() == second.ranking.model_dump()
    assert [c.model_dump() for c in first.checks] == [c.model_dump() for c in second.checks]


def _assert_grounded(source: DirectoryBundleSource) -> int:
    engine = IntegratedDealEngine(source)
    checked = 0
    for deal_id in source.deal_ids():
        raw = {e.id: e.raw_text for e in source.get_bundle(deal_id).events}
        decision = engine.decide(deal_id, RULES)
        payload = decision.model_dump(mode="json") | {
            "state": engine.reconstruct_state(deal_id).model_dump(mode="json")
        }
        for ref in evidence_refs(payload):
            assert ref["event_id"] in raw, (deal_id, ref)
            assert ref["quote"] in raw[ref["event_id"]], (deal_id, ref)
            checked += 1
    return checked


def test_every_quote_in_every_showcase_decision_is_verbatim(showcase_source):
    assert _assert_grounded(showcase_source) > 100


@pytest.mark.skipif(not DEV_BUNDLES.exists(), reason="W3 dev corpus not present")
def test_every_quote_in_every_dev_decision_is_verbatim():
    assert _assert_grounded(DirectoryBundleSource(DEV_BUNDLES)) > 400


# -- F: provider failure inside the engine ---------------------------------------
class _FailingProvider:
    """Looks like a real configured provider, then fails every call."""

    calls = 0

    @property
    def available(self) -> bool:
        return True

    @property
    def provider(self) -> str:
        return "fake-remote"

    def complete(self, request: LLMRequest) -> LLMResponse:
        type(self).calls += 1
        raise LLMError("adaption_timeout: simulated outage")


def test_a_failing_real_provider_degrades_the_decision_instead_of_crashing(showcase_source):
    engine = IntegratedDealEngine(showcase_source, llm=_FailingProvider())
    assert engine.llm_available

    decision = engine.decide("deal_show_001", DecisionOptions(use_llm=True))

    assert decision.engine_mode in (EngineMode.PARTIAL, EngineMode.RULES_ONLY)
    assert decision.degraded_reasons
    assert decision.ranking.recommended_candidate_id is not None
    rules = IntegratedDealEngine(showcase_source).decide("deal_show_001", RULES)
    assert decision.diagnosis.primary_code == rules.diagnosis.primary_code


def test_the_mock_client_is_never_mistaken_for_a_real_model(showcase_source):
    from app.providers.mock import MockLLMClient

    engine = IntegratedDealEngine(showcase_source, llm=MockLLMClient())

    assert not engine.llm_available
    decision = engine.decide("deal_show_001", DecisionOptions(use_llm=True))
    assert decision.engine_mode is EngineMode.RULES_ONLY
    assert any("llm_not_configured" in r for r in decision.degraded_reasons)


def test_no_decision_claims_a_timestamp_from_the_future(showcase_source):
    decision = IntegratedDealEngine(showcase_source).decide("deal_show_004", RULES)
    assert decision.created_at <= datetime.now(timezone.utc)
