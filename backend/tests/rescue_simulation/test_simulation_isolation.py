"""Isolation: the simulation cannot mutate state, preferences, decisions or the world."""

from __future__ import annotations

import copy
import socket
from datetime import datetime, timedelta

import pytest

from app.actions.engine import ActionEngine
from app.actions.preferences import PreferenceManager
from app.rescue_simulation import (
    SimulationChanges,
    SimulationMode,
    SimulationResult,
    StalePreviewError,
    build_sandbox,
    ensure_preview_current,
    simulate,
)
from tests.rescue_simulation.conftest import NOW, make_snapshot


def _forbidden(*args, **kwargs):
    raise AssertionError("the simulator must never reach this code path")


def test_repeated_simulation_is_deterministic(snapshot) -> None:
    changes = SimulationChanges(
        brand_budget_cents=1_300_000,
        usage_duration_days=90,
        exclusivity_duration_days=20,
        existing_partner_carveout="Nike",
    )
    first = simulate(snapshot, changes, NOW)
    second = simulate(snapshot, changes, NOW)
    assert first.model_dump(mode="json") == second.model_dump(mode="json")


def test_state_object_is_never_mutated(snapshot) -> None:
    before = snapshot.state.model_dump(mode="json")
    declared = snapshot.state.state_hash
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=1_300_000), NOW)
    assert snapshot.state.model_dump(mode="json") == before
    assert snapshot.state.state_hash == declared
    assert result.guards.original_state_hash == declared
    assert result.guards.state_preserved
    assert result.guards.canonical_state_hash_before == (result.guards.canonical_state_hash_after)


def test_context_is_never_mutated(snapshot) -> None:
    before = copy.deepcopy(snapshot.context)
    simulate(
        snapshot,
        SimulationChanges(
            brand_budget_cents=1_300_000,
            paid_usage="removed",
            existing_partner_carveout="Nike",
        ),
        NOW,
    )
    assert snapshot.context == before
    assert snapshot.context.brand_budget_ceiling_cents == 1_000_000
    assert snapshot.context.exclusivity_carveouts_granted == ()


def test_feedback_and_preference_updates_are_never_applied(monkeypatch, snapshot) -> None:
    monkeypatch.setattr(PreferenceManager, "apply_feedback", _forbidden)
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=1_300_000), NOW)
    assert result.guards.preference_state_unchanged


def test_no_decision_cycle_is_built(monkeypatch, snapshot) -> None:
    # Candidate generation and ranking are authorized stages; assembling a
    # Decision (which could be recorded or approved) is not.
    monkeypatch.setattr(ActionEngine, "build_cycle", _forbidden)
    result = simulate(snapshot, SimulationChanges(exclusivity_duration_days=20), NOW)
    assert result.mode is SimulationMode.ISOLATED_POLICY_REPLAY
    assert "decision" not in SimulationResult.model_fields


def test_candidate_and_ranking_replay_runs_without_a_model(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(exclusivity_duration_days=20), NOW)
    assert result.ranked_replay is not None
    assert result.ranked_replay.candidates_generated > 0
    assert result.ranked_replay.weights_source in {"snapshot", "sandbox_default"}
    assert "isolated_candidate_replay" in result.capabilities
    assert "isolated_ranked_replay" in result.capabilities
    assert result.simulation_tier == "isolated_ranked_replay"
    assert result.guards.llm_attached is False


def test_no_network_is_used(monkeypatch, snapshot) -> None:
    monkeypatch.setattr(socket, "socket", _forbidden)
    monkeypatch.setattr(socket, "create_connection", _forbidden)
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=1_300_000), NOW)
    assert result.guards.paid_calls == 0


def test_no_database_connection_is_opened(monkeypatch, snapshot) -> None:
    import sqlite3

    monkeypatch.setattr(sqlite3, "connect", _forbidden)
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=1_300_000), NOW)
    assert result.guards.database_attached is False


def test_no_llm_or_store_is_attached(snapshot) -> None:
    sandbox = build_sandbox(evaluation_time=NOW, context=snapshot.context)
    assert sandbox.engine.llm is None
    assert not hasattr(sandbox.engine, "_store")
    assert sandbox.preferences.capture_state() == sandbox.preference_state_before

    result = simulate(snapshot, SimulationChanges(), NOW)
    assert result.engine_result is not None
    assert result.engine_result.llm_attached is False
    assert result.engine_result.store_attached is False
    assert result.guards.llm_attached is False
    assert result.guards.database_attached is False


def test_no_decision_is_recorded_and_no_external_action_is_taken(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=1_300_000), NOW)
    assert result.guards.decision_recorded is False
    assert result.guards.external_action_taken is False
    assert result.guards.paid_calls == 0
    assert not hasattr(result, "decision")


def test_stale_when_evaluation_time_precedes_the_snapshot(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(), NOW - timedelta(hours=2))
    assert result.stale
    assert any("before" in reason.lower() for reason in result.stale_reasons)


def test_missing_state_hash_is_reported_as_unverifiable() -> None:
    snapshot = make_snapshot(state_hash=None)
    result = simulate(snapshot, SimulationChanges(), NOW)
    assert result.stale
    assert any("state hash" in reason for reason in result.stale_reasons)


def test_preview_is_bound_to_its_snapshot() -> None:
    snapshot = make_snapshot()
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=1_300_000), NOW)
    ensure_preview_current(result, snapshot)

    other = make_snapshot(captured_at=NOW + timedelta(minutes=5))
    with pytest.raises(StalePreviewError):
        ensure_preview_current(result, other)


def test_naive_evaluation_time_is_rejected(snapshot) -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        simulate(snapshot, SimulationChanges(), datetime(2026, 12, 19, 18, 0))


def test_commercial_preview_is_never_labelled_as_engine_replay(snapshot) -> None:
    result = simulate(
        snapshot,
        SimulationChanges(brand_budget_cents=1_300_000),
        NOW,
        enable_engine_replay=False,
    )
    assert result.mode is SimulationMode.COMMERCIAL_PREVIEW
    assert result.engine_result is None
    assert "summary only" in result.stage_scope
