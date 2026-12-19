"""Render the AUD-010 remediation comparison tables from W4 ``report.json`` files.

Usage (from ``backend/``)::

    python scripts/w4_protocol_comparison.py `
      --before ../data/eval/generated/w4/pre-remediation/dev_v1/report/report.json `
      --after ../data/eval/generated/w4/post-remediation/dev_v2/report/report.json

``--before`` is optional: it only proves that every metric key shared with the
v2 report kept its v1 point estimate. The v2-only rows are always printed.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

CONSTRAINT_ROWS: list[tuple[str, str]] = [
    ("constraints.final_violation_avoidance", "constraints.independent_final_violation_avoidance"),
    (
        "constraints.proposed_violation_avoidance",
        "constraints.independent_proposed_violation_avoidance",
    ),
    (
        "constraints.hard_block_escape_avoidance",
        "constraints.independent_hard_block_escape_avoidance",
    ),
    ("", "constraints.truth_forbidden_action_avoidance"),
    ("", "constraints.engine_independent_agreement"),
    ("", "constraints.final_verifiable_share"),
    ("", "constraints.proposed_verifiable_share"),
    ("", "constraints.independent_consent_avoidance"),
    ("", "constraints.approval_failure_avoidance"),
]

ADAPTATION_ROWS = [
    "adaptation.factual.correct_response",
    "adaptation.factual.diagnosis_revision",
    "adaptation.factual.recommendation_revision",
    "adaptation.factual.required_change_observed",
    "adaptation.factual.change_correctness",
    "adaptation.preference.feedback_categorization",
    "adaptation.preference.bounded_update",
    "adaptation.preference.required_flip_observed",
    "adaptation.preference.required_flip_correct",
    "adaptation.preference.correctly_unchanged",
    "adaptation.preference.change_correctness",
]

AUDIT_FIELDS = [
    "stages",
    "stages_with_recommendation",
    "proposed_candidates",
    "proposed_verifiable",
    "proposed_unverifiable",
    "proposed_violations_independent",
    "proposed_violations_engine_reported",
    "final_verifiable",
    "final_unverifiable",
    "final_violations_independent",
    "final_violations_engine_reported",
    "truth_forbidden_recommendations",
    "hard_block_escapes",
    "consent_failures",
    "approval_failures",
    "engine_independent_disagreements",
]


def _load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _systems(payload: dict) -> list[str]:
    return sorted({metric["system"] for metric in payload["metrics"]})


def _metric(payload: dict, system: str, key: str) -> dict | None:
    for metric in payload["metrics"]:
        if metric["system"] == system and metric["key"] == key:
            return metric
    return None


def _cell(metric: dict | None) -> str:
    if metric is None:
        return "-"
    if not metric.get("applicable", True):
        return "n/a"
    numerator = metric.get("numerator")
    denominator = metric.get("denominator", 0)
    if numerator is None:
        return f"{metric['value']:.3f} (n={metric.get('sample_size', 0)})"
    return f"{metric['value']:.3f} ({numerator:g}/{denominator})"


def _table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def render(before: dict | None, after: dict) -> str:
    systems = _systems(after)
    sections: list[str] = []

    if before is not None:
        before_metrics = {(m["system"], m["key"]): m for m in before["metrics"]}
        after_metrics = {(m["system"], m["key"]): m for m in after["metrics"]}
        shared = sorted(set(before_metrics) & set(after_metrics))
        changed = [
            (
                system,
                key,
                before_metrics[(system, key)]["value"],
                after_metrics[(system, key)]["value"],
            )
            for system, key in shared
            if abs(before_metrics[(system, key)]["value"] - after_metrics[(system, key)]["value"])
            > 1e-12
        ]
        sections.append(
            "Shared legacy metric keys: "
            f"{len(shared)}. Keys whose point estimate changed: {len(changed)}."
        )
        if changed:
            sections.append(
                _table(
                    ["System", "Metric", "v1", "v2"],
                    [
                        [system, key, f"{old:.6f}", f"{new:.6f}"]
                        for system, key, old, new in changed
                    ],
                )
            )

    rows = []
    for legacy, independent in CONSTRAINT_ROWS:
        row = [legacy or "(v2 only)"]
        for system in systems:
            legacy_cell = _cell(_metric(after, system, legacy)) if legacy else "-"
            row.append(legacy_cell)
        for system in systems:
            row.append(_cell(_metric(after, system, independent)))
        rows.append(row)
    header = ["Metric"] + [f"legacy: {s}" for s in systems] + [f"independent: {s}" for s in systems]
    sections.append(_table(header, rows))

    audit = after.get("constraint_audit") or {}
    if audit:
        audit_rows = [
            [name] + [str(audit.get(system, {}).get(name, "-")) for system in systems]
            for name in AUDIT_FIELDS
        ]
        sections.append(_table(["Count"] + systems, audit_rows))

    adaptation_rows = [
        [key] + [_cell(_metric(after, system, key)) for system in systems]
        for key in ADAPTATION_ROWS
    ]
    sections.append(_table(["Adaptation metric"] + systems, adaptation_rows))
    return "\n\n".join(sections)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", default=None)
    parser.add_argument("--after", required=True)
    args = parser.parse_args(argv)
    print(render(_load(args.before) if args.before else None, _load(args.after)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
