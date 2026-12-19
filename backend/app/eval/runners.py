"""Run registered methods over a dataset and persist reproducible artifacts.

Layout of one run directory (under the caller's output root)::

    run_config.json          provenance: dataset hash, methods, seeds, limits
    stage_plans.jsonl        public stage inputs, one case per line
    predictions.jsonl        W0 PredictionRecord, one line per method/stage
    rich_predictions.jsonl   W4 detail used by the metric layer
    raw/<system>/<case>__<stage>.json
                             full raw method output per stage

Re-scoring reads the last two files and never calls a provider again.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.domain.context import DealBundle, EvidenceRef
from app.domain.eval import PredictionRecord
from app.domain.intelligence import DiffKind
from app.eval.dataset import DatasetError, EvalDataset
from app.eval.methods import EvaluationMethod
from app.eval.policies import blocking_failures
from app.eval.records import (
    AdaptationObservation,
    CaseInput,
    CaseTruth,
    MethodCaseInput,
    MethodDescriptor,
    MethodPrediction,
    RunConfig,
)
from app.eval.stages import assert_no_future_events, plan_case_stages
from app.eval.util import canonical_json

StagePlanner = Callable[[CaseInput, CaseTruth | None], MethodCaseInput]


@dataclass
class RunArtifacts:
    run_id: str
    run_dir: Path
    config: RunConfig
    predictions: dict[str, list[MethodPrediction]]
    prediction_records: list[PredictionRecord]
    stage_plans: dict[str, MethodCaseInput]


def default_run_id(dataset: EvalDataset) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{dataset.dataset_id}_{stamp}"


def run_dataset(
    dataset: EvalDataset,
    methods: list[EvaluationMethod],
    out_root: Path,
    *,
    run_id: str | None = None,
    timeout_seconds: float = 30.0,
    seed: int = 7,
    bootstrap_samples: int = 2000,
    repeats: int = 1,
    stage_planner: StagePlanner | None = None,
    now: datetime | None = None,
) -> RunArtifacts:
    if repeats != 1:
        raise ValueError(
            "W4-T2 pre-registers single-repeat runs; multi-repeat aggregation needs "
            "a separate protocol version"
        )
    if not methods:
        raise ValueError("at least one method is required")
    truth_available = dataset.truth_loaded()
    if not truth_available and stage_planner is None:
        raise DatasetError("dataset has no truth loaded; a stage planner is required to run it")

    run_id = run_id or default_run_id(dataset)
    run_dir = Path(out_root) / run_id
    raw_dir = run_dir / "raw"
    run_dir.mkdir(parents=True, exist_ok=True)

    descriptors = [method.descriptor() for method in methods]
    config = RunConfig(
        run_id=run_id,
        created_at=now or datetime.now(timezone.utc),
        dataset_id=dataset.dataset_id,
        dataset_hash=dataset.dataset_hash,
        dataset_root=dataset.source_root,
        split=dataset.split,
        methods=descriptors,
        repeats=repeats,
        seed=seed,
        bootstrap_samples=bootstrap_samples,
        timeout_seconds=timeout_seconds,
        max_retries=max((getattr(method, "max_retries", 0) for method in methods), default=0),
    )
    (run_dir / "run_config.json").write_text(config.model_dump_json(indent=2), encoding="utf-8")

    cases = dataset.case_inputs()
    plans: dict[str, MethodCaseInput] = {}
    for case in cases:
        truth = dataset.truth_for(case.case_id) if truth_available else None
        plan = stage_planner(case, truth) if stage_planner else plan_case_stages(case, truth)
        if truth is not None:
            for stage in plan.stages:
                assert_no_future_events(stage, truth)
        plans[case.case_id] = plan

    with (run_dir / "stage_plans.jsonl").open("w", encoding="utf-8") as handle:
        for case in cases:
            handle.write(plans[case.case_id].model_dump_json() + "\n")

    all_rich: list[MethodPrediction] = []
    all_records: list[PredictionRecord] = []
    by_system: dict[str, list[MethodPrediction]] = {}

    for method, descriptor in zip(methods, descriptors):
        system_predictions: list[MethodPrediction] = []
        for case in cases:
            plan = plans[case.case_id]
            started = time.perf_counter()
            output, timed_out, execution_error = _execute(method, plan, timeout_seconds)
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            normalized = _normalize_case_output(
                output,
                plan,
                descriptor,
                timed_out=timed_out,
                execution_error=execution_error,
                elapsed_ms=elapsed_ms,
            )
            _finalize_adaptation(normalized, plan)
            for prediction in normalized:
                bundle = next(
                    stage.deal_bundle for stage in plan.stages if stage.stage is prediction.stage
                )
                _persist_raw(raw_dir, run_dir, prediction)
                all_records.append(to_prediction_record(prediction, bundle))
                system_predictions.append(prediction)
        by_system[descriptor.system.value] = system_predictions
        all_rich.extend(system_predictions)

    _write_jsonl(run_dir / "predictions.jsonl", [r.model_dump(mode="json") for r in all_records])
    _write_jsonl(run_dir / "rich_predictions.jsonl", [p.model_dump(mode="json") for p in all_rich])
    return RunArtifacts(
        run_id=run_id,
        run_dir=run_dir,
        config=config,
        predictions=by_system,
        prediction_records=all_records,
        stage_plans=plans,
    )


# ---------------------------------------------------------------------------
# Execution, normalization and persistence
# ---------------------------------------------------------------------------


def _execute(
    method: EvaluationMethod, plan: MethodCaseInput, timeout_seconds: float
) -> tuple[object | None, bool, str | None]:
    """Run one case, bounded in time and never raising into the run loop."""

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(method.predict, plan)
    try:
        return future.result(timeout=timeout_seconds), False, None
    except FuturesTimeout:
        # A hung provider thread cannot be killed from Python; the process
        # should be restarted after a real timeout.
        return None, True, "timeout"
    except Exception as exc:  # noqa: BLE001 - a method bug must not abort the whole run
        return None, False, f"method_error:{type(exc).__name__}:{exc}"
    finally:
        executor.shutdown(wait=False)


def _normalize_case_output(
    output,
    plan: MethodCaseInput,
    descriptor: MethodDescriptor,
    *,
    timed_out: bool,
    execution_error: str | None,
    elapsed_ms: int,
) -> list[MethodPrediction]:
    reported = {}
    duplicates: set[str] = set()
    if output is not None:
        for prediction in output.predictions:
            if prediction.stage in reported:
                duplicates.add(prediction.stage.value)
                continue
            reported[prediction.stage] = prediction

    normalized: list[MethodPrediction] = []
    for index, stage in enumerate(plan.stages):
        prediction = reported.get(stage.stage)
        if timed_out:
            prediction = MethodPrediction(
                case_id=stage.case_id,
                system=descriptor.system,
                stage=stage.stage,
                abstained=True,
                error="timeout",
                timed_out=True,
                latency_ms=elapsed_ms if index == 0 else 0,
            )
        elif prediction is None:
            prediction = MethodPrediction(
                case_id=stage.case_id,
                system=descriptor.system,
                stage=stage.stage,
                abstained=True,
                error=execution_error or "missing_prediction",
            )
        else:
            issues = list(prediction.normalization_issues)
            if prediction.system is not descriptor.system:
                issues.append(f"system_overridden:{prediction.system.value}")
            if stage.stage.value in duplicates:
                issues.append("duplicate_stage_output_ignored")
            prediction = prediction.model_copy(
                update={
                    "case_id": stage.case_id,
                    "system": descriptor.system,
                    "stage": stage.stage,
                    "normalization_issues": issues,
                }
            )
        normalized.append(prediction)
    return normalized


def _finalize_adaptation(predictions: list[MethodPrediction], plan: MethodCaseInput) -> None:
    """Merge method-reported adaptation with the observed before/after diff."""

    if len(predictions) < 2:
        return
    before, after = predictions[0], predictions[-1]
    observed = after.adaptation or AdaptationObservation()
    weights_before = observed.weights_before
    version_before = observed.weights_version_before
    if plan.stages[0].preference_state is not None:
        weights_before = weights_before or dict(plan.stages[0].preference_state.weights)
        version_before = version_before or plan.stages[0].preference_state.version

    blockers_changed = list(before.predicted_blockers) != list(after.predicted_blockers)
    action_changed = before.recommended_action is not after.recommended_action
    weights_reported = observed.weights_reported or observed.weights_after is not None
    version_after = observed.weights_version_after
    if (
        weights_reported
        and observed.weights_after is not None
        and weights_before is not None
        and observed.weights_after == weights_before
        and version_after is None
    ):
        version_after = version_before
    weights_changed = (
        weights_reported
        and observed.weights_after is not None
        and weights_before is not None
        and observed.weights_after != weights_before
    )

    change_kind = observed.change_kind
    if change_kind is None or not observed.diff_available:
        if weights_changed and (blockers_changed or action_changed):
            change_kind = DiffKind.MIXED
        elif weights_changed:
            change_kind = DiffKind.PREFERENCE
        elif blockers_changed or action_changed:
            change_kind = DiffKind.FACTUAL
        else:
            change_kind = DiffKind.NOOP

    after.adaptation = observed.model_copy(
        update={
            "change_kind": change_kind,
            "blockers_before": list(before.predicted_blockers),
            "blockers_after": list(after.predicted_blockers),
            "recommendation_before": before.recommended_action,
            "recommendation_after": after.recommended_action,
            "weights_before": weights_before,
            "weights_version_before": version_before,
            "weights_version_after": version_after,
            "weights_reported": weights_reported,
            "blocker_changes": observed.blocker_changes
            or len(set(before.predicted_blockers) ^ set(after.predicted_blockers)),
        }
    )


def _persist_raw(raw_dir: Path, run_dir: Path, prediction: MethodPrediction) -> None:
    target = (
        raw_dir / prediction.system.value / f"{prediction.case_id}__{prediction.stage.value}.json"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(prediction.model_dump_json(indent=2), encoding="utf-8")
    prediction.raw_output_ref = target.relative_to(run_dir).as_posix()


def evidence_ref_valid(ref: EvidenceRef, bundle: DealBundle) -> bool:
    events = {event.id: event for event in bundle.events}
    event = events.get(ref.event_id)
    if event is None:
        return False
    return ref.quote in event.raw_text


def to_prediction_record(prediction: MethodPrediction, bundle: DealBundle) -> PredictionRecord:
    valid = {
        (claim_ref.event_id, claim_ref.quote)
        for claim in prediction.claims
        for claim_ref in claim.evidence
        if evidence_ref_valid(claim_ref, bundle)
    }
    unsupported = sum(
        1
        for claim in prediction.claims
        if not any((ref.event_id, ref.quote) in valid for ref in claim.evidence)
    )
    return PredictionRecord(
        scenario_id=prediction.case_id,
        system=prediction.system,
        predicted_blockers=list(prediction.predicted_blockers),
        predicted_action=prediction.recommended_action,
        abstained=prediction.abstained,
        proposed_constraint_violations=len(blocking_failures(prediction.proposed_checks)),
        final_constraint_violations=len(blocking_failures(prediction.final_checks)),
        unsupported_claims=unsupported,
        total_claims=len(prediction.claims),
        latency_ms=prediction.latency_ms,
        # The W0 contract cannot express unknown cost. 0.0 here is a storage
        # compromise; reports use the rich record and count unknown separately.
        cost_usd=prediction.cost_usd if prediction.cost_usd is not None else 0.0,
        error=prediction.error,
        raw_output_ref=prediction.raw_output_ref,
    )


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(canonical_json(row) + "\n")


# ---------------------------------------------------------------------------
# Loading a finished run (re-scoring without inference)
# ---------------------------------------------------------------------------


def load_rich_predictions(run_dir: Path) -> list[MethodPrediction]:
    path = Path(run_dir) / "rich_predictions.jsonl"
    if not path.exists():
        raise DatasetError(f"no predictions at {path}")
    return [
        MethodPrediction.model_validate(json.loads(line))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def load_stage_plans(run_dir: Path) -> dict[str, MethodCaseInput]:
    path = Path(run_dir) / "stage_plans.jsonl"
    plans: dict[str, MethodCaseInput] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        plan = MethodCaseInput.model_validate(json.loads(line))
        plans[plan.case_id] = plan
    return plans


def load_run_config(run_dir: Path) -> RunConfig:
    return RunConfig.model_validate_json(
        (Path(run_dir) / "run_config.json").read_text(encoding="utf-8")
    )
