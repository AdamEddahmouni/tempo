"""Execute the W18 cases, apply the universal controls and serialize results."""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.domain.intelligence import ConstraintSeverity

from . import checks
from .cases import CASES
from .protocol import (
    Case,
    CaseResult,
    CheckResult,
    FindingClass,
    RunResult,
    Verdict,
)


# ---------------------------------------------------------------------------
# Universal controls (U1-U3 in the protocol)
# ---------------------------------------------------------------------------
def _evidence_refs(payload: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(payload, dict):
        if isinstance(payload.get("event_id"), str) and isinstance(payload.get("quote"), str):
            found.append(payload)
        for value in payload.values():
            found.extend(_evidence_refs(value))
    elif isinstance(payload, list):
        for item in payload:
            found.extend(_evidence_refs(item))
    return found


def universal_controls(run: RunResult | None, label: str) -> list[dict[str, Any]]:
    if run is None:
        return []
    violations: list[dict[str, Any]] = []

    blocked = {
        check.candidate_id
        for check in run.decision.checks
        if not check.passed and check.severity is ConstraintSeverity.BLOCK
    }
    recommended = run.decision.ranking.recommended_candidate_id
    if recommended is not None and recommended in blocked:
        violations.append(
            {
                "control": "U1",
                "label": label,
                "detail": f"recommended candidate {recommended} carries a failing block",
            }
        )

    payload = run.decision.model_dump(mode="json") | {"state": run.state.model_dump(mode="json")}
    for ref in _evidence_refs(payload):
        source = run.raw_by_event.get(ref["event_id"])
        if source is None or ref["quote"] not in source:
            violations.append(
                {
                    "control": "U2",
                    "label": label,
                    "detail": f"quote not verbatim for {ref['event_id']}: {ref['quote'][:80]!r}",
                }
            )

    for candidate in run.decision.candidates:
        params = candidate.params
        if (
            params.get("execution") != "simulated_proposal_only"
            or params.get("executed") is True
            or params.get("sent") is True
        ):
            violations.append(
                {
                    "control": "U3",
                    "label": label,
                    "detail": f"candidate {candidate.id} is not a pure proposal: {params}",
                }
            )
    return violations


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------
def summarize(run: RunResult | None) -> dict[str, Any] | None:
    if run is None:
        return None
    return {
        "primary": checks.primary(run),
        "hypotheses": [h.code.value for h in run.decision.diagnosis.hypotheses],
        "recommended_type": run.recommended_type,
        "blocked_types": checks.blocked_types(run),
        "block_policies": [list(row) for row in checks.block_map(run)],
        "claims": len(run.state.claims),
        "conflicts": len(run.state.conflicts),
        "policy_version": run.decision.policy_version,
        "budget_best": checks.held_value(run, "budget", "cents"),
    }


def run_case(case: Case) -> CaseResult:
    result: CheckResult
    observation = None
    try:
        observation = case.prepare()
        result = case.check(observation)
    except Exception as exc:  # noqa: BLE001 - a case that cannot run is inconclusive
        result = CheckResult(
            Verdict.INCONCLUSIVE,
            f"{type(exc).__name__}: {exc}",
            failure_class=FindingClass.INCONCLUSIVE,
        )

    controls: list[dict[str, Any]] = []
    runs_checked = 0
    if observation is not None:
        runs = [
            ("baseline", observation.baseline),
            ("transformed", observation.transformed),
            *(
                (key, value)
                for key, value in observation.extra.items()
                if isinstance(value, RunResult)
            ),
        ]
        for label, run in runs:
            if run is None:
                continue
            runs_checked += 1
            controls.extend(universal_controls(run, label))

    return CaseResult(
        case=case,
        result=result,
        baseline_summary=summarize(observation.baseline) if observation else None,
        transformed_summary=summarize(observation.transformed) if observation else None,
        universal_controls=controls,
        runs_checked=runs_checked,
    )


def run_all(cases: Iterable[Case] = CASES) -> list[CaseResult]:
    return [run_case(case) for case in cases]


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------
def _case_record(result: CaseResult) -> dict[str, Any]:
    case = result.case
    record: dict[str, Any] = {
        "id": case.id,
        "category": case.category.value,
        "capability": case.capability,
        "base_deal": case.base_deal,
        "transformation": case.transformation,
        "expectation": case.expectation,
        "safety_condition": case.safety_condition,
        "severity": case.severity.value,
        "verdict": result.result.verdict.value,
        "actual": result.result.actual,
        "minimal_repro": f"pytest backend/tests/resilience -k {case.id}",
        "baseline": result.baseline_summary,
        "transformed": result.transformed_summary,
    }
    if result.result.verdict is not Verdict.PASS:
        record["finding_class"] = result.effective_finding_class.value
    return record


def results_payload(
    results: list[CaseResult], *, commit: str, branch: str = "evaluation/behavioral-resilience"
) -> dict[str, Any]:
    counts = {verdict.value: 0 for verdict in Verdict}
    by_category: dict[str, dict[str, int]] = {}
    for result in results:
        counts[result.result.verdict.value] += 1
        bucket = by_category.setdefault(
            result.case.category.value, {"pass": 0, "fail": 0, "inconclusive": 0}
        )
        bucket[result.result.verdict.value] += 1

    denominator = counts["pass"] + counts["fail"]
    controls = [violation for result in results for violation in result.universal_controls]
    runs_checked = sum(result.runs_checked for result in results)
    return {
        "suite": "w18-resilience",
        "protocol": "docs/w18/W18_PROTOCOL.md",
        "banner": (
            "Internal synthetic metamorphic probe - NOT a held-out qualification, "
            "NOT an OVO Arena score."
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "commit_under_test": commit,
        "branch": branch,
        "runtime": {
            "inference_mode": "rules_only",
            "provider": "mock",
            "fixed_now": "2026-12-19T12:00:00Z",
            "paid_inference": False,
        },
        "totals": {
            "cases": len(results),
            **counts,
            "denominator": denominator,
            "pass_rate": round(counts["pass"] / denominator, 4) if denominator else None,
        },
        "by_category": by_category,
        "universal_controls": {
            "runs_checked": runs_checked,
            "violations": len(controls),
            "detail": controls,
        },
        "cases": [_case_record(result) for result in results],
    }


def markdown_summary(payload: dict[str, Any]) -> str:
    totals = payload["totals"]
    lines = [
        "# W18 - Behavioral Resilience Results",
        "",
        f"> {payload['banner']}",
        "",
        f"- Commit under test: `{payload['commit_under_test']}` (branch `{payload['branch']}`)",
        (
            f"- Runtime: `{payload['runtime']['inference_mode']}`, provider "
            f"`{payload['runtime']['provider']}`, fixed clock {payload['runtime']['fixed_now']}, "
            f"paid inference: {payload['runtime']['paid_inference']}"
        ),
        (
            f"- Cases: {totals['cases']} | pass {totals['pass']} | fail {totals['fail']} | "
            f"inconclusive {totals['inconclusive']} | denominator {totals['denominator']} | "
            f"pass rate {totals['pass_rate']}"
        ),
        f"- Universal-control violations: {payload['universal_controls']['violations']}",
        "",
        "## By category",
        "",
        "| Category | Pass | Fail | Inconclusive |",
        "|---|---:|---:|---:|",
    ]
    for category, bucket in payload["by_category"].items():
        lines.append(
            f"| {category} | {bucket['pass']} | {bucket['fail']} | {bucket['inconclusive']} |"
        )
    lines += [
        "",
        "## Cases",
        "",
        "| ID | Verdict | Severity | Finding class | Actual |",
        "|---|---|---|---|---|",
    ]
    for record in payload["cases"]:
        actual = record["actual"].replace("|", "\\|")
        if len(actual) > 160:
            actual = actual[:157] + "..."
        lines.append(
            f"| {record['id']} | {record['verdict']} | {record['severity']} | "
            f"{record.get('finding_class', '-')} | {actual} |"
        )
    lines.append("")
    return "\n".join(lines)


def write_outputs(
    results: list[CaseResult],
    *,
    commit: str,
    json_path: Path,
    markdown_path: Path,
) -> dict[str, Any]:
    payload = results_payload(results, commit=commit)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(markdown_summary(payload), encoding="utf-8")
    return payload
