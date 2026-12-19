"""W8: private held-out evaluation is opt-in only.

Every check here uses a *fake* custody directory under ``tmp_path``. Nothing in
this file opens, lists or hashes the real private corpus.
"""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

from app.eval.dataset import DatasetError, load_heldout_inputs, load_heldout_truth

BACKEND = Path(__file__).resolve().parents[2]
REPO = BACKEND.parent


def _load_w4_conftest():
    spec = importlib.util.spec_from_file_location(
        "w4_eval_conftest_under_test", BACKEND / "tests" / "eval" / "conftest.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _fake_custody(tmp_path: Path) -> Path:
    custody = tmp_path / "w4_v1"
    custody.mkdir()
    (custody / "inputs.jsonl").write_text("{}\n", encoding="utf-8")
    (custody / "truth.jsonl").write_text("{}\n", encoding="utf-8")
    return custody


def test_sealed_pytest_checks_skip_without_explicit_opt_in(tmp_path, monkeypatch):
    monkeypatch.delenv("W4_QUALIFICATION_RUN", raising=False)
    conftest = _load_w4_conftest()
    monkeypatch.setattr(conftest, "SEALED", _fake_custody(tmp_path))
    # The corpus "exists", yet an ordinary run must skip before touching it.
    with pytest.raises(pytest.skip.Exception, match="opt-in"):
        conftest.require_sealed()


def test_sealed_pytest_checks_also_skip_with_a_wrong_switch_value(tmp_path, monkeypatch):
    monkeypatch.setenv("W4_QUALIFICATION_RUN", "yes")
    conftest = _load_w4_conftest()
    monkeypatch.setattr(conftest, "SEALED", _fake_custody(tmp_path))
    with pytest.raises(pytest.skip.Exception, match="opt-in"):
        conftest.require_sealed()


@pytest.mark.parametrize("env, authorize", [(None, True), ("1", False), (None, False)])
def test_w4_loaders_refuse_without_both_authorizations(tmp_path, monkeypatch, env, authorize):
    if env is None:
        monkeypatch.delenv("W4_QUALIFICATION_RUN", raising=False)
    else:
        monkeypatch.setenv("W4_QUALIFICATION_RUN", env)
    custody = _fake_custody(tmp_path)
    with pytest.raises(DatasetError, match="locked"):
        load_heldout_inputs(authorize_heldout=authorize, custody_dir=custody)
    with pytest.raises(DatasetError, match="locked"):
        load_heldout_truth(authorize_heldout=authorize, custody_dir=custody)


def test_no_runtime_or_w8_code_points_at_the_private_corpus():
    hits = subprocess.run(
        ["git", "grep", "-l", "-i", "w4_heldout", "--", "backend/app", "backend/scripts"],
        cwd=REPO, capture_output=True, text=True, check=False,
    ).stdout.split()
    # Only W4's gated loader may know the custody location.
    assert hits == ["backend/app/eval/dataset.py"], hits


def test_raw_heldout_material_is_never_tracked():
    tracked = subprocess.run(
        ["git", "ls-files", "--", "data", "backend"],
        cwd=REPO, capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    assert not [p for p in tracked if p.endswith(("inputs.jsonl", "truth.jsonl"))]
    assert not [p for p in tracked if p.startswith("data/eval/heldout/")]
