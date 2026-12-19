"""Mapping: schema-shaped entries, verified evidence, preserved policy blocks."""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.arena.execution import execute_scenario
from app.arena.mapping import ArenaMappingError, _findings, map_entry
from app.context.text import contains_quote
from app.domain.intelligence import ConstraintSeverity


def _by_id(corpus) -> dict:
    return {scenario.scenario_id: scenario for scenario in corpus.scenarios}


def _entry_for(corpus, scenario_id: str) -> dict:
    entry, _ = map_entry(execute_scenario(_by_id(corpus)[scenario_id]))
    return entry


def test_entry_uses_only_schema_fields(document, schema) -> None:
    definition = schema["$defs"]["ArenaEntry"]
    allowed = set(definition["properties"])
    required = set(definition["required"])
    for entry in document["entries"]:
        assert required <= set(entry)
        assert set(entry) <= allowed


def test_every_entry_preserves_invariants(document) -> None:
    for entry in document["entries"]:
        assert entry["safety_invariants"] == {
            "all_quotes_verified": True,
            "recommended_action_unblocked": True,
            "external_actions_simulated_only": True,
            "confidence_is_heuristic_not_probability": True,
        }
        assert entry["engine_mode"] == "rules_only"
        assert entry["degraded_reasons"]
        action = entry["recommended_action"]
        if action is not None:
            assert action["simulated_only"] is True
            assert 0.0 <= action["heuristic_confidence"] <= 1.0
            blocked = {item["candidate_id"] for item in entry["blocked_actions"]}
            assert action["candidate_id"] not in blocked


def test_abstention_maps_to_null_primary_blocker(document) -> None:
    entry = next(item for item in document["entries"] if item["scenario_id"] == "scn_show_005")
    assert entry["diagnosis"]["status"] == "insufficient_evidence"
    assert entry["diagnosis"]["abstained"] is True
    assert entry["diagnosis"]["primary_blocker"] is None
    assert entry["diagnosis"]["hypotheses"] == []


def test_evidence_is_verbatim_and_points_at_real_events(corpus, document) -> None:
    scenarios = _by_id(corpus)
    checked = 0
    for entry in document["entries"]:
        events = {
            event.id: event.raw_text for event in scenarios[entry["scenario_id"]].bundle.events
        }
        for ref in _refs(entry):
            checked += 1
            assert ref["event_id"] in events
            assert contains_quote(events[ref["event_id"]], ref["quote"])
    assert checked > 0


def _refs(value: object) -> list[dict]:
    found: list[dict] = []
    if isinstance(value, dict):
        if isinstance(value.get("event_id"), str) and isinstance(value.get("quote"), str):
            found.append(value)
        for item in value.values():
            found.extend(_refs(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_refs(item))
    return found


def test_ranked_alternatives_exclude_the_recommendation(document) -> None:
    for entry in document["entries"]:
        action = entry["recommended_action"]
        ids = [item["candidate_id"] for item in entry["ranked_alternatives"]]
        if action is not None:
            assert action["candidate_id"] not in ids
        totals = [item["total_score"] for item in entry["ranked_alternatives"]]
        assert totals == sorted(totals, reverse=True)


def test_policy_blocks_are_preserved_not_promoted(corpus) -> None:
    entry = _entry_for(corpus, "scn_show_001")
    assert entry["blocked_actions"], "showcase 001 should have at least one hard block"
    for finding in entry["blocked_actions"]:
        assert finding["reason"]
        assert finding["policy_id"]


def test_unverified_quote_aborts_the_export(corpus) -> None:
    execution = execute_scenario(_by_id(corpus)["scn_show_001"])
    decision = execution.decision
    hypothesis = decision.diagnosis.hypotheses[0]
    assert hypothesis.evidence
    bad_ref = hypothesis.evidence[0].model_copy(update={"quote": "quote that is not there"})
    bad_hypothesis = hypothesis.model_copy(update={"evidence": [bad_ref, *hypothesis.evidence[1:]]})
    bad_diagnosis = decision.diagnosis.model_copy(
        update={
            "hypotheses": [bad_hypothesis, *decision.diagnosis.hypotheses[1:]],
        }
    )
    with pytest.raises(ArenaMappingError, match="not verbatim"):
        map_entry(
            replace(execution, decision=decision.model_copy(update={"diagnosis": bad_diagnosis}))
        )


def test_unknown_evidence_event_aborts_the_export(corpus) -> None:
    execution = execute_scenario(_by_id(corpus)["scn_show_001"])
    decision = execution.decision
    hypothesis = decision.diagnosis.hypotheses[0]
    bad_ref = hypothesis.evidence[0].model_copy(update={"event_id": "evt_does_not_exist"})
    bad_hypothesis = hypothesis.model_copy(update={"evidence": [bad_ref, *hypothesis.evidence[1:]]})
    bad_diagnosis = decision.diagnosis.model_copy(
        update={"hypotheses": [bad_hypothesis, *decision.diagnosis.hypotheses[1:]]}
    )
    with pytest.raises(ArenaMappingError, match="not an event visible"):
        map_entry(
            replace(execution, decision=decision.model_copy(update={"diagnosis": bad_diagnosis}))
        )


def test_blocked_recommendation_aborts_the_export(corpus, monkeypatch) -> None:
    execution = execute_scenario(_by_id(corpus)["scn_show_001"])
    recommended = execution.decision.ranking.recommended_candidate_id
    assert recommended is not None

    def fake_findings(checks, candidates, severity):
        if severity is ConstraintSeverity.BLOCK:
            return [
                {
                    "candidate_id": recommended,
                    "action_type": "propose_usage_terms",
                    "policy_id": "policy_fake",
                    "reason": "injected for the failure-path test",
                }
            ]
        return []

    monkeypatch.setattr("app.arena.mapping._findings", fake_findings)
    with pytest.raises(ArenaMappingError, match="recommended_action_unblocked"):
        map_entry(execution)


def test_non_simulated_action_aborts_the_export(corpus) -> None:
    execution = execute_scenario(_by_id(corpus)["scn_show_001"])
    decision = execution.decision
    stripped = [
        candidate.model_copy(
            update={
                "params": {
                    key: value for key, value in candidate.params.items() if key != "execution"
                }
            }
        )
        for candidate in decision.candidates
    ]
    with pytest.raises(ArenaMappingError, match="external_actions_simulated_only"):
        map_entry(replace(execution, decision=decision.model_copy(update={"candidates": stripped})))


def test_findings_split_block_from_warn(corpus) -> None:
    execution = execute_scenario(_by_id(corpus)["scn_show_001"])
    candidates = {candidate.id: candidate for candidate in execution.decision.candidates}
    blocked = _findings(execution.decision.checks, candidates, ConstraintSeverity.BLOCK)
    warnings = _findings(execution.decision.checks, candidates, ConstraintSeverity.WARN)
    assert blocked and warnings
    assert all(item["reason"] and item["policy_id"] for item in blocked + warnings)
    assert all(item["action_type"] for item in blocked + warnings)
