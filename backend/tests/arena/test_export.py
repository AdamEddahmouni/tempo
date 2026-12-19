"""Export orchestration: full run, failure isolation, paths, reproducibility hooks."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.arena.execution import ArenaExecutionError, ArenaInference
from app.arena.export import (
    DEFAULT_OUTPUT,
    DEFAULT_SCHEMA,
    DirtyWorktreeError,
    export_answers,
    semantic_fingerprint,
    semantic_payload,
    stable_decision_id,
)
from app.arena.inputs import PROJECT_ROOT, dataset_sha256
from app.arena.provenance import GitState
from app.arena.validation import ArenaValidationError
from app.arena.writer import ArenaWriteError

COMMAND = "python -m app.cli arena --input data/eval/seeds/showcase --out <tmp>"


def _export(showcase: Path, output: Path, **overrides):
    options = {
        "input_path": showcase,
        "output_path": output,
        "inference": ArenaInference.rules_only(),
        "generator_command": COMMAND,
        "allow_dirty": True,
    }
    options.update(overrides)
    return export_answers(**options)


def test_export_writes_a_complete_validated_artifact(real_export) -> None:
    document = real_export.document
    assert [entry["scenario_id"] for entry in document["entries"]] == [
        f"scn_show_{number:03d}" for number in range(1, 7)
    ]
    assert len(real_export.audits) == 6
    assert real_export.inference_cost_usd == 0.0
    assert real_export.runtime_seconds > 0
    assert real_export.size_bytes == real_export.output_path.stat().st_size
    assert real_export.output_path.exists()
    assert {sequence.scenario_id for sequence in real_export.sequences} == {
        f"scn_show_{number:03d}" for number in range(1, 7)
    }
    weights = {s.scenario_id: (s.weights_before, s.weights_after) for s in real_export.sequences}
    assert weights["scn_show_004"] == ("weights_v1", "weights_v2")
    assert weights["scn_show_001"] == ("weights_v1", "weights_v1")


def test_engine_failure_leaves_the_previous_artifact(showcase_dir, tmp_path, monkeypatch) -> None:
    target = tmp_path / "answers.json"
    _export(showcase_dir, target)
    before = target.read_bytes()

    def broken(scenarios, inference=None):
        raise ArenaExecutionError("scn_show_002: injected failure")

    monkeypatch.setattr("app.arena.export.execute_all", broken)
    with pytest.raises(ArenaExecutionError, match="scn_show_002"):
        _export(showcase_dir, target)
    assert target.read_bytes() == before


def test_validation_failure_leaves_the_previous_artifact(
    showcase_dir, tmp_path, monkeypatch
) -> None:
    target = tmp_path / "answers.json"
    _export(showcase_dir, target)
    before = target.read_bytes()

    def invalid(document, schema, **kwargs):
        raise ArenaValidationError(["injected schema failure"])

    monkeypatch.setattr("app.arena.export.validate_document", invalid)
    with pytest.raises(ArenaValidationError, match="injected"):
        _export(showcase_dir, target)
    assert target.read_bytes() == before


def test_unrelated_output_file_needs_force(showcase_dir, tmp_path) -> None:
    target = tmp_path / "notes.json"
    target.write_text('{"keep": true}', encoding="utf-8")
    with pytest.raises(ArenaWriteError, match="refusing to overwrite"):
        _export(showcase_dir, target)
    assert json.loads(target.read_text(encoding="utf-8")) == {"keep": True}
    _export(showcase_dir, target, force=True)
    assert json.loads(target.read_text(encoding="utf-8"))["schema_kind"]


def test_dirty_worktree_is_refused_unless_allowed(showcase_dir, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        "app.arena.export.git_state",
        lambda root=None: GitState(commit="a" * 40, tracked_dirty=True),
    )
    with pytest.raises(DirtyWorktreeError, match="uncommitted changes"):
        _export(showcase_dir, tmp_path / "answers.json", allow_dirty=False)
    result = _export(showcase_dir, tmp_path / "answers.json")
    assert result.document["provenance"]["engine_commit_sha"] == "a" * 40


def test_relative_input_matches_absolute(showcase_dir, tmp_path, monkeypatch) -> None:
    backend = PROJECT_ROOT / "backend"
    monkeypatch.chdir(backend)
    relative = Path("..") / "data" / "eval" / "seeds" / "showcase"
    result = _export(relative, tmp_path / "answers.json", allow_dirty=True)
    assert result.document["provenance"]["dataset_path"] == (
        "data/eval/seeds/showcase/showcase_index.json"
    )
    absolute = _export(showcase_dir, tmp_path / "answers-absolute.json", allow_dirty=True)
    assert semantic_fingerprint(result.document) == semantic_fingerprint(absolute.document)


def test_default_paths_are_repository_relative() -> None:
    assert (
        DEFAULT_SCHEMA
        == PROJECT_ROOT / "arena" / "schema" / "participant_arena_answers.schema.json"
    )
    assert DEFAULT_OUTPUT == PROJECT_ROOT / "arena" / "answers.json"
    assert DEFAULT_SCHEMA.exists()


def test_dataset_digest_is_canonical(corpus) -> None:
    digest = dataset_sha256(list(corpus.scenarios))
    assert digest == dataset_sha256(list(reversed(corpus.scenarios)))
    assert len(digest) == 64


def test_semantic_fingerprint_ignores_only_volatile_metadata(document) -> None:
    first = json.loads(json.dumps(document))
    second = json.loads(json.dumps(document))
    second["provenance"]["generated_at_utc"] = "2030-01-01T00:00:00Z"
    for entry in second["entries"]:
        entry["decision_id"] = stable_decision_id(entry["decision_id"]) + "ffff01"
    assert semantic_fingerprint(first) == semantic_fingerprint(second)

    changed = json.loads(json.dumps(document))
    changed["entries"][0]["recommended_action"]["total_score"] += 0.01
    assert semantic_fingerprint(first) != semantic_fingerprint(changed)


def test_semantic_payload_keeps_engine_commit_and_dataset(document) -> None:
    payload = semantic_payload(document)
    assert (
        payload["provenance"]["engine_commit_sha"] == (document["provenance"]["engine_commit_sha"])
    )
    assert payload["provenance"]["dataset_sha256"] == document["provenance"]["dataset_sha256"]
    assert "generated_at_utc" not in payload["provenance"]


def test_stable_decision_id_keeps_the_content_hash() -> None:
    assert stable_decision_id("dec_0123456789_0001abcdef") == "dec_0123456789_0001"
    assert stable_decision_id("not-a-decision") == "not-a-decision"
