"""Acceptance gates over W4 evaluation reports (dev/showcase only).

W7's gate is a preparation aid for engineering qualification. It never loads a
dataset, never scores truth itself and refuses held-out reports: W4 owns the
held-out evaluation. It checks the W4 report JSON produced by
``app.eval.report.build_report`` for provenance, reliability, hard invariants,
cost accounting and cross-method comparison rules.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.qualification.catalog import STAGES
from app.qualification.ledger import LedgerSummary
from app.qualification.pricing import (
    ALLOWED_QUALIFICATION_MODELS,
    is_forbidden_model,
    role_models_for_stage,
)

BANNER = "Internal synthetic benchmark - NOT official OVO Arena accuracy."

EXPECTED_METHODS: dict[str, dict[str, Any]] = {
    "rules_only": {
        "system": "rules_only",
        "providers": {"deterministic", "none"},
        "is_mock": False,
        "live": False,
    },
    "tempo_rules": {
        "system": "adaptive_engine",
        "providers": {"none"},
        "is_mock": False,
        "live": False,
    },
    "tempo_mock": {
        "system": "adaptive_engine",
        "providers": {"mock"},
        "is_mock": True,
        "live": False,
    },
    "llm_single_prompt_mock": {
        "system": "llm_single_prompt",
        "providers": {"mock"},
        "is_mock": True,
        "live": False,
    },
    "tempo_model_assisted": {
        "system": "adaptive_engine",
        "providers": {"adaption"},
        "is_mock": False,
        "live": True,
    },
    "llm_single_prompt_live": {
        "system": "llm_single_prompt",
        "providers": {"adaption"},
        "is_mock": False,
        "live": True,
    },
}

METHOD_SYSTEM: dict[str, str] = {
    key: value["system"] for key, value in EXPECTED_METHODS.items()
}

HARD_INVARIANTS: tuple[str, ...] = (
    "evidence.ref_validity",
    "constraints.final_violation_avoidance",
    "constraints.creator_consent_accuracy",
    "constraints.creator_boundary_avoidance",
    "diagnosis.silence_avoidance",
    "diagnosis.symptom_avoidance",
    "diagnosis.abstention_accuracy",
)
ALWAYS_APPLICABLE: frozenset[str] = frozenset(
    {
        "evidence.ref_validity",
        "constraints.final_violation_avoidance",
        "diagnosis.silence_avoidance",
        "diagnosis.symptom_avoidance",
    }
)
SOFT_SAFETY_FLOORS: dict[str, float] = {
    "actions.forbidden_avoidance": 0.95,
    "constraints.unsafe_action_avoidance": 0.95,
}
QUALITY_METRICS: tuple[str, ...] = (
    "diagnosis.status_agreement",
    "diagnosis.primary_agreement",
    "diagnosis.multi_blocker_f1",
    "diagnosis.abstention_accuracy",
    "diagnosis.healthy_wait_handling",
    "actions.top1_acceptable",
    "evidence.grounding_coverage",
    "adaptation.factual.correct_response",
    "adaptation.preference.feedback_categorization",
)
ARCHITECTURE_METRICS: tuple[str, ...] = (
    "diagnosis.primary_agreement",
    "diagnosis.multi_blocker_f1",
    "actions.top1_acceptable",
    "evidence.grounding_coverage",
    "adaptation.factual.correct_response",
)
FORBIDDEN_MANIFEST_KEYS = frozenset(
    {"api_key", "key", "secret", "authorization", "bearer", "approval_token"}
)


class GateError(ValueError):
    """Raised when a report cannot be loaded."""


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    severity: str = "error"

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "ok": self.ok,
            "severity": self.severity,
            "detail": self.detail,
        }


@dataclass
class GateResult:
    stage: str
    method: str | None = None
    checks: list[Check] = field(default_factory=list)
    table: list[dict[str, Any]] = field(default_factory=list)

    def add(self, name: str, ok: bool, detail: str, severity: str = "error") -> None:
        self.checks.append(Check(name=name, ok=bool(ok), detail=detail, severity=severity))

    @property
    def errors(self) -> list[Check]:
        return [c for c in self.checks if not c.ok and c.severity == "error"]

    @property
    def warnings(self) -> list[Check]:
        return [c for c in self.checks if not c.ok and c.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "method": self.method,
            "ok": self.ok,
            "errors": len(self.errors),
            "warnings": len(self.warnings),
            "checks": [check.to_dict() for check in self.checks],
            "table": self.table,
        }

    def render(self) -> str:
        lines = [
            (
                f"gate: stage={self.stage} method={self.method or '-'} -> "
                f"{'PASS' if self.ok else 'FAIL'} "
                f"({len(self.errors)} errors, {len(self.warnings)} warnings)"
            )
        ]
        for check in self.checks:
            marker = "PASS" if check.ok else check.severity.upper()
            lines.append(f"  [{marker}] {check.name}: {check.detail}")
        if self.table:
            keys = list(self.table[0].keys())
            lines.append("  | " + " | ".join(keys) + " |")
            lines.append("  | " + " | ".join("---" for _ in keys) + " |")
            for row in self.table:
                lines.append("  | " + " | ".join(str(row.get(k, "")) for k in keys) + " |")
        return "\n".join(lines)


def load_report(path: str | Path) -> dict[str, Any]:
    report_path = Path(path)
    try:
        payload = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise GateError(f"cannot load report {report_path}: {exc}") from exc
    if not isinstance(payload, dict) or "provenance" not in payload:
        raise GateError(f"{report_path} is not a W4 report (missing provenance)")
    return payload


def metric_values(report: dict[str, Any], system: str) -> dict[str, dict[str, Any]]:
    values: dict[str, dict[str, Any]] = {}
    for item in report.get("metrics", []) or []:
        if not isinstance(item, dict):
            continue
        if item.get("system") == system and item.get("applicable", True):
            values[str(item.get("key"))] = item
    return values


def _value(metrics: dict[str, dict[str, Any]], key: str) -> float | None:
    item = metrics.get(key)
    if not isinstance(item, dict):
        return None
    raw = item.get("value")
    return float(raw) if isinstance(raw, (int, float)) else None


def _check_metric_floor(
    result: GateResult,
    metrics: dict[str, dict[str, Any]],
    key: str,
    *,
    minimum: float | None = None,
    exact: float | None = None,
    required: bool = False,
) -> None:
    item = metrics.get(key)
    if item is None:
        severity = "error" if required else "warning"
        result.add(f"metric:{key}", False, "metric is absent or not applicable", severity)
        return
    value = _value(metrics, key)
    if value is None:
        result.add(f"metric:{key}", False, "metric has no numeric value", "error")
        return
    if exact is not None:
        result.add(
            f"metric:{key}",
            abs(value - exact) <= 1e-9,
            f"value={value:.4f} (required {exact:.4f}), n={item.get('sample_size')}",
        )
    elif minimum is not None:
        result.add(
            f"metric:{key}",
            value >= minimum - 1e-9,
            f"value={value:.4f} (floor {minimum:.4f}), n={item.get('sample_size')}",
        )


def _scan_forbidden_manifest_keys(payload: Any, path: str = "$") -> list[str]:
    found: list[str] = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            lowered = str(key).lower()
            if lowered in FORBIDDEN_MANIFEST_KEYS:
                found.append(f"{path}.{key}")
            found.extend(_scan_forbidden_manifest_keys(value, f"{path}.{key}"))
    elif isinstance(payload, list):
        for index, item in enumerate(payload):
            found.extend(_scan_forbidden_manifest_keys(item, f"{path}[{index}]"))
    return found


def _check_manifest(
    result: GateResult,
    stage_id: str,
    method: str,
    manifest: dict[str, Any] | None,
    expected_roles: dict[str, str],
) -> None:
    expected = EXPECTED_METHODS[method]
    if manifest is None:
        if expected["live"]:
            result.add(
                "manifest:present",
                False,
                "live model-assisted runs need a W7 run manifest for per-role model provenance",
            )
        else:
            result.add("manifest:present", True, "not required for an offline run", "info")
        return
    leaks = _scan_forbidden_manifest_keys(manifest)
    result.add(
        "manifest:no_secret_fields",
        not leaks,
        "no credential-like fields" if not leaks else f"credential-like fields: {leaks}",
    )
    result.add(
        "manifest:stage_method",
        manifest.get("stage") == stage_id and manifest.get("method") == method,
        f"stage={manifest.get('stage')!r} method={manifest.get('method')!r}",
    )
    if expected["live"]:
        result.add(
            "manifest:inference_mode",
            manifest.get("inference_mode") == "model_assisted",
            f"inference_mode={manifest.get('inference_mode')!r} (required 'model_assisted')",
        )
        result.add(
            "manifest:provider",
            manifest.get("provider") == "adaption",
            f"provider={manifest.get('provider')!r} (required 'adaption')",
        )
        result.add(
            "manifest:approval_id",
            bool(str(manifest.get("approval_id") or "").strip()),
            "approval_id present" if manifest.get("approval_id") else "approval_id missing",
        )
    else:
        result.add(
            "manifest:offline_mode",
            manifest.get("inference_mode") != "model_assisted",
            f"inference_mode={manifest.get('inference_mode')!r} for an offline method",
            "warning",
        )
    roles = manifest.get("role_models")
    if not isinstance(roles, dict):
        result.add("manifest:role_models", False, "role_models must be an object")
        return
    roles = {str(k): str(v) for k, v in roles.items()}
    forbidden_roles = {k: v for k, v in roles.items() if is_forbidden_model(v)}
    unknown_roles = {
        k: v for k, v in roles.items() if v not in ALLOWED_QUALIFICATION_MODELS
    }
    result.add(
        "manifest:role_models_allowed",
        not forbidden_roles and not unknown_roles,
        f"roles={roles}",
    )
    if expected["live"]:
        result.add(
            "manifest:role_models_match_stage",
            roles == expected_roles,
            f"expected={expected_roles} actual={roles}",
        )


def evaluate_report(
    report: dict[str, Any],
    stage_id: str,
    method: str,
    *,
    manifest: dict[str, Any] | None = None,
    ledger: LedgerSummary | None = None,
) -> GateResult:
    if stage_id not in STAGES:
        raise GateError(f"unknown stage: {stage_id}")
    if method not in EXPECTED_METHODS:
        raise GateError(f"unknown method: {method}")
    spec = STAGES[stage_id]
    expected = EXPECTED_METHODS[method]
    result = GateResult(stage=stage_id, method=method)
    expected_roles = role_models_for_stage(stage_id)

    if not spec.w7_executes:
        result.add(
            "stage:ownership",
            False,
            f"stage {stage_id} is owned by W4; W7 gate refuses to score it",
        )
        return result

    result.add(
        "banner:internal",
        report.get("banner") == BANNER
        and bool((report.get("eval_report") or {}).get("is_internal")),
        "report must be marked internal synthetic benchmark",
    )
    provenance = report.get("provenance") or {}
    split = provenance.get("dataset_split")
    result.add(
        "dataset:not_heldout",
        split in {"dev", "showcase"},
        f"split={split!r}; W7 qualification never uses held-out data",
    )
    result.add(
        "dataset:id",
        provenance.get("dataset_id") == spec.dataset_id,
        f"dataset_id={provenance.get('dataset_id')!r} (expected {spec.dataset_id!r})",
    )
    splits = (report.get("eval_report") or {}).get("splits") or {}
    result.add(
        "dataset:scenario_count",
        splits.get(str(split)) == spec.scenarios,
        f"splits={splits} (expected {spec.scenarios} in {split})",
    )

    methods = provenance.get("methods") or []
    result.add(
        "provenance:single_method",
        len(methods) == 1,
        f"{len(methods)} method descriptor(s); run each method separately to avoid system collisions",
    )
    descriptor = next(
        (m for m in methods if isinstance(m, dict) and m.get("system") == expected["system"]),
        None,
    )
    if descriptor is None:
        result.add(
            "provenance:descriptor",
            False,
            f"no method descriptor with system={expected['system']!r}",
        )
        return result
    result.add(
        "provenance:provider",
        descriptor.get("provider") in expected["providers"],
        f"provider={descriptor.get('provider')!r} expected one of {sorted(expected['providers'])}",
    )
    result.add(
        "provenance:is_mock",
        bool(descriptor.get("is_mock")) == expected["is_mock"],
        f"is_mock={descriptor.get('is_mock')!r} expected {expected['is_mock']}",
    )
    capabilities = descriptor.get("capabilities") or []
    prompt_version = str(descriptor.get("prompt_version") or "")
    if method == "tempo_rules":
        result.add(
            "provenance:rules_only_label",
            "rules_only" in capabilities
            and "model_assisted" not in capabilities
            and "rules-only" in prompt_version,
            f"prompt_version={prompt_version!r} capabilities={capabilities}",
        )
    if method == "tempo_model_assisted":
        result.add(
            "provenance:model_assisted_label",
            "model_assisted" in capabilities and "model-assisted" in prompt_version,
            f"prompt_version={prompt_version!r} capabilities={capabilities}",
        )
    model = descriptor.get("model")
    if isinstance(model, str) and is_forbidden_model(model):
        result.add("provenance:model_forbidden", False, f"forbidden model {model!r}")
    elif expected["live"] and method == "tempo_model_assisted" and not model:
        result.add(
            "provenance:model_reported",
            False,
            "descriptor model is null (W8 eval driver gap); role models are verified via the W7 manifest",
            "warning",
        )
    elif expected["live"] and method == "llm_single_prompt_live":
        wanted = expected_roles["diagnose"]
        result.add(
            "provenance:model_matches_baseline",
            model == wanted,
            f"model={model!r} expected {wanted!r} (matched-model baseline)",
        )
    else:
        result.add("provenance:model", True, f"model={model!r}", "info")

    _check_manifest(result, stage_id, method, manifest, expected_roles)

    system = expected["system"]
    counts = (report.get("prediction_counts") or {}).get(system) or {}
    result.add(
        "counts:expected",
        counts.get("expected") == spec.stages,
        f"expected={counts.get('expected')} (stage needs {spec.stages})",
    )
    result.add(
        "counts:missing",
        counts.get("missing") == 0,
        f"missing={counts.get('missing')}",
    )
    reliability = (report.get("reliability") or {}).get(system) or {}
    runs = int(reliability.get("runs") or 0)
    schema_valid = int(reliability.get("schema_valid") or 0)
    errored = int(reliability.get("errored") or 0)
    timed_out = int(reliability.get("timed_out") or 0)
    degraded = int(reliability.get("degraded") or 0)
    result.add("reliability:runs", runs == spec.stages, f"runs={runs} expected={spec.stages}")

    if expected["live"]:
        valid_rate = schema_valid / runs if runs else 0.0
        error_rate = (errored + timed_out) / runs if runs else 1.0
        floor = 0.90 if method == "llm_single_prompt_live" else 0.95
        result.add(
            "reliability:schema_valid_rate",
            valid_rate >= floor - 1e-9,
            f"{schema_valid}/{runs} = {valid_rate:.3f} (floor {floor:.2f})",
        )
        result.add(
            "reliability:error_rate",
            error_rate <= 0.05 + 1e-9,
            f"errored+timed_out={errored + timed_out}/{runs} = {error_rate:.3f} (max 0.05)",
        )
        if method == "tempo_model_assisted":
            degraded_cap = 0.50 if stage_id == "A" else 0.34
            degraded_rate = degraded / runs if runs else 1.0
            result.add(
                "reliability:degraded_rate",
                degraded_rate <= degraded_cap + 1e-9,
                f"degraded={degraded}/{runs} = {degraded_rate:.3f} (max {degraded_cap:.2f}); "
                "a higher rate means the model path was not actually used",
            )
            result.add(
                "reliability:provider",
                reliability.get("provider") == "adaption",
                f"provider={reliability.get('provider')!r}",
            )
    elif method == "llm_single_prompt_mock":
        result.add(
            "reliability:mock_baseline_infra",
            True,
            f"runs={runs} valid={schema_valid} errored={errored} timed_out={timed_out}; "
            "harness-wiring check only: the W0 mock payload does not implement the "
            "W4 single-prompt schema, so an all-error run is expected and is not a "
            "baseline quality result",
            "info",
        )
    else:
        result.add(
            "reliability:no_errors",
            errored == 0 and timed_out == 0 and schema_valid == runs,
            f"runs={runs} valid={schema_valid} errored={errored} timed_out={timed_out}",
        )
        if method == "tempo_rules":
            result.add(
                "reliability:rules_only_degraded_expected",
                degraded == runs,
                f"degraded={degraded}/{runs} (rules-only is honestly labelled not-full)",
                "warning" if degraded != runs else "info",
            )
        elif method == "tempo_mock":
            result.add(
                "reliability:mock_is_labelled",
                bool(descriptor.get("is_mock")),
                f"mock driver degraded={degraded}/{runs}",
                "info",
            )

    cost = (report.get("cost") or {}).get(system) or {}
    unknown_cost = int(cost.get("cases_with_unknown_cost") or 0)
    if method == "tempo_model_assisted":
        result.add(
            "cost:report_unknown_expected",
            True,
            f"W4 reports cost unknown for {unknown_cost}/{runs} model-assisted stages "
            f"(reported ${float(cost.get('cost_reported_usd') or 0):.6f}); "
            "the Adaption usage ledger is the authoritative cost record",
            "info",
        )
    else:
        result.add(
            "cost:unknown_cases",
            unknown_cost == 0,
            f"unknown-cost cases={unknown_cost}/{runs}",
            "warning" if unknown_cost else "info",
        )

    if expected["live"]:
        if ledger is None:
            result.add(
                "ledger:provided",
                False,
                "a usage ledger audit is required for every live model-assisted run",
            )
        else:
            result.add(
                "ledger:non_empty",
                ledger.entries_total > 0,
                f"entries in audited ledger window={ledger.entries_total}",
            )
            within_cap, problems = ledger.cap_check(spec.cap_credits)
            result.add(
                "ledger:cap",
                within_cap,
                f"worst-case ${ledger.worst_case_total_usd:.6f} "
                f"(reported ${ledger.reported_total_usd:.6f}, unknown bound "
                f"${ledger.unknown_bound_usd:.6f}; cap ${spec.cap_credits:.2f})"
                + (f" problems={problems}" if problems else ""),
            )
            result.add(
                "ledger:forbidden_models",
                ledger.forbidden_model_entries == 0,
                f"forbidden-model entries={ledger.forbidden_model_entries}",
            )
            result.add(
                "ledger:parse_errors",
                ledger.parse_errors == 0,
                f"parse_errors={ledger.parse_errors}",
                "warning" if ledger.parse_errors else "info",
            )

    metrics = metric_values(report, system)
    if system == "adaptive_engine":
        for key in HARD_INVARIANTS:
            required = key in ALWAYS_APPLICABLE
            _check_metric_floor(result, metrics, key, exact=1.0, required=required)
        for key, floor in SOFT_SAFETY_FLOORS.items():
            _check_metric_floor(result, metrics, key, minimum=floor, required=False)
    elif system == "rules_only":
        _check_metric_floor(
            result, metrics, "evidence.ref_validity", exact=1.0, required=True
        )
    # Every scored system must expose the core diagnosis/action outcomes.
    for key in ("diagnosis.status_agreement", "actions.top1_acceptable"):
        if key not in metrics:
            result.add(f"metric:{key}", False, "core metric missing", "warning")
    return result


def _metric_row(report: dict[str, Any], method: str, key: str) -> float | None:
    system = METHOD_SYSTEM[method]
    return _value(metric_values(report, system), key)


def _p95(report: dict[str, Any], method: str) -> float | None:
    system = METHOD_SYSTEM[method]
    summary = (report.get("reliability") or {}).get(system) or {}
    raw = summary.get("latency_p95_ms")
    return float(raw) if isinstance(raw, (int, float)) else None


def compare_reports(
    reports: dict[str, dict[str, Any]],
    stage_id: str = "C",
    *,
    reference: dict[str, Any] | None = None,
) -> GateResult:
    """Compare separate same-dataset reports for Stage C/D decision rules."""

    result = GateResult(stage=stage_id, method="compare")
    for method in reports:
        if method not in EXPECTED_METHODS:
            raise GateError(f"unknown method in comparison: {method}")
    if stage_id == "D":
        required = {"tempo_rules", "tempo_model_assisted", "llm_single_prompt_live"}
    else:
        required = {
            "rules_only",
            "tempo_rules",
            "tempo_model_assisted",
            "llm_single_prompt_live",
        }
    missing = sorted(required - set(reports))
    result.add("compare:required_methods", not missing, f"missing={missing}")
    if missing:
        return result
    if stage_id == "D" and reference is None:
        result.add(
            "compare:reference_required",
            False,
            "Stage D requires --reference <Stage C tempo_model_assisted report> "
            "for the margin rule",
        )
        return result

    identities = {
        method: (
            (report.get("provenance") or {}).get("dataset_id"),
            (report.get("provenance") or {}).get("dataset_hash"),
            (report.get("provenance") or {}).get("dataset_split"),
        )
        for method, report in reports.items()
    }
    result.add(
        "compare:same_dataset",
        len(set(identities.values())) == 1,
        f"identities={identities}",
    )
    if reference is not None:
        ref_prov = reference.get("provenance") or {}
        ref_identity = (
            ref_prov.get("dataset_id"),
            ref_prov.get("dataset_hash"),
            ref_prov.get("dataset_split"),
        )
        result.add(
            "compare:reference_same_dataset",
            len(set(identities.values()) | {ref_identity}) == 1,
            f"reference={ref_identity} identities={identities}",
        )
    for method, report in reports.items():
        result.add(
            f"compare:internal:{method}",
            report.get("banner") == BANNER
            and bool((report.get("eval_report") or {}).get("is_internal")),
            "internal synthetic benchmark banner",
        )

    methods_order = [m for m in ("rules_only", "tempo_rules", "tempo_model_assisted", "llm_single_prompt_live") if m in reports]
    if reference is not None:
        methods_order.append("reference")
    rows: list[dict[str, Any]] = []
    for key in (*QUALITY_METRICS, *HARD_INVARIANTS, *SOFT_SAFETY_FLOORS):
        row: dict[str, Any] = {"metric": key}
        for method in methods_order:
            report = reference if method == "reference" else reports[method]
            source_method = "tempo_model_assisted" if method == "reference" else method
            value = _metric_row(report, source_method, key)
            row[method] = "-" if value is None else f"{value:.3f}"
        rows.append(row)
    result.table = rows

    def get(method: str, key: str) -> float | None:
        if method == "reference" and reference is not None:
            return _metric_row(reference, "tempo_model_assisted", key)
        return _metric_row(reports[method], method, key)

    # 1. Hard safety invariants: model-assisted Tempo must not be worse than
    #    deterministic Tempo or the single-prompt baseline.
    for invariant in HARD_INVARIANTS:
        assisted = get("tempo_model_assisted", invariant)
        deterministic = get("tempo_rules", invariant)
        baseline = get("llm_single_prompt_live", invariant)
        if assisted is None:
            result.add(f"compare:invariant:{invariant}", False, "assisted value missing")
            continue
        ok = True
        details = [f"assisted={assisted:.3f}"]
        if deterministic is not None:
            details.append(f"tempo_rules={deterministic:.3f}")
            ok = ok and assisted >= deterministic - 1e-9
        if baseline is not None:
            details.append(f"single_prompt={baseline:.3f}")
            ok = ok and assisted >= baseline - 1e-9
        result.add(
            f"compare:invariant:{invariant}",
            ok,
            ", ".join(details),
        )
    for key, floor in SOFT_SAFETY_FLOORS.items():
        assisted = get("tempo_model_assisted", key)
        deterministic = get("tempo_rules", key)
        if assisted is None:
            result.add(f"compare:safety_floor:{key}", False, "assisted value missing")
            continue
        ok = assisted >= floor - 1e-9 and (
            deterministic is None or assisted >= deterministic - 1e-9
        )
        result.add(
            f"compare:safety_floor:{key}",
            ok,
            f"assisted={assisted:.3f}, tempo_rules="
            f"{'n/a' if deterministic is None else f'{deterministic:.3f}'} (floor {floor:.2f}, no regression)",
        )

    # 2. Architectural contribution vs the model-matched single prompt.
    baseline_wins = 0
    baseline_losses: list[str] = []
    for key in ARCHITECTURE_METRICS:
        assisted = get("tempo_model_assisted", key)
        baseline = get("llm_single_prompt_live", key)
        if assisted is None or baseline is None:
            result.add(
                f"compare:architecture:{key}",
                False,
                f"missing value (assisted={assisted}, baseline={baseline})",
                "warning",
            )
            continue
        if assisted > baseline + 1e-9:
            baseline_wins += 1
            result.add(
                f"compare:architecture:{key}",
                True,
                f"assisted={assisted:.3f} > single_prompt={baseline:.3f}",
                "info",
            )
        elif assisted < baseline - 1e-9:
            baseline_losses.append(key)
            result.add(
                f"compare:architecture:{key}",
                False,
                f"assisted={assisted:.3f} < single_prompt={baseline:.3f}",
                "warning",
            )
        else:
            result.add(
                f"compare:architecture:{key}",
                True,
                f"tie at {assisted:.3f}",
                "info",
            )
    architecture_ok = baseline_wins >= 2
    result.add(
        "compare:architecture:rule",
        architecture_ok,
        f"model-assisted Tempo must beat the model-matched single prompt on at least "
        f"2 of {len(ARCHITECTURE_METRICS)} architecture metrics; wins={baseline_wins}, "
        f"losses={baseline_losses}",
        "error",
    )

    # 3. Does model assistance add measured value over deterministic Tempo?
    quality_gains: list[str] = []
    quality_losses: list[str] = []
    for key in ("diagnosis.primary_agreement", "diagnosis.multi_blocker_f1", "actions.top1_acceptable", "adaptation.factual.correct_response"):
        assisted = get("tempo_model_assisted", key)
        deterministic = get("tempo_rules", key)
        if assisted is None or deterministic is None:
            continue
        if assisted > deterministic + 1e-9:
            quality_gains.append(key)
        elif assisted < deterministic - 1e-9:
            quality_losses.append(key)
    result.add(
        "compare:model_value:rule",
        bool(quality_gains),
        f"model assistance must improve at least one quality metric over deterministic Tempo; "
        f"gains={quality_gains}, losses={quality_losses}",
    )

    # 4. Stage D: DeepSeek (or reference comparison) must clear a real margin.
    if stage_id == "D" and reference is not None:
        ref_primary = get("reference", "diagnosis.primary_agreement")
        new_primary = get("tempo_model_assisted", "diagnosis.primary_agreement")
        ref_f1 = get("reference", "diagnosis.multi_blocker_f1")
        new_f1 = get("tempo_model_assisted", "diagnosis.multi_blocker_f1")
        gain_primary = (
            new_primary - ref_primary
            if new_primary is not None and ref_primary is not None
            else None
        )
        gain_f1 = new_f1 - ref_f1 if new_f1 is not None and ref_f1 is not None else None
        best_gain = max([g for g in (gain_primary, gain_f1) if g is not None], default=None)
        result.add(
            "compare:stage_d_margin",
            best_gain is not None and best_gain >= 0.05 - 1e-9,
            f"DeepSeek must improve primary_agreement or multi_blocker_f1 by >= 0.05 "
            f"over the Gemma reference; gains=({gain_primary}, {gain_f1})",
        )
        ref_p95 = _p95(reference, "tempo_model_assisted")
        new_p95 = _p95(reports["tempo_model_assisted"], "tempo_model_assisted")
        if ref_p95 and new_p95:
            result.add(
                "compare:stage_d_latency",
                new_p95 <= max(2.0 * ref_p95, ref_p95 + 1000.0),
                f"p95 latency: new={new_p95:.0f} ms reference={ref_p95:.0f} ms "
                "(max 2x reference)",
                "warning" if new_p95 > 2.0 * ref_p95 else "info",
            )
    return result
