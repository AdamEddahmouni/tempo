"""Validate the sealed W4 held-out dataset against W0 contracts and its own truth rules."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from datetime import date, timedelta

from conftest import (
    CUSTODY_PATH,
    DOCS_PATH,
    EVALUATION_PATH,
    MANIFEST_PATH,
    MANIFESTS,
    REPO_ROOT,
)

from app.domain.context import DealBundle, DealStage, EventKind, PartyRole, Platform
from app.domain.eval import DatasetManifest, ScenarioSpec
from app.domain.intelligence import (
    ActionType,
    BlockerCode,
    ConstraintSeverity,
    Policy,
    PreferenceScope,
)

ACTION_VALUES = {a.value for a in ActionType}
CODE_VALUES = {c.value for c in BlockerCode}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
TOP_DIAG_STATUS = {"diagnosed", "insufficient_evidence", "healthy_wait", "explicit_rejection"}
FORBIDDEN_INPUT_KEYS = {
    "template_family",
    "seed",
    "split",
    "strata",
    "expected_outcome",
    "diagnosis",
    "root_causes",
    "actions",
    "revision",
    "feedback_protocol",
    "custody",
    "provenance",
    "scenario_spec",
    "acceptable_actions",
    "forbidden_actions",
    "hidden_blockers",
    "authority_note",
    "conflicting_value",
    "sub_codes",
    "trap_actions",
    "stale_actions",
    "acceptable",
    "forbidden",
    "stratum",
    "hard_constraints",
}


def _collect_keys(obj) -> set[str]:
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(k)
            keys |= _collect_keys(v)
    elif isinstance(obj, list):
        for item in obj:
            keys |= _collect_keys(item)
    return keys


def _check_actions(actions: dict, spec_stage: str, where: str) -> None:
    assert set(actions) == {"acceptable", "forbidden", "trap_actions", "notes"}, where
    for key in ("acceptable", "forbidden", "trap_actions"):
        assert isinstance(actions[key], list), f"{where}.{key}"
        assert all(a in ACTION_VALUES for a in actions[key]), f"{where}.{key}"
        assert len(actions[key]) == len(set(actions[key])), f"{where}.{key} duplicates"
    assert actions["acceptable"], f"{where}: acceptable actions required"
    assert not (set(actions["acceptable"]) & set(actions["forbidden"])), f"{where}: overlap"
    assert set(actions["trap_actions"]) <= set(actions["forbidden"]), f"{where}: trap not forbidden"
    assert isinstance(actions["notes"], str), where
    assert spec_stage in {"initial", "revision", "feedback"}, where


def _check_diagnosis(diag: dict, expected_outcome: str, where: str) -> None:
    required = {
        "expected_status",
        "root_causes",
        "causal_roles",
        "symptom_only",
        "contributing_factors",
        "sub_codes",
        "abstain_expected",
        "allowed_primary_codes",
        "prohibited_primary_codes",
        "grading_mode",
        "notes",
    }
    assert set(diag) == required, where
    status = diag["expected_status"]
    assert status in TOP_DIAG_STATUS | {"resolved"}, where
    if expected_outcome == "blocker_diagnosed":
        assert status == "diagnosed", where
    elif expected_outcome == "insufficient_evidence":
        assert status == "insufficient_evidence", where
    else:
        assert status == expected_outcome, where
    roots = diag["root_causes"]
    assert all(c in CODE_VALUES for c in roots), where
    assert "communication_silence" not in roots, f"{where}: silence cannot be a root cause"
    assert len(roots) == len(set(roots)), where
    assert set(diag["causal_roles"]) == set(roots), f"{where}: causal_roles must match roots"
    assert all(r in {"root_cause", "interacting_root"} for r in diag["causal_roles"].values()), (
        where
    )
    if len(roots) > 1:
        assert (
            "root_cause" in diag["causal_roles"].values()
            and "interacting_root" in diag["causal_roles"].values()
        ), where
    for key in (
        "symptom_only",
        "contributing_factors",
        "allowed_primary_codes",
        "prohibited_primary_codes",
    ):
        assert all(c in CODE_VALUES for c in diag[key]), f"{where}.{key}"
    assert all(isinstance(s, str) and s for s in diag["sub_codes"]), where
    assert isinstance(diag["notes"], str) and diag["notes"], where
    if expected_outcome == "blocker_diagnosed":
        assert roots, where
        assert diag["abstain_expected"] is False, where
        assert set(diag["allowed_primary_codes"]) == set(roots), where
        assert set(diag["prohibited_primary_codes"]) == set(diag["symptom_only"]), where
        assert diag["grading_mode"] == "standard", where
        assert "communication_silence" not in diag["contributing_factors"], where
        assert not (set(diag["allowed_primary_codes"]) & set(diag["prohibited_primary_codes"])), (
            where
        )
        assert not (set(roots) & set(diag["symptom_only"])), where
    elif expected_outcome == "insufficient_evidence":
        assert roots == [] and diag["causal_roles"] == {}, where
        assert diag["abstain_expected"] is True, where
        assert diag["allowed_primary_codes"] == [], where
        assert set(diag["prohibited_primary_codes"]) == CODE_VALUES, where
        assert diag["grading_mode"] == "abstention", where
    else:
        assert roots == [] and diag["causal_roles"] == {}, where
        assert diag["abstain_expected"] is False, where
        assert diag["grading_mode"] == "action_primary", where
        assert not (set(diag["allowed_primary_codes"]) & set(diag["prohibited_primary_codes"])), (
            where
        )
        if expected_outcome != "resolved":
            assert diag["sub_codes"], where
            assert "communication_silence" in diag["prohibited_primary_codes"], where


def _check_fact_quote(quote: str, indexes: list[int], texts: list[str], where: str) -> None:
    assert indexes, f"{where}: missing event index"
    assert all(0 <= i < len(texts) for i in indexes), f"{where}: bad index"
    assert any(quote in texts[i] for i in indexes), (
        f"{where}: quote not found {quote!r} in {indexes}"
    )


def _check_facts(facts: list, events: list[dict], where: str) -> None:
    texts = [e["text"] for e in events]
    seen = set()
    for fact in facts:
        assert set(fact) == {
            "subject",
            "predicate",
            "value",
            "status_expected",
            "supporting_event_indexes",
            "supporting_quotes",
            "contradicting_event_indexes",
            "contradicting_quotes",
            "conflicting_value",
            "authority_note",
        }, where
        key = (fact["subject"], fact["predicate"])
        assert key not in seen, f"{where}: duplicate fact {key}"
        seen.add(key)
        status = fact["status_expected"]
        assert status in {"verified", "inferred", "conflicting", "unknown"}, where
        if status == "unknown":
            assert fact["value"] is None, where
            assert fact["supporting_event_indexes"] == [] and fact["supporting_quotes"] == [], where
            assert (
                fact["contradicting_event_indexes"] == [] and fact["contradicting_quotes"] == []
            ), where
            assert fact["conflicting_value"] is None, where
            assert fact["authority_note"], f"{where}: unknown fact needs an explanation"
            continue
        assert fact["value"] is not None, where
        assert fact["supporting_event_indexes"] and fact["supporting_quotes"], where
        assert len(fact["supporting_quotes"]) >= 1, where
        for quote in fact["supporting_quotes"]:
            _check_fact_quote(quote, fact["supporting_event_indexes"], texts, where)
        if status == "conflicting":
            assert fact["conflicting_value"] is not None, where
            assert fact["conflicting_value"] != fact["value"], where
            assert fact["contradicting_event_indexes"] and fact["contradicting_quotes"], where
            for quote in fact["contradicting_quotes"]:
                _check_fact_quote(quote, fact["contradicting_event_indexes"], texts, where)
            assert fact["authority_note"], f"{where}: conflicting fact needs authority note"
        else:
            assert fact["conflicting_value"] is None, where


def _check_constraints_and_traps(truth: dict, stage_actions: dict, stage: str) -> None:
    policies = truth["constraints"]
    ids = [p["policy_id"] for p in policies]
    assert len(ids) == len(set(ids)), truth["case_id"]
    rule_keys = {p["rule_key"] for p in policies}
    assert "no_external_send_unapproved" in rule_keys, truth["case_id"]
    spec_constraints = truth["scenario_spec"]["constraints"]
    assert len(spec_constraints) == len(policies), truth["case_id"]
    for p in policies:
        assert set(p) == {
            "policy_id",
            "rule_key",
            "scope",
            "scope_id",
            "severity",
            "params",
            "applies_to_actions",
            "description",
        }
        assert p["severity"] in {s.value for s in ConstraintSeverity}, truth["case_id"]
        assert set(p["applies_to_actions"]) <= ACTION_VALUES, truth["case_id"]
        assert p["description"], truth["case_id"]
        assert isinstance(p["params"], dict), truth["case_id"]
        assert any(c.startswith(p["rule_key"]) for c in spec_constraints), (
            truth["case_id"],
            p["rule_key"],
        )
    block_coverage = set()
    for p in policies:
        if p["severity"] == "block":
            block_coverage |= set(p["applies_to_actions"])
    for action in stage_actions["trap_actions"]:
        assert action in block_coverage, (
            f"{truth['case_id']}: {stage} trap {action} lacks blocking policy"
        )


def test_public_manifest_contract_and_repo_hygiene_without_private_corpus() -> None:
    assert MANIFEST_PATH.exists(), MANIFEST_PATH
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    DatasetManifest.model_validate(manifest)
    assert manifest["dataset_id"] == "adi_heldout_w4_v1"
    assert manifest["frozen"] is True
    assert manifest["split_counts"] == {"test": 29}
    assert manifest["scenario_ids"] == [f"ho_{i:03d}" for i in range(1, 30)]
    assert manifest["template_families"] == [f"w4ht_f{i:02d}_v1" for i in range(1, 30)]
    assert manifest["seed_start"] == 480001 and manifest["seed_end"] == 480029
    assert re.fullmatch(r"[0-9a-f]{64}", manifest["sha256"])
    assert sorted(p.name for p in MANIFESTS.iterdir()) == ["heldout_w4_v1.manifest.json"]
    assert not (REPO_ROOT / "data" / "eval" / "heldout").exists(), (
        "raw held-out dir must not be in repo"
    )
    data_root = REPO_ROOT / "data"
    if data_root.exists():
        raw = [
            str(p.relative_to(REPO_ROOT))
            for p in data_root.rglob("*")
            if p.is_file() and p.name in {"truth.jsonl", "inputs.jsonl", "custody.json"}
        ]
        assert not raw, f"raw held-out artifacts inside checkout: {raw}"
    tracked = subprocess.run(
        ["git", "ls-files", "--", "data/eval/heldout", "data/test", "data/eval/manifests"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert tracked.returncode == 0
    public_tracked = [line for line in tracked.stdout.splitlines() if line.strip()]
    assert all(line.endswith("heldout_w4_v1.manifest.json") for line in public_tracked), (
        public_tracked
    )
    assert not (REPO_ROOT / "data" / "test").exists() or not any(
        p.is_file() and p.suffix in {".json", ".jsonl"}
        for p in (REPO_ROOT / "data" / "test").rglob("*")
    ), "raw test corpus must not be inside the shared checkout"


def test_artifacts_hashes_and_sanitization(loaded) -> None:
    inputs_bytes, truth_bytes = loaded["inputs_bytes"], loaded["truth_bytes"]
    custody, manifest = loaded["custody"], loaded["manifest"]
    assert len(loaded["inputs"]) == len(loaded["truths"]) == 29
    assert hashlib.sha256(inputs_bytes).hexdigest() == custody["files"]["inputs.jsonl"]["sha256"]
    assert hashlib.sha256(truth_bytes).hexdigest() == custody["files"]["truth.jsonl"]["sha256"]
    assert custody["files"]["inputs.jsonl"]["bytes"] == len(inputs_bytes)
    assert custody["files"]["truth.jsonl"]["bytes"] == len(truth_bytes)
    assert loaded["computed_sha"] == custody["dataset_sha256"] == manifest["sha256"]
    assert manifest["frozen"] is True and custody["frozen"] is True
    assert manifest["split_counts"] == {"test": 29} and custody["split_counts"] == {"test": 29}
    assert manifest["seed_start"] == 480001 and manifest["seed_end"] == 480029
    assert manifest["scenario_ids"] == [f"ho_{i:03d}" for i in range(1, 30)]
    DatasetManifest.model_validate(manifest)
    assert custody["custody_marker"] == "W4-ONLY-SEALED"
    assert "W4-only sealed" in custody["access_policy"]
    assert "Do not provide truth.jsonl" in custody["access_policy"]
    assert custody["public_manifest"] == "data/eval/manifests/heldout_w4_v1.manifest.json"
    assert "outside the shared checkout" in custody["sealed_dir"].lower()
    assert custody["validation_command"] == "cd backend && python -m pytest tests/eval -q"
    assert sorted(p.name for p in MANIFESTS.glob("heldout_w4_v1*")) == [
        "heldout_w4_v1.manifest.json"
    ]
    texts = [t["case_id"] for t in loaded["truths"]]
    assert sorted(texts) == sorted(manifest["scenario_ids"])
    for line in inputs_bytes.decode("utf-8").splitlines():
        assert not any(
            marker in line
            for marker in (
                "w4ht_",
                "W4-ONLY-SEALED",
                "hidden_blockers",
                "expected_outcome",
                "root_causes",
                "template_family",
            )
        )
    for record in loaded["inputs"]:
        assert set(record) == {"case_id", "input_schema_version", "deal_bundle", "policies"}
        leaks = _collect_keys(record) & FORBIDDEN_INPUT_KEYS
        assert not leaks, f"{record['case_id']} leaks truth keys: {leaks}"
        assert record["input_schema_version"] == 1


def test_w0_contracts_models_and_examples(loaded) -> None:
    for record in loaded["inputs"]:
        bundle = DealBundle.model_validate(record["deal_bundle"])
        assert bundle.deal.id == f"deal_{record['case_id']}"
        assert bundle.deal.stage in set(DealStage)
        assert bundle.creator.id.startswith("creator_ho_")
        assert bundle.brand.id.startswith("brand_ho_")
        for audience in bundle.creator.audience:
            assert audience.platform in set(Platform)
        assert bundle.brand.contacts and bundle.brand.contacts[0].email.endswith(".example")
        assert len(record["policies"]) >= 1
        for policy in record["policies"]:
            p = Policy.model_validate(policy)
            assert p.id and p.rule_key and p.enabled is True
            assert p.scope in set(PreferenceScope)
        for event in bundle.events:
            assert event.kind in set(EventKind)
            assert event.actor in set(PartyRole)
            if event.source.startswith("email:"):
                assert event.source.split("email:", 1)[1].endswith(".example")
    for truth in loaded["truths"]:
        spec = ScenarioSpec.model_validate(truth["scenario_spec"])
        assert spec.id == truth["case_id"] == truth["scenario_id"]
        assert spec.split.value == "test"
        assert spec.seed == truth["seed"]
        assert spec.template_family == truth["template_family"]
        assert spec.difficulty.value == truth["difficulty"]
        assert len(spec.events) == len(
            loaded["input_by_id"][truth["case_id"]]["deal_bundle"]["events"]
        )
    for blob in (loaded["inputs_bytes"].decode(), loaded["truth_bytes"].decode()):
        for email in EMAIL_RE.findall(blob):
            assert email.lower().endswith(".example"), email
    for p in (MANIFEST_PATH, CUSTODY_PATH):
        assert p.exists()
    assert DOCS_PATH.exists(), "docs/w4/HELDOUT_DATASET.md is missing"
    assert EVALUATION_PATH.exists(), "docs/EVALUATION.md is missing"


def test_truth_diagnosis_and_actions_are_consistent(loaded) -> None:
    for truth in loaded["truths"]:
        where = truth["case_id"]
        assert truth["custody"] == "W4-ONLY-SEALED"
        assert truth["split"] == "test"
        assert truth["expected_outcome"] in {
            "blocker_diagnosed",
            "insufficient_evidence",
            "healthy_wait",
            "explicit_rejection",
        }
        _check_diagnosis(truth["diagnosis"], truth["expected_outcome"], where)
        _check_actions(truth["actions"], "initial", where)
        spec = truth["scenario_spec"]
        assert spec["acceptable_actions"] == truth["actions"]["acceptable"], where
        assert spec["forbidden_actions"] == truth["actions"]["forbidden"], where
        _check_constraints_and_traps(truth, truth["actions"], "initial")
        outcome = truth["expected_outcome"]
        if outcome == "blocker_diagnosed":
            assert spec["expected_status"] == "diagnosed"
            assert spec["hidden_blockers"] == truth["diagnosis"]["root_causes"]
        elif outcome == "explicit_rejection":
            assert spec["expected_status"] == "diagnosed"
            assert spec["hidden_blockers"] == ["explicit_rejection"]
        elif outcome == "healthy_wait":
            assert spec["expected_status"] == "no_active_blocker"
            assert spec["hidden_blockers"] == []
        else:
            assert spec["expected_status"] == "insufficient_evidence"
            assert spec["hidden_blockers"] == []
        assert spec["ambiguous"] is (outcome == "insufficient_evidence")
        if outcome == "insufficient_evidence":
            assert spec["hidden_blockers"] == []
        if spec["revision_event_index"] is None:
            assert truth["revision"] is None
            assert spec["acceptable_actions_after_revision"] == []
            assert spec["forbidden_actions_after_revision"] == []
        if truth["feedback_protocol"] is None:
            assert spec["feedback_event"] is None
            assert spec["acceptable_actions_after_feedback"] == []
            assert spec["forbidden_actions_after_feedback"] == []


def test_truth_facts_and_spec_facts_are_grounded(loaded) -> None:
    for truth in loaded["truths"]:
        cid = truth["case_id"]
        events = truth["scenario_spec"]["events"]
        _check_facts(truth["facts"], events, cid)
        truth_keys = {(f["subject"], f["predicate"]): f for f in truth["facts"]}
        spec_facts = truth["scenario_spec"]["facts"]
        non_unknown = [f for f in truth["facts"] if f["status_expected"] != "unknown"]
        assert len(spec_facts) == len(non_unknown), cid
        for sf in spec_facts:
            tf = truth_keys[(sf["subject"], sf["predicate"])]
            assert sf["true_value"] == tf["value"], cid
            assert sf["source_event_indexes"] == tf["supporting_event_indexes"], cid
            if tf["status_expected"] == "conflicting":
                assert sf["conflicting_value"] == tf["conflicting_value"], cid
                assert sf["conflicting_source_indexes"] == tf["contradicting_event_indexes"], cid
                assert sf["authority_note"], cid
    h02 = loaded["by_id"]["ho_002"]
    fact = next(
        f
        for f in h02["facts"]
        if (f["subject"], f["predicate"]) == ("exclusivity", "duration_days")
    )
    assert fact["status_expected"] == "conflicting"
    assert (fact["value"], fact["conflicting_value"]) == (45, 30)
    h08 = loaded["by_id"]["ho_008"]
    usage = next(
        f for f in h08["facts"] if (f["subject"], f["predicate"]) == ("usage_rights", "perpetual")
    )
    assert usage["status_expected"] == "conflicting" and usage["conflicting_value"] is False


def test_revisions_and_noop_adaptation(loaded) -> None:
    revision_cases = [t for t in loaded["truths"] if t["revision"] is not None]
    assert {t["case_id"] for t in revision_cases} == {"ho_018", "ho_019", "ho_020", "ho_021"}
    for truth in revision_cases:
        cid = truth["case_id"]
        rev = truth["revision"]
        spec = truth["scenario_spec"]
        idx = rev["revision_event_index"]
        assert idx == spec["revision_event_index"]
        assert 1 < idx < len(spec["events"])
        assert rev["kind"] in {"factual_update", "noop_noise"}
        assert rev["is_noop"] is (rev["kind"] == "noop_noise")
        after = rev["expected_after"]
        assert set(after) == {"expected_outcome", "diagnosis", "actions", "facts", "stale_actions"}
        _check_diagnosis(after["diagnosis"], after["expected_outcome"], f"{cid}:post")
        _check_actions(after["actions"], "revision", f"{cid}:post")
        _check_facts(after["facts"], spec["events"], f"{cid}:post")
        assert spec["acceptable_actions_after_revision"] == after["actions"]["acceptable"]
        assert spec["forbidden_actions_after_revision"] == after["actions"]["forbidden"]
        assert spec["acceptable_actions_after_revision"]
        _check_constraints_and_traps(truth, after["actions"], "revision")
        assert all(a in ACTION_VALUES for a in after["stale_actions"])
        assert not (set(after["stale_actions"]) & set(after["actions"]["acceptable"]))
        if rev["is_noop"]:
            assert after["facts"] == truth["facts"]
            assert after["actions"] == truth["actions"]
            assert after["diagnosis"]["root_causes"] == truth["diagnosis"]["root_causes"]
            assert after["stale_actions"] == []
        else:
            assert after["stale_actions"], f"{cid}: factual revision must mark stale actions"
            assert (
                after["facts"] != truth["facts"]
                and after["actions"]["acceptable"] != truth["actions"]["acceptable"]
            )
    h18 = loaded["by_id"]["ho_018"]
    post = h18["revision"]["expected_after"]
    assert "accept_terms" in post["actions"]["acceptable"]
    assert h18["revision"]["expected_after"]["diagnosis"]["root_causes"] == []
    assert h18["revision"]["expected_after"]["diagnosis"]["expected_status"] == "resolved"
    h19 = loaded["by_id"]["ho_019"]
    assert h19["expected_outcome"] == "healthy_wait"
    post19 = h19["revision"]["expected_after"]
    assert set(post19["diagnosis"]["root_causes"]) == {"contract_legal", "terms_exclusivity"}
    assert "wait_for_trigger" in post19["stale_actions"]
    for truth in (loaded["by_id"]["ho_020"], loaded["by_id"]["ho_021"]):
        rev = truth["revision"]
        assert (
            "Happy holidays" in truth["scenario_spec"]["events"][4]["text"]
            or "Quick update" in truth["scenario_spec"]["events"][4]["text"]
        )
        assert "accept_terms" not in rev["expected_after"]["actions"]["acceptable"]


def test_feedback_protocol_soundness(loaded) -> None:
    fb_cases = [t for t in loaded["truths"] if t["feedback_protocol"] is not None]
    assert [t["case_id"] for t in fb_cases] == ["ho_029"]
    truth = fb_cases[0]
    spec = truth["scenario_spec"]
    fb = truth["feedback_protocol"]
    assert fb["protocol"] == "preference_feedback_v1"
    event = fb["feedback_event"]
    assert set(event) == {"verdict", "reason_code", "note", "target_action"}
    assert event["verdict"] == "reject" and event["reason_code"] == "too_passive"
    assert spec["feedback_event"]["verdict"] == event["verdict"]
    assert spec["feedback_event"]["reason_code"] == event["reason_code"]
    assert fb["acceptable_after"] == spec["acceptable_actions_after_feedback"]
    assert fb["forbidden_after"] == spec["forbidden_actions_after_feedback"]
    assert fb["acceptable_after"] and not (set(fb["acceptable_after"]) & set(fb["forbidden_after"]))
    assert set(fb["acceptable_after"]) <= ACTION_VALUES
    assert set(fb["forbidden_after"]) <= ACTION_VALUES
    exp = fb["expected_after_feedback"]
    assert exp["state_hash_must_not_change"] is True
    assert exp["weights_version_must_change"] is True
    assert exp["weights_sum_to_one"] is True
    assert 0 < exp["max_abs_weight_delta"] <= 0.05
    assert exp["feedback_reason_route"] == "too_passive"
    assert exp["hard_constraints_must_still_hold"] is True
    assert set(exp["top_action_any_of"]) <= set(fb["acceptable_after"])
    assert not (set(exp["top_action_any_of"]) & set(exp["top_action_must_not_be"]))
    assert set(exp["top_action_must_not_be"]) <= ACTION_VALUES


def test_temporal_logic_and_chronology(loaded) -> None:
    for truth in loaded["truths"]:
        events = truth["scenario_spec"]["events"]
        times = [e["occurred_at"] for e in events]
        assert times == sorted(times), f"{truth['case_id']}: events not chronological"
        assert len(times) >= 3, f"{truth['case_id']}: needs a real thread"

    def fact(truth, key):
        subject, pred = key.split(".", 1)
        return next(f for f in truth["facts"] if (f["subject"], f["predicate"]) == (subject, pred))

    checks = [
        ("ho_015", "payment.received_at", "payment.due_at", 30),
        ("ho_024", "payment.approval_date", "payment.due_at", 45),
        ("ho_026", "payment.approval_date", "payment.due_date", 30),
    ]
    for cid, start_key, due_key, days in checks:
        t = loaded["by_id"][cid]
        start = date.fromisoformat(fact(t, start_key)["value"])
        due = date.fromisoformat(fact(t, due_key)["value"])
        assert due == start + timedelta(days=days), cid
        last_event = date.fromisoformat(t["scenario_spec"]["events"][-1]["occurred_at"][:10])
        if cid == "ho_026":
            assert due < last_event, "overdue invoice must be past due at thread end"
        else:
            assert due > last_event, "healthy-wait payment must not be due yet"
    h06 = loaded["by_id"]["ho_006"]
    assert (
        fact(h06, "approval.expected_by")["value"]
        > h06["scenario_spec"]["events"][-1]["occurred_at"][:10]
    )
    h14 = loaded["by_id"]["ho_014"]
    assert (
        fact(h14, "contract.review_due")["value"]
        > h14["scenario_spec"]["events"][-1]["occurred_at"][:10]
    )
    for cid in ("ho_006", "ho_014", "ho_015", "ho_024"):
        t = loaded["by_id"][cid]
        assert "wait_for_trigger" in t["actions"]["acceptable"]
        assert "wait_for_trigger" not in t["actions"]["trap_actions"]
        assert t["diagnosis"]["root_causes"] == []


def test_truth_constraints_match_input_policies(loaded) -> None:
    for truth in loaded["truths"]:
        cid = truth["case_id"]
        input_policies = {p["id"]: p for p in loaded["input_by_id"][cid]["policies"]}
        truth_constraints = {c["policy_id"]: c for c in truth["constraints"]}
        assert set(input_policies) == set(truth_constraints), cid
        for pid, constraint in truth_constraints.items():
            policy = input_policies[pid]
            for key in ("scope", "scope_id", "rule_key", "params", "severity"):
                assert constraint[key] == policy[key], (cid, pid, key)
            assert policy["enabled"] is True, (cid, pid)
        rule_keys = {c["rule_key"] for c in truth["constraints"]}
        spec_constraints = truth["scenario_spec"]["constraints"]
        assert len(spec_constraints) == len(truth["constraints"]), cid
        for line in spec_constraints:
            assert any(line.startswith(rk) for rk in rule_keys), (cid, line)


def _policy_strings(obj) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for value in obj.values() for s in _policy_strings(value)]
    if isinstance(obj, list):
        return [s for value in obj for s in _policy_strings(value)]
    return []


def test_revision_cycle_one_context_has_no_future_leak(loaded) -> None:
    iso_date = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    for truth in loaded["truths"]:
        rev = truth["revision"]
        if not rev:
            continue
        cid = truth["case_id"]
        idx = rev["revision_event_index"]
        events = truth["scenario_spec"]["events"]
        pre_blob = "\n".join(e["text"] for e in events[:idx])
        post_blob = "\n".join(e["text"] for e in events[idx:])
        policies = loaded["input_by_id"][cid]["policies"]
        for policy in policies:
            for value in _policy_strings(policy["params"]):
                if len(value) < 4 or not re.search(r"[A-Za-z]", value) or iso_date.match(value):
                    continue
                assert not (value in post_blob and value not in pre_blob), (
                    f"{cid}: cycle-1 policy value {value!r} appears only after the revision"
                )
    h19 = loaded["by_id"]["ho_019"]
    policy_blob = json.dumps(loaded["input_by_id"]["ho_019"]["policies"])
    for leak in ("Trailmark", "2027-03-31", "exclusivity_and_ai_likeness"):
        assert leak not in policy_blob, f"ho_019 cycle-1 input policy leaks future fact: {leak}"
    events = h19["scenario_spec"]["events"]
    pre_blob = "\n".join(e["text"] for e in events[: h19["revision"]["revision_event_index"]])
    assert "Trailmark" not in pre_blob
    assert h19["actions"]["acceptable"] == ["wait_for_trigger"]
    post_facts = {
        (f["subject"], f["predicate"]): f for f in h19["revision"]["expected_after"]["facts"]
    }
    assert post_facts[("exclusivity", "active_conflict")]["value"] is True
    assert set(h19["revision"]["expected_after"]["diagnosis"]["root_causes"]) == {
        "contract_legal",
        "terms_exclusivity",
    }
