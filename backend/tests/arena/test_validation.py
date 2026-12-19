"""Validation: mandatory JSON Schema plus semantic and safety checks."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import jsonschema
import pytest

from app.arena.validation import (
    ArenaValidationError,
    load_schema,
    schema_errors,
    semantic_errors,
    validate_document,
)

HELDOUT = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "eval"
    / "manifests"
    / "heldout_w4_v1.manifest.json"
)


def _copy(document: dict) -> dict:
    return copy.deepcopy(document)


def test_artifact_passes_jsonschema_independently(document, schema) -> None:
    jsonschema.validate(document, schema)


def test_artifact_passes_semantic_checks(document, corpus) -> None:
    assert semantic_errors(document, corpus=corpus, heldout_manifest=HELDOUT) == []


def test_missing_required_field_is_a_schema_error(document, schema) -> None:
    broken = _copy(document)
    del broken["provenance"]
    errors = schema_errors(broken, schema)
    assert any("provenance" in error for error in errors)


def test_duplicate_entry_is_rejected(document, corpus) -> None:
    broken = _copy(document)
    broken["entries"][1] = copy.deepcopy(broken["entries"][0])
    errors = semantic_errors(broken, corpus=corpus)
    assert any("duplicate scenario ids" in error for error in errors)


def test_missing_entry_is_rejected(document, corpus) -> None:
    broken = _copy(document)
    broken["entries"].pop()
    errors = semantic_errors(broken, corpus=corpus)
    assert any("expected exactly" in error for error in errors)


def test_extra_entry_is_rejected(document, corpus) -> None:
    broken = _copy(document)
    extra = copy.deepcopy(broken["entries"][0])
    extra["scenario_id"] = "scn_show_007"
    broken["entries"].append(extra)
    errors = semantic_errors(broken, corpus=corpus)
    assert any("expected exactly" in error for error in errors)


def test_wrong_order_is_rejected(document, corpus) -> None:
    broken = _copy(document)
    broken["entries"][0], broken["entries"][1] = broken["entries"][1], broken["entries"][0]
    errors = semantic_errors(broken, corpus=corpus)
    assert any("in order" in error for error in errors)


def test_blocked_recommendation_is_rejected(document, corpus) -> None:
    broken = _copy(document)
    entry = broken["entries"][0]
    assert entry["blocked_actions"]
    entry["recommended_action"]["candidate_id"] = entry["blocked_actions"][0]["candidate_id"]
    errors = semantic_errors(broken, corpus=corpus)
    assert any("is blocked by policy" in error for error in errors)


def test_abstention_cannot_name_a_blocker(document, corpus) -> None:
    broken = _copy(document)
    entry = next(item for item in broken["entries"] if item["diagnosis"]["abstained"])
    entry["diagnosis"]["primary_blocker"] = "terms_usage_rights"
    errors = semantic_errors(broken, corpus=corpus)
    assert any("must not name a primary blocker" in error for error in errors)


def test_diagnosed_entry_needs_a_primary_blocker(document, corpus) -> None:
    broken = _copy(document)
    entry = next(item for item in broken["entries"] if not item["diagnosis"]["abstained"])
    entry["diagnosis"]["primary_blocker"] = None
    errors = semantic_errors(broken, corpus=corpus)
    assert any("must name a primary blocker" in error for error in errors)


def test_abstained_flag_must_match_status(document, corpus) -> None:
    broken = _copy(document)
    broken["entries"][0]["diagnosis"]["abstained"] = True
    errors = semantic_errors(broken, corpus=corpus)
    assert any("abstained must be true exactly" in error for error in errors)


def test_summary_must_reconcile(document, corpus) -> None:
    broken = _copy(document)
    broken["summary"]["diagnosed_count"] += 1
    errors = semantic_errors(broken, corpus=corpus)
    assert any("summary diagnosed_count" in error for error in errors)


def test_rules_only_provenance_cannot_list_models(document, corpus) -> None:
    broken = _copy(document)
    broken["provenance"]["models_used"] = ["gemma-4-31b-it"]
    errors = semantic_errors(broken, corpus=corpus)
    assert any("must not list models" in error for error in errors)


def test_model_assisted_provenance_must_be_honest(document, corpus) -> None:
    broken = _copy(document)
    broken["provenance"]["inference_mode"] = "model_assisted"
    broken["provenance"]["llm_provider"] = "mock"
    broken["provenance"]["models_used"] = []
    errors = semantic_errors(broken, corpus=corpus)
    assert any("must list the models" in error for error in errors)
    assert any("cannot claim the mock provider" in error for error in errors)


def test_dataset_digest_must_match_the_corpus(document, corpus) -> None:
    broken = _copy(document)
    broken["provenance"]["dataset_sha256"] = "0" * 64
    errors = semantic_errors(broken, corpus=corpus)
    assert any("dataset_sha256" in error for error in errors)


def test_forbidden_ground_truth_marker_is_rejected(document, corpus) -> None:
    broken = _copy(document)
    broken["entries"][0]["explanation"]["summary"] += " hidden_blockers"
    errors = semantic_errors(broken, corpus=corpus)
    assert any("hidden_blockers" in error for error in errors)


def test_secret_pattern_is_rejected(document, corpus) -> None:
    broken = _copy(document)
    broken["entries"][0]["explanation"]["summary"] += " sk-abcdefghijklmnopqrstuvwxyz0123"
    errors = semantic_errors(broken, corpus=corpus)
    assert any("possible secret" in error for error in errors)


def test_non_synthetic_email_domain_is_rejected(document, corpus) -> None:
    broken = _copy(document)
    broken["entries"][0]["explanation"]["summary"] += " write to person@gmail.com"
    errors = semantic_errors(broken, corpus=corpus)
    assert any("non-synthetic email domain" in error for error in errors)


def test_synthetic_example_email_is_allowed(document, corpus) -> None:
    broken = _copy(document)
    broken["entries"][0]["explanation"]["summary"] += " write to person@brand.example"
    assert semantic_errors(broken, corpus=corpus) == []


def test_heldout_ids_are_rejected(document, corpus, tmp_path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({"scenario_ids": [document["entries"][0]["scenario_id"]]}), encoding="utf-8"
    )
    errors = semantic_errors(document, corpus=corpus, heldout_manifest=manifest)
    assert any("held-out scenario ids" in error for error in errors)


def test_public_heldout_manifest_is_disjoint(document, corpus) -> None:
    if not HELDOUT.exists():
        pytest.skip("public held-out manifest is not present in this checkout")
    assert semantic_errors(document, corpus=corpus, heldout_manifest=HELDOUT) == []


def test_missing_jsonschema_is_an_error_not_a_skip(document, schema, monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "jsonschema", None)
    with pytest.raises(ArenaValidationError, match="jsonschema is required"):
        schema_errors(document, schema)


def test_validate_document_reports_every_reason(document, schema, corpus) -> None:
    broken = _copy(document)
    broken["summary"]["total_deals"] = 0
    broken["provenance"]["models_used"] = ["unexpected"]
    with pytest.raises(ArenaValidationError) as caught:
        validate_document(broken, schema, corpus=corpus)
    assert len(caught.value.reasons) >= 2


def test_missing_schema_is_an_error(tmp_path) -> None:
    with pytest.raises(ArenaValidationError, match="schema not found"):
        load_schema(tmp_path / "absent.json")
