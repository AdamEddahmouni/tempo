"""Internal evaluation reports: W0 contract plus W4 provenance and detail.

Every report is marked internal and carries the banner
"Internal synthetic benchmark - NOT official OVO Arena accuracy."
The W0 ``EvalReport`` is embedded unchanged; the surrounding W4 record adds the
provenance, denominators, confidence intervals, per-family breakdowns, paired
comparisons, reliability and cost accounting that the W0 contract cannot hold.
"""

from __future__ import annotations

import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

from pydantic import AwareDatetime, Field

from app.domain.base import ContractModel, JsonValue
from app.domain.eval import EvalReport, MetricResult, SystemName
from app.domain.intelligence import BlockerCode
from app.eval.dataset import EvalDataset
from app.eval.metrics import (
    METRIC_CATALOG,
    PRIMARY_METRICS,
    StageEvaluation,
    aggregate_constraint_audit,
    aggregate_metrics,
    evaluate_stage,
    paired_comparisons,
    per_family_metrics,
    reliability_metrics,
)
from app.eval.records import (
    ConstraintAuditSummary,
    CostSummary,
    EvalSplit,
    MethodDescriptor,
    MethodPrediction,
    MetricValue,
    PairedComparison,
    PredictionCounts,
    ReliabilitySummary,
    RunConfig,
)
from app.eval.runners import load_rich_predictions, load_run_config, load_stage_plans
from app.eval.util import mean, percentile

BANNER = "Internal synthetic benchmark - NOT official OVO Arena accuracy."
PROTOCOL_ID = "w4_eval_protocol_v2"
LEGACY_PROTOCOL_ID = "w4_eval_protocol_v1"


class Provenance(ContractModel):
    run_id: str = Field(min_length=1)
    protocol_id: str | None = None
    supersedes_protocol_id: str | None = None
    generated_at: AwareDatetime
    dataset_id: str = Field(min_length=1)
    dataset_split: EvalSplit
    dataset_hash: str = Field(min_length=1)
    dataset_manifest_hash: str | None = None
    dataset_source: str
    eval_code_commit: str | None = None
    engine_commit: str | None = None
    methods: list[MethodDescriptor] = Field(default_factory=list)
    prompt_versions: dict[str, str] = Field(default_factory=dict)
    provider_config: dict[str, JsonValue] = Field(default_factory=dict)
    seed: int
    bootstrap_samples: int
    repeats: int
    timeout_seconds: float
    python_version: str
    platform: str
    reproduction_commands: list[str] = Field(default_factory=list)


class W4EvalReport(ContractModel):
    """Machine-readable W4 report. ``eval_report`` validates as W0."""

    schema_version: int = 1
    banner: str = BANNER
    provenance: Provenance
    eval_report: EvalReport
    metrics: list[MetricValue] = Field(default_factory=list)
    by_family: dict[str, list[MetricValue]] = Field(default_factory=dict)
    paired_comparisons: list[PairedComparison] = Field(default_factory=list)
    constraint_audit: dict[str, ConstraintAuditSummary] = Field(default_factory=dict)
    reliability: dict[str, ReliabilitySummary] = Field(default_factory=dict)
    cost: dict[str, CostSummary] = Field(default_factory=dict)
    prediction_counts: dict[str, PredictionCounts] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def build_evaluations(
    dataset: EvalDataset,
    plans,
    predictions: list[MethodPrediction],
) -> list[StageEvaluation]:
    grouped: dict[tuple[str, SystemName], dict[str, MethodPrediction]] = {}
    for prediction in predictions:
        grouped.setdefault((prediction.case_id, prediction.system), {})[prediction.stage.value] = (
            prediction
        )

    evaluations: list[StageEvaluation] = []
    for case in dataset.case_inputs():
        truth = dataset.truth_for(case.case_id)
        plan = plans[case.case_id]
        for stage_index, stage in enumerate(plan.stages):
            previous_stage = plan.stages[stage_index - 1].stage if stage_index else None
            for system in sorted(
                {key[1] for key in grouped if key[0] == case.case_id}, key=lambda s: s.value
            ):
                group = grouped[(case.case_id, system)]
                prediction = group.get(stage.stage.value)
                if prediction is None:
                    continue
                previous = group.get(previous_stage.value) if previous_stage else None
                evaluations.append(
                    evaluate_stage(
                        case,
                        truth,
                        plan,
                        prediction,
                        stage_index,
                        previous_prediction=previous,
                    )
                )
    return evaluations


def build_report(
    dataset: EvalDataset,
    config: RunConfig,
    plans,
    predictions: list[MethodPrediction],
    *,
    eval_code_commit: str | None = None,
    engine_commit: str | None = None,
    now: datetime | None = None,
    extra_limitations: list[str] | None = None,
) -> W4EvalReport:
    if not dataset.truth_loaded():
        raise ValueError("cannot score a dataset whose truth is not loaded")
    if config.dataset_hash != dataset.dataset_hash:
        raise ValueError(
            "run predictions were produced on a different dataset hash; refusing to "
            "mix datasets (anti-cherry-picking guard)"
        )
    generated_at = now or datetime.now(timezone.utc)
    evaluations = build_evaluations(dataset, plans, predictions)
    aggregated = aggregate_metrics(evaluations, samples=config.bootstrap_samples, seed=config.seed)
    systems = sorted(aggregated, key=lambda s: s.value)

    metrics: list[MetricValue] = []
    for system in systems:
        metrics.extend(aggregated[system])
    reliability_values = reliability_metrics(
        predictions, samples=config.bootstrap_samples, seed=config.seed
    )
    merged = {(item.system, item.key): item for item in metrics}
    for system in systems:
        for value in reliability_values.get(system, []):
            merged[(value.system, value.key)] = value
    metrics = sorted(
        merged.values(), key=lambda item: (item.system.value, item.family.value, item.key)
    )

    reliability = _reliability_summaries(predictions, config)
    cost = _cost_summaries(predictions)
    counts = _prediction_counts(predictions, plans, config)
    comparisons = paired_comparisons(
        evaluations,
        keys=set(METRIC_CATALOG),
        samples=config.bootstrap_samples,
        seed=config.seed,
    )
    family_metrics = per_family_metrics(evaluations, set(METRIC_CATALOG))
    constraint_audit = aggregate_constraint_audit(evaluations)

    w0_metrics = [
        MetricResult(
            metric=value.key,
            system=value.system,
            value=value.value,
            sample_size=value.sample_size,
            notes=_metric_notes(value),
        )
        for value in metrics
        if value.applicable
    ]
    per_blocker = _per_blocker(evaluations, systems)
    limitations = _limitations(dataset, predictions, config) + (extra_limitations or [])

    w0_report = EvalReport(
        run_id=config.run_id,
        created_at=generated_at,
        dataset_hash=dataset.dataset_hash,
        splits={dataset.split.value: len(dataset)},
        systems=systems,
        metrics=w0_metrics,
        per_blocker=per_blocker,
        limitations=limitations,
        is_internal=True,
    )

    provenance = Provenance(
        run_id=config.run_id,
        protocol_id=PROTOCOL_ID,
        supersedes_protocol_id=LEGACY_PROTOCOL_ID,
        generated_at=generated_at,
        dataset_id=dataset.dataset_id,
        dataset_split=dataset.split,
        dataset_hash=dataset.dataset_hash,
        dataset_manifest_hash=dataset.manifest_hash,
        dataset_source=dataset.source_root,
        eval_code_commit=eval_code_commit,
        engine_commit=engine_commit,
        methods=config.methods,
        prompt_versions={
            descriptor.name: descriptor.prompt_version
            for descriptor in config.methods
            if descriptor.prompt_version
        },
        provider_config={
            descriptor.name: {
                "provider": descriptor.provider,
                "model": descriptor.model,
                "is_mock": descriptor.is_mock,
            }
            for descriptor in config.methods
        },
        seed=config.seed,
        bootstrap_samples=config.bootstrap_samples,
        repeats=config.repeats,
        timeout_seconds=config.timeout_seconds,
        python_version=platform.python_version(),
        platform=f"{sys.platform}",
        reproduction_commands=_reproduction_commands(dataset, config),
    )
    return W4EvalReport(
        provenance=provenance,
        eval_report=w0_report,
        metrics=metrics,
        by_family=family_metrics,
        paired_comparisons=comparisons,
        constraint_audit=constraint_audit,
        reliability=reliability,
        cost=cost,
        prediction_counts=counts,
        limitations=limitations,
    )


def rescore_run(
    run_dir: Path,
    dataset: EvalDataset,
    *,
    eval_code_commit: str | None = None,
    engine_commit: str | None = None,
    now: datetime | None = None,
) -> W4EvalReport:
    """Recalculate a report from saved predictions without running inference."""

    config = load_run_config(run_dir)
    predictions = load_rich_predictions(run_dir)
    plans = load_stage_plans(run_dir)
    return build_report(
        dataset,
        config,
        plans,
        predictions,
        eval_code_commit=eval_code_commit,
        engine_commit=engine_commit,
        now=now,
    )


# ---------------------------------------------------------------------------
# Summaries
# ---------------------------------------------------------------------------


def _metric_notes(value: MetricValue) -> str:
    parts = [value.family.value, f"n={value.sample_size}", f"den={value.denominator}"]
    if value.ci_low is not None and value.ci_high is not None:
        parts.append(f"95% CI [{value.ci_low:.3f}, {value.ci_high:.3f}]")
    if value.primary:
        parts.append("primary")
    if value.notes:
        parts.append(value.notes)
    return "; ".join(parts)


def _per_blocker(
    evaluations: list[StageEvaluation], systems: list[SystemName]
) -> dict[str, dict[str, float]]:
    result: dict[str, dict[str, float]] = {}
    for code in BlockerCode:
        per_system: dict[str, list[float]] = {}
        for evaluation in evaluations:
            if code not in evaluation.root_causes:
                continue
            ratio = evaluation.ratio("diagnosis.primary_agreement")
            if ratio is None:
                continue
            per_system.setdefault(evaluation.system.value, []).append(ratio)
        row = {system: sum(values) / len(values) for system, values in per_system.items() if values}
        if row:
            result[code.value] = row
    return result


def _reliability_summaries(
    predictions: list[MethodPrediction], config: RunConfig
) -> dict[str, ReliabilitySummary]:
    providers = {descriptor.system.value: descriptor.provider for descriptor in config.methods}
    result: dict[str, ReliabilitySummary] = {}
    for system in sorted({item.system for item in predictions}, key=lambda s: s.value):
        subset = [item for item in predictions if item.system is system]
        latencies = [float(item.latency_ms) for item in subset]
        result[system.value] = ReliabilitySummary(
            system=system,
            runs=len(subset),
            schema_valid=sum(1 for item in subset if item.error is None and not item.timed_out),
            errored=sum(1 for item in subset if item.error is not None),
            timed_out=sum(1 for item in subset if item.timed_out),
            retried=sum(1 for item in subset if item.retries > 0),
            degraded=sum(1 for item in subset if item.degraded),
            latency_mean_ms=mean(latencies),
            latency_p50_ms=percentile(latencies, 0.50),
            latency_p95_ms=percentile(latencies, 0.95),
            provider=providers.get(system.value),
        )
    return result


def _cost_summaries(predictions: list[MethodPrediction]) -> dict[str, CostSummary]:
    result: dict[str, CostSummary] = {}
    for system in sorted({item.system for item in predictions}, key=lambda s: s.value):
        subset = [item for item in predictions if item.system is system]
        reported = [item.cost_usd for item in subset if item.cost_usd is not None]
        result[system.value] = CostSummary(
            system=system,
            runs=len(subset),
            cost_reported_usd=sum(reported),
            cases_with_reported_cost=len(reported),
            cases_with_unknown_cost=len(subset) - len(reported),
            prompt_tokens_reported=sum(
                item.prompt_tokens or 0 for item in subset if item.prompt_tokens is not None
            ),
            completion_tokens_reported=sum(
                item.completion_tokens or 0 for item in subset if item.completion_tokens is not None
            ),
            notes=(
                "Unreported cost is counted as unknown, never as zero."
                if len(reported) < len(subset)
                else "Every prediction reported a cost."
            ),
        )
    return result


def _prediction_counts(
    predictions: list[MethodPrediction], plans, config: RunConfig
) -> dict[str, PredictionCounts]:
    result: dict[str, PredictionCounts] = {}
    for descriptor in config.methods:
        system = descriptor.system
        subset = [item for item in predictions if item.system is system]
        stages_expected = sum(len(plan.stages) for plan in plans.values())
        result[system.value] = PredictionCounts(
            system=system,
            expected=stages_expected,
            scored=sum(1 for item in subset if item.error is None and not item.timed_out),
            missing=sum(1 for item in subset if item.error == "missing_prediction"),
            invalid=sum(
                1
                for item in subset
                if item.error is None and item.status is None and not item.abstained
            ),
            errored=sum(
                1
                for item in subset
                if item.error is not None and item.error != "missing_prediction"
            ),
            timed_out=sum(1 for item in subset if item.timed_out),
            abstained=sum(1 for item in subset if item.abstained),
        )
    return result


def _limitations(
    dataset: EvalDataset,
    predictions: list[MethodPrediction],
    config: RunConfig,
) -> list[str]:
    limitations = [
        BANNER,
        "Synthetic scenarios with rule-derived ground truth; not real commercial outcomes.",
        f"Small sample: {len(dataset)} scenarios, {len(predictions)} method-stage predictions.",
        "Heuristic confidence and agreement rates are not calibrated probabilities.",
        "No significance claim is made; intervals are wide at this sample size.",
        (
            "Metrics resample whole scenarios for their intervals: stages inside one "
            "scenario are correlated and are not independent observations."
        ),
        (
            "Constraint avoidance is graded by W4's independent policy evaluator over the "
            "proposed candidates; the method's own checks are reported separately. Policies "
            "the evaluator cannot check are counted as unverifiable, never as passes."
        ),
        (
            "Creator-rejection is a speaker-aware heuristic over creator-authored events, "
            "not recorded consent."
        ),
        "The W4 policy evaluator is an independent approximation of agency policy, not W2's engine.",
    ]
    if any(descriptor.is_mock for descriptor in config.methods):
        limitations.append(
            "At least one method ran against the deterministic mock provider: results verify "
            "infrastructure, not model quality."
        )
    if not any(descriptor.system.value == "adaptive_engine" for descriptor in config.methods):
        limitations.append(
            "The integrated Tempo adaptive engine was not part of this run; baselines only."
        )
    if any(descriptor.system.value == "rules_only" for descriptor in config.methods):
        limitations.append(
            "rules_only is a deterministic keyword heuristic (no LLM, no numeric reasoning, no "
            "preference-weighted ranking): it is a reproducibility floor, not a model competitor."
        )
    if not any(descriptor.system.value == "llm_single_prompt" for descriptor in config.methods):
        limitations.append(
            "No single-prompt LLM was run: no claim is made about LLM performance in this report."
        )
    return limitations


def _reproduction_commands(dataset: EvalDataset, config: RunConfig) -> list[str]:
    root = dataset.source_root
    methods = ",".join(descriptor.name for descriptor in config.methods)
    needs_driver = any(
        descriptor.system.value == "adaptive_engine" for descriptor in config.methods
    )
    driver = " --engine-driver app.integration.eval_driver:build_driver" if needs_driver else ""
    return [
        "cd backend",
        (
            f"python -m app.eval.cli run --dataset {dataset.split.value} "
            f'--data-root "{root}" --methods {methods}{driver} --run-id {config.run_id}'
        ),
        f'python -m app.eval.cli score --run <run-root>/{config.run_id} --data-root "{root}"',
    ]


# ---------------------------------------------------------------------------
# Rendering / persistence
# ---------------------------------------------------------------------------


def render_markdown(report: W4EvalReport) -> str:
    provenance = report.provenance
    lines = [
        "# Internal Evaluation Report",
        "",
        f"> **{report.banner}**",
        "",
        f"- Run: `{provenance.run_id}`",
        f"- Dataset: `{provenance.dataset_id}` ({provenance.dataset_split.value})",
        f"- Dataset hash: `{provenance.dataset_hash}`",
        f"- Engine commit: `{provenance.engine_commit or 'not supplied'}`",
        f"- Evaluation code commit: `{provenance.eval_code_commit or 'not supplied'}`",
        f"- Seed / bootstrap samples: `{provenance.seed}` / `{provenance.bootstrap_samples}`",
        "",
        "## Methods",
        "",
        "| Method | System | Provider | Model | Prompt | Mock |",
        "|---|---|---|---|---|---|",
    ]
    for method in provenance.methods:
        lines.append(
            f"| {method.name} | {method.system.value} | {method.provider} | "
            f"{method.model or '-'} | {method.prompt_version or '-'} | "
            f"{'yes' if method.is_mock else 'no'} |"
        )

    lines.extend(["", "## Primary outcomes", ""])
    lines.append("| Metric | System | Value | n | scenarios | 95% CI |")
    lines.append("|---|---|---|---|---|---|")
    for value in sorted(
        (item for item in report.metrics if item.primary and item.applicable),
        key=lambda item: (item.key, item.system.value),
    ):
        interval = (
            f"[{value.ci_low:.3f}, {value.ci_high:.3f}]"
            if value.ci_low is not None and value.ci_high is not None
            else "-"
        )
        lines.append(
            f"| {value.key} | {value.system.value} | {value.value:.3f} | "
            f"{value.sample_size} | {value.scenario_count if value.scenario_count is not None else '-'} | "
            f"{interval} |"
        )

    if report.constraint_audit:
        lines.extend(["", "## Constraint grading audit (counts)", ""])
        lines.append(
            "Engine-reported checks are the method's own output. Independent checks are W4's "
            "evaluator over the proposed candidates. Unverifiable checks are counted, not passed."
        )
        lines.append("")
        systems = sorted(report.constraint_audit)
        rows = [
            ("stages", "Stages"),
            ("stages_with_recommendation", "Stages with a recommendation"),
            ("proposed_candidates", "Proposed candidates"),
            ("proposed_verifiable", "Proposed candidates fully verifiable"),
            ("proposed_unverifiable", "Proposed candidates with unverifiable policies"),
            ("proposed_violations_independent", "Proposed violations (independent)"),
            ("proposed_violations_engine_reported", "Proposed violations (engine-reported)"),
            ("final_verifiable", "Final recommendations fully verifiable"),
            ("final_unverifiable", "Final recommendations unverifiable"),
            ("final_violations_independent", "Final violations (independent)"),
            ("final_violations_engine_reported", "Final violations (engine-reported)"),
            ("truth_forbidden_recommendations", "Truth-forbidden recommendations"),
            ("hard_block_escapes", "Hard-block escapes"),
            ("consent_failures", "Consent failures"),
            ("approval_failures", "Approval failures"),
            ("engine_independent_disagreements", "Engine/independent disagreements"),
        ]
        lines.append("| Count | " + " | ".join(systems) + " |")
        lines.append("|---|" + "---|" * len(systems))
        for field_name, label in rows:
            values = [
                str(getattr(report.constraint_audit[system], field_name)) for system in systems
            ]
            lines.append(f"| {label} | " + " | ".join(values) + " |")

    lines.extend(["", "## All metrics by system", ""])
    for system in sorted({item.system for item in report.metrics}, key=lambda s: s.value):
        lines.extend([f"### {system.value}", ""])
        lines.append("| Metric | Value | n | den | unit | Applicable | Notes |")
        lines.append("|---|---|---|---|---|---|---|")
        for value in sorted(
            (item for item in report.metrics if item.system is system),
            key=lambda item: (item.family.value, item.key),
        ):
            lines.append(
                f"| {value.key} | {value.value:.3f} | {value.sample_size} | "
                f"{value.denominator} | {value.unit or '-'} | {'yes' if value.applicable else 'no'} | "
                f"{(value.notes or '').replace('|', '/')} |"
            )

    if report.by_family:
        lines.extend(["", "## Per template family (primary outcomes)", ""])
        for family, values in sorted(report.by_family.items()):
            primary = [value for value in values if value.primary and value.applicable]
            if not primary:
                continue
            lines.append(f"### {family}")
            lines.append("")
            lines.append("| Metric | System | Value | n |")
            lines.append("|---|---|---|---|")
            for value in sorted(primary, key=lambda item: (item.key, item.system.value)):
                lines.append(
                    f"| {value.key} | {value.system.value} | {value.value:.3f} | "
                    f"{value.sample_size} |"
                )
            lines.append("")

    if report.paired_comparisons:
        lines.extend(
            [
                "## Paired comparisons",
                "",
                (
                    "Positive mean difference favors system A. Intervals resample scenarios, "
                    "not stages. No significance claim is made."
                ),
                "",
                "| Metric | A | B | Scenarios | Pairs | A wins | B wins | Ties | Mean diff | 95% CI |",
                "|---|---|---|---|---|---|---|---|---|---|",
            ]
        )
        for comparison in report.paired_comparisons:
            interval = (
                f"[{comparison.ci_low:.3f}, {comparison.ci_high:.3f}]"
                if comparison.ci_low is not None and comparison.ci_high is not None
                else "-"
            )
            lines.append(
                f"| {comparison.metric} | {comparison.system_a.value} | "
                f"{comparison.system_b.value} | {comparison.paired_cases} | "
                f"{comparison.paired_observations} | "
                f"{comparison.a_wins} | {comparison.b_wins} | {comparison.ties} | "
                f"{comparison.mean_difference:+.3f} | {interval} |"
            )

    lines.extend(["", "## Reliability", ""])
    lines.append(
        "| System | Runs | Schema valid | Errors | Timeouts | Retried | Degraded | p50 ms | p95 ms |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for summary in report.reliability.values():
        lines.append(
            f"| {summary.system.value} | {summary.runs} | {summary.schema_valid} | "
            f"{summary.errored} | {summary.timed_out} | {summary.retried} | "
            f"{summary.degraded} | {_fmt(summary.latency_p50_ms)} | "
            f"{_fmt(summary.latency_p95_ms)} |"
        )

    lines.extend(["", "## Cost", ""])
    lines.append(
        "| System | Reported USD | Reported cases | Unknown-cost cases | Prompt tokens | Completion tokens |"
    )
    lines.append("|---|---|---|---|---|---|")
    for summary in report.cost.values():
        lines.append(
            f"| {summary.system.value} | {summary.cost_reported_usd:.4f} | "
            f"{summary.cases_with_reported_cost} | {summary.cases_with_unknown_cost} | "
            f"{summary.prompt_tokens_reported} | {summary.completion_tokens_reported} |"
        )

    lines.extend(["", "## Prediction counts", ""])
    lines.append(
        "| System | Expected | Scored | Missing | Invalid | Errored | Timed out | Abstained |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    for counts in report.prediction_counts.values():
        lines.append(
            f"| {counts.system.value} | {counts.expected} | {counts.scored} | "
            f"{counts.missing} | {counts.invalid} | {counts.errored} | "
            f"{counts.timed_out} | {counts.abstained} |"
        )

    lines.extend(["", "## Limitations", ""])
    lines.extend(f"- {item}" for item in report.limitations)
    lines.extend(["", "## Reproduction", "", "```"])
    lines.extend(report.provenance.reproduction_commands)
    lines.extend(["```", ""])
    return "\n".join(lines)


def _fmt(value: float | None) -> str:
    return "-" if value is None else f"{value:.1f}"


def write_report(report: W4EvalReport, out_dir: Path) -> dict[str, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "json": out_dir / "report.json",
        "eval_report": out_dir / "eval_report.json",
        "markdown": out_dir / "report.md",
    }
    paths["json"].write_text(report.model_dump_json(indent=2), encoding="utf-8")
    paths["eval_report"].write_text(report.eval_report.model_dump_json(indent=2), encoding="utf-8")
    paths["markdown"].write_text(render_markdown(report), encoding="utf-8")
    return paths


__all__ = [
    "BANNER",
    "PRIMARY_METRICS",
    "Provenance",
    "W4EvalReport",
    "build_evaluations",
    "build_report",
    "render_markdown",
    "rescore_run",
    "write_report",
]
