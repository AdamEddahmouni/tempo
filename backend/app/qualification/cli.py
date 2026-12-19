"""CLI for W7 integrated qualification preparation.

All commands are offline except ``dev_runner`` when explicitly authorized.
No command in this module calls a provider.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from app.qualification.catalog import (
    STAGES,
    all_stage_estimates,
    planned_w7_ceiling_credits,
    stage_estimate,
)
from app.qualification.gate import (
    GateError,
    compare_reports,
    evaluate_report,
    load_report,
)
from app.qualification.ledger import read_ledger, render_markdown
from app.qualification.preflight import run_preflight


def _parse_ts(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


# ---------------------------------------------------------------------------
# estimate
# ---------------------------------------------------------------------------


def cmd_estimate(args: argparse.Namespace) -> int:
    if args.stage:
        payload: Any = stage_estimate(args.stage)
        estimates = [payload]
    else:
        estimates = all_stage_estimates()
    if args.json:
        _print_json(estimates if not args.stage else estimates[0])
        return 0
    print("# W7 Integrated Qualification Estimates (ESTIMATES ONLY - NOT QUOTES)")
    print(
        "Prices: credits per 1M tokens, treated 1:1 with USD platform usage. "
        "Authoritative spend = Adaption usage ledger.\n"
    )
    for item in estimates:
        print(
            f"Stage {item['stage']}: {item['title']}\n"
            f"  corpus={item['corpus']} ({item['dataset_id']}), "
            f"scenarios={item['scenarios']}, stages={item['stages']}, "
            f"model decision cycles={item['llm_cycles']}, "
            f"w7_executes={item['w7_executes']}\n"
            f"  role models={item['role_models']}\n"
            f"  live calls={item['live_calls']}, "
            f"estimated=${item['estimated_live_cost_usd']:.6f}, "
            f"conservative(+50%)=${item['conservative_live_cost_usd']:.6f}, "
            f"worst-case(ceiling x4)=${item['worst_case_live_cost_usd']:.6f}, "
            f"hard cap=${item['cap_credits']:.2f}"
        )
        for condition in item["conditions"]:
            print(
                f"    - {condition['condition']}: calls={condition['calls']}, "
                f"estimated=${condition['estimated_cost_usd']:.6f}, "
                f"worst-case=${condition['worst_case_cost_usd']:.6f}"
            )
        print()
    print(f"Planned W7 hard caps (stages A-D): {planned_w7_ceiling_credits():.2f} credits")
    print("Stage E is W4-owned and requires separate authorization.")
    return 0


# ---------------------------------------------------------------------------
# preflight
# ---------------------------------------------------------------------------


def cmd_preflight(args: argparse.Namespace) -> int:
    result = run_preflight(
        args.stage,
        args.method,
        environ=None,
        qual_backend=args.qual_backend,
        data_root=args.data_root,
        balance_credits=args.balance_credits,
        phase_cap=args.phase_cap,
        authorize_live=args.authorize_live,
        approval_id=args.approval_id or "",
        expect_commit=args.expect_commit,
        allow_dirty=args.allow_dirty,
    )
    if args.json:
        _print_json(result.to_dict())
    else:
        print(result.render())
    return 0 if result.ok else 1


# ---------------------------------------------------------------------------
# ledger
# ---------------------------------------------------------------------------


def cmd_ledger(args: argparse.Namespace) -> int:
    summary = read_ledger(
        args.ledger,
        since=_parse_ts(args.since),
        until=_parse_ts(args.until),
    )
    ok = True
    problems: list[str] = []
    if args.cap is not None:
        ok, problems = summary.cap_check(args.cap)
    payload = summary.to_dict()
    if args.cap is not None:
        payload["cap_credits"] = args.cap
        payload["cap_ok"] = ok
        payload["cap_problems"] = problems
    if args.json:
        _print_json(payload)
    else:
        print(render_markdown(summary))
        if args.cap is not None:
            print(
                f"Cap check: {'PASS' if ok else 'FAIL'} (cap ${args.cap:.2f})"
                + (f" problems={problems}" if problems else "")
            )
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# gate
# ---------------------------------------------------------------------------


def _load_manifest(path: str | None) -> dict[str, Any] | None:
    if not path:
        return None
    return json.loads(Path(path).read_text(encoding="utf-8"))


def cmd_gate(args: argparse.Namespace) -> int:
    try:
        report = load_report(args.report)
        manifest = _load_manifest(args.manifest)
        ledger = None
        if args.ledger:
            ledger = read_ledger(args.ledger, since=_parse_ts(args.ledger_since))
        result = evaluate_report(
            report,
            args.stage,
            args.method,
            manifest=manifest,
            ledger=ledger,
        )
    except (GateError, OSError, json.JSONDecodeError) as exc:
        print(f"gate error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        _print_json(result.to_dict())
    else:
        print(result.render())
    return 0 if result.ok else 1


def cmd_compare(args: argparse.Namespace) -> int:
    reports: dict[str, dict[str, Any]] = {}
    try:
        for item in args.report:
            if "=" not in item:
                print(f"--report must be METHOD=PATH (got {item!r})", file=sys.stderr)
                return 2
            method, _, path = item.partition("=")
            reports[method.strip()] = load_report(path.strip())
        reference = load_report(args.reference) if args.reference else None
        result = compare_reports(reports, args.stage, reference=reference)
    except (GateError, OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"compare error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        _print_json(result.to_dict())
    else:
        print(result.render())
    return 0 if result.ok else 1


# ---------------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.qualification.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    estimate = sub.add_parser("estimate", help="show stage call counts and cost estimates")
    estimate.add_argument("--stage", choices=sorted(STAGES), default=None)
    estimate.add_argument("--json", action="store_true")
    estimate.set_defaults(func=cmd_estimate)

    preflight = sub.add_parser("preflight", help="refuse unsafe or unconfigured runs")
    preflight.add_argument("--stage", required=True, choices=sorted(STAGES))
    preflight.add_argument("--method", required=True)
    preflight.add_argument("--qual-backend", default=None)
    preflight.add_argument("--data-root", default=None)
    preflight.add_argument("--balance-credits", type=float, default=None)
    preflight.add_argument("--phase-cap", type=float, default=None)
    preflight.add_argument("--authorize-live", action="store_true")
    preflight.add_argument("--approval-id", default="")
    preflight.add_argument("--expect-commit", default=None)
    preflight.add_argument("--allow-dirty", action="store_true")
    preflight.add_argument("--json", action="store_true")
    preflight.set_defaults(func=cmd_preflight)

    ledger = sub.add_parser("ledger", help="audit usage.jsonl and check a cap")
    ledger.add_argument("--ledger", required=True)
    ledger.add_argument("--cap", type=float, default=None)
    ledger.add_argument("--since", default=None)
    ledger.add_argument("--until", default=None)
    ledger.add_argument("--json", action="store_true")
    ledger.set_defaults(func=cmd_ledger)

    gate = sub.add_parser("gate", help="evaluate one W4 report against acceptance criteria")
    gate.add_argument("--report", required=True)
    gate.add_argument("--stage", required=True, choices=sorted(STAGES))
    gate.add_argument("--method", required=True)
    gate.add_argument("--manifest", default=None)
    gate.add_argument("--ledger", default=None)
    gate.add_argument("--ledger-since", default=None)
    gate.add_argument("--json", action="store_true")
    gate.set_defaults(func=cmd_gate)

    compare = sub.add_parser("compare", help="compare separate same-dataset reports")
    compare.add_argument("--stage", default="C", choices=["C", "D"])
    compare.add_argument("--report", action="append", required=True, help="METHOD=PATH")
    compare.add_argument("--reference", default=None, help="Stage C report for Stage D")
    compare.add_argument("--json", action="store_true")
    compare.set_defaults(func=cmd_compare)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
