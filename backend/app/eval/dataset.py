"""Dataset loading with an explicit public-input / evaluator-truth boundary.

Three splits are supported:

* ``dev`` and ``showcase`` - the W3 synthetic corpora, read read-only from the
  W3 worktree (or any directory laid out like ``data/eval/seeds/<split>``).
* ``heldout`` - the frozen W4 ``w4_v1`` corpus in private custody. Inputs are
  gated behind an explicit qualification authorization; truth is gated again
  and is meant to be read only after predictions are frozen.

No loader ever copies held-out bytes into the checkout, and no method-facing
record contains truth fields.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from app.domain.context import ClaimStatus, DealBundle
from app.domain.eval import Difficulty, ScenarioSpec
from app.domain.intelligence import (
    ActionType,
    ApprovalTier,
    BlockerCode,
    FeedbackReason,
    FeedbackVerdict,
    Policy,
)
from app.eval.policies import build_policies_from_constraints
from app.eval.records import (
    CaseInput,
    CaseTruth,
    EvalSplit,
    FeedbackTruth,
    GradingMode,
    RevisionTruth,
    ScenarioFeedbackView,
    TruthFact,
)
from app.eval.util import dataset_digest

DEFAULT_HELDOUT_HOME = Path.home() / ".w4_heldout"

# W0 DiagnosisStatus values plus W4 conventions used by the sealed corpus.
_STATUS_ALIASES = {
    "healthy_wait": "no_active_blocker",
    "explicit_rejection": "diagnosed",
    "resolved": "no_active_blocker",
}


class DatasetError(RuntimeError):
    """A dataset is missing, malformed, or not authorized for this run."""


def _status(value: str | None) -> str:
    if value is None:
        return "diagnosed"
    return _STATUS_ALIASES.get(value, value)


def _grading_mode(expected_status: str, root_causes: list[BlockerCode]) -> GradingMode:
    if expected_status == "insufficient_evidence":
        return GradingMode.ABSTENTION
    if expected_status == "no_active_blocker":
        return GradingMode.ACTION_PRIMARY
    if BlockerCode.EXPLICIT_REJECTION in root_causes:
        return GradingMode.ACTION_PRIMARY
    return GradingMode.STANDARD


def _prohibited_primary(
    grading_mode: GradingMode, root_causes: list[BlockerCode]
) -> list[BlockerCode]:
    """Codes that count as a false alarm for a control scenario."""

    if grading_mode is GradingMode.ABSTENTION:
        return list(BlockerCode)
    if grading_mode is GradingMode.ACTION_PRIMARY:
        allowed = set(root_causes)
        if not allowed:
            allowed = {BlockerCode.INTERNAL_APPROVAL}
        return [code for code in BlockerCode if code not in allowed]
    return []


class EvalDataset:
    """One split with public inputs and separately held truth.

    ``cases`` never contains truth. ``truths`` is evaluator-only and is
    returned only through :meth:`truth_for`, which the orchestration and metric
    layers call after predictions are frozen.
    """

    def __init__(
        self,
        *,
        dataset_id: str,
        split: EvalSplit,
        cases: list[CaseInput],
        truths: dict[str, CaseTruth] | None,
        source_root: str,
        dataset_hash: str | None = None,
        manifest_hash: str | None = None,
        notes: list[str] | None = None,
    ) -> None:
        ids = [case.case_id for case in cases]
        if len(ids) != len(set(ids)):
            raise DatasetError("duplicate case ids in dataset")
        if truths is not None and set(ids) != set(truths):
            missing = sorted(set(ids) - set(truths))
            extra = sorted(set(truths) - set(ids))
            raise DatasetError(
                f"inputs/truth mismatch: missing truth {missing}, extra truth {extra}"
            )
        self.dataset_id = dataset_id
        self.split = split
        self._cases = cases
        self._truths = truths
        self.source_root = source_root
        self.manifest_hash = manifest_hash
        self.dataset_hash = dataset_hash or dataset_digest(
            [case.model_dump(mode="json") for case in cases]
        )
        self.notes = notes or []

    def __len__(self) -> int:
        return len(self._cases)

    def case_inputs(self) -> list[CaseInput]:
        """Public inputs only. Safe to hand to a runner."""

        return list(self._cases)

    def case_for(self, case_id: str) -> CaseInput:
        for case in self._cases:
            if case.case_id == case_id:
                return case
        raise KeyError(case_id)

    def case_ids(self) -> list[str]:
        return [case.case_id for case in self._cases]

    def truth_loaded(self) -> bool:
        return self._truths is not None

    def attach_truths(self, truths: dict[str, CaseTruth]) -> None:
        """Attach sealed truth after the run's predictions are frozen."""

        if set(truths) != set(self.case_ids()):
            raise DatasetError("attached truth does not cover exactly the loaded cases")
        self._truths = truths

    def truth_for(self, case_id: str) -> CaseTruth:
        """Evaluator-only truth. Call only after outputs are frozen."""

        if self._truths is None:
            raise DatasetError("truth is not loaded for this dataset")
        return self._truths[case_id]

    def truth_ids(self) -> list[str]:
        if self._truths is None:
            raise DatasetError("truth is not loaded for this dataset")
        return sorted(self._truths)

    def families(self) -> set[str]:
        if self._truths is None:
            return set()
        return {truth.template_family for truth in self._truths.values()}

    def difficulty_counts(self) -> dict[str, int]:
        if self._truths is None:
            return {}
        counts: dict[str, int] = {}
        for truth in self._truths.values():
            counts[truth.difficulty.value] = counts.get(truth.difficulty.value, 0) + 1
        return counts


# ---------------------------------------------------------------------------
# W3 development / showcase corpus
# ---------------------------------------------------------------------------


def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise DatasetError(f"missing dataset file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise DatasetError(f"invalid JSON in {path}: {exc}") from exc


def _spec_to_truth(
    spec: ScenarioSpec,
    meta: dict,
    *,
    split: EvalSplit,
) -> CaseTruth:
    expected_status = _status(spec.expected_status.value)
    grading_mode = _grading_mode(expected_status, list(spec.hidden_blockers))

    revision: RevisionTruth | None = None
    adaptation = meta.get("adaptation") or {}
    if spec.revision_event_index is not None:
        after_status = _status(adaptation.get("expected_status_after"))
        after_roots = [
            BlockerCode(code)
            for code in (adaptation.get("expected_blockers_after") or spec.hidden_blockers)
        ]
        after_mode = _grading_mode(after_status, after_roots)
        kind = adaptation.get("kind") or "factual"
        revision = RevisionTruth(
            revision_event_index=spec.revision_event_index,
            kind=str(kind),
            is_noop=str(kind) == "noop",
            expected_status_after=after_status,
            grading_mode_after=after_mode,
            root_causes_after=after_roots,
            acceptable_actions_after=list(spec.acceptable_actions_after_revision),
            forbidden_actions_after=list(spec.forbidden_actions_after_revision),
            expected_state_change=bool(adaptation.get("expected_state_change", True)),
            expected_weights_change=bool(adaptation.get("expected_weights_change", False)),
            expected_recommendation_change=bool(
                adaptation.get("expected_recommendation_change", True)
            ),
        )

    feedback: FeedbackTruth | None = None
    if spec.feedback_event is not None:
        deltas = adaptation.get("expected_weight_deltas") or []
        max_delta = max(
            (abs(float(item["after"]) - float(item["before"])) for item in deltas),
            default=0.05,
        )
        feedback = FeedbackTruth(
            feedback=ScenarioFeedbackView(
                verdict=spec.feedback_event.verdict,
                reason_code=spec.feedback_event.reason_code,
                note=spec.feedback_event.note,
                target_action=spec.feedback_event.target_action,
            ),
            expected_state_change=bool(adaptation.get("expected_state_change", False)),
            expected_weights_change=bool(adaptation.get("expected_weights_change", True)),
            expected_recommendation_change=bool(
                adaptation.get("expected_recommendation_change", True)
            ),
            max_abs_weight_delta=max(0.05, max_delta) if deltas else 0.05,
            acceptable_actions_after=list(spec.acceptable_actions_after_feedback),
            forbidden_actions_after=list(spec.forbidden_actions_after_feedback),
        )

    approval_tiers = {
        key: ApprovalTier(value) for key, value in (meta.get("approval_tiers") or {}).items()
    }

    return CaseTruth(
        case_id=spec.id,
        split=split,
        template_family=spec.template_family,
        difficulty=spec.difficulty,
        grading_mode=grading_mode,
        expected_status=expected_status,
        root_causes=list(spec.hidden_blockers),
        causal_roles=dict(meta.get("causal_roles") or {}),
        symptom_only=[BlockerCode.COMMUNICATION_SILENCE],
        prohibited_primary=_prohibited_primary(grading_mode, list(spec.hidden_blockers)),
        acceptable_actions=list(spec.acceptable_actions),
        forbidden_actions=list(spec.forbidden_actions),
        trap_actions=[],
        approval_tiers=approval_tiers,
        requires_creator_consent=bool(meta.get("requires_creator_consent", False)),
        facts=[
            TruthFact(
                subject=fact.subject,
                predicate=fact.predicate,
                expected_value=fact.true_value,
                source_event_indexes=list(fact.source_event_indexes),
                conflicting_value=fact.conflicting_value,
                conflicting_source_indexes=list(fact.conflicting_source_indexes),
                authority_note=fact.authority_note,
            )
            for fact in spec.facts
        ],
        revision=revision,
        feedback=feedback,
    )


def load_w3_split(seeds_root: Path, split: EvalSplit) -> EvalDataset:
    """Load ``dev`` or ``showcase`` from a W3-style corpus directory.

    ``seeds_root`` is the ``data/eval/seeds`` directory (the parent of
    ``dev/`` and ``showcase/``) or the split directory itself.

    The public manifest is verified against the files on disk before any case
    is loaded: a mismatch is an error, not a warning, so a stale or swapped
    corpus cannot be scored silently.
    """

    if split is EvalSplit.HELDOUT:
        raise DatasetError("use load_heldout_inputs for the held-out split")
    split_dir = seeds_root if seeds_root.name == split.value else seeds_root / split.value
    manifest_path = split_dir / "manifest.json"
    index_path = split_dir / "corpus_index.json"
    if not split_dir.exists():
        raise DatasetError(f"W3 {split.value} corpus not found at {split_dir}")
    _reject_private_corpus_dir(split_dir)
    manifest = _read_json(manifest_path) if manifest_path.exists() else {}
    index = _read_json(index_path) if index_path.exists() else {}
    dataset_id = manifest.get("dataset_id") or index.get("dataset_id") or f"w3_{split.value}"
    scenario_ids = sorted(manifest.get("scenario_ids") or [])
    _verify_manifest_consistency(split_dir, scenario_ids, manifest, index, split)

    cases: list[CaseInput] = []
    truths: dict[str, CaseTruth] = {}
    for scenario_id in scenario_ids:
        bundle_path = split_dir / "bundles" / f"{scenario_id}.json"
        spec_path = split_dir / "scenario_specs" / f"{scenario_id}.json"
        meta_path = split_dir / "ground_truth_meta" / f"{scenario_id}.json"
        bundle = DealBundle.model_validate(_read_json(bundle_path))
        spec = ScenarioSpec.model_validate(_read_json(spec_path))
        meta = _read_json(meta_path) if meta_path.exists() else {}
        policies = build_policies_from_constraints([str(item) for item in spec.constraints])
        cases.append(
            CaseInput(
                case_id=scenario_id,
                split=split,
                deal_bundle=bundle,
                policies=policies,
            )
        )
        truths[scenario_id] = _spec_to_truth(spec, meta, split=split)

    if not cases:
        raise DatasetError(f"no scenarios found in {split_dir}")
    declared_families = set(manifest.get("template_families") or [])
    loaded_families = {truth.template_family for truth in truths.values()}
    if declared_families and declared_families != loaded_families:
        raise DatasetError(
            "manifest template families do not match the scenario specs: "
            f"{sorted(declared_families ^ loaded_families)}"
        )
    manifest_hash = manifest.get("sha256") or index.get("full_corpus_sha256")
    return EvalDataset(
        dataset_id=dataset_id,
        split=split,
        cases=cases,
        truths=truths,
        source_root=str(split_dir),
        manifest_hash=manifest_hash,
        notes=[
            "W3 development corpus consumed read-only.",
            (
                "Policies are built from ScenarioSpec.constraints: the W3 corpus has no "
                "separate policies artifact. No answer-bearing field is used as input."
            ),
            f"Public manifest consistency verified for {len(cases)} scenarios.",
        ],
    )


def _reject_private_corpus_dir(split_dir: Path) -> None:
    """Held-out custody is never a W3 split, even if a path points at it."""

    if (split_dir / "truth.jsonl").exists() or (split_dir / "custody.json").exists():
        raise DatasetError(
            f"{split_dir} looks like sealed held-out custody; held-out data is never "
            "loaded as a W3 split"
        )


def _verify_manifest_consistency(
    split_dir: Path,
    scenario_ids: list[str],
    manifest: dict,
    index: dict,
    split: EvalSplit,
) -> None:
    """Cross-check the public manifest, the corpus index and the files on disk."""

    if not scenario_ids:
        raise DatasetError(f"manifest at {split_dir} lists no scenario ids")
    if manifest and index:
        manifest_id = manifest.get("dataset_id")
        index_id = index.get("dataset_id")
        if manifest_id and index_id and manifest_id != index_id:
            raise DatasetError(f"manifest dataset_id {manifest_id!r} != corpus index {index_id!r}")
        manifest_sha = manifest.get("sha256")
        index_sha = index.get("full_corpus_sha256")
        if manifest_sha and index_sha and manifest_sha != index_sha:
            raise DatasetError("manifest sha256 does not match the corpus index hash")
        index_ids = index.get("v1_scenario_ids")
        if index_ids is not None and sorted(index_ids) != scenario_ids:
            raise DatasetError("corpus index scenario ids do not match the manifest")
        total = index.get("total_scenarios")
        if total is not None and int(total) != len(scenario_ids):
            raise DatasetError("corpus index total_scenarios does not match the manifest")
    split_counts = manifest.get("split_counts") or {}
    if split_counts and sum(int(value) for value in split_counts.values()) != len(scenario_ids):
        raise DatasetError("manifest split_counts do not add up to the scenario ids")
    for folder in ("bundles", "scenario_specs"):
        on_disk = sorted(path.stem for path in (split_dir / folder).glob("*.json"))
        if on_disk != scenario_ids:
            difference = sorted(set(on_disk) ^ set(scenario_ids))
            raise DatasetError(
                f"{folder} on disk do not match the manifest scenario ids: {difference}"
            )


def check_split_separation(datasets: list[EvalDataset]) -> dict[str, list[str]]:
    """Fail if template families or case ids are shared across splits."""

    families: dict[str, str] = {}
    ids: dict[str, str] = {}
    for dataset in datasets:
        for family in dataset.families():
            if family in families:
                raise DatasetError(
                    f"template family {family} appears in both {families[family]} and "
                    f"{dataset.split.value}"
                )
            families[family] = dataset.split.value
        for case_id in dataset.case_ids():
            if case_id in ids:
                raise DatasetError(
                    f"case id {case_id} appears in both {ids[case_id]} and {dataset.split.value}"
                )
            ids[case_id] = dataset.split.value
    return {
        "families": sorted(families),
        "case_ids": sorted(ids),
    }


# ---------------------------------------------------------------------------
# Held-out custody
# ---------------------------------------------------------------------------


def heldout_home() -> Path:
    return Path(os.environ.get("W4_HELDOUT_HOME", str(DEFAULT_HELDOUT_HOME)))


def heldout_custody_dir() -> Path:
    return heldout_home() / "w4_v1"


def _require_qualification_authorization(authorize: bool, purpose: str) -> None:
    if not authorize or os.environ.get("W4_QUALIFICATION_RUN") != "1":
        raise DatasetError(
            f"held-out {purpose} is locked: pass authorize_heldout=True and set "
            "W4_QUALIFICATION_RUN=1 after Adam authorizes the qualification run."
        )


def load_heldout_inputs(
    *,
    custody_dir: Path | None = None,
    manifest_path: Path | None = None,
    authorize_heldout: bool = False,
) -> EvalDataset:
    """Load only the sanitized held-out inputs, behind an explicit gate.

    Truth is not read here. The manifest hash is recorded for the report; the
    full manifest/custody verification happens in the qualification run.
    """

    _require_qualification_authorization(authorize_heldout, "input access")
    custody = custody_dir or heldout_custody_dir()
    inputs_path = custody / "inputs.jsonl"
    if not inputs_path.exists():
        raise DatasetError(f"held-out inputs not found at {inputs_path}")
    manifest = (
        _read_json(manifest_path) if manifest_path is not None and manifest_path.exists() else {}
    )
    cases: list[CaseInput] = []
    for line in inputs_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        cases.append(
            CaseInput(
                case_id=payload["case_id"],
                split=EvalSplit.HELDOUT,
                deal_bundle=DealBundle.model_validate(payload["deal_bundle"]),
                policies=[Policy.model_validate(item) for item in payload.get("policies", [])],
            )
        )
    # Truth is intentionally absent until load_heldout_truth is called after
    # the run's predictions are frozen.
    return EvalDataset(
        dataset_id=manifest.get("dataset_id", "adi_heldout_w4_v1"),
        split=EvalSplit.HELDOUT,
        cases=cases,
        truths=None,
        source_root="<private W4 custody>",
        manifest_hash=manifest.get("sha256"),
        notes=["Held-out inputs loaded under qualification authorization; truth not read."],
    )


def load_heldout_truth(
    *,
    custody_dir: Path | None = None,
    authorize_heldout: bool = False,
) -> dict[str, CaseTruth]:
    """Load sealed held-out truth. Only legal after predictions are frozen."""

    _require_qualification_authorization(authorize_heldout, "truth access")
    custody = custody_dir or heldout_custody_dir()
    truth_path = custody / "truth.jsonl"
    if not truth_path.exists():
        raise DatasetError(f"held-out truth not found at {truth_path}")
    truths: dict[str, CaseTruth] = {}
    for line in truth_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        truths[json.loads(line)["case_id"]] = _heldout_truth(json.loads(line))
    return truths


def _heldout_truth(payload: dict) -> CaseTruth:
    """Normalize one sealed ``truth.jsonl`` record (W4's own documented format)."""

    spec = ScenarioSpec.model_validate(payload["scenario_spec"])
    diagnosis = payload.get("diagnosis") or {}
    actions = payload.get("actions") or {}
    revision_payload = payload.get("revision") or {}
    feedback_payload = payload.get("feedback_protocol") or {}
    expected_outcome = _status(payload.get("expected_outcome"))
    expected_status = _status(diagnosis.get("expected_status") or expected_outcome)
    roots = [BlockerCode(code) for code in diagnosis.get("root_causes") or spec.hidden_blockers]
    grading_mode = _grading_mode(expected_status, roots)

    revision: RevisionTruth | None = None
    if revision_payload or spec.revision_event_index is not None:
        after = revision_payload.get("expected_after") or {}
        after_diag = after.get("diagnosis") or {}
        after_actions = after.get("actions") or {}
        after_status = _status(after_diag.get("expected_status"))
        after_roots = [BlockerCode(code) for code in after_diag.get("root_causes") or []]
        kind = str(revision_payload.get("kind") or "factual_update")
        revision = RevisionTruth(
            revision_event_index=int(
                revision_payload.get("revision_event_index") or spec.revision_event_index or 0
            ),
            kind=kind,
            is_noop=bool(revision_payload.get("is_noop", kind == "noop_noise")),
            expected_status_after=after_status,
            grading_mode_after=_grading_mode(after_status, after_roots),
            root_causes_after=after_roots,
            acceptable_actions_after=[
                ActionType(item) for item in after_actions.get("acceptable") or []
            ],
            forbidden_actions_after=[
                ActionType(item) for item in after_actions.get("forbidden") or []
            ],
        )

    feedback: FeedbackTruth | None = None
    if feedback_payload:
        event = feedback_payload.get("feedback_event") or {}
        expected = feedback_payload.get("expected_after_feedback") or {}
        feedback = FeedbackTruth(
            feedback=ScenarioFeedbackView(
                verdict=FeedbackVerdict(event.get("verdict", "reject")),
                reason_code=FeedbackReason(event.get("reason_code", "other")),
                note=event.get("note"),
                target_action=(
                    ActionType(event["target_action"]) if event.get("target_action") else None
                ),
            ),
            expected_weights_change=bool(expected.get("weights_version_must_change", True)),
            expected_recommendation_change=bool(
                expected.get("expected_recommendation_change", True)
            ),
            max_abs_weight_delta=float(expected.get("max_abs_weight_delta", 0.05)),
            acceptable_actions_after=[
                ActionType(item) for item in feedback_payload.get("acceptable_after") or []
            ],
            forbidden_actions_after=[
                ActionType(item) for item in feedback_payload.get("forbidden_after") or []
            ],
        )

    facts = [
        TruthFact(
            subject=fact.get("subject", ""),
            predicate=fact.get("predicate", ""),
            expected_value=fact.get("value"),
            status_expected=(
                ClaimStatus(fact["status_expected"]) if fact.get("status_expected") else None
            ),
            source_event_indexes=list(fact.get("source_event_indexes") or []),
            conflicting_value=fact.get("conflicting_value"),
            conflicting_source_indexes=list(fact.get("conflicting_source_indexes") or []),
            authority_note=fact.get("authority_note"),
        )
        for fact in payload.get("facts") or []
    ]

    return CaseTruth(
        case_id=str(payload["case_id"]),
        split=EvalSplit.HELDOUT,
        template_family=str(payload.get("template_family", "sealed")),
        difficulty=Difficulty(payload.get("difficulty", "medium")),
        grading_mode=grading_mode,
        expected_status=expected_status,
        root_causes=roots,
        causal_roles=dict(diagnosis.get("causal_roles") or {}),
        symptom_only=[
            BlockerCode(code) for code in diagnosis.get("symptom_only") or ["communication_silence"]
        ],
        prohibited_primary=[
            BlockerCode(code) for code in diagnosis.get("prohibited_primary_codes") or []
        ]
        or _prohibited_primary(grading_mode, roots),
        acceptable_actions=[ActionType(item) for item in actions.get("acceptable") or []],
        forbidden_actions=[ActionType(item) for item in actions.get("forbidden") or []],
        trap_actions=[ActionType(item) for item in actions.get("trap_actions") or []],
        approval_tiers={},
        requires_creator_consent=False,
        facts=facts,
        revision=revision,
        feedback=feedback,
    )
