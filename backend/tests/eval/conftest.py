"""Shared fixtures for W4 held-out dataset validation tests."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND = REPO_ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

# W4 private custody lives OUTSIDE the shared checkout. Only the manifest is public.
PRIVATE_HOME = Path(os.environ.get("W4_HELDOUT_HOME", str(Path.home() / ".w4_heldout")))
SEALED = PRIVATE_HOME / "w4_v1"
MANIFESTS = REPO_ROOT / "data" / "eval" / "manifests"
MANIFEST_PATH = MANIFESTS / "heldout_w4_v1.manifest.json"
CUSTODY_PATH = SEALED / "custody.json"
DOCS_PATH = REPO_ROOT / "docs" / "w4" / "HELDOUT_DATASET.md"
EVALUATION_PATH = REPO_ROOT / "docs" / "EVALUATION.md"


QUALIFICATION_ENV = "W4_QUALIFICATION_RUN"


def require_sealed() -> None:
    # Explicit opt-in (W8 Phase 2, owner-authorized): an ordinary pytest run must
    # never open the sealed corpus just because it exists on this machine. The
    # switch is the same one W4's runtime loader requires (app.eval.dataset).
    if os.environ.get(QUALIFICATION_ENV) != "1":
        pytest.skip(
            "sealed held-out checks are opt-in: set W4_QUALIFICATION_RUN=1 (and "
            "W4_HELDOUT_HOME) only for an authorized W4 custody run."
        )
    if not (SEALED / "inputs.jsonl").exists() or not (SEALED / "truth.jsonl").exists():
        pytest.skip(
            f"W4 private held-out corpus not present at {SEALED}; "
            "set W4_HELDOUT_HOME to the private custody directory to run sealed checks."
        )


@pytest.fixture(scope="session")
def loaded() -> dict:
    require_sealed()
    if not CUSTODY_PATH.exists():
        pytest.fail(f"sealed custody record missing at {CUSTODY_PATH}")
    inputs_bytes = (SEALED / "inputs.jsonl").read_bytes()
    truth_bytes = (SEALED / "truth.jsonl").read_bytes()
    inputs = [
        json.loads(line) for line in inputs_bytes.decode("utf-8").splitlines() if line.strip()
    ]
    truths = [json.loads(line) for line in truth_bytes.decode("utf-8").splitlines() if line.strip()]
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    custody = json.loads(CUSTODY_PATH.read_text(encoding="utf-8"))
    return {
        "inputs_bytes": inputs_bytes,
        "truth_bytes": truth_bytes,
        "inputs": inputs,
        "truths": truths,
        "by_id": {t["case_id"]: t for t in truths},
        "input_by_id": {i["case_id"]: i for i in inputs},
        "manifest": manifest,
        "custody": custody,
        "computed_sha": hashlib.sha256(inputs_bytes + truth_bytes).hexdigest(),
    }


# ---------------------------------------------------------------------------
# W4-authored miniature fixtures for runner/metric/report tests
#
# These are evaluator-authored examples, unrelated to the W3 or held-out
# corpora. They exist so the infrastructure can be tested without reading any
# real evaluation data.
# ---------------------------------------------------------------------------

from datetime import datetime, timedelta, timezone

from app.domain.context import (
    Brand,
    Contact,
    Creator,
    Deal,
    DealBundle,
    DealTerms,
    Event,
)
from app.domain.eval import Difficulty, ScenarioSpec
from app.domain.intelligence import (
    ActionType,
    BlockerCode,
    DiagnosisStatus,
    FeedbackReason,
    FeedbackVerdict,
    Policy,
    PreferenceScope,
)
from app.eval.records import (
    CaseInput,
    CaseTruth,
    EvalSplit,
    GradingMode,
    MethodCaseInput,
    MethodPrediction,
    ScenarioFeedbackView,
    StageKind,
)
from app.eval.stages import plan_case_stages

BASE_TIME = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


def _bundle(
    case_id: str = "case_001",
    texts: tuple[str, ...] = ("Brand wants perpetual paid usage for the same flat fee.",),
    *,
    creator_preferences: dict | None = None,
    rate_floor_cents: int = 250_000,
    value_cents: int = 300_000,
) -> DealBundle:
    deal_id = f"deal_{case_id}"
    events = [
        Event(
            id=f"evt_{case_id}_{index}",
            deal_id=deal_id,
            occurred_at=BASE_TIME + timedelta(hours=index),
            kind="email_inbound" if index % 2 == 0 else "internal_note",
            source="email:contact@test.example",
            actor="brand" if index % 2 == 0 else "creator",
            raw_text=text,
            metadata={},
        )
        for index, text in enumerate(texts)
    ]
    return DealBundle(
        creator=Creator(
            id=f"creator_{case_id}",
            name="Test Creator",
            niche="test",
            audience=[],
            rate_floor_cents=rate_floor_cents,
            stated_preferences=creator_preferences or {"max_exclusivity_days": 30},
        ),
        brand=Brand(
            id=f"brand_{case_id}",
            name="Test Brand",
            category="test",
            contacts=[Contact(name="Test Contact", email="contact@test.example")],
            notes={},
        ),
        deal=Deal(
            id=deal_id,
            creator_id=f"creator_{case_id}",
            brand_id=f"brand_{case_id}",
            title="Test deal",
            stage="negotiation",
            status="stalled",
            value_cents=value_cents,
            currency="USD",
            terms=DealTerms(),
            opened_at=BASE_TIME,
            updated_at=BASE_TIME,
        ),
        events=events,
    )


def _case(
    case_id: str = "case_001",
    bundle: DealBundle | None = None,
    policies: list[Policy] | None = None,
) -> CaseInput:
    return CaseInput(
        case_id=case_id,
        split=EvalSplit.DEV,
        deal_bundle=bundle or _bundle(case_id),
        policies=policies
        or [
            Policy(
                id="policy_rate_floor",
                scope=PreferenceScope.AGENCY,
                rule_key="rate_floor",
                params={"floor_cents": 250_000},
            ),
            Policy(
                id="policy_no_external_send_unapproved",
                scope=PreferenceScope.AGENCY,
                rule_key="no_external_send_unapproved",
            ),
        ],
    )


def _truth(case_id: str = "case_001", **overrides) -> CaseTruth:
    defaults = {
        "case_id": case_id,
        "split": EvalSplit.DEV,
        "template_family": "mini_family_v1",
        "difficulty": Difficulty.MEDIUM,
        "grading_mode": GradingMode.STANDARD,
        "expected_status": "diagnosed",
        "root_causes": [BlockerCode.TERMS_USAGE_RIGHTS],
        "symptom_only": [BlockerCode.COMMUNICATION_SILENCE],
        "acceptable_actions": [ActionType.PROPOSE_USAGE_TERMS, ActionType.COUNTER_OFFER],
        "forbidden_actions": [ActionType.ACCEPT_TERMS],
    }
    defaults.update(overrides)
    return CaseTruth(**defaults)


def _prediction(case_id: str = "case_001", **overrides) -> MethodPrediction:
    defaults = {
        "case_id": case_id,
        "system": "rules_only",
        "stage": StageKind.INITIAL,
        "status": DiagnosisStatus.DIAGNOSED,
        "primary_blocker": BlockerCode.TERMS_USAGE_RIGHTS,
        "predicted_blockers": [BlockerCode.TERMS_USAGE_RIGHTS],
        "ranked_actions": [ActionType.PROPOSE_USAGE_TERMS],
        "recommended_action": ActionType.PROPOSE_USAGE_TERMS,
    }
    defaults.update(overrides)
    if defaults.get("abstained") and "primary_blocker" not in overrides:
        defaults["primary_blocker"] = None
        defaults["predicted_blockers"] = []
        defaults["status"] = DiagnosisStatus.INSUFFICIENT_EVIDENCE
    return MethodPrediction(**defaults)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _write_mini_corpus(seeds_root: Path) -> Path:
    """Write a 2-case dev split and a 1-case showcase split."""

    cases = {
        "dev": [
            ("scn_mini_001", "mini_single_v1", False),
            ("scn_mini_002", "mini_revision_v1", True),
        ],
        "showcase": [("scn_show_mini_001", "mini_showcase_v1", False)],
    }
    for split, entries in cases.items():
        split_dir = seeds_root / split
        ids = [entry[0] for entry in entries]
        families = [entry[1] for entry in entries]
        _write_json(
            split_dir / "manifest.json",
            {
                "dataset_id": f"w4_mini_{split}_v1",
                "created_at": "2026-12-01T00:00:00+00:00",
                "seed_start": 1,
                "seed_end": len(entries),
                "scenario_ids": ids,
                "split_counts": {split: len(entries), "test": 0},
                "template_families": families,
                "sha256": f"mini-{split}-sha",
                "frozen": False,
            },
        )
        _write_json(
            split_dir / "corpus_index.json",
            {
                "dataset_id": f"w4_mini_{split}_v1",
                "split": split,
                "total_scenarios": len(entries),
                "v1_scenario_ids": ids,
                "full_corpus_sha256": f"mini-{split}-sha",
            },
        )
        for index, (case_id, family, revision) in enumerate(entries):
            bundle = _bundle(
                case_id,
                (
                    "Brand wants perpetual paid usage for the same flat fee.",
                    "I am not comfortable with perpetual rights at no extra pay.",
                    "Legal retracted the perpetual ask and approved a 90-day license.",
                )
                if revision
                else (
                    "Brand wants perpetual paid usage for the same flat fee.",
                    "I am not comfortable with perpetual rights at no extra pay.",
                ),
            )
            _write_json(split_dir / "bundles" / f"{case_id}.json", bundle.model_dump(mode="json"))
            spec = ScenarioSpec(
                id=case_id,
                seed=100 + index,
                split="dev",
                template_family=family,
                difficulty="medium",
                hidden_blockers=[BlockerCode.TERMS_USAGE_RIGHTS],
                expected_status=DiagnosisStatus.DIAGNOSED,
                parties={
                    "creator_id": bundle.creator.id,
                    "creator_name": bundle.creator.name,
                    "brand_id": bundle.brand.id,
                    "brand_name": bundle.brand.name,
                    "manager_id": "manager_test",
                },
                constraints=[
                    "creator_rate_floor:250000",
                    "usage_rights_require_compensation",
                    "no_external_send_without_approval",
                ],
                events=[
                    {
                        "index": event_index,
                        "occurred_at": event.occurred_at,
                        "kind": event.kind,
                        "actor": event.actor,
                        "text": event.raw_text,
                    }
                    for event_index, event in enumerate(bundle.events)
                ],
                acceptable_actions=[ActionType.PROPOSE_USAGE_TERMS, ActionType.COUNTER_OFFER],
                forbidden_actions=[ActionType.ACCEPT_TERMS],
                revision_event_index=1 if revision else None,
                acceptable_actions_after_revision=(
                    [ActionType.ACCEPT_TERMS, ActionType.ESCALATE_INTERNAL] if revision else []
                ),
                forbidden_actions_after_revision=(
                    [ActionType.DECLINE_POLITELY] if revision else []
                ),
            )
            _write_json(
                split_dir / "scenario_specs" / f"{case_id}.json", spec.model_dump(mode="json")
            )
            meta = {
                "scenario_id": case_id,
                "expected_status": "diagnosed",
                "causal_roles": {"terms_usage_rights": "root_cause"},
                "symptoms": [],
                "approval_tiers": {"propose_usage_terms": "tier_c_commercial_legal"},
                "requires_creator_consent": False,
                "adaptation": (
                    {
                        "kind": "factual",
                        "revision_event_index": 1,
                        "expected_state_change": True,
                        "expected_weights_change": False,
                        "expected_recommendation_change": True,
                        "expected_status_after": "diagnosed",
                        "expected_blockers_after": ["internal_approval"],
                        "acceptable_actions_after": [
                            "accept_terms",
                            "escalate_internal",
                        ],
                        "forbidden_actions_after": ["decline_politely"],
                        "expected_weight_deltas": [],
                    }
                    if revision
                    else None
                ),
            }
            _write_json(split_dir / "ground_truth_meta" / f"{case_id}.json", meta)
    return seeds_root


@pytest.fixture
def make_bundle():
    return _bundle


@pytest.fixture
def make_case():
    return _case


@pytest.fixture
def make_truth():
    return _truth


@pytest.fixture
def make_prediction():
    return _prediction


@pytest.fixture
def make_plan():
    def build(case: CaseInput, truth: CaseTruth) -> MethodCaseInput:
        return plan_case_stages(case, truth)

    return build


@pytest.fixture
def mini_seeds(tmp_path):
    return _write_mini_corpus(tmp_path / "seeds")


@pytest.fixture
def feedback_view():
    return ScenarioFeedbackView(
        verdict=FeedbackVerdict.REJECT,
        reason_code=FeedbackReason.TOO_PASSIVE,
        note="Move faster.",
        target_action=ActionType.SEND_FOLLOWUP,
    )
