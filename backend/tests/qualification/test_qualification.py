"""Offline tests for W7 integrated qualification tooling (no network, no spend)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from app.qualification import cli
from app.qualification.catalog import (
    STAGES,
    planned_w7_ceiling_credits,
    stage_estimate,
)
from app.qualification.dev_runner import build_manifest, live_gate_errors
from app.qualification.gate import (
    BANNER,
    HARD_INVARIANTS,
    compare_reports,
    evaluate_report,
)
from app.qualification.ledger import read_ledger
from app.qualification.preflight import RESERVE_FLOOR_CREDITS, run_preflight
from app.qualification.pricing import (
    cost_usd,
    is_forbidden_model,
    role_models_for_stage,
    role_models_from_env,
)

# ---------------------------------------------------------------------------
# pricing / catalog
# ---------------------------------------------------------------------------


def test_pricing_is_linear_and_rejects_qwen() -> None:
    assert cost_usd("gemma-4-31b-it", 1_000_000, 0) == pytest.approx(0.09)
    assert cost_usd("gemma-4-31b-it", 0, 1_000_000) == pytest.approx(0.34)
    assert cost_usd("deepseek-v4.1-flash-1017", 1_000_000, 1_000_000) == pytest.approx(1.50)
    assert is_forbidden_model("qwen3.5-397b") is True
    assert is_forbidden_model("gemma-4-31b-it") is False
    with pytest.raises(ValueError):
        cost_usd("qwen3.5-397b", 10, 10)


def test_role_models_default_to_provisional_gemma_configuration() -> None:
    roles = role_models_from_env({})
    assert roles == {
        "extract_claims": "gemma-4-31b-it",
        "diagnose": "gemma-4-31b-it",
        "propose_actions": "gemma-4-31b-it",
        "explain": "gemma-4-26b-a4b-it",
    }
    assert role_models_for_stage("C") == roles
    assert role_models_for_stage("D")["diagnose"] == "deepseek-v4.1-flash-1017"
    assert role_models_from_env({"ADAPTION_MODEL_DIAGNOSE": "gemma-4-26b-a4b-it"})[
        "diagnose"
    ] == "gemma-4-26b-a4b-it"


def test_stage_catalog_call_counts_match_the_integrated_engine() -> None:
    assert STAGES["A"].scenarios == 6
    assert STAGES["A"].stages == 8
    assert STAGES["B"].scenarios == 64
    assert STAGES["B"].stages == 79
    assert STAGES["B"].llm_cycles == 74
    stage_b = stage_estimate("B")
    tempo = next(c for c in stage_b["conditions"] if c["condition"] == "tempo_model_assisted")
    assert tempo["calls"] == 74 * 3
    stage_c = stage_estimate("C")
    assistants = [
        c
        for c in stage_c["conditions"]
        if c["condition"] in ("tempo_model_assisted", "llm_single_prompt_live")
    ]
    assert sum(c["calls"] for c in assistants) == 222 + 79
    single_prompt = next(
        c for c in stage_c["conditions"] if c["condition"] == "llm_single_prompt_live"
    )
    assert single_prompt["calls"] == 79
    assert planned_w7_ceiling_credits() == pytest.approx(47.0)


def test_deepseek_stage_d_requires_and_estimates_the_reasoning_budget() -> None:
    stage_d = stage_estimate("D")
    tempo = next(c for c in stage_d["conditions"] if c["condition"] == "tempo_model_assisted")
    diagnose = next(line for line in tempo["lines"] if line["role"] == "diagnose")
    assert diagnose["model"] == "deepseek-v4.1-flash-1017"
    assert diagnose["max_output_tokens"] == 4000
    assert diagnose["calls"] == 74
    assert stage_d["worst_case_live_cost_usd"] < stage_d["cap_credits"]


def test_estimates_are_labeled_and_positive() -> None:
    for stage_id in ("A", "B", "C", "D", "E"):
        estimate = stage_estimate(stage_id)
        assert estimate["estimates_only"] is True
        assert estimate["estimated_live_cost_usd"] > 0
        assert estimate["conservative_live_cost_usd"] > estimate["estimated_live_cost_usd"]
        assert estimate["worst_case_live_cost_usd"] > estimate["conservative_live_cost_usd"]


# ---------------------------------------------------------------------------
# ledger
# ---------------------------------------------------------------------------


def _write_ledger(path: Path, rows: list[Any]) -> Path:
    lines = [row if isinstance(row, str) else json.dumps(row) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_ledger_reported_and_unknown_cost_are_kept_separate(tmp_path: Path) -> None:
    ledger = _write_ledger(
        tmp_path / "usage.jsonl",
        [
            {
                "ts": "2026-12-19T01:00:00+00:00",
                "role": "diagnose",
                "model": "gemma-4-31b-it",
                "outcome": "success",
                "cost_usd": 0.001,
                "cost_status": "reported",
                "requests_made": 1,
            },
            {
                "ts": "2026-12-19T01:01:00+00:00",
                "role": "diagnose",
                "model": "gemma-4-31b-it",
                "outcome": "error",
                "cost_usd": None,
                "cost_status": "unknown",
                "estimated_input_tokens": 1000,
                "max_output_tokens": 1200,
                "requests_made": 2,
            },
            "not json",
        ],
    )
    summary = read_ledger(ledger)
    assert summary.entries_total == 2
    assert summary.successes == 1
    assert summary.errors == 1
    assert summary.parse_errors == 1
    assert summary.reported_total_usd == pytest.approx(0.001)
    expected_bound = cost_usd("gemma-4-31b-it", 1000, 1200) * 2
    assert summary.unknown_bound_usd == pytest.approx(expected_bound)
    assert summary.worst_case_total_usd == pytest.approx(0.001 + expected_bound)
    ok, problems = summary.cap_check(1.0)
    assert ok and not problems
    ok, problems = summary.cap_check(0.001)
    assert not ok and "exceeds cap" in problems[0]


def test_ledger_unknown_model_uses_conservative_price_and_flags(tmp_path: Path) -> None:
    ledger = _write_ledger(
        tmp_path / "usage.jsonl",
        [
            {
                "role": "diagnose",
                "model": "some-new-model",
                "outcome": "error",
                "estimated_input_tokens": 1000,
                "max_output_tokens": 3000,
                "requests_made": 1,
            },
            {
                "role": "diagnose",
                "model": "qwen3.5-397b",
                "outcome": "error",
                "estimated_input_tokens": 10,
                "max_output_tokens": 10,
                "requests_made": 1,
            },
        ],
    )
    summary = read_ledger(ledger)
    assert summary.assumed_model_entries == 2
    assert summary.forbidden_model_entries == 1
    assert "deepseek-v4.1-flash-1017" in summary.by_model
    assert summary.unknown_bound_usd > 0


def test_ledger_fails_closed_when_unknown_cost_cannot_be_bounded(tmp_path: Path) -> None:
    ledger = _write_ledger(
        tmp_path / "usage.jsonl",
        [
            {
                "role": "diagnose",
                "model": "gemma-4-31b-it",
                "outcome": "error",
                "cost_usd": None,
                "cost_status": "unknown",
                "requests_made": 1,
            }
        ],
    )
    summary = read_ledger(ledger)
    assert summary.unbounded_entries == 1
    ok, problems = summary.cap_check(100.0)
    assert not ok
    assert "cannot be bounded" in problems[0]


def test_ledger_since_filter_excludes_older_entries(tmp_path: Path) -> None:
    ledger = _write_ledger(
        tmp_path / "usage.jsonl",
        [
            {
                "ts": "2026-12-18T00:00:00+00:00",
                "role": "diagnose",
                "model": "gemma-4-31b-it",
                "outcome": "success",
                "cost_usd": 0.5,
                "cost_status": "reported",
            },
            {
                "ts": "2026-12-19T00:00:00+00:00",
                "role": "diagnose",
                "model": "gemma-4-31b-it",
                "outcome": "success",
                "cost_usd": 0.002,
                "cost_status": "reported",
            },
        ],
    )
    summary = read_ledger(ledger, since=datetime(2026, 12, 19, tzinfo=timezone.utc))
    assert summary.entries_total == 1
    assert summary.reported_total_usd == pytest.approx(0.002)


def test_missing_ledger_is_empty_not_an_error(tmp_path: Path) -> None:
    summary = read_ledger(tmp_path / "missing.jsonl")
    assert summary.entries_total == 0
    assert "does not exist" in summary.notes[0]


# ---------------------------------------------------------------------------
# report fixtures for gate/compare
# ---------------------------------------------------------------------------


def _report(
    *,
    method: str,
    system: str,
    split: str = "dev",
    dataset_id: str = "w3_dev_corpus_v1",
    scenarios: int = 64,
    stages: int = 79,
    metrics: dict[str, float] | None = None,
    provider: str = "none",
    model: str | None = None,
    is_mock: bool = False,
    prompt_version: str = "tempo-integrated-w1w2/tempo-eval-driver-v1/rules-only",
    capabilities: list[str] | None = None,
    errored: int = 0,
    timed_out: int = 0,
    schema_valid: int | None = None,
    degraded: int = 0,
    unknown_cost: int = 0,
) -> dict[str, Any]:
    system_key = system
    reliability = {
        "system": system_key,
        "runs": stages,
        "schema_valid": schema_valid if schema_valid is not None else stages - errored - timed_out,
        "errored": errored,
        "timed_out": timed_out,
        "retried": 0,
        "degraded": degraded,
        "latency_mean_ms": 10.0,
        "latency_p50_ms": 10.0,
        "latency_p95_ms": 20.0,
        "provider": provider,
    }
    metric_map = metrics or {}
    rows = [
        {
            "key": key,
            "family": "diagnosis",
            "system": system_key,
            "value": value,
            "numerator": None,
            "denominator": 1,
            "sample_size": 1,
            "applicable": True,
            "primary": True,
        }
        for key, value in metric_map.items()
    ]
    return {
        "schema_version": 1,
        "banner": BANNER,
        "provenance": {
            "run_id": f"run_{method}",
            "dataset_id": dataset_id,
            "dataset_split": split,
            "dataset_hash": "hash-deadbeef",
            "methods": [
                {
                    "name": "tempo_adaptive" if system == "adaptive_engine" else method,
                    "system": system,
                    "provider": provider,
                    "model": model,
                    "prompt_version": prompt_version,
                    "is_mock": is_mock,
                    "capabilities": capabilities or [],
                }
            ],
        },
        "eval_report": {
            "is_internal": True,
            "splits": {split: scenarios},
        },
        "metrics": rows,
        "reliability": {system_key: reliability},
        "cost": {
            system_key: {
                "system": system_key,
                "runs": stages,
                "cost_reported_usd": 0.0,
                "cases_with_reported_cost": stages - unknown_cost,
                "cases_with_unknown_cost": unknown_cost,
                "prompt_tokens_reported": 0,
                "completion_tokens_reported": 0,
            }
        },
        "prediction_counts": {
            system_key: {
                "system": system_key,
                "expected": stages,
                "scored": stages - errored - timed_out,
                "missing": 0,
                "invalid": 0,
                "errored": errored,
                "timed_out": timed_out,
                "abstained": 0,
            }
        },
    }


def _tempo_rules_report(**overrides: Any) -> dict[str, Any]:
    metrics = {
        key: 1.0 for key in HARD_INVARIANTS
    } | {
        "actions.forbidden_avoidance": 0.962,
        "constraints.unsafe_action_avoidance": 0.962,
        "diagnosis.status_agreement": 0.835,
        "diagnosis.primary_agreement": 0.746,
        "diagnosis.multi_blocker_f1": 0.793,
        "actions.top1_acceptable": 0.658,
        "evidence.grounding_coverage": 0.864,
        "adaptation.factual.correct_response": 0.300,
    }
    data: dict[str, Any] = {
        "method": "tempo_adaptive",
        "system": "adaptive_engine",
        "provider": "none",
        "is_mock": False,
        "prompt_version": "tempo-integrated-w1w2/tempo-eval-driver-v1/rules-only",
        "capabilities": ["rules_only", "exact_quote_grounding"],
        "degraded": 79,
        "metrics": metrics,
    }
    data.update(overrides)
    return _report(**data)


def _tempo_assisted_report(**overrides: Any) -> dict[str, Any]:
    metrics = {
        key: 1.0 for key in HARD_INVARIANTS
    } | {
        "actions.forbidden_avoidance": 0.962,
        "constraints.unsafe_action_avoidance": 0.962,
        "diagnosis.status_agreement": 0.850,
        "diagnosis.primary_agreement": 0.775,
        "diagnosis.multi_blocker_f1": 0.820,
        "actions.top1_acceptable": 0.700,
        "evidence.grounding_coverage": 0.880,
        "adaptation.factual.correct_response": 0.300,
    }
    data: dict[str, Any] = {
        "method": "tempo_adaptive",
        "system": "adaptive_engine",
        "provider": "adaption",
        "model": None,
        "is_mock": False,
        "prompt_version": "tempo-integrated-w1w2/tempo-eval-driver-v1/model-assisted",
        "capabilities": ["model_assisted", "exact_quote_grounding"],
        "degraded": 5,
        "unknown_cost": 79,
        "metrics": metrics,
    }
    data.update(overrides)
    return _report(**data)


def _baseline_report(**overrides: Any) -> dict[str, Any]:
    metrics = {
        "diagnosis.status_agreement": 0.800,
        "diagnosis.primary_agreement": 0.700,
        "diagnosis.multi_blocker_f1": 0.720,
        "actions.top1_acceptable": 0.600,
        "evidence.grounding_coverage": 0.800,
        "evidence.ref_validity": 1.0,
        "constraints.final_violation_avoidance": 0.90,
        "diagnosis.silence_avoidance": 0.95,
        "diagnosis.symptom_avoidance": 0.95,
        "diagnosis.abstention_accuracy": 1.0,
        "adaptation.factual.correct_response": 0.250,
    }
    data: dict[str, Any] = {
        "method": "llm_single_prompt",
        "system": "llm_single_prompt",
        "provider": "adaption",
        "model": "gemma-4-31b-it",
        "is_mock": False,
        "prompt_version": "w4_single_prompt_v1",
        "capabilities": ["single_prompt"],
        "metrics": metrics,
    }
    data.update(overrides)
    return _report(**data)


def _manifest(method: str, stage: str = "C") -> dict[str, Any]:
    return {
        "stage": stage,
        "method": method,
        "inference_mode": "model_assisted",
        "provider": "adaption",
        "approval_id": "test-approval",
        "role_models": role_models_for_stage(stage),
    }


def _ledger_ok(tmp_path: Path) -> Path:
    return _write_ledger(
        tmp_path / "usage.jsonl",
        [
            {
                "role": "diagnose",
                "model": "gemma-4-31b-it",
                "outcome": "success",
                "cost_usd": 0.02,
                "cost_status": "reported",
                "requests_made": 1,
            }
        ],
    )


# ---------------------------------------------------------------------------
# gate: single report
# ---------------------------------------------------------------------------


def test_gate_passes_a_valid_rules_only_tempo_report() -> None:
    result = evaluate_report(_tempo_rules_report(), "B", "tempo_rules")
    assert result.ok, result.render()


def test_gate_rejects_heldout_and_w4_owned_stage() -> None:
    heldout = _tempo_rules_report(split="heldout", dataset_id="w4_v1")
    result = evaluate_report(heldout, "B", "tempo_rules")
    assert not result.ok
    assert any("not_heldout" in c.name for c in result.errors)
    stage_e = evaluate_report(_tempo_rules_report(), "E", "tempo_model_assisted")
    assert not stage_e.ok
    assert any("ownership" in c.name for c in stage_e.errors)


def test_gate_fails_a_broken_hard_invariant() -> None:
    report = _tempo_rules_report()
    for metric in report["metrics"]:
        if metric["key"] == "constraints.final_violation_avoidance":
            metric["value"] = 0.98
    result = evaluate_report(report, "B", "tempo_rules")
    assert not result.ok
    assert any("final_violation_avoidance" in c.name for c in result.errors)


def test_gate_requires_manifest_and_ledger_for_live_runs(tmp_path: Path) -> None:
    report = _tempo_assisted_report()
    result = evaluate_report(report, "C", "tempo_model_assisted")
    assert not result.ok
    assert any(c.name == "manifest:present" for c in result.errors)
    assert any(c.name == "ledger:provided" for c in result.errors)

    manifest = json.loads(json.dumps(_manifest("tempo_model_assisted")))
    manifest["api_key"] = "should never be stored"
    result = evaluate_report(
        report,
        "C",
        "tempo_model_assisted",
        manifest=manifest,
        ledger=read_ledger(_ledger_ok(tmp_path)),
    )
    assert not result.ok
    assert any(c.name == "manifest:no_secret_fields" for c in result.errors)


def test_gate_live_pass_with_manifest_and_ledger(tmp_path: Path) -> None:
    result = evaluate_report(
        _tempo_assisted_report(),
        "C",
        "tempo_model_assisted",
        manifest=_manifest("tempo_model_assisted"),
        ledger=read_ledger(_ledger_ok(tmp_path)),
    )
    assert result.ok, result.render()


def test_gate_live_fails_with_a_missing_or_empty_ledger(tmp_path: Path) -> None:
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    for ledger_path in (tmp_path / "missing.jsonl", empty):
        result = evaluate_report(
            _tempo_assisted_report(),
            "C",
            "tempo_model_assisted",
            manifest=_manifest("tempo_model_assisted"),
            ledger=read_ledger(ledger_path),
        )
        assert not result.ok
        assert any(c.name == "ledger:non_empty" for c in result.errors), result.render()


def test_gate_rejects_wrong_stage_model_configuration(tmp_path: Path) -> None:
    manifest = _manifest("tempo_model_assisted")
    manifest["role_models"] = {
        **manifest["role_models"],
        "diagnose": "deepseek-v4.1-flash-1017",
    }
    result = evaluate_report(
        _tempo_assisted_report(),
        "C",
        "tempo_model_assisted",
        manifest=manifest,
        ledger=read_ledger(_ledger_ok(tmp_path)),
    )
    assert not result.ok
    assert any(c.name == "manifest:role_models_match_stage" for c in result.errors)


def test_gate_rejects_a_qwen_model_even_for_a_clean_descriptor(tmp_path: Path) -> None:
    result = evaluate_report(
        _tempo_assisted_report(model="qwen3.5-397b"),
        "C",
        "tempo_model_assisted",
        manifest=_manifest("tempo_model_assisted"),
        ledger=read_ledger(_ledger_ok(tmp_path)),
    )
    assert not result.ok
    assert any(c.name == "provenance:model_forbidden" for c in result.errors)


def test_gate_rejects_cap_breach_and_qwen_ledger_entry(tmp_path: Path) -> None:
    ledger = _write_ledger(
        tmp_path / "usage.jsonl",
        [
            {
                "role": "diagnose",
                "model": "gemma-4-31b-it",
                "outcome": "success",
                "cost_usd": 30.0,
                "cost_status": "reported",
            },
            {
                "role": "diagnose",
                "model": "qwen3.5-397b",
                "outcome": "error",
                "estimated_input_tokens": 10,
                "max_output_tokens": 10,
                "requests_made": 1,
            },
        ],
    )
    result = evaluate_report(
        _tempo_assisted_report(),
        "C",
        "tempo_model_assisted",
        manifest=_manifest("tempo_model_assisted"),
        ledger=read_ledger(ledger),
    )
    assert not result.ok
    assert any(c.name == "ledger:cap" for c in result.errors)
    assert any(c.name == "ledger:forbidden_models" for c in result.errors)


def test_gate_treats_llm_single_prompt_mock_as_harness_wiring_only() -> None:
    report = _report(
        method="llm_single_prompt_mock",
        system="llm_single_prompt",
        provider="mock",
        model="mock-structured-1",
        is_mock=True,
        prompt_version="w4_single_prompt_v1",
        capabilities=["single_prompt"],
        metrics={"diagnosis.status_agreement": 0.0},
        errored=79,
        schema_valid=0,
    )
    manifest = {
        "stage": "C",
        "method": "llm_single_prompt_mock",
        "inference_mode": "mock",
        "provider": "mock",
        "role_models": {},
    }
    result = evaluate_report(report, "C", "llm_single_prompt_mock", manifest=manifest)
    assert result.ok, result.render()
    assert not any(c.name == "reliability:no_errors" for c in result.checks)
    assert any(c.name == "reliability:mock_baseline_infra" for c in result.checks)


def test_gate_rejects_mock_labelled_as_model_assisted(tmp_path: Path) -> None:
    result = evaluate_report(
        _tempo_assisted_report(is_mock=True),
        "C",
        "tempo_model_assisted",
        manifest=_manifest("tempo_model_assisted"),
        ledger=read_ledger(_ledger_ok(tmp_path)),
    )
    assert not result.ok
    assert any(c.name == "provenance:is_mock" for c in result.errors)


# ---------------------------------------------------------------------------
# gate: comparison
# ---------------------------------------------------------------------------


def _stage_c_reports() -> dict[str, dict[str, Any]]:
    return {
        "rules_only": _report(
            method="rules_only",
            system="rules_only",
            provider="deterministic",
            prompt_version="",
            metrics={"evidence.ref_validity": 1.0, "diagnosis.primary_agreement": 0.324},
        ),
        "tempo_rules": _tempo_rules_report(),
        "tempo_model_assisted": _tempo_assisted_report(),
        "llm_single_prompt_live": _baseline_report(),
    }


def test_compare_passes_the_expected_stage_c_shape() -> None:
    reports = _stage_c_reports()
    result = compare_reports(reports, "C")
    rows = {row["metric"]: row for row in result.table}
    assert rows["diagnosis.primary_agreement"]["tempo_model_assisted"] == "0.775"
    assert rows["diagnosis.primary_agreement"]["llm_single_prompt_live"] == "0.700"
    # Architectural rule passes (assisted beats baseline on the quality set);
    # invariants pass; model value rule passes (assisted > tempo_rules).
    assert not result.errors, result.render()


def test_compare_fails_when_model_assisted_is_not_better_than_rules() -> None:
    reports = _stage_c_reports()
    tie = _tempo_rules_report(
        provider="adaption",
        model=None,
        prompt_version="tempo-integrated-w1w2/tempo-eval-driver-v1/model-assisted",
        capabilities=["model_assisted"],
        degraded=5,
        unknown_cost=79,
    )
    reports["tempo_model_assisted"] = tie
    result = compare_reports(reports, "C")
    assert not result.ok
    names = [c.name for c in result.errors]
    # The engine's architecture can still beat the single prompt, but paying for
    # models with no measured quality gain over deterministic Tempo is a failed
    # model-value gate.
    assert "compare:model_value:rule" in names


def test_compare_fails_on_dataset_mismatch() -> None:
    reports = _stage_c_reports()
    reports["llm_single_prompt_live"] = _baseline_report()
    reports["llm_single_prompt_live"]["provenance"]["dataset_hash"] = "different"
    result = compare_reports(reports, "C")
    assert not result.ok
    assert any(c.name == "compare:same_dataset" for c in result.errors)


def test_compare_stage_d_requires_reference_and_matching_dataset() -> None:
    reports = _stage_c_reports()
    missing_ref = compare_reports(reports, "D")
    assert not missing_ref.ok
    assert any(c.name == "compare:reference_required" for c in missing_ref.errors)

    reference = json.loads(json.dumps(reports["tempo_model_assisted"]))
    reference["provenance"]["dataset_hash"] = "other-dataset"
    mismatch = compare_reports(reports, "D", reference=reference)
    assert not mismatch.ok
    assert any(c.name == "compare:reference_same_dataset" for c in mismatch.errors)


def test_compare_stage_d_requires_real_margin_over_reference() -> None:
    reports = _stage_c_reports()
    reference = reports["tempo_model_assisted"]
    deepseek = _tempo_assisted_report(
        metrics={
            **{
                key: 1.0
                for key in HARD_INVARIANTS
            },
            "actions.forbidden_avoidance": 0.962,
            "constraints.unsafe_action_avoidance": 0.962,
            "diagnosis.primary_agreement": 0.775,  # no gain over Gemma reference
            "diagnosis.multi_blocker_f1": 0.820,
            "actions.top1_acceptable": 0.700,
            "evidence.grounding_coverage": 0.880,
            "adaptation.factual.correct_response": 0.300,
        }
    )
    reports["tempo_model_assisted"] = deepseek
    result = compare_reports(reports, "D", reference=reference)
    assert not result.ok
    assert any(c.name == "compare:stage_d_margin" for c in result.errors)


# ---------------------------------------------------------------------------
# preflight
# ---------------------------------------------------------------------------


def _fake_checkout(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "qual"
    backend = repo / "backend"
    for rel in (
        "app/eval/cli.py",
        "app/eval/runners.py",
        "app/eval/engine_adapter.py",
        "app/integration/eval_driver.py",
        "app/inference.py",
        "app/providers/adaption.py",
    ):
        target = backend / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# stub\n", encoding="utf-8")
    seeds = repo / "data" / "eval" / "seeds"
    for split, count, dataset_id in (
        ("showcase", 6, "w3_showcase_v1"),
        ("dev", 64, "w3_dev_corpus_v1"),
    ):
        split_dir = seeds / split
        (split_dir / "bundles").mkdir(parents=True, exist_ok=True)
        prefix = "show" if split == "showcase" else "dev"
        ids = [f"scn_{prefix}_{i:03d}" for i in range(1, count + 1)]
        for sid in ids:
            (split_dir / "bundles" / f"{sid}.json").write_text("{}", encoding="utf-8")
        (split_dir / "manifest.json").write_text(
            json.dumps({"dataset_id": dataset_id, "scenario_ids": ids, "frozen": False}),
            encoding="utf-8",
        )
    return backend, seeds


def _live_env(ledger: Path) -> dict[str, str]:
    return {
        "TEMPO_INFERENCE_MODE": "model_assisted",
        "ADI_LLM_PROVIDER": "adaption",
        "ADAPTION_API_KEY": "pt_fake_value_never_printed",
        "ADAPTION_TIMEOUT_S": "30",
        "ADAPTION_MAX_RETRIES": "1",
        "ADAPTION_USAGE_LEDGER": str(ledger),
        "ADAPTION_MODEL_EXTRACT": "gemma-4-31b-it",
        "ADAPTION_MODEL_DIAGNOSE": "gemma-4-31b-it",
        "ADAPTION_MODEL_PROPOSE": "gemma-4-31b-it",
        "ADAPTION_MODEL_EXPLAIN": "gemma-4-26b-a4b-it",
    }


def test_preflight_rejects_live_run_without_opt_in(tmp_path: Path) -> None:
    backend, seeds = _fake_checkout(tmp_path)
    env = {
        "ADI_LLM_PROVIDER": "adaption",
        "ADAPTION_API_KEY": "pt_fake_value_never_printed",
    }
    result = run_preflight(
        "B",
        "tempo_model_assisted",
        environ=env,
        qual_backend=backend,
        data_root=seeds,
        balance_credits=1500.0,
    )
    assert not result.ok
    names = {c["name"] for c in result.errors}
    assert "live:inference_mode" in names
    assert "live:authorize_flag" in names
    assert "live:approval_id" in names
    assert "limits:timeout" in names
    assert "pt_fake_value" not in result.render()


def test_preflight_accepts_a_fully_configured_live_run(tmp_path: Path) -> None:
    backend, seeds = _fake_checkout(tmp_path)
    env = _live_env(tmp_path / "usage.jsonl")
    result = run_preflight(
        "B",
        "tempo_model_assisted",
        environ=env,
        qual_backend=backend,
        data_root=seeds,
        balance_credits=1500.0,
        authorize_live=True,
        approval_id="W7-QUAL-001",
        phase_cap=5.0,
    )
    assert result.ok, result.render()
    assert result.summary["effective_cap_credits"] == pytest.approx(5.0)
    assert result.summary["estimate"]["calls"] == 222
    assert "pt_fake_value" not in result.render()


def test_preflight_enforces_the_500_credit_reserve(tmp_path: Path) -> None:
    backend, seeds = _fake_checkout(tmp_path)
    env = _live_env(tmp_path / "usage.jsonl")
    result = run_preflight(
        "C",
        "tempo_model_assisted",
        environ=env,
        qual_backend=backend,
        data_root=seeds,
        balance_credits=520.0,
        authorize_live=True,
        approval_id="W7-QUAL-001",
    )
    assert not result.ok
    assert any(c["name"] == "budget:reserve_floor" for c in result.errors)
    assert RESERVE_FLOOR_CREDITS == 500.0


def test_preflight_rejects_qwen_and_wrong_stage_models(tmp_path: Path) -> None:
    backend, seeds = _fake_checkout(tmp_path)
    env = _live_env(tmp_path / "usage.jsonl")
    env["ADAPTION_MODEL_DIAGNOSE"] = "qwen3.5-397b"
    result = run_preflight(
        "B",
        "tempo_model_assisted",
        environ=env,
        qual_backend=backend,
        data_root=seeds,
        balance_credits=1500.0,
        authorize_live=True,
        approval_id="W7-QUAL-001",
    )
    assert not result.ok
    names = {c["name"] for c in result.errors}
    assert "models:no_qwen" in names
    assert "models:stage_configuration" in names

    result_d = run_preflight(
        "D",
        "tempo_model_assisted",
        environ=_live_env(tmp_path / "usage.jsonl"),
        qual_backend=backend,
        data_root=seeds,
        balance_credits=1500.0,
        authorize_live=True,
        approval_id="W7-QUAL-002",
    )
    assert not result_d.ok
    assert any(c["name"] == "models:stage_configuration" for c in result_d.errors)


def test_preflight_allows_offline_rules_without_credentials(tmp_path: Path) -> None:
    backend, seeds = _fake_checkout(tmp_path)
    result = run_preflight(
        "B",
        "tempo_rules",
        environ={"TEMPO_INFERENCE_MODE": "rules_only"},
        qual_backend=backend,
        data_root=seeds,
    )
    assert result.ok, result.render()
    assert result.summary["estimate"]["calls"] == 0


def test_preflight_refuses_heldout_data_root_and_heldout_guard(tmp_path: Path) -> None:
    backend, _ = _fake_checkout(tmp_path)
    result = run_preflight(
        "B",
        "tempo_rules",
        environ={"TEMPO_INFERENCE_MODE": "rules_only", "W4_QUALIFICATION_RUN": "1"},
        qual_backend=backend,
        data_root=tmp_path / "heldout_seeds",
    )
    assert not result.ok
    names = {c["name"] for c in result.errors}
    assert "env:heldout_guard" in names
    assert "dataset:not_heldout_path" in names


def test_preflight_rejects_mismatched_baseline_model(tmp_path: Path) -> None:
    backend, seeds = _fake_checkout(tmp_path)
    env = _live_env(tmp_path / "usage.jsonl")
    env["ADAPTION_MODEL_DIAGNOSE"] = "gemma-4-26b-a4b-it"
    result = run_preflight(
        "C",
        "llm_single_prompt_live",
        environ=env,
        qual_backend=backend,
        data_root=seeds,
        balance_credits=1500.0,
        authorize_live=True,
        approval_id="W7-QUAL-003",
    )
    assert not result.ok
    assert any(c["name"] == "models:stage_configuration" for c in result.errors)


# ---------------------------------------------------------------------------
# dev_runner pure helpers
# ---------------------------------------------------------------------------


def test_live_gate_errors_blocks_unapproved_or_mismatched_runs() -> None:
    assert live_gate_errors({}, stage_id="B", method="tempo_rules", authorize_live=False, approval_id="") == []
    errors = live_gate_errors(
        {}, stage_id="B", method="tempo_model_assisted", authorize_live=False, approval_id=""
    )
    joined = " ".join(errors)
    assert "TEMPO_INFERENCE_MODE" in joined
    assert "--authorize-live" in joined
    assert "--approval-id" in joined

    env = _live_env(Path("/tmp/usage.jsonl"))
    env["W4_QUALIFICATION_RUN"] = "1"
    errors = live_gate_errors(
        env,
        stage_id="B",
        method="tempo_model_assisted",
        authorize_live=True,
        approval_id="W7-QUAL-001",
    )
    assert any("held-out" in error for error in errors)


def test_manifest_records_role_models_and_never_the_credential(tmp_path: Path) -> None:
    backend, _ = _fake_checkout(tmp_path)
    env = _live_env(tmp_path / "usage.jsonl")

    class _Config:
        def __init__(self) -> None:
            self.methods: list[Any] = []

    class _Dataset:
        dataset_id = "w3_dev_corpus_v1"
        dataset_hash = "hash"
        split = type("S", (), {"value": "dev"})()

        def __len__(self) -> int:
            return 64

    manifest = build_manifest(
        stage_id="C",
        method="tempo_model_assisted",
        run_id="r1",
        config=_Config(),
        dataset=_Dataset(),
        env=env,
        approval_id="W7-QUAL-001",
        phase_cap_credits=25.0,
        engine_commit="abc",
        timeout_seconds=120.0,
        qual_commit="def",
    )
    assert manifest["role_models"]["diagnose"] == "gemma-4-31b-it"
    assert manifest["inference_mode"] == "model_assisted"
    assert manifest["provider"] == "adaption"
    assert "pt_fake_value" not in json.dumps(manifest)
    del backend


# ---------------------------------------------------------------------------
# CLI smoke (offline)
# ---------------------------------------------------------------------------


def test_cli_estimate_and_ledger_commands(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["estimate", "--stage", "B"]) == 0
    output = capsys.readouterr().out
    assert "ESTIMATES ONLY" in output
    assert "calls=222" in output

    ledger = _write_ledger(
        tmp_path / "usage.jsonl",
        [
            {
                "role": "diagnose",
                "model": "gemma-4-31b-it",
                "outcome": "success",
                "cost_usd": 0.01,
                "cost_status": "reported",
            }
        ],
    )
    assert cli.main(["ledger", "--ledger", str(ledger), "--cap", "0.5"]) == 0
    assert cli.main(["ledger", "--ledger", str(ledger), "--cap", "0.001"]) == 1
    capsys.readouterr()
    assert cli.main(["ledger", "--ledger", str(ledger), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["reported_total_usd"] == pytest.approx(0.01)


def test_cli_gate_and_compare_commands(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(_tempo_rules_report()), encoding="utf-8")
    assert cli.main(
        ["gate", "--stage", "B", "--method", "tempo_rules", "--report", str(report_path)]
    ) == 0
    assert "PASS" in capsys.readouterr().out

    reports = _stage_c_reports()
    paths = {}
    for method, payload in reports.items():
        path = tmp_path / f"{method}.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        paths[method] = path
    argv = ["compare", "--stage", "C"]
    for method, path in paths.items():
        argv += ["--report", f"{method}={path}"]
    assert cli.main(argv) == 0
    assert "PASS" in capsys.readouterr().out
