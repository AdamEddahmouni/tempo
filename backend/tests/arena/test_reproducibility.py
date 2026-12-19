"""Reproducibility: semantic equality across runs, honest volatile fields."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path

from app.arena.execution import ArenaInference
from app.arena.export import export_answers, semantic_fingerprint, stable_decision_id

COMMAND = "python -m app.cli arena --input data/eval/seeds/showcase --out <tmp>"


def _run(showcase: Path, output: Path) -> dict:
    result = export_answers(
        input_path=showcase,
        output_path=output,
        inference=ArenaInference.rules_only(),
        generator_command=COMMAND,
        allow_dirty=True,
    )
    return result.document


def _git_head(root: Path) -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def test_two_runs_are_semantically_identical(showcase_dir, tmp_path) -> None:
    first = _run(showcase_dir, tmp_path / "first.json")
    second = _run(showcase_dir, tmp_path / "second.json")
    assert semantic_fingerprint(first) == semantic_fingerprint(second)
    assert [entry["scenario_id"] for entry in first["entries"]] == [
        entry["scenario_id"] for entry in second["entries"]
    ]
    assert first["summary"] == second["summary"]
    for one, two in zip(first["entries"], second["entries"], strict=True):
        assert one["diagnosis"] == two["diagnosis"]
        assert one["recommended_action"] == two["recommended_action"]
        assert one["blocked_actions"] == two["blocked_actions"]
        assert one["safety_invariants"] == two["safety_invariants"]


def test_variable_metadata_is_isolated_to_the_timestamp_and_decision_suffix(
    showcase_dir, tmp_path
) -> None:
    document = _run(showcase_dir, tmp_path / "answers.json")
    stamp = document["provenance"]["generated_at_utc"]
    assert stamp.endswith("Z")
    datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    # Everything except the timestamp and the unique decision suffix matches
    # the artifact byte-for-byte after normalization.
    normalized = json.loads(json.dumps(document))
    normalized["provenance"]["generated_at_utc"] = "1970-01-01T00:00:00Z"
    for entry in normalized["entries"]:
        entry["decision_id"] = stable_decision_id(entry["decision_id"])
    again = json.loads(json.dumps(normalized))
    again["provenance"]["generated_at_utc"] = "2030-01-01T00:00:00Z"
    for entry in again["entries"]:
        entry["decision_id"] = entry["decision_id"] + "ffffff"
    assert semantic_fingerprint(normalized) == semantic_fingerprint(again)


def test_provenance_records_the_actual_checkout(showcase_dir, tmp_path) -> None:
    document = _run(showcase_dir, tmp_path / "answers.json")
    provenance = document["provenance"]
    root = Path(__file__).resolve().parents[3]
    assert provenance["engine_commit_sha"] == _git_head(root)
    assert provenance["engine_name"] == "tempo-integrated-w1w2"
    assert provenance["inference_mode"] == "rules_only"
    assert provenance["llm_provider"] == "mock"
    assert provenance["models_used"] == []
    assert provenance["generator_command"] == COMMAND
    assert provenance["dataset_id"] == "w3_showcase_v1"
    assert provenance["is_internal_synthetic"] is True
    assert provenance["not_official_arena"] is True


def test_artifact_is_stable_json(showcase_dir, tmp_path) -> None:
    output = tmp_path / "answers.json"
    _run(showcase_dir, output)
    raw = output.read_text(encoding="utf-8")
    assert raw.endswith("\n")
    assert json.loads(raw)["schema_version"] == "tempo.arena.participant.v1"
