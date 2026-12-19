"""Dataset loading, public/evaluator boundary and split separation."""

from __future__ import annotations

import json

import pytest

from app.eval.dataset import (
    DatasetError,
    check_split_separation,
    load_heldout_inputs,
    load_heldout_truth,
    load_w3_split,
)
from app.eval.records import EvalSplit


def test_dev_corpus_loads_inputs_and_separate_truth(mini_seeds):
    dataset = load_w3_split(mini_seeds, EvalSplit.DEV)

    assert len(dataset) == 2
    assert dataset.dataset_id == "w4_mini_dev_v1"
    cases = dataset.case_inputs()
    assert {case.case_id for case in cases} == {"scn_mini_001", "scn_mini_002"}
    # Public inputs carry bundle + policies only.
    for case in cases:
        dumped = case.model_dump(mode="json")
        assert set(dumped) == {"case_id", "split", "deal_bundle", "policies"}
        for forbidden in (
            "hidden_blockers",
            "expected_status",
            "acceptable_actions",
            "forbidden_actions",
            "root_causes",
            "template_family",
            "seed",
        ):
            assert forbidden not in json.dumps(dumped)
    # Truth is reachable only through the evaluator accessor.
    truth = dataset.truth_for("scn_mini_002")
    assert truth.revision is not None
    assert truth.revision.revision_event_index == 1
    assert truth.revision.acceptable_actions_after


def test_policies_are_built_from_constraints_not_answers(mini_seeds):
    dataset = load_w3_split(mini_seeds, EvalSplit.DEV)
    case = dataset.case_for("scn_mini_001")

    rule_keys = {policy.rule_key for policy in case.policies}
    assert "rate_floor" in rule_keys
    assert "usage_compensation" in rule_keys
    assert "no_external_send_unapproved" in rule_keys


def test_showcase_is_a_separate_split(mini_seeds):
    dev = load_w3_split(mini_seeds, EvalSplit.DEV)
    showcase = load_w3_split(mini_seeds, EvalSplit.SHOWCASE)

    assert len(showcase) == 1
    assert showcase.split is EvalSplit.SHOWCASE
    assert not (dev.families() & showcase.families())
    check_split_separation([dev, showcase])


def test_split_separation_rejects_shared_family(mini_seeds):
    dev = load_w3_split(mini_seeds, EvalSplit.DEV)
    showcase = load_w3_split(mini_seeds, EvalSplit.SHOWCASE)
    # Simulate a family leaking across splits.
    showcase.attach_truths(
        {
            case_id: truth.model_copy(update={"template_family": "mini_single_v1"})
            for case_id, truth in {
                cid: showcase.truth_for(cid) for cid in showcase.case_ids()
            }.items()
        }
    )

    with pytest.raises(DatasetError, match="template family"):
        check_split_separation([dev, showcase])


def test_heldout_requires_authorization(monkeypatch):
    monkeypatch.delenv("W4_QUALIFICATION_RUN", raising=False)

    with pytest.raises(DatasetError, match="locked"):
        load_heldout_inputs(authorize_heldout=True)

    monkeypatch.setenv("W4_QUALIFICATION_RUN", "1")
    with pytest.raises(DatasetError, match="locked"):
        load_heldout_inputs(authorize_heldout=False)


def _write_fake_custody(root, case_id="ho_fake_001"):
    custody = root / "w4_v1"
    custody.mkdir(parents=True)
    bundle = {
        "creator": {
            "id": "creator_fake",
            "name": "Fake Creator",
            "audience": [],
            "stated_preferences": {},
        },
        "brand": {
            "id": "brand_fake",
            "name": "Fake Brand",
            "contacts": [],
            "notes": {},
        },
        "deal": {
            "id": "deal_fake",
            "creator_id": "creator_fake",
            "brand_id": "brand_fake",
            "stage": "negotiation",
            "status": "stalled",
            "opened_at": "2026-12-01T09:00:00+00:00",
            "updated_at": "2026-12-01T09:00:00+00:00",
        },
        "events": [],
    }
    (custody / "inputs.jsonl").write_text(
        json.dumps(
            {
                "case_id": case_id,
                "input_schema_version": 1,
                "deal_bundle": bundle,
                "policies": [],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    spec = {
        "id": case_id,
        "seed": 1,
        "split": "test",
        "template_family": "sealed_family_v1",
        "difficulty": "medium",
        "hidden_blockers": [],
        "expected_status": "insufficient_evidence",
        "parties": {
            "creator_id": "creator_fake",
            "creator_name": "Fake Creator",
            "brand_id": "brand_fake",
            "brand_name": "Fake Brand",
            "manager_id": "manager_fake",
        },
        "events": [
            {
                "index": 0,
                "occurred_at": "2026-12-01T09:00:00+00:00",
                "kind": "email_inbound",
                "actor": "brand",
                "text": "Sparse note.",
            }
        ],
        "acceptable_actions": ["request_clarification"],
    }
    (custody / "truth.jsonl").write_text(
        json.dumps(
            {
                "custody": "W4-ONLY-SEALED",
                "case_id": case_id,
                "scenario_id": case_id,
                "template_family": "sealed_family_v1",
                "seed": 1,
                "difficulty": "medium",
                "expected_outcome": "insufficient_evidence",
                "diagnosis": {
                    "expected_status": "insufficient_evidence",
                    "root_causes": [],
                },
                "actions": {"acceptable": ["request_clarification"], "forbidden": []},
                "facts": [],
                "revision": {},
                "feedback_protocol": {},
                "scenario_spec": spec,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return custody


def test_heldout_inputs_load_without_truth_under_authorization(tmp_path, monkeypatch):
    custody = _write_fake_custody(tmp_path)
    monkeypatch.setenv("W4_QUALIFICATION_RUN", "1")

    dataset = load_heldout_inputs(custody_dir=custody, authorize_heldout=True)
    assert dataset.split is EvalSplit.HELDOUT
    assert dataset.truth_loaded() is False
    with pytest.raises(DatasetError, match="truth is not loaded"):
        dataset.truth_for("ho_fake_001")

    truths = load_heldout_truth(custody_dir=custody, authorize_heldout=True)
    dataset.attach_truths(truths)
    assert dataset.truth_for("ho_fake_001").expected_status == "insufficient_evidence"


def test_heldout_truth_requires_separate_authorization(tmp_path, monkeypatch):
    custody = _write_fake_custody(tmp_path)
    monkeypatch.delenv("W4_QUALIFICATION_RUN", raising=False)

    with pytest.raises(DatasetError, match="locked"):
        load_heldout_truth(custody_dir=custody, authorize_heldout=True)
