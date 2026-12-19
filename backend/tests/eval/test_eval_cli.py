"""CLI workflow: select split, run methods, score and re-score offline."""

from __future__ import annotations

from pathlib import Path

from app.eval.cli import main


def test_list_methods(capsys):
    assert main(["list-methods"]) == 0
    output = capsys.readouterr().out
    assert "rules_only" in output
    assert "llm_single_prompt" in output
    assert "tempo_adaptive" in output


def test_validate_dataset_reports_separation(mini_seeds, capsys):
    assert (
        main(
            [
                "validate-dataset",
                "--dataset",
                "dev",
                "--data-root",
                str(mini_seeds),
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    assert "cases: 2" in output
    assert "separation: no shared ids or families with showcase" in output


def test_run_and_rescore_workflow(mini_seeds, tmp_path, capsys):
    out_root = tmp_path / "runs"
    assert (
        main(
            [
                "run",
                "--dataset",
                "dev",
                "--data-root",
                str(mini_seeds),
                "--methods",
                "rules_only,llm_single_prompt",
                "--out-root",
                str(out_root),
                "--run-id",
                "cli_run",
                "--bootstrap-samples",
                "100",
            ]
        )
        == 0
    )
    run_dir = out_root / "cli_run"
    assert (run_dir / "report" / "report.md").exists()
    assert (run_dir / "predictions.jsonl").exists()

    rescored = tmp_path / "rescored"
    assert (
        main(
            [
                "score",
                "--run",
                str(run_dir),
                "--data-root",
                str(mini_seeds),
                "--out",
                str(rescored),
            ]
        )
        == 0
    )
    assert (rescored / "report.json").exists()
    assert (rescored / "eval_report.json").exists()
    capsys.readouterr()


def test_heldout_run_is_refused_without_authorization(monkeypatch, capsys):
    monkeypatch.delenv("W4_QUALIFICATION_RUN", raising=False)
    code = main(
        [
            "run",
            "--dataset",
            "heldout",
            "--methods",
            "rules_only",
            "--out-root",
            str(Path.cwd() / "never-written"),
        ]
    )
    assert code == 2
    assert "locked" in capsys.readouterr().err


def test_tempo_adaptive_requires_a_driver():
    import pytest

    with pytest.raises(SystemExit) as excinfo:
        main(["run", "--methods", "tempo_adaptive"])
    assert "engine-driver" in str(excinfo.value)
