"""Contract tests: every fixture must validate, round-trip and stay evidence-grounded."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.api import contracts as api
from app.domain import context, intelligence
from app.domain import eval as eval_contracts

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "contracts" / "fixtures"

FIXTURE_MODELS = {
    "deal_usage_rights_stall.json": context.DealBundle,
    "deal_state_usage_rights.json": context.DealState,
    "decision_usage_rights.json": intelligence.Decision,
    "feedback_usage_rights.json": intelligence.DecisionFeedback,
    "preference_snapshot_v2.json": intelligence.PreferenceSnapshot,
    "scenario_spec_usage_rights.json": eval_contracts.ScenarioSpec,
    "scenario_spec_insufficient_evidence.json": eval_contracts.ScenarioSpec,
    "scenario_spec_healthy_wait.json": eval_contracts.ScenarioSpec,
    "scenario_spec_adaptation.json": eval_contracts.ScenarioSpec,
    "dataset_manifest_example.json": eval_contracts.DatasetManifest,
    "prediction_record_example.json": eval_contracts.PredictionRecord,
    "eval_report_example.json": eval_contracts.EvalReport,
    "decision_diff_example.json": intelligence.DecisionDiff,
    "operations_queue_response.json": api.OperationsQueueResponse,
}


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("file_name,model", FIXTURE_MODELS.items())
def test_fixture_round_trips(file_name: str, model: type) -> None:
    payload = load_fixture(file_name)
    parsed = model.model_validate(payload)
    assert model.model_validate(parsed.model_dump(mode="json", exclude_unset=True)) == parsed


def _assert_refs_are_grounded(refs, events: dict[str, context.Event]) -> None:
    assert refs, "expected at least one evidence reference"
    for ref in refs:
        assert ref.event_id in events, f"unknown event {ref.event_id}"
        assert ref.quote in events[ref.event_id].raw_text, (
            f"quote does not occur in {ref.event_id}: {ref.quote!r}"
        )


def test_deal_state_evidence_is_grounded() -> None:
    bundle = context.DealBundle.model_validate(load_fixture("deal_usage_rights_stall.json"))
    state = context.DealState.model_validate(load_fixture("deal_state_usage_rights.json"))
    events = {event.id: event for event in bundle.events}
    assert state.deal_id == bundle.deal.id
    refs = [ref for claim in state.claims for ref in claim.evidence]
    refs += [ref for dep in state.dependencies for ref in dep.evidence]
    refs += [ref for commitment in state.commitments for ref in commitment.evidence]
    _assert_refs_are_grounded(refs, events)


def test_decision_evidence_is_grounded() -> None:
    bundle = context.DealBundle.model_validate(load_fixture("deal_usage_rights_stall.json"))
    decision = intelligence.Decision.model_validate(load_fixture("decision_usage_rights.json"))
    events = {event.id: event for event in bundle.events}
    assert decision.deal_id == bundle.deal.id
    refs = [ref for hypothesis in decision.diagnosis.hypotheses for ref in hypothesis.evidence]
    refs += [ref for candidate in decision.candidates for ref in candidate.evidence]
    refs += decision.explanation.evidence_highlights
    _assert_refs_are_grounded(refs, events)


def test_preference_updates_are_bounded_and_explained() -> None:
    snapshot = intelligence.PreferenceSnapshot.model_validate(
        load_fixture("preference_snapshot_v2.json")
    )
    assert snapshot.updates
    for update in snapshot.updates:
        assert update.bounded
        assert abs(update.after - update.before) <= 0.05 + 1e-9
        assert update.explanation.strip()


def test_scenario_is_listed_in_manifest() -> None:
    spec = eval_contracts.ScenarioSpec.model_validate(
        load_fixture("scenario_spec_usage_rights.json")
    )
    manifest = eval_contracts.DatasetManifest.model_validate(
        load_fixture("dataset_manifest_example.json")
    )
    assert spec.id in manifest.scenario_ids
    assert spec.template_family in manifest.template_families


def test_prediction_belongs_to_manifest() -> None:
    prediction = eval_contracts.PredictionRecord.model_validate(
        load_fixture("prediction_record_example.json")
    )
    manifest = eval_contracts.DatasetManifest.model_validate(
        load_fixture("dataset_manifest_example.json")
    )
    assert prediction.scenario_id in manifest.scenario_ids


def test_eval_report_is_internal_only() -> None:
    report = eval_contracts.EvalReport.model_validate(load_fixture("eval_report_example.json"))
    assert report.is_internal
    assert report.limitations


def test_scenario_spec_supports_abstention_without_fake_blockers() -> None:
    spec = eval_contracts.ScenarioSpec.model_validate(
        load_fixture("scenario_spec_insufficient_evidence.json")
    )
    assert spec.hidden_blockers == []
    assert spec.expected_status is intelligence.DiagnosisStatus.INSUFFICIENT_EVIDENCE
    assert spec.ambiguous


def test_scenario_spec_rejects_abstention_with_hidden_blockers() -> None:
    payload = load_fixture("scenario_spec_insufficient_evidence.json")
    payload["hidden_blockers"] = ["terms_usage_rights"]
    with pytest.raises(ValidationError):
        eval_contracts.ScenarioSpec.model_validate(payload)


def test_scenario_spec_supports_healthy_wait() -> None:
    spec = eval_contracts.ScenarioSpec.model_validate(
        load_fixture("scenario_spec_healthy_wait.json")
    )
    assert spec.hidden_blockers == []
    assert spec.expected_status is intelligence.DiagnosisStatus.NO_ACTIVE_BLOCKER
    assert "wait_for_trigger" in [action.value for action in spec.acceptable_actions]


def test_scenario_spec_rejects_healthy_wait_with_blockers() -> None:
    payload = load_fixture("scenario_spec_healthy_wait.json")
    payload["hidden_blockers"] = ["terms_exclusivity"]
    with pytest.raises(ValidationError):
        eval_contracts.ScenarioSpec.model_validate(payload)


def test_revision_scenario_requires_post_revision_actions() -> None:
    payload = load_fixture("scenario_spec_adaptation.json")
    payload["acceptable_actions_after_revision"] = []
    with pytest.raises(ValidationError):
        eval_contracts.ScenarioSpec.model_validate(payload)


def test_feedback_scenario_requires_post_feedback_actions() -> None:
    payload = load_fixture("scenario_spec_adaptation.json")
    payload["feedback_event"] = None
    with pytest.raises(ValidationError):
        eval_contracts.ScenarioSpec.model_validate(payload)


def test_causal_role_modality_and_party_are_exercised() -> None:
    decision = intelligence.Decision.model_validate(load_fixture("decision_usage_rights.json"))
    roles = [hypothesis.causal_role for hypothesis in decision.diagnosis.hypotheses]
    assert roles[0] is intelligence.CausalRole.ROOT_CAUSE
    assert intelligence.CausalRole.SYMPTOM in roles
    state = context.DealState.model_validate(load_fixture("deal_state_usage_rights.json"))
    assert all(claim.modality is not None for claim in state.claims)
    parties = {claim.party for claim in state.claims}
    assert context.PartyRole.BRAND in parties
    assert context.PartyRole.SYSTEM in parties


def test_no_active_blocker_diagnosis_must_not_list_blockers() -> None:
    with pytest.raises(ValidationError):
        intelligence.DiagnosisResult.model_validate(
            {
                "deal_id": "deal_001",
                "status": "no_active_blocker",
                "hypotheses": [{"code": "terms_usage_rights", "confidence": 0.4, "rationale": "x"}],
                "primary_code": None,
            }
        )
    result = intelligence.DiagnosisResult.model_validate(
        {
            "deal_id": "deal_001",
            "status": "no_active_blocker",
            "hypotheses": [],
            "primary_code": None,
        }
    )
    assert result.hypotheses == []


def test_degraded_decision_requires_a_reason() -> None:
    payload = load_fixture("decision_usage_rights.json")
    payload["engine_mode"] = "rules_only"
    payload["degraded_reasons"] = []
    with pytest.raises(ValidationError):
        intelligence.Decision.model_validate(payload)
    payload["degraded_reasons"] = ["Model provider unavailable; deterministic rules only."]
    decision = intelligence.Decision.model_validate(payload)
    assert decision.engine_mode is intelligence.EngineMode.RULES_ONLY


def test_preference_diff_is_distinct_from_factual_diff() -> None:
    diff = intelligence.DecisionDiff.model_validate(load_fixture("decision_diff_example.json"))
    assert diff.change_kind is intelligence.DiffKind.PREFERENCE
    assert diff.state_hash_before == diff.state_hash_after
    assert diff.weights_version_before != diff.weights_version_after
    assert diff.fact_changes == []


def test_preference_update_actually_flips_the_ranking() -> None:
    decision = intelligence.Decision.model_validate(load_fixture("decision_usage_rights.json"))
    snapshot = intelligence.PreferenceSnapshot.model_validate(
        load_fixture("preference_snapshot_v2.json")
    )
    diff = intelligence.DecisionDiff.model_validate(load_fixture("decision_diff_example.json"))
    weights = snapshot.weights.as_dict()
    before = {score.candidate_id: score for score in decision.ranking.ranked}
    after = {
        candidate_id: sum(
            component.normalized * weights[component.name] for component in score.components
        )
        for candidate_id, score in before.items()
    }
    for change in diff.ranking_changes:
        assert change.before_score == pytest.approx(before[change.candidate_id].total)
        assert change.after_score == pytest.approx(after[change.candidate_id], abs=1e-9)
    assert before["act_propose_terms"].total > before["act_counter_perpetual"].total
    assert after["act_counter_perpetual"] > after["act_propose_terms"]


def test_relationship_risk_is_documented_as_safety_polarity() -> None:
    description = intelligence.ObjectiveWeights.model_fields["relationship_risk"].description or ""
    assert "higher-is-safer" in description
    assert "1 - risk" in description


def test_fixtures_use_only_fictional_brands() -> None:
    real_brands = [
        "Gymshark",
        "Celsius",
        "Nike",
        "SKIMS",
        "GNC",
        "Cal AI",
        "5-Hour Energy",
        "Darc Sport",
        "BetterMe",
        "Teveo",
        "Eato",
        "Alpha Lion",
        "AYBL",
    ]
    for path in FIXTURES.glob("*.json"):
        text = path.read_text(encoding="utf-8")
        for brand in real_brands:
            assert brand not in text, f"real brand {brand!r} found in {path.name}"
