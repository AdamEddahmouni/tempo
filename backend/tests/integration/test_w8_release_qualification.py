"""W8-R2 release qualification: positive regressions across the remediated branches.

These tests exist because the independent audit's own tests assert that defects
*exist*.  A failing defect assertion is not proof that the behavior is now
correct, so each cross-workstream invariant is re-asserted here as a positive
expectation on the integrated tree (W5 + W12 + W4 + W7 + W9 + W10).

Everything is deterministic ``rules_only`` ($0.00), on the public W3 corpora or
hand-authored synthetic state.  The private W4 held-out corpus is never read.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.actions.engine import ActionEngine
from app.actions.preferences import PreferenceManager
from app.arena.execution import ArenaInference
from app.arena.export import (
    DEFAULT_SCHEMA,
    HELDOUT_MANIFEST,
    export_answers,
    semantic_fingerprint,
)
from app.arena.inputs import FORMAT_SHOWCASE, adapter_for
from app.arena.validation import ArenaValidationError, load_schema, validate_document
from app.context.bundles import InMemoryBundleSource
from app.domain.intelligence import DecisionOptions, FeedbackReason
from app.eval import records as eval_records
from app.eval.dataset import EvalSplit, load_w3_split
from app.integration.engine import IntegratedDealEngine
from tests.actions.support import NOW, feedback, usage_rights_stall

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SEEDS = PROJECT_ROOT / "data" / "eval" / "seeds"


def _decision():
    state, diagnosis = usage_rights_stall()
    return (
        ActionEngine(now=lambda: NOW)
        .build_cycle("deal_test", state, diagnosis, options=DecisionOptions(use_llm=False))
        .decision
    )


def _deltas(outcome) -> dict[str, float]:
    return {u.key: round(u.after - u.before, 6) for u in outcome.updates}


# ---------------------------------------------------------------------------
# Preference state: W5 capture/rollback must carry W12's corroboration state
# ---------------------------------------------------------------------------


def test_capture_roundtrips_sign_aware_corroboration() -> None:
    manager = PreferenceManager(now=NOW)
    decision = _decision()
    first = manager.apply_feedback(
        decision, feedback(FeedbackReason.TOO_PASSIVE, feedback_id="fb_1"), now=NOW
    )
    second = manager.apply_feedback(
        decision, feedback(FeedbackReason.TOO_PASSIVE, feedback_id="fb_2"), now=NOW
    )
    # Repeated consistent feedback strengthens the bounded step (W12) ...
    assert abs(_deltas(second)["expected_progress"]) > abs(_deltas(first)["expected_progress"])

    saved = manager.capture_state()
    # ... and the signed corroboration keys are part of W5's captured state.
    assert saved.direction_counts
    assert any("+" in key[2] or "-" in key[2] for key in saved.direction_counts)

    manager.apply_feedback(
        decision, feedback(FeedbackReason.TOO_PASSIVE, feedback_id="fb_3"), now=NOW
    )
    assert manager.capture_state() != saved

    manager.restore_state(saved)
    assert manager.capture_state() == saved


def test_engine_capture_includes_w7_decision_diagnostics() -> None:
    bundle = load_w3_split(SEEDS, EvalSplit.SHOWCASE).case_for("scn_show_001").deal_bundle
    engine = IntegratedDealEngine(InMemoryBundleSource([bundle]))
    first = engine.decide(bundle.deal.id, DecisionOptions(use_llm=False))
    assert engine.decision_diagnostics(first.id) is not None

    saved = engine.capture_preference_state()
    assert first.id in saved["decision_diagnostics"]

    second = engine.decide(bundle.deal.id, DecisionOptions(use_llm=False))
    assert second.id != first.id
    engine.restore_preference_state(saved)

    assert engine.decision_diagnostics(second.id) is None
    assert engine.decision_diagnostics(first.id) == saved["decision_diagnostics"][first.id]


# ---------------------------------------------------------------------------
# HTTP transport: structured direction and bounded corroboration (W5 -> W12)
# ---------------------------------------------------------------------------


def _decide(client: TestClient, deal_id: str) -> dict:
    resp = client.post(f"/api/deals/{deal_id}/decisions", json={"use_llm": False})
    assert resp.status_code == 200, resp.text
    return resp.json()["decision"]


def test_http_direction_reaches_w12_and_repeat_feedback_strengthens(client: TestClient) -> None:
    decision = _decide(client, "deal_show_004")

    directed = client.post(
        f"/api/decisions/{decision['id']}/feedback",
        json={
            "verdict": "reject",
            "reason_code": "preference_changed",
            "preference_direction": {
                "prefer": "relationship_risk",
                "over": "revenue_impact",
            },
        },
    )
    assert directed.status_code == 200, directed.text
    updates = {
        u["key"]: u["after"] - u["before"] for u in directed.json()["preferences"]["updates"]
    }
    assert updates["relationship_risk"] > 0
    assert updates["revenue_impact"] < 0

    # Two consistent TOO_PASSIVE rejections: the second step is corroborated.
    after_directed = directed.json()["next_decision"]
    assert after_directed is not None
    first = client.post(
        f"/api/decisions/{after_directed['id']}/feedback",
        json={"verdict": "reject", "reason_code": "too_passive"},
    )
    assert first.status_code == 200, first.text
    next_decision = first.json()["next_decision"]
    assert next_decision is not None
    second = client.post(
        f"/api/decisions/{next_decision['id']}/feedback",
        json={"verdict": "reject", "reason_code": "too_passive"},
    )
    assert second.status_code == 200, second.text

    def progress_step(body: dict) -> float:
        return next(
            abs(u["after"] - u["before"])
            for u in body["preferences"]["updates"]
            if u["key"] == "expected_progress"
        )

    assert progress_step(second.json()) > progress_step(first.json())


# ---------------------------------------------------------------------------
# Commercial copy: usage menu params, price and description agree (W12)
# ---------------------------------------------------------------------------


def test_usage_menu_params_price_and_description_agree() -> None:
    bundle = load_w3_split(SEEDS, EvalSplit.SHOWCASE).case_for("scn_show_001").deal_bundle
    decision = IntegratedDealEngine(InMemoryBundleSource([bundle])).decide(
        bundle.deal.id, DecisionOptions(use_llm=False)
    )
    rec = next(c for c in decision.candidates if c.id == decision.ranking.recommended_candidate_id)
    assert rec.id == "act_usage_menu_60d"

    params = rec.params
    assert params["term_days"] == 60
    # Pro-rated from the manager's own $900 / 180-day quote, not a generic anchor.
    assert params["compensation_cents"] == 30_000
    # scn_show_001 explicitly asks for 6 months of Meta paid-media ads; W11 D4
    # extracts usage_rights.paid_media=True so params, line items and copy all
    # agree on paid-media usage rather than mislabelling it organic.
    assert params["paid_media"] is True
    assert params["unbundled_line_items"]["paid_media_cents"] == 30_000
    assert params["unbundled_line_items"]["organic_usage_cents"] == 0
    assert params["channels"] == ["tiktok", "instagram"]
    assert params["renewal_option"] is True

    line_items = params["unbundled_line_items"]
    assert (
        line_items["base_fee_cents"]
        + line_items["organic_usage_cents"]
        + line_items["paid_media_cents"]
        == params["total_value_cents"]
    )

    description = rec.description.lower()
    assert "60-day" in description
    assert "paid-media usage" in description
    assert "organic usage" not in description
    assert "renewal" in description


# ---------------------------------------------------------------------------
# Arena exporter: the W7 merge must not have removed W5's arena package
# ---------------------------------------------------------------------------


def test_arena_export_remains_deterministic_and_schema_valid(tmp_path: Path) -> None:
    inference = ArenaInference.rules_only()
    showcase_path = SEEDS / "showcase"
    first = export_answers(
        input_path=showcase_path,
        output_path=tmp_path / "arena_1.json",
        inference=inference,
        generator_command="python -m app.cli arena",
        allow_dirty=True,
    )
    second = export_answers(
        input_path=showcase_path,
        output_path=tmp_path / "arena_2.json",
        inference=inference,
        generator_command="python -m app.cli arena",
        allow_dirty=True,
    )

    assert first.inference_cost_usd == 0.0
    assert len(first.document["entries"]) == 6
    assert first.document["provenance"]["not_official_arena"] is True
    assert first.document["provenance"]["inference_mode"] == "rules_only"
    assert sum(a.quotes_total for a in first.audits) == sum(a.quotes_exact for a in first.audits)
    assert sum(a.quotes_exact for a in first.audits) > 0
    assert semantic_fingerprint(first.document) == semantic_fingerprint(second.document)

    schema = load_schema(DEFAULT_SCHEMA)
    corpus = adapter_for(FORMAT_SHOWCASE).load(showcase_path)
    validate_document(first.document, schema, corpus=corpus, heldout_manifest=HELDOUT_MANIFEST)

    bad_quote = copy.deepcopy(first.document)
    bad_quote["entries"][0]["diagnosis"]["hypotheses"][0]["evidence"][0]["quote"] = (
        "Fabricated quote that never appeared in any event."
    )
    with pytest.raises(ArenaValidationError):
        validate_document(bad_quote, schema, corpus=corpus, heldout_manifest=HELDOUT_MANIFEST)

    bad_marker = copy.deepcopy(first.document)
    bad_marker["entries"][0]["explanation"]["summary"] += " leaked heldout corpus"
    with pytest.raises(ArenaValidationError):
        validate_document(bad_marker, schema, corpus=corpus, heldout_manifest=HELDOUT_MANIFEST)

    bad_secret = copy.deepcopy(first.document)
    fake_secret = "sk-" + "abcdefghijklmnopqrstuvwxyz0123"
    bad_secret["entries"][0]["explanation"]["summary"] += f" {fake_secret}"
    with pytest.raises(ArenaValidationError):
        validate_document(bad_secret, schema, corpus=corpus, heldout_manifest=HELDOUT_MANIFEST)


# ---------------------------------------------------------------------------
# Contract merge integrity: W4 and W7 both extend the evaluation records
# ---------------------------------------------------------------------------


def test_w4_and_w7_evaluation_record_extensions_coexist() -> None:
    method_fields = set(eval_records.MethodPrediction.model_fields)
    assert {"degraded_reasons", "diagnostics"} <= method_fields

    metric_fields = set(eval_records.MetricValue.model_fields)
    assert {"ci_method", "unit", "scenario_count", "stage_count"} <= metric_fields

    assert "paired_observations" in eval_records.PairedComparison.model_fields
    assert "ConstraintAuditSummary" in vars(eval_records)


# ---------------------------------------------------------------------------
# Protocol history: v1 is preserved, v2 is the registered successor
# ---------------------------------------------------------------------------


def test_protocol_v2_is_registered_and_v1_is_preserved() -> None:
    import json

    protocol_dir = PROJECT_ROOT / "data" / "eval" / "w4"
    v1 = json.loads((protocol_dir / "protocol_v1.json").read_text(encoding="utf-8"))
    v2 = json.loads((protocol_dir / "protocol_v2.json").read_text(encoding="utf-8"))

    assert v1["protocol_id"] == "w4_eval_protocol_v1"
    assert v2["protocol_id"] == "w4_eval_protocol_v2"
    assert v2["supersedes"] == v1["protocol_id"]
    assert v2["status"] == "pre_registered"
