"""Statistics and dataset-discovery regression tests.

* Intervals resample scenarios, not stages, and say which unit n counts.
* Public dataset discovery prefers this checkout and never picks sealed custody.
* The public manifest is verified against the files on disk.
"""

from __future__ import annotations

import argparse
import json

import pytest

from app.domain.eval import SystemName
from app.eval import cli
from app.eval.dataset import DatasetError, load_w3_split
from app.eval.metrics import StageEvaluation, aggregate_metrics, paired_comparisons
from app.eval.records import EvalSplit, StageKind
from app.eval.util import clustered_bootstrap_interval

# ---------------------------------------------------------------------------
# Clustered statistics
# ---------------------------------------------------------------------------


def test_clustered_interval_is_wider_than_iid_when_scenarios_correlate():
    clustered = {
        "s1": [(1.0, 1.0), (1.0, 1.0)],
        "s2": [(1.0, 1.0), (1.0, 1.0)],
        "s3": [(0.0, 1.0), (0.0, 1.0)],
        "s4": [(0.0, 1.0), (0.0, 1.0)],
    }
    iid = {
        f"o{index}": [item]
        for index, item in enumerate(
            [observation for observations in clustered.values() for observation in observations]
        )
    }
    clustered_ci = clustered_bootstrap_interval(clustered, samples=500, seed=7)
    iid_ci = clustered_bootstrap_interval(iid, samples=500, seed=7)
    assert clustered_ci is not None and iid_ci is not None
    assert (clustered_ci[1] - clustered_ci[0]) > (iid_ci[1] - iid_ci[0])


def test_clustered_interval_needs_more_than_one_scenario():
    assert clustered_bootstrap_interval({"s1": [(1.0, 1.0)]}, samples=100) is None


def test_metric_reports_scenario_and_stage_units():
    evaluations = []
    for case_id in ("c1", "c2"):
        for stage in (StageKind.INITIAL, StageKind.REVISION):
            evaluation = StageEvaluation(
                case_id=case_id,
                system=SystemName.RULES_ONLY,
                stage=stage,
                template_family="f",
                difficulty="easy",
            )
            evaluation.add("diagnosis.status_agreement", 1.0, 1.0)
            evaluations.append(evaluation)
    value = next(
        item
        for item in aggregate_metrics(evaluations, samples=100)[SystemName.RULES_ONLY]
        if item.key == "diagnosis.status_agreement"
    )
    assert value.sample_size == 4
    assert value.scenario_count == 2
    assert value.stage_count == 4
    assert value.unit == "stage"
    assert value.ci_method == "scenario_cluster_bootstrap"
    assert "scenarios=2" in (value.notes or "")


def test_candidate_metric_reports_candidate_unit():
    evaluation = StageEvaluation(
        case_id="c1",
        system=SystemName.RULES_ONLY,
        stage=StageKind.INITIAL,
        template_family="f",
        difficulty="easy",
    )
    evaluation.add("actions.admissibility", 1.0, 1.0)
    evaluation.add("actions.admissibility", 0.0, 1.0)
    value = next(
        item
        for item in aggregate_metrics([evaluation], samples=100)[SystemName.RULES_ONLY]
        if item.key == "actions.admissibility"
    )
    assert value.unit == "candidate"
    assert value.denominator == 2


def test_paired_comparison_counts_scenarios_and_observations():
    rows = [
        ("c1", StageKind.INITIAL, 1.0, 0.0),
        ("c1", StageKind.REVISION, 0.0, 1.0),
        ("c2", StageKind.INITIAL, 1.0, 1.0),
    ]
    evaluations = []
    for case_id, stage, rules_value, llm_value in rows:
        for system, value in (
            (SystemName.RULES_ONLY, rules_value),
            (SystemName.LLM_SINGLE_PROMPT, llm_value),
        ):
            evaluation = StageEvaluation(
                case_id=case_id,
                system=system,
                stage=stage,
                template_family="f",
                difficulty="easy",
            )
            evaluation.add("diagnosis.multi_blocker_f1", value, 1.0)
            evaluations.append(evaluation)
    comparison = next(
        item
        for item in paired_comparisons(
            evaluations, keys={"diagnosis.multi_blocker_f1"}, samples=100, seed=3
        )
    )
    assert comparison.paired_cases == 2  # scenarios
    assert comparison.paired_observations == 3  # stage pairs
    assert comparison.resampling_unit == "scenario"


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------


def _write_public_split(seeds_root, split: str = "dev") -> None:
    split_dir = seeds_root / split
    split_dir.mkdir(parents=True)
    (split_dir / "manifest.json").write_text(
        json.dumps({"dataset_id": "mini", "scenario_ids": []}), encoding="utf-8"
    )


def _write_custody(split_dir) -> None:
    split_dir.mkdir(parents=True)
    (split_dir / "manifest.json").write_text("{}", encoding="utf-8")
    (split_dir / "inputs.jsonl").write_text("{}\n", encoding="utf-8")
    (split_dir / "truth.jsonl").write_text("{}\n", encoding="utf-8")


def test_discovery_prefers_the_integrated_checkout(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    sibling = tmp_path / "sibling"
    _write_public_split(repo / "data" / "eval" / "seeds")
    _write_public_split(sibling / "data" / "eval" / "seeds")
    monkeypatch.setattr(cli, "REPO_ROOT", repo)
    monkeypatch.setattr(cli, "_git_worktree_paths", lambda cwd: [sibling])

    assert cli.discover_seeds_root("dev", start=tmp_path) == repo / "data" / "eval" / "seeds"


def test_discovery_falls_back_to_a_sibling_worktree(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    sibling = tmp_path / "sibling"
    _write_public_split(sibling / "data" / "eval" / "seeds")
    monkeypatch.setattr(cli, "REPO_ROOT", repo)
    monkeypatch.setattr(cli, "_git_worktree_paths", lambda cwd: [sibling])

    assert cli.discover_seeds_root("dev", start=tmp_path) == sibling / "data" / "eval" / "seeds"


def test_discovery_fails_loudly_when_no_public_corpus_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "REPO_ROOT", tmp_path / "empty")
    monkeypatch.setattr(cli, "_git_worktree_paths", lambda cwd: [])
    with pytest.raises(DatasetError, match="--data-root"):
        cli.discover_seeds_root("dev", start=tmp_path)


def test_discovery_never_selects_sealed_custody(tmp_path, monkeypatch):
    custody = tmp_path / "sealed"
    _write_custody(custody / "data" / "eval" / "seeds" / "dev")
    monkeypatch.setattr(cli, "REPO_ROOT", custody)
    monkeypatch.setattr(cli, "_git_worktree_paths", lambda cwd: [])
    with pytest.raises(DatasetError):
        cli.discover_seeds_root("dev", start=tmp_path)


def test_w3_loader_rejects_sealed_custody(tmp_path):
    _write_custody(tmp_path / "dev")
    with pytest.raises(DatasetError, match="sealed held-out custody"):
        load_w3_split(tmp_path, EvalSplit.DEV)


def test_explicit_data_root_wins_over_discovery(mini_seeds, monkeypatch):
    def _must_not_discover(*args, **kwargs):
        raise AssertionError("discovery must not run when --data-root is given")

    monkeypatch.setattr(cli, "discover_seeds_root", _must_not_discover)
    dataset = cli.load_dataset(
        argparse.Namespace(dataset="dev", data_root=str(mini_seeds), authorize_heldout=False)
    )
    assert len(dataset) == 2


def test_this_clean_checkout_discovers_its_own_corpus():
    seeds = cli.discover_seeds_root("dev")
    assert seeds == cli.REPO_ROOT / "data" / "eval" / "seeds"


# ---------------------------------------------------------------------------
# Public manifest consistency
# ---------------------------------------------------------------------------


def test_missing_bundle_is_a_manifest_error(mini_seeds):
    (mini_seeds / "dev" / "bundles" / "scn_mini_002.json").unlink()
    with pytest.raises(DatasetError, match="bundles on disk"):
        load_w3_split(mini_seeds, EvalSplit.DEV)


def test_corpus_index_hash_mismatch_is_an_error(mini_seeds):
    index_path = mini_seeds / "dev" / "corpus_index.json"
    payload = json.loads(index_path.read_text(encoding="utf-8"))
    payload["full_corpus_sha256"] = "a-different-hash"
    index_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(DatasetError, match="sha256"):
        load_w3_split(mini_seeds, EvalSplit.DEV)


def test_manifest_family_mismatch_is_an_error(mini_seeds):
    manifest_path = mini_seeds / "dev" / "manifest.json"
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload["template_families"] = ["not_the_loaded_family_v1"]
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(DatasetError, match="template families"):
        load_w3_split(mini_seeds, EvalSplit.DEV)
