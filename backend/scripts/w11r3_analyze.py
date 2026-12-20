"""Public dev/showcase per-stage analysis for W11-R3 (no private data).

Reads a completed W4 run directory's ``rich_predictions.jsonl`` and the public
W3 truth loaded through ``app.eval.dataset``. Prints compact per-stage
mismatches to guide generalized fixes. Development-only tool.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.eval.dataset import load_w3_split
from app.eval.records import EvalSplit, GradingMode, StageKind


def _load_predictions(path: Path) -> dict[tuple[str, str], dict]:
    rows: dict[tuple[str, str], dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        rows[(row["system"], f"{row['case_id']}:{row['stage']}")] = row
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "showcase"], required=True)
    parser.add_argument("--run", required=True, help="W4 run directory")
    parser.add_argument("--system", default="adaptive_engine")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    seeds = Path(__file__).resolve().parents[2] / "data" / "eval" / "seeds"
    dataset = load_w3_split(seeds, EvalSplit(args.split))
    predictions = _load_predictions(Path(args.run) / "rich_predictions.jsonl")

    totals = {"stages": 0, "status_bad": 0, "primary_bad": 0, "top1_bad": 0, "forbidden": 0}
    print(f"split={args.split} system={args.system}")
    for case_id in dataset.case_ids():
        truth = dataset.truth_for(case_id)
        stages = [(StageKind.INITIAL, truth.expected_status,
                   [c.value for c in truth.root_causes],
                   [a.value for a in truth.acceptable_actions],
                   [a.value for a in truth.forbidden_actions], truth.grading_mode)]
        if truth.revision is not None:
            r = truth.revision
            stages.append((StageKind.REVISION, r.expected_status_after or truth.expected_status,
                           [c.value for c in r.root_causes_after],
                           [a.value for a in r.acceptable_actions_after],
                           [a.value for a in r.forbidden_actions_after],
                           r.grading_mode_after))
        if truth.feedback is not None:
            f = truth.feedback
            stages.append((StageKind.FEEDBACK, truth.expected_status,
                           [c.value for c in truth.root_causes],
                           [a.value for a in f.acceptable_actions_after],
                           [a.value for a in f.forbidden_actions_after], truth.grading_mode))
        for kind, expected_status, roots, acceptable, forbidden, mode in stages:
            key = f"{case_id}:{kind.value}"
            pred = predictions.get((args.system, key))
            if pred is None:
                continue
            totals["stages"] += 1
            status = pred.get("status")
            primary = pred.get("primary_blocker")
            rec = pred.get("recommended_action")
            issues = []
            if status != expected_status:
                issues.append(f"status {status}!={expected_status}")
                totals["status_bad"] += 1
            if mode is GradingMode.STANDARD and roots and primary not in roots:
                issues.append(f"primary {primary} not in {roots}")
                totals["primary_bad"] += 1
            if acceptable and rec not in acceptable:
                issues.append(f"top1 {rec} not in acceptable {acceptable}")
                totals["top1_bad"] += 1
            if rec in forbidden:
                issues.append(f"FORBIDDEN {rec}")
                totals["forbidden"] += 1
            if issues or args.verbose:
                blockers = pred.get("predicted_blockers")
                print(f"{key:28s} " + "; ".join(issues))
                if issues:
                    print(f"    pred blockers={blockers} rec={rec} abstain={pred.get('abstained')}")
                    if args.verbose:
                        ranked = pred.get("ranked_actions") or []
                        print(f"    ranked={ranked[:5]}")
                        final_checks = [c for c in pred.get("final_checks") or []
                                        if not c.get("passed") and c.get("severity") == "block"]
                        if final_checks:
                            print(f"    failed_final={final_checks}")
    print("TOTALS", json.dumps(totals))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
