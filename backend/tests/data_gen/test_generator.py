"""Automated tests for W3 deterministic synthetic generator and committed seed artifacts."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.domain.context import ClaimModality, DealBundle
from app.domain.eval import DatasetManifest, ScenarioSpec, Split
from app.domain.intelligence import ActionType, ApprovalTier, BlockerCode, DiagnosisStatus
from app.eval.generate import (
    DEFAULT_DEV_SEED,
    DEFAULT_MANIFEST_CREATED_AT,
    DEFAULT_SHOWCASE_SEED,
    build_manifest,
    build_template_family_registry,
    generate_dev_scenarios,
    generate_showcase_scenarios,
)
from app.eval.generate import (
    main as generate_main,
)
from app.eval.scenarios.renderers import verify_text_polish_survival
from app.eval.scenarios.types import (
    AdaptationKind,
    CausalRole,
    ContractStatus,
    ScenarioCategory,
    ScenarioMetadata,
)
from app.eval.scenarios.validate import (
    compute_dataset_sha256,
    validate_corpus,
    validate_group_isolation,
    validate_manifest,
    validate_split_isolation,
)

WORKTREE_ROOT = Path(__file__).resolve().parents[3]
SEEDS_ROOT = WORKTREE_ROOT / "data" / "eval" / "seeds"


def test_deterministic_reproducibility_showcase_and_dev() -> None:
    show_a = generate_showcase_scenarios(DEFAULT_SHOWCASE_SEED)
    show_b = generate_showcase_scenarios(DEFAULT_SHOWCASE_SEED)
    assert compute_dataset_sha256(show_a) == compute_dataset_sha256(show_b)

    dev_a = generate_dev_scenarios(DEFAULT_DEV_SEED)
    dev_b = generate_dev_scenarios(DEFAULT_DEV_SEED)
    assert compute_dataset_sha256(dev_a) == compute_dataset_sha256(dev_b)


def test_showcase_inventory_and_validation() -> None:
    showcase = generate_showcase_scenarios(DEFAULT_SHOWCASE_SEED)
    assert len(showcase) == 6
    manifest = build_manifest("w3_showcase_v1", showcase, created_at=DEFAULT_MANIFEST_CREATED_AT)
    report = validate_corpus(showcase, manifest=manifest, require_min_count=6)
    assert report.ok, f"Showcase errors: {report.errors}"
    assert report.stats["v1_compliant_count"] == 6
    assert report.stats["pending_w0_contract_count"] == 0
    assert report.stats["template_family_count"] == 6

    abstain_items = [s for s in showcase if s.meta.expected_abstain]
    assert len(abstain_items) == 1
    abstain = abstain_items[0]
    assert abstain.meta.scenario_id == "scn_show_005"
    assert abstain.meta.contract_status is ContractStatus.V1_COMPLIANT
    assert abstain.spec is not None
    assert abstain.pending_spec is None
    assert abstain.spec.expected_status is DiagnosisStatus.INSUFFICIENT_EVIDENCE
    assert abstain.spec.hidden_blockers == []
    assert ActionType.ABSTAIN_GATHER_EVIDENCE in abstain.spec.acceptable_actions


def test_dev_corpus_counts_diversity_and_categories() -> None:
    dev = generate_dev_scenarios(DEFAULT_DEV_SEED)
    showcase = generate_showcase_scenarios(DEFAULT_SHOWCASE_SEED)
    assert len(dev) == 64
    manifest = build_manifest("w3_dev_corpus_v1", dev, created_at=DEFAULT_MANIFEST_CREATED_AT)
    report = validate_corpus(dev, manifest=manifest, require_min_count=64)
    assert report.ok, f"Dev corpus errors: {report.errors}"
    assert report.stats["v1_compliant_count"] == 64
    assert report.stats["pending_w0_contract_count"] == 0

    # All 11 substantive W0 BlockerCodes appear in ScenarioSpec.hidden_blockers;
    # communication_silence appears strictly as a SYMPTOM (never hidden root cause).
    substantive_codes = {code for code in BlockerCode if code is not BlockerCode.COMMUNICATION_SILENCE}
    present_blockers = {b for s in dev if s.spec is not None for b in s.spec.hidden_blockers}
    assert substantive_codes.issubset(present_blockers), (
        f"Missing substantive blockers: {substantive_codes - present_blockers}"
    )
    assert BlockerCode.COMMUNICATION_SILENCE not in present_blockers
    for item in dev + showcase:
        if "communication_silence" in item.meta.causal_roles:
            assert item.meta.causal_roles["communication_silence"] is CausalRole.SYMPTOM

    # All 13 W0 ActionTypes appear in acceptable actions across initial/post-revision/post-feedback stages.
    present_actions: set[ActionType] = set()
    for item in dev:
        assert item.spec is not None
        present_actions.update(item.spec.acceptable_actions)
        present_actions.update(item.spec.acceptable_actions_after_revision)
        present_actions.update(item.spec.acceptable_actions_after_feedback)
    assert set(ActionType).issubset(present_actions), (
        f"Missing ActionTypes: {set(ActionType) - present_actions}"
    )

    # All 3 DiagnosisStatus values, all 6 ClaimModalities, and all 3 ApprovalTiers are covered.
    present_statuses = {s.spec.expected_status for s in dev if s.spec is not None}
    assert present_statuses == set(DiagnosisStatus)

    present_modalities = {c.modality for s in dev + showcase for c in s.meta.stakeholder_claims if c.modality}
    assert present_modalities == set(ClaimModality)

    present_tiers = {tier for s in dev + showcase for tier in s.meta.approval_tiers.values()}
    assert present_tiers == set(ApprovalTier)

    required_categories = {
        ScenarioCategory.SINGLE_BLOCKER,
        ScenarioCategory.COMPOUND_MULTI_BLOCKER,
        ScenarioCategory.MISLEADING_SYMPTOM,
        ScenarioCategory.MISSING_INFO,
        ScenarioCategory.CONFLICTING_INFO,
        ScenarioCategory.SUPERSEDED_INFO,
        ScenarioCategory.HARD_CONSTRAINT,
        ScenarioCategory.SOFT_PREFERENCE,
        ScenarioCategory.UNRESOLVED_TERMS,
        ScenarioCategory.EXPLICIT_REJECTION,
        ScenarioCategory.PROCUREMENT,
        ScenarioCategory.HEALTHY_WAIT,
        ScenarioCategory.ABSTENTION,
        ScenarioCategory.FACTUAL_ADAPTATION,
        ScenarioCategory.PREFERENCE_ADAPTATION,
        ScenarioCategory.NOOP_ADAPTATION,
        ScenarioCategory.PROMPT_INJECTION,
    }
    present_categories = {cat for s in dev for cat in s.meta.categories}
    assert required_categories.issubset(present_categories), (
        f"Missing categories: {required_categories - present_categories}"
    )


def test_reconciled_seven_scenarios_semantics() -> None:
    by_id = {
        s.meta.scenario_id: s
        for s in generate_showcase_scenarios(DEFAULT_SHOWCASE_SEED) + generate_dev_scenarios(DEFAULT_DEV_SEED)
    }

    for sid in ("scn_show_005", "scn_dev_054", "scn_dev_055"):
        item = by_id[sid]
        assert item.spec is not None and item.pending_spec is None
        assert item.spec.expected_status is DiagnosisStatus.INSUFFICIENT_EVIDENCE
        assert item.spec.hidden_blockers == []
        assert item.spec.ambiguous is True
        assert ActionType.ABSTAIN_GATHER_EVIDENCE in item.spec.acceptable_actions

    for sid in ("scn_dev_052", "scn_dev_053"):
        item = by_id[sid]
        assert item.spec is not None and item.pending_spec is None
        assert item.spec.expected_status is DiagnosisStatus.NO_ACTIVE_BLOCKER
        assert item.spec.hidden_blockers == []
        assert item.spec.acceptable_actions == [ActionType.WAIT_FOR_TRIGGER]
        assert ActionType.SEND_FOLLOWUP in item.spec.forbidden_actions

    for sid in ("scn_dev_050", "scn_dev_051"):
        item = by_id[sid]
        assert item.spec is not None and item.pending_spec is None
        assert item.spec.expected_status is DiagnosisStatus.DIAGNOSED
        assert item.spec.hidden_blockers == [BlockerCode.EXPLICIT_REJECTION]
        assert item.meta.causal_roles["explicit_rejection"] is CausalRole.TERMINAL_NON_STALL
        for banned in (
            ActionType.ACCEPT_TERMS,
            ActionType.COUNTER_OFFER,
            ActionType.PROPOSE_USAGE_TERMS,
            ActionType.SEND_FOLLOWUP,
        ):
            assert banned in item.spec.forbidden_actions


def test_adaptation_coverage_factual_preference_and_guardrails() -> None:
    all_items = generate_showcase_scenarios(DEFAULT_SHOWCASE_SEED) + generate_dev_scenarios(DEFAULT_DEV_SEED)
    by_id = {s.meta.scenario_id: s for s in all_items}

    factual = [s for s in all_items if s.meta.adaptation and s.meta.adaptation.kind is AdaptationKind.FACTUAL]
    pref = [s for s in all_items if s.meta.adaptation and s.meta.adaptation.kind is AdaptationKind.PREFERENCE]
    noop = [s for s in all_items if s.meta.adaptation and s.meta.adaptation.kind is AdaptationKind.NOOP]
    fb_noop = [s for s in all_items if s.meta.adaptation and s.meta.adaptation.kind is AdaptationKind.FEEDBACK_NOOP]

    assert len(factual) >= 9
    assert len(pref) >= 5
    assert len(noop) >= 2
    assert len(fb_noop) >= 1

    # Hard-constraint override blocked guardrail (scn_dev_062)
    guardrail = by_id["scn_dev_062"]
    assert guardrail.spec is not None and guardrail.meta.adaptation is not None
    assert guardrail.meta.adaptation.constraint_override_blocked is True
    assert ActionType.ACCEPT_TERMS in guardrail.spec.forbidden_actions
    assert ActionType.ACCEPT_TERMS in guardrail.spec.forbidden_actions_after_feedback
    assert ActionType.ACCEPT_TERMS not in guardrail.spec.acceptable_actions_after_feedback

    # Non-preference feedback produces zero weight drift (scn_dev_063)
    zero_drift = by_id["scn_dev_063"]
    assert zero_drift.spec is not None and zero_drift.meta.adaptation is not None
    assert zero_drift.meta.adaptation.expected_weights_change is False
    assert zero_drift.meta.adaptation.expected_weight_deltas == []
    assert zero_drift.spec.feedback_event is not None

    # Stalled -> healthy wait transition (scn_dev_060)
    stalled_to_wait = by_id["scn_dev_060"]
    assert stalled_to_wait.spec is not None and stalled_to_wait.meta.adaptation is not None
    assert stalled_to_wait.meta.adaptation.expected_status_after is DiagnosisStatus.NO_ACTIVE_BLOCKER
    assert stalled_to_wait.spec.acceptable_actions_after_revision == [ActionType.WAIT_FOR_TRIGGER]
    assert ActionType.SEND_FOLLOWUP in stalled_to_wait.spec.forbidden_actions_after_revision


def test_showcase_and_dev_families_disjoint_and_dev_only() -> None:
    showcase = generate_showcase_scenarios(DEFAULT_SHOWCASE_SEED)
    dev = generate_dev_scenarios(DEFAULT_DEV_SEED)
    show_fams = {s.meta.template_family for s in showcase}
    dev_fams = {s.meta.template_family for s in dev}
    assert not (show_fams & dev_fams)
    assert not validate_group_isolation(showcase, dev)

    registry = build_template_family_registry(showcase, dev)
    assert registry["family_count"] == len(show_fams) + len(dev_fams) == 33
    assert all(entry["split"] == "dev" for entry in registry["families"])
    assert all(s.meta.split is Split.DEV for s in showcase + dev)
    assert not validate_split_isolation(show_fams | dev_fams, {"w4_heldout_unrelated_v1"})


def test_cli_generation_matches_committed_seed_hashes(tmp_path: Path) -> None:
    exit_code = generate_main(["--split", "all", "--out", str(tmp_path)])
    assert exit_code == 0

    for group in ("showcase", "dev"):
        gen_manifest = DatasetManifest.model_validate(
            json.loads((tmp_path / group / "manifest.json").read_text(encoding="utf-8"))
        )
        assert gen_manifest.split_counts["test"] == 0
        if (SEEDS_ROOT / group / "manifest.json").exists():
            seed_manifest = DatasetManifest.model_validate(
                json.loads((SEEDS_ROOT / group / "manifest.json").read_text(encoding="utf-8"))
            )
            assert gen_manifest.sha256 == seed_manifest.sha256


@pytest.mark.parametrize("group", ["showcase", "dev"])
def test_committed_seed_artifacts_validate_cleanly(group: str) -> None:
    group_dir = SEEDS_ROOT / group
    assert group_dir.exists(), f"Missing committed seed dir: {group_dir}"

    manifest = DatasetManifest.model_validate(
        json.loads((group_dir / "manifest.json").read_text(encoding="utf-8"))
    )
    corpus_index = json.loads((group_dir / "corpus_index.json").read_text(encoding="utf-8"))
    assert corpus_index["is_internal_synthetic"] is True
    assert corpus_index["not_official_arena"] is True
    assert corpus_index["pending_w0_contract_count"] == 0
    assert corpus_index["pending_scenario_ids"] == []
    assert not (group_dir / "pending_contract_specs").exists()
    assert manifest.split_counts["test"] == 0

    for sid in corpus_index["v1_scenario_ids"]:
        bundle = DealBundle.model_validate(
            json.loads((group_dir / "bundles" / f"{sid}.json").read_text(encoding="utf-8"))
        )
        spec = ScenarioSpec.model_validate(
            json.loads((group_dir / "scenario_specs" / f"{sid}.json").read_text(encoding="utf-8"))
        )
        meta = ScenarioMetadata.model_validate(
            json.loads((group_dir / "ground_truth_meta" / f"{sid}.json").read_text(encoding="utf-8"))
        )
        assert DealBundle.model_validate(bundle.model_dump(mode="json")) == bundle
        assert ScenarioSpec.model_validate(spec.model_dump(mode="json")) == spec
        assert spec.split is Split.DEV
        assert meta.split is Split.DEV

    # Re-validate manifest hash directly against regenerated list
    scenarios = generate_showcase_scenarios() if group == "showcase" else generate_dev_scenarios()
    v1_only = [s for s in scenarios if s.spec is not None]
    registry = json.loads((SEEDS_ROOT / "template_family_registry.json").read_text(encoding="utf-8"))
    registered = {entry["template_family"] for entry in registry["families"]}
    assert not validate_manifest(manifest, v1_only, registered_families=registered)


def test_text_polish_survival_gate() -> None:
    original = "We can stretch to $4,200 with 90 days exclusivity."
    verify_text_polish_survival(original, "Updated: we can stretch to $4,200 with 90 days exclusivity.", ("$4,200", "90 days"))
    with pytest.raises(ValueError, match="dropped required"):
        verify_text_polish_survival(original, "We can stretch to $4,000 with 90 days exclusivity.", ("$4,200", "90 days"))
