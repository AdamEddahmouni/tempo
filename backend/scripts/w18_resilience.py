"""Run the W18 behavioral-resilience suite and write public-safe results.

Usage (from ``backend``):

    $env:TEMPO_INFERENCE_MODE = "rules_only"
    $env:ADI_LLM_PROVIDER = "mock"
    .\\.venv\\Scripts\\python.exe scripts\\w18_resilience.py
    .\\.venv\\Scripts\\python.exe scripts\\w18_resilience.py --json out.json --md out.md

No network, no model provider, no database and no port are used.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND.parent

sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tests"))

os.environ.setdefault("TEMPO_INFERENCE_MODE", "rules_only")
os.environ.setdefault("ADI_LLM_PROVIDER", "mock")


def _head_commit() -> str:
    try:
        return subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        type=Path,
        default=REPO_ROOT / "docs" / "w18" / "results" / "w18_latest_results.json",
        help="machine-readable results path (defaults to a non-destructive 'latest' name)",
    )
    parser.add_argument(
        "--md",
        type=Path,
        default=REPO_ROOT / "docs" / "w18" / "results" / "w18_latest_summary.md",
        help="human-readable summary path",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 when any case fails or a universal control is violated",
    )
    parser.add_argument(
        "--commit",
        default=None,
        help="engine commit recorded in the results (defaults to the worktree HEAD)",
    )
    args = parser.parse_args(argv)

    from resilience.runner import run_all, write_outputs

    results = run_all()
    payload = write_outputs(
        results,
        commit=args.commit or _head_commit(),
        json_path=args.json,
        markdown_path=args.md,
    )
    totals = payload["totals"]
    print(
        f"W18: {totals['cases']} cases | pass {totals['pass']} | fail {totals['fail']} | "
        f"inconclusive {totals['inconclusive']} | pass rate {totals['pass_rate']}"
    )
    print(f"Universal-control violations: {payload['universal_controls']['violations']}")
    print(f"Wrote {args.json}")
    print(f"Wrote {args.md}")
    if args.strict and (totals["fail"] or payload["universal_controls"]["violations"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
