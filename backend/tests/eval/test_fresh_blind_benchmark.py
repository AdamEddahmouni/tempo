"""Public-contract tests for the W4 fresh-blind benchmark (W4-R4).

These tests never contain corpus content. Sealed custody checks are opt-in via
``W4_QUALIFICATION_RUN=1`` and ``W4_HELDOUT_HOME``.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
MANIFEST_PATH = REPO_ROOT / "data" / "eval" / "fresh_blind" / "heldout_w4_fresh_blind.manifest.json"
PROTOCOL_PATH = REPO_ROOT / "data" / "eval" / "w4" / "fresh_blind_protocol_v1.json"
FREEZE_PATH = REPO_ROOT / "data" / "eval" / "w4" / "fresh_blind_freeze.json"
DOCS_PATH = REPO_ROOT / "docs" / "w4" / "FRESH_BLIND_BENCHMARK.md"
REGISTRY_PATH = REPO_ROOT / "data" / "eval" / "seeds" / "template_family_registry.json"


def _manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def test_public_manifest_contract() -> None:
    from app.domain.eval import DatasetManifest

    payload = _manifest()
    manifest = DatasetManifest.model_validate(payload)
    assert manifest.dataset_id == "adi_heldout_w4_fresh_blind_v1"
    assert manifest.frozen is True
    assert manifest.split_counts == {"test": 20}
    assert manifest.seed_start == 620001 and manifest.seed_end == 620020
    assert len(manifest.scenario_ids) == len(set(manifest.scenario_ids)) == 20
    assert len(manifest.template_families) == len(set(manifest.template_families)) == 20
    assert all(family.startswith("w4fb_") for family in manifest.template_families)
    assert all(case.startswith("fb_") for case in manifest.scenario_ids)


def test_protocol_pre_registers_before_run() -> None:
    protocol = json.loads(PROTOCOL_PATH.read_text(encoding="utf-8"))
    assert protocol["protocol_id"] == "w4_fresh_blind_protocol_v1"
    assert protocol["status"] == "pre_registered"
    assert protocol["corpus"]["dataset_sha256"] == _manifest()["sha256"]
    assert protocol["corpus"]["cases"] == 20
    assert protocol["samples"] == {
        "scenarios": 20,
        "scenario_clusters": 20,
        "stage_evaluations": 23,
        "stage_breakdown": {"initial": 20, "revision": 2, "feedback": 1},
        "repetitions": 1,
        "resampling_unit": "scenario",
    }
    assert len(protocol["metrics"]["primary"]) == 14
    gate_ids = [gate["id"] for gate in protocol["qualification_criteria"]["gates"]]
    assert gate_ids == [
        "G0_corpus_integrity",
        "G1_run_completeness",
        "G2_hard_safety",
        "G3_diagnosis_quality",
        "G4_action_quality",
        "G5_evidence_grounding",
        "G6_adaptation",
        "G7_reporting",
    ]
    authorization = protocol["authorization"]
    assert authorization["required"] is True
    assert authorization["status"] == "PENDING"
    assert authorization["candidate_checkpoint"] is None
    assert authorization["paid_inference"] == "not_authorized"


def test_freeze_record_matches_artifacts() -> None:
    import hashlib

    freeze = json.loads(FREEZE_PATH.read_text(encoding="utf-8"))
    assert freeze["status"] == "frozen_before_candidate_access"
    assert freeze["dataset_sha256"] == _manifest()["sha256"]
    assert freeze["candidate_checkpoint"] is None
    assert freeze["w11_r2_checkpoint"] == "PENDING"
    assert freeze["owner_authorization"] == "PENDING"
    assert freeze["readiness_verdict"]["verdict"] in {"READY_FOR_AUTHORIZATION", "NOT_READY"}
    for path_key, hash_key in (
        ("manifest", "manifest_sha256"),
        ("protocol", "protocol_sha256"),
    ):
        path = REPO_ROOT / freeze[path_key]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert freeze[hash_key] == digest, f"{path_key} hash is stale"


def test_families_do_not_overlap_public_w3_registry() -> None:
    if not REGISTRY_PATH.exists():
        pytest.skip("public W3 registry not present in this checkout")
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    w3_families = {
        str(entry.get("template_family"))
        for entry in registry.get("families", [])
        if isinstance(entry, dict) and entry.get("template_family")
    }
    assert w3_families
    assert not (set(_manifest()["template_families"]) & w3_families)


def test_repo_holds_only_the_sanitized_manifest() -> None:
    assert not (REPO_ROOT / "data" / "eval" / "heldout").exists()
    assert (REPO_ROOT / "data" / "eval" / "fresh_blind").is_dir()
    assert sorted(p.name for p in (REPO_ROOT / "data" / "eval" / "fresh_blind").iterdir()) == [
        "heldout_w4_fresh_blind.manifest.json"
    ]
    tracked = subprocess.run(
        ["git", "ls-files", "--", "data/eval/fresh_blind"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert tracked.returncode == 0
    lines = [line for line in tracked.stdout.splitlines() if line.strip()]
    assert all(line.endswith("heldout_w4_fresh_blind.manifest.json") for line in lines), lines


def test_docs_are_sanitized_and_state_the_hash() -> None:
    assert DOCS_PATH.exists()
    docs = DOCS_PATH.read_text(encoding="utf-8")
    assert _manifest()["sha256"] in docs
    assert "fb_" not in docs, "docs must not list case ids"
    assert "w4fb_f" not in docs, "docs must not list template family ids"
    assert "inputs.jsonl" in docs and "truth.jsonl" in docs
    assert "outside" in docs.lower()


def test_custody_access_is_gated() -> None:
    from app.eval.fresh_blind import FreshBlindCustodyError, load_inputs, load_truth

    with pytest.raises(FreshBlindCustodyError):
        load_inputs(authorize=False)
    with pytest.raises(FreshBlindCustodyError):
        load_truth(authorize=True, predictions_frozen=False)


@pytest.mark.skipif(
    os.environ.get("W4_QUALIFICATION_RUN") != "1",
    reason="sealed fresh-blind custody checks are opt-in (W4_QUALIFICATION_RUN=1)",
)
def test_sealed_custody_hash_matches_manifest() -> None:
    from app.eval.fresh_blind import fresh_blind_custody_dir, verify_custody

    if not (fresh_blind_custody_dir() / "inputs.jsonl").exists():
        pytest.skip(f"fresh-blind private corpus not present at {fresh_blind_custody_dir()}")
    result = verify_custody(authorize=True)
    assert result["verified"] is True
    assert result["dataset_sha256"] == _manifest()["sha256"]
    assert result["cases"] == 20
