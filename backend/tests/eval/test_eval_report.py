"""Report generation: W0 schema validity, provenance, cost and re-scoring."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.domain.eval import EvalReport
from app.eval.dataset import load_w3_split
from app.eval.llm_baseline import SinglePromptLLM
from app.eval.methods import EvaluationMethod
from app.eval.records import (
    EvalSplit,
    MethodCaseInput,
    MethodCaseOutput,
    MethodDescriptor,
    MethodPrediction,
)
from app.eval.report import BANNER, build_report, render_markdown, rescore_run, write_report
from app.eval.rules import RulesOnlyBaseline
from app.eval.runners import load_rich_predictions, run_dataset
from app.interfaces.llm import LLMRole
from app.providers.mock import MockLLMClient

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)


def _valid_payload() -> dict:
    return {
        "status": "diagnosed",
        "primary_blocker": "terms_usage_rights",
        "predicted_blockers": ["terms_usage_rights"],
        "recommended_action": "propose_usage_terms",
        "alternative_actions": ["counter_offer"],
        "evidence": [],
        "explanation": "unpriced perpetual usage",
        "weights_after": None,
    }


def _run(mini_seeds, tmp_path, extra_methods=None):
    dataset = load_w3_split(mini_seeds, EvalSplit.DEV)
    llm = SinglePromptLLM(
        MockLLMClient({LLMRole.DIAGNOSE: [_valid_payload() for _ in range(20)]}),
        model="mock-structured-1",
    )
    methods = [RulesOnlyBaseline(), llm, *(extra_methods or [])]
    artifacts = run_dataset(
        dataset,
        methods,
        tmp_path / "runs",
        run_id="report_run",
        seed=11,
        bootstrap_samples=200,
    )
    predictions = [item for rows in artifacts.predictions.values() for item in rows]
    report = build_report(
        dataset,
        artifacts.config,
        artifacts.stage_plans,
        predictions,
        now=NOW,
    )
    return dataset, artifacts, report


def test_report_is_internal_and_w0_valid(mini_seeds, tmp_path):
    _dataset, _artifacts, report = _run(mini_seeds, tmp_path)

    assert report.banner == BANNER
    assert report.eval_report.is_internal is True
    assert report.eval_report.splits == {"dev": 2}
    assert set(report.eval_report.systems) == {
        "rules_only",
        "llm_single_prompt",
    }
    assert report.eval_report.metrics
    assert report.eval_report.per_blocker
    # The embedded W0 object re-validates from its own dump.
    EvalReport.model_validate(report.eval_report.model_dump())


def test_extended_report_keeps_inapplicable_metrics(mini_seeds, tmp_path):
    _dataset, _artifacts, report = _run(mini_seeds, tmp_path)

    extended_keys = {(item.system.value, item.key) for item in report.metrics}
    w0_keys = {(item.system.value, item.metric) for item in report.eval_report.metrics}
    inapplicable = {(item.system.value, item.key) for item in report.metrics if not item.applicable}
    assert inapplicable
    assert inapplicable <= extended_keys
    assert not (inapplicable & w0_keys)


def test_report_is_deterministic(mini_seeds, tmp_path):
    dataset, artifacts, first = _run(mini_seeds, tmp_path)
    predictions = [item for rows in artifacts.predictions.values() for item in rows]
    second = build_report(
        dataset,
        artifacts.config,
        artifacts.stage_plans,
        predictions,
        now=NOW,
    )
    assert first.model_dump_json() == second.model_dump_json()


def test_rescore_from_saved_predictions_matches(mini_seeds, tmp_path):
    dataset, artifacts, original = _run(mini_seeds, tmp_path)

    rescored = rescore_run(artifacts.run_dir, dataset, now=NOW)
    assert [item.model_dump() for item in rescored.metrics] == [
        item.model_dump() for item in original.metrics
    ]
    assert [item.model_dump() for item in rescored.paired_comparisons] == [
        item.model_dump() for item in original.paired_comparisons
    ]
    # Re-scoring loads stored predictions; no method is involved.
    assert load_rich_predictions(artifacts.run_dir)


def test_rescore_refuses_a_different_dataset(mini_seeds, tmp_path):
    dataset, artifacts, _report = _run(mini_seeds, tmp_path)
    dataset.dataset_hash = "a-different-corpus"

    with pytest.raises(ValueError, match="different dataset hash"):
        rescore_run(artifacts.run_dir, dataset, now=NOW)


def test_write_report_artifacts_validate_against_w0_schema(mini_seeds, tmp_path):
    _dataset, _artifacts, report = _run(mini_seeds, tmp_path)
    paths = write_report(report, tmp_path / "out")

    assert set(paths) == {"json", "eval_report", "markdown"}
    payload = json.loads(paths["eval_report"].read_text(encoding="utf-8"))
    jsonschema = pytest.importorskip("jsonschema")
    schema_path = Path(__file__).resolve().parents[3] / "contracts" / "schemas" / "eval_report.json"
    jsonschema.validate(payload, json.loads(schema_path.read_text(encoding="utf-8")))
    markdown = paths["markdown"].read_text(encoding="utf-8")
    assert BANNER in markdown
    assert "## Limitations" in markdown
    assert "## Paired comparisons" in markdown


def test_per_family_breakdown_is_present(mini_seeds, tmp_path):
    dataset, _artifacts, report = _run(mini_seeds, tmp_path)
    assert set(report.by_family) == set(dataset.families())


class _UnknownCostMethod(EvaluationMethod):
    def descriptor(self) -> MethodDescriptor:
        return MethodDescriptor(
            name="unknown_cost",
            system="adaption_variant",
            provider="scripted",
            is_mock=True,
        )

    def predict(self, case: MethodCaseInput) -> MethodCaseOutput:
        return MethodCaseOutput(
            case_id=case.case_id,
            predictions=[
                MethodPrediction(
                    case_id=case.case_id,
                    system="adaption_variant",
                    stage=stage.stage,
                    abstained=True,
                    error="provider_down",
                    cost_usd=None,
                )
                for stage in case.stages
            ],
        )


def test_unknown_cost_is_not_counted_as_zero(mini_seeds, tmp_path):
    _dataset, _artifacts, report = _run(mini_seeds, tmp_path, extra_methods=[_UnknownCostMethod()])
    summary = report.cost["adaption_variant"]

    assert summary.cost_reported_usd == 0.0
    assert summary.cases_with_reported_cost == 0
    assert summary.cases_with_unknown_cost == summary.runs
    assert summary.cases_with_unknown_cost > 0
    assert "never as zero" in (summary.notes or "")


def test_markdown_renders_without_error(mini_seeds, tmp_path):
    _dataset, _artifacts, report = _run(mini_seeds, tmp_path)
    markdown = render_markdown(report)

    assert markdown.startswith("# Internal Evaluation Report")
    assert "## Reliability" in markdown
    assert "## Cost" in markdown
    assert "## Prediction counts" in markdown


def test_protocol_artifact_matches_code():
    from app.eval.metrics import PRIMARY_METRICS
    from app.eval.report import LEGACY_PROTOCOL_ID, PROTOCOL_ID

    repo_root = Path(__file__).resolve().parents[3]
    # v1 is historical evidence: preserved byte-for-byte, never re-labelled.
    v1 = json.loads(
        (repo_root / "data" / "eval" / "w4" / "protocol_v1.json").read_text(encoding="utf-8")
    )
    assert v1["protocol_id"] == LEGACY_PROTOCOL_ID
    assert v1["status"] == "pre_registered"
    assert v1["repetitions"] == 1
    # v2 is the methodology the code implements now.
    v2 = json.loads(
        (repo_root / "data" / "eval" / "w4" / "protocol_v2.json").read_text(encoding="utf-8")
    )
    assert v2["protocol_id"] == PROTOCOL_ID
    assert v2["supersedes"] == LEGACY_PROTOCOL_ID
    assert v2["status"] == "pre_registered"
    assert set(v2["metrics"]["primary"]) == PRIMARY_METRICS
    assert v2["repetitions"] == 1
    assert v2["statistics"]["resampling_unit"] == "scenario"
