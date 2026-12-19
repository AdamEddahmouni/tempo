"""Contract tests: every fixture must validate, round-trip and stay evidence-grounded."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.api import contracts as api
from app.domain import context, eval as eval_contracts, intelligence

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "contracts" / "fixtures"

FIXTURE_MODELS = {
    "deal_usage_rights_stall.json": context.DealBundle,
    "deal_state_usage_rights.json": context.DealState,
    "decision_usage_rights.json": intelligence.Decision,
    "feedback_usage_rights.json": intelligence.DecisionFeedback,
    "preference_snapshot_v2.json": intelligence.PreferenceSnapshot,
    "scenario_spec_usage_rights.json": eval_contracts.ScenarioSpec,
    "dataset_manifest_example.json": eval_contracts.DatasetManifest,
    "prediction_record_example.json": eval_contracts.PredictionRecord,
    "eval_report_example.json": eval_contracts.EvalReport,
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
