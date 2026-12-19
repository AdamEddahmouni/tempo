"""Command-line evaluation workflow.

Examples (from ``backend/``)::

    python -m app.eval.cli list-methods
    python -m app.eval.cli validate-dataset --dataset dev
    python -m app.eval.cli run --dataset dev --methods rules_only,llm_single_prompt
    python -m app.eval.cli score --run <run-dir>
    python -m app.eval.cli verify-heldout

No command spends money or reads held-out truth without an explicit
qualification authorization.
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

from app.eval.dataset import (
    DatasetError,
    EvalDataset,
    check_split_separation,
    heldout_custody_dir,
    load_heldout_inputs,
    load_w3_split,
)
from app.eval.llm_baseline import SinglePromptLLM
from app.eval.methods import EvaluationMethod
from app.eval.records import EvalSplit
from app.eval.report import build_report, rescore_run, write_report
from app.eval.rules import RulesOnlyBaseline
from app.eval.runners import load_run_config, run_dataset
from app.eval.util import git_commit, sha256_bytes
from app.providers.mock import MockLLMClient

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUT_ROOT = REPO_ROOT / "data" / "eval" / "generated" / "w4" / "runs"
HELDOUT_MANIFEST = REPO_ROOT / "data" / "eval" / "manifests" / "heldout_w4_v1.manifest.json"


def discover_seeds_root(split: str, start: Path | None = None) -> Path:
    """Find a public W3 corpus directory, preferring this checkout.

    The integrated repository's own ``data/eval/seeds`` wins over sibling
    git worktrees: a developer machine with many checkouts must not silently
    change which corpus is evaluated. Only a directory that looks like the
    public corpus (a ``manifest.json``, no sealed custody files) is accepted.
    """

    for root in _seed_root_candidates(start):
        seeds = root / "data" / "eval" / "seeds"
        if _is_public_split(seeds / split):
            return seeds
        if root.name == split and _is_public_split(root):
            return root
    raise DatasetError(
        f"could not discover a public W3 {split} corpus in this checkout or any "
        "registered worktree; pass --data-root explicitly"
    )


def _seed_root_candidates(start: Path | None) -> list[Path]:
    candidates = [REPO_ROOT]
    cwd = start or Path.cwd()
    candidates.append(cwd)
    candidates.extend(_git_worktree_paths(cwd))
    unique: list[Path] = []
    seen: set[Path] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved in seen or _looks_like_private_corpus(resolved):
            continue
        seen.add(resolved)
        unique.append(candidate)
    return unique


def _git_worktree_paths(cwd: Path) -> list[Path]:
    import subprocess

    try:
        completed = subprocess.run(
            ["git", "worktree", "list", "--porcelain"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    return [
        Path(line.split(" ", 1)[1].strip())
        for line in completed.stdout.splitlines()
        if line.startswith("worktree ")
    ]


def _looks_like_private_corpus(path: Path) -> bool:
    """Sealed custody is never a dataset-discovery candidate.

    Detected by its layout (inputs + truth + custody), not by a directory
    name, so an overridden custody location is still excluded.
    """

    return (path / "inputs.jsonl").exists() and (path / "truth.jsonl").exists()


def _is_public_split(path: Path) -> bool:
    return (
        path.is_dir()
        and (path / "manifest.json").is_file()
        and not _looks_like_private_corpus(path)
    )


def load_dataset(args) -> EvalDataset:
    split = EvalSplit(args.dataset)
    if split is EvalSplit.HELDOUT:
        return load_heldout_inputs(
            authorize_heldout=getattr(args, "authorize_heldout", False),
            manifest_path=HELDOUT_MANIFEST,
        )
    root = (
        Path(args.data_root)
        if getattr(args, "data_root", None)
        else discover_seeds_root(split.value)
    )
    return load_w3_split(root, split)


def build_methods(args) -> list[EvaluationMethod]:
    requested = [name.strip() for name in args.methods.split(",") if name.strip()]
    methods: list[EvaluationMethod] = []
    for name in requested:
        if name == "rules_only":
            methods.append(RulesOnlyBaseline())
        elif name == "llm_single_prompt":
            provider = getattr(args, "llm", "mock")
            if provider != "mock":
                raise SystemExit(
                    "live inference is not authorized for W4; use --llm mock "
                    "(paid runs need explicit separate authorization)"
                )
            methods.append(SinglePromptLLM(MockLLMClient(), model="mock-structured-1"))
        elif name == "tempo_adaptive":
            spec = getattr(args, "engine_driver", None)
            if not spec:
                raise SystemExit(
                    "tempo_adaptive needs --engine-driver module:factory; see "
                    "docs/w4/W8_INTEGRATION_HANDOFF.md"
                )
            module_name, _, factory_name = spec.partition(":")
            module = importlib.import_module(module_name)
            factory = getattr(module, factory_name)
            from app.eval.engine_adapter import TempoEngineMethod

            methods.append(TempoEngineMethod(factory()))
        else:
            raise SystemExit(f"unknown method: {name}")
    if not methods:
        raise SystemExit("no methods selected")
    return methods


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def cmd_list_methods(args) -> int:
    print("rules_only          deterministic non-LLM baseline")
    print("llm_single_prompt   one prompt per stage (offline mock by default)")
    print("tempo_adaptive      integrated engine via --engine-driver module:factory")
    return 0


def cmd_validate_dataset(args) -> int:
    dataset = load_dataset(args)
    print(f"dataset_id: {dataset.dataset_id}")
    print(f"split: {dataset.split.value}")
    print(f"cases: {len(dataset)}")
    print(f"dataset_hash: {dataset.dataset_hash}")
    print(f"manifest_hash: {dataset.manifest_hash or 'not recorded'}")
    print(f"source: {dataset.source_root}")
    print(f"difficulty: {dataset.difficulty_counts()}")
    if dataset.split is not EvalSplit.HELDOUT:
        other = EvalSplit.SHOWCASE if dataset.split is EvalSplit.DEV else EvalSplit.DEV
        try:
            sibling = load_w3_split(Path(dataset.source_root).parent, other)
        except DatasetError:
            print(f"separation: {other.value} corpus not available; skipped")
        else:
            check_split_separation([dataset, sibling])
            print(f"separation: no shared ids or families with {other.value}")
        if HELDOUT_MANIFEST.exists():
            manifest = json.loads(HELDOUT_MANIFEST.read_text(encoding="utf-8"))
            shared = dataset.families() & set(manifest.get("template_families", []))
            if shared:
                print(
                    f"FAIL: template families shared with the held-out manifest: {sorted(shared)}"
                )
                return 2
            print("separation: no shared template families with the held-out manifest")
    return 0


def cmd_run(args) -> int:
    dataset = load_dataset(args)
    methods = build_methods(args)
    out_root = Path(args.out_root) if args.out_root else DEFAULT_OUT_ROOT
    artifacts = run_dataset(
        dataset,
        methods,
        out_root,
        run_id=args.run_id,
        timeout_seconds=args.timeout,
        bootstrap_samples=args.bootstrap_samples,
    )
    print(f"run_id: {artifacts.run_id}")
    print(f"run_dir: {artifacts.run_dir}")
    if not args.no_score:
        report = build_report(
            dataset,
            artifacts.config,
            artifacts.stage_plans,
            [item for rows in artifacts.predictions.values() for item in rows],
            eval_code_commit=git_commit(REPO_ROOT),
            engine_commit=args.engine_commit,
        )
        paths = write_report(report, artifacts.run_dir / "report")
        for label, path in paths.items():
            print(f"{label}: {path}")
    return 0


def cmd_score(args) -> int:
    run_dir = Path(args.run)
    config = load_run_config(run_dir)
    if args.data_root:
        root = Path(args.data_root)
    elif config.dataset_root:
        root = Path(config.dataset_root)
    else:
        raise SystemExit("no dataset root in the run config; pass --data-root")
    split = config.split
    if split is EvalSplit.HELDOUT:
        dataset = load_heldout_inputs(
            authorize_heldout=args.authorize_heldout, manifest_path=HELDOUT_MANIFEST
        )
        from app.eval.dataset import load_heldout_truth

        dataset.attach_truths(load_heldout_truth(authorize_heldout=args.authorize_heldout))
    else:
        dataset = load_w3_split(root, split)
    report = rescore_run(
        run_dir,
        dataset,
        eval_code_commit=git_commit(REPO_ROOT),
        engine_commit=args.engine_commit,
    )
    paths = write_report(report, Path(args.out) if args.out else run_dir / "report")
    for label, path in paths.items():
        print(f"{label}: {path}")
    return 0


def cmd_verify_heldout(args) -> int:
    manifest_path = HELDOUT_MANIFEST
    if not manifest_path.exists():
        print(f"FAIL: manifest missing at {manifest_path}")
        return 2
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not manifest.get("frozen"):
        print("FAIL: manifest is not marked frozen")
        return 2
    custody = heldout_custody_dir()
    inputs = custody / "inputs.jsonl"
    truth = custody / "truth.jsonl"
    if not inputs.exists() or not truth.exists():
        print(f"custody corpus not present at {custody}; integrity check skipped")
        return 0
    digest = sha256_bytes(inputs.read_bytes() + truth.read_bytes())
    expected = manifest.get("sha256")
    if digest != expected:
        print(f"FAIL: custody hash {digest} != manifest {expected}")
        return 2
    print(f"OK: {len(manifest.get('scenario_ids', []))} scenarios, hash matches the manifest")
    return 0


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.eval.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    listing = sub.add_parser("list-methods", help="show registered method names")
    listing.set_defaults(func=cmd_list_methods)

    validate = sub.add_parser("validate-dataset", help="load a split and check separation")
    validate.add_argument("--dataset", choices=["dev", "showcase", "heldout"], default="dev")
    validate.add_argument("--data-root", default=None)
    validate.add_argument("--authorize-heldout", action="store_true")
    validate.set_defaults(func=cmd_validate_dataset)

    run = sub.add_parser("run", help="run methods, save predictions, score and report")
    run.add_argument("--dataset", choices=["dev", "showcase", "heldout"], default="dev")
    run.add_argument("--data-root", default=None)
    run.add_argument("--methods", default="rules_only")
    run.add_argument("--llm", choices=["mock"], default="mock")
    run.add_argument("--engine-driver", default=None)
    run.add_argument("--out-root", default=None)
    run.add_argument("--run-id", default=None)
    run.add_argument("--timeout", type=float, default=30.0)
    run.add_argument("--bootstrap-samples", type=int, default=2000)
    run.add_argument("--engine-commit", default=None)
    run.add_argument("--no-score", action="store_true")
    run.add_argument("--authorize-heldout", action="store_true")
    run.set_defaults(func=cmd_run)

    score = sub.add_parser("score", help="recalculate a report from saved predictions")
    score.add_argument("--run", required=True)
    score.add_argument("--data-root", default=None)
    score.add_argument("--out", default=None)
    score.add_argument("--engine-commit", default=None)
    score.add_argument("--authorize-heldout", action="store_true")
    score.set_defaults(func=cmd_score)

    verify = sub.add_parser("verify-heldout", help="custody hash check (no truth output)")
    verify.set_defaults(func=cmd_verify_heldout)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except DatasetError as exc:
        print(f"dataset error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
