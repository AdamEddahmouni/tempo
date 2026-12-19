"""Execution: the real integrated engine, honest stages, no paid path."""

from __future__ import annotations

import pytest

from app.arena.execution import (
    ArenaExecutionError,
    ArenaInference,
    execute_all,
    execute_scenario,
)
from app.inference import InferenceMode
from app.integration.engine import ENGINE_NAME, IntegratedDealEngine
from app.providers.mock import MockLLMClient


def _by_id(corpus) -> dict:
    return {scenario.scenario_id: scenario for scenario in corpus.scenarios}


def test_decisions_come_from_the_integrated_engine(corpus, monkeypatch) -> None:
    calls: list[tuple[str, str]] = []
    original = IntegratedDealEngine.decide

    def spy(self, deal_id, options=None):
        calls.append((type(self).__name__, self.name))
        return original(self, deal_id, options)

    monkeypatch.setattr(IntegratedDealEngine, "decide", spy)
    execution = execute_scenario(_by_id(corpus)["scn_show_001"])
    assert calls == [("IntegratedDealEngine", ENGINE_NAME)]
    assert execution.decision.engine_mode.value == "rules_only"
    assert execution.decision.degraded_reasons
    assert execution.decision.deal_id == "deal_show_001"


def test_rules_only_constructs_no_provider_even_with_a_key(corpus, monkeypatch) -> None:
    monkeypatch.setenv("ADAPTION_API_KEY", "would-be-a-secret")

    def _must_not_build():
        raise AssertionError("a credential alone must never construct a provider")

    from app.providers import adaption

    monkeypatch.setattr(adaption, "build_adaption_client", _must_not_build)
    inference = ArenaInference.rules_only()
    execution = execute_scenario(_by_id(corpus)["scn_show_001"], inference)
    assert inference.llm is None
    assert execution.decision.engine_mode.value == "rules_only"


def test_initial_stage_cannot_see_the_revision_event(corpus) -> None:
    scenario = _by_id(corpus)["scn_show_003"]
    execution = execute_scenario(scenario)
    assert scenario.revision_event_index == 4
    assert execution.stages[0].stage == "initial"
    assert execution.stages[0].visible_event_ids == tuple(
        event.id for event in scenario.bundle.events[:4]
    )
    assert len(execution.stages[0].visible_event_ids) < len(scenario.bundle.events)


def test_revision_stage_sees_the_full_timeline_and_changes_state(corpus) -> None:
    scenario = _by_id(corpus)["scn_show_003"]
    execution = execute_scenario(scenario)
    assert [stage.stage for stage in execution.stages] == ["initial", "revision"]
    assert execution.stages[-1].visible_event_ids == tuple(
        event.id for event in scenario.bundle.events
    )
    assert execution.diff is not None
    assert execution.diff.change_kind.value == "factual"
    assert execution.diff.state_hash_before != execution.diff.state_hash_after


def test_feedback_sequence_moves_weights_not_facts(corpus) -> None:
    scenario = _by_id(corpus)["scn_show_004"]
    execution = execute_scenario(scenario)
    assert [stage.stage for stage in execution.stages] == ["initial", "feedback"]
    assert execution.initial_decision.weights_version == "weights_v1"
    assert execution.decision.weights_version == "weights_v2"
    assert execution.preference_snapshot.version == "weights_v2"
    assert execution.initial_decision.state_hash == execution.decision.state_hash
    assert execution.diff is not None
    assert execution.diff.change_kind.value == "preference"


def test_every_showcase_scenario_runs(corpus) -> None:
    executions = execute_all(list(corpus.scenarios))
    assert [item.scenario.scenario_id for item in executions] == [
        scenario.scenario_id for scenario in corpus.scenarios
    ]
    for execution in executions:
        assert execution.decision.deal_id == execution.scenario.deal_id
        assert execution.state.deal_id == execution.scenario.deal_id


def test_abstention_scenario_is_preserved(corpus) -> None:
    execution = execute_scenario(_by_id(corpus)["scn_show_005"])
    assert execution.decision.diagnosis.status.value == "insufficient_evidence"
    assert execution.decision.diagnosis.primary_code is None


def test_mock_inference_mode_is_refused() -> None:
    with pytest.raises(ArenaExecutionError, match="mock"):
        ArenaInference(mode=InferenceMode.MOCK)


def test_rules_only_cannot_carry_an_llm_client() -> None:
    with pytest.raises(ArenaExecutionError, match="rules_only"):
        ArenaInference(mode=InferenceMode.RULES_ONLY, llm=MockLLMClient())


def test_model_assisted_needs_a_real_explicit_client() -> None:
    with pytest.raises(ArenaExecutionError, match="explicit LLM client"):
        ArenaInference(mode=InferenceMode.MODEL_ASSISTED)
    with pytest.raises(ArenaExecutionError, match="mock provider"):
        ArenaInference(
            mode=InferenceMode.MODEL_ASSISTED,
            llm=MockLLMClient(),
            provider="mock",
            models=("mock-structured-1",),
        )
    with pytest.raises(ArenaExecutionError, match="model ids"):
        ArenaInference(mode=InferenceMode.MODEL_ASSISTED, llm=MockLLMClient(), provider="adaption")


def test_one_broken_case_aborts_with_its_id(corpus, monkeypatch) -> None:
    def broken(self, deal_id, options=None):
        raise RuntimeError("boom")

    monkeypatch.setattr(IntegratedDealEngine, "decide", broken)
    with pytest.raises(ArenaExecutionError, match="scn_show_001.*boom"):
        execute_scenario(_by_id(corpus)["scn_show_001"])


def test_engine_output_is_deterministic_apart_from_decision_id(corpus) -> None:
    scenario = _by_id(corpus)["scn_show_001"]
    first = execute_scenario(scenario)
    second = execute_scenario(scenario)
    assert first.decision.id != second.decision.id  # immutable records, unique by design
    assert first.decision.model_dump(exclude={"id"}) == second.decision.model_dump(exclude={"id"})
    assert first.state.state_hash == second.state.state_hash
