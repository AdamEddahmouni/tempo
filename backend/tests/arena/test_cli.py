"""CLI: documented command, exit codes, safe defaults, no paid path."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.arena.provenance import GitState
from app.cli import main


def _argv(showcase: Path, output: Path, *extra: str) -> list[str]:
    return ["arena", "--input", str(showcase), "--out", str(output), *extra]


def test_export_command_writes_a_valid_artifact(showcase_dir, tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("TEMPO_INFERENCE_MODE", raising=False)
    output = tmp_path / "answers.json"
    assert main(_argv(showcase_dir, output, "--allow-dirty")) == 0
    document = json.loads(output.read_text(encoding="utf-8"))
    assert document["schema_kind"] == "participant_defined_not_official_ovo_schema"
    assert len(document["entries"]) == 6
    assert document["provenance"]["inference_mode"] == "rules_only"
    assert document["provenance"]["models_used"] == []
    assert document["provenance"]["generator_command"].startswith("python -m app.cli arena")
    assert str(showcase_dir) in document["provenance"]["generator_command"]


def test_input_may_be_the_index_file(showcase_dir, tmp_path) -> None:
    output = tmp_path / "answers.json"
    argv = _argv(showcase_dir / "showcase_index.json", output, "--allow-dirty")
    assert main(argv) == 0
    assert output.exists()


def test_validate_only_accepts_the_generated_artifact(showcase_dir, tmp_path, capsys) -> None:
    output = tmp_path / "answers.json"
    assert main(_argv(showcase_dir, output, "--allow-dirty")) == 0
    assert main(["arena", "--validate-only", str(output), "--input", str(showcase_dir)]) == 0
    assert "Valid:" in capsys.readouterr().out


def test_validate_only_rejects_a_broken_artifact(showcase_dir, tmp_path) -> None:
    broken = tmp_path / "answers.json"
    broken.write_text('{"schema_kind": "participant_defined_not_official_ovo_schema"}', "utf-8")
    assert main(["arena", "--validate-only", str(broken), "--input", str(showcase_dir)]) == 3


def test_validate_only_missing_file_is_a_usage_error(showcase_dir, tmp_path) -> None:
    assert (
        main(
            [
                "arena",
                "--validate-only",
                str(tmp_path / "absent.json"),
                "--input",
                str(showcase_dir),
            ]
        )
        == 2
    )


def test_missing_input_is_a_usage_error(tmp_path) -> None:
    assert main(_argv(tmp_path / "absent", tmp_path / "answers.json")) == 2


def test_mock_mode_is_refused(showcase_dir, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TEMPO_INFERENCE_MODE", "mock")
    output = tmp_path / "answers.json"
    assert main(_argv(showcase_dir, output)) == 2
    assert not output.exists()


def test_model_assisted_needs_an_explicit_flag(showcase_dir, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TEMPO_INFERENCE_MODE", "model_assisted")
    monkeypatch.setenv("ADI_LLM_PROVIDER", "adaption")
    output = tmp_path / "answers.json"
    assert main(_argv(showcase_dir, output)) == 2
    assert not output.exists()


def test_a_credential_alone_cannot_construct_a_provider(
    showcase_dir, tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("TEMPO_INFERENCE_MODE", "rules_only")
    monkeypatch.setenv("ADAPTION_API_KEY", "would-be-a-secret")

    def _must_not_build(*args, **kwargs):
        raise AssertionError("rules_only must never construct the Adaption provider")

    from app.providers import adaption

    monkeypatch.setattr(adaption, "build_adaption_client", _must_not_build)
    output = tmp_path / "answers.json"
    assert main(_argv(showcase_dir, output, "--allow-dirty")) == 0
    document = json.loads(output.read_text(encoding="utf-8"))
    assert document["provenance"]["models_used"] == []
    assert document["provenance"]["llm_provider"] == "mock"


def test_dirty_worktree_is_refused_then_allowed(showcase_dir, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        "app.arena.export.git_state",
        lambda root=None: GitState(commit="b" * 40, tracked_dirty=True),
    )
    output = tmp_path / "answers.json"
    assert main(_argv(showcase_dir, output)) == 3
    assert not output.exists()
    assert main(_argv(showcase_dir, output, "--allow-dirty")) == 0
    assert json.loads(output.read_text(encoding="utf-8"))["provenance"]["engine_commit_sha"] == (
        "b" * 40
    )


def test_unrelated_output_needs_force(showcase_dir, tmp_path) -> None:
    output = tmp_path / "notes.json"
    output.write_text('{"keep": 1}', encoding="utf-8")
    assert main(_argv(showcase_dir, output, "--allow-dirty")) == 3
    assert json.loads(output.read_text(encoding="utf-8")) == {"keep": 1}
    assert main(_argv(showcase_dir, output, "--allow-dirty", "--force")) == 0
    assert json.loads(output.read_text(encoding="utf-8"))["schema_kind"]


def test_invalid_corpus_is_a_usage_error(tmp_path) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "showcase_index.json").write_text("{broken", encoding="utf-8")
    assert main(_argv(corpus, tmp_path / "answers.json")) == 2


def test_subcommand_is_required() -> None:
    with pytest.raises(SystemExit) as caught:
        main([])
    assert caught.value.code == 2
