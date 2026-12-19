"""W7-owned dev/showcase runner over W4's evaluation code (live or offline).

Why this exists: W4's CLI accepts ``--llm mock`` only for the single-prompt
baseline; live runs need explicit separate authorization. For W7 engineering
qualification on the public W3 dev/showcase splits (never held-out), this
runner drives the same W4 ``run_dataset`` / ``build_report`` code with an
explicit, guarded choice of method:

* ``rules_only`` - W4 deterministic baseline;
* ``tempo_rules`` - the real integrated engine, rules-only;
* ``tempo_mock`` - the real integrated engine with the W0 mock (offline);
* ``llm_single_prompt_mock`` - W4 baseline with the mock (infrastructure only);
* ``tempo_model_assisted`` - the real integrated engine with Adaption;
* ``llm_single_prompt_live`` - W4 single prompt with Adaption (matched model).

It refuses held-out data and refuses live methods without an explicit
inference mode, approval id, balance declaration, authorize flag and the
preflight checks. Every run writes ``w7_run_manifest.json`` beside the report
so per-role model provenance and cost provenance are recorded without secrets.

W8/W4 modules are imported lazily so this file can be unit-tested from the W7
worktree, where those modules are not present.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.qualification import QUALIFICATION_VERSION
from app.qualification.catalog import STAGES
from app.qualification.gate import EXPECTED_METHODS
from app.qualification.preflight import run_preflight
from app.qualification.pricing import role_models_for_stage, role_models_from_env

LIVE_METHODS = frozenset({"tempo_model_assisted", "llm_single_prompt_live"})
RUNNABLE_DATASETS = {"dev", "showcase"}


def live_gate_errors(
    environ: dict[str, str] | os._Environ[str] | Any,
    *,
    stage_id: str,
    method: str,
    authorize_live: bool,
    approval_id: str,
) -> list[str]:
    """Pure guard used before building any live method (also unit-tested)."""

    if method not in LIVE_METHODS:
        return []
    errors: list[str] = []
    mode = (environ.get("TEMPO_INFERENCE_MODE") or "").strip().lower()
    if mode != "model_assisted":
        errors.append(
            "TEMPO_INFERENCE_MODE=model_assisted is required for live methods "
            f"(got {mode or 'unset'!r})"
        )
    provider = (environ.get("ADI_LLM_PROVIDER") or "mock").strip().lower()
    if provider != "adaption":
        errors.append(f"ADI_LLM_PROVIDER=adaption is required (got {provider!r})")
    if not (environ.get("ADAPTION_API_KEY") or "").strip():
        errors.append("ADAPTION_API_KEY is missing")
    if not authorize_live:
        errors.append("--authorize-live is required for live methods")
    if not str(approval_id or "").strip():
        errors.append("--approval-id is required for live methods")
    if environ.get("W4_QUALIFICATION_RUN") == "1":
        errors.append("W4_QUALIFICATION_RUN=1 is set; W7 never runs the held-out evaluation")
    roles = role_models_from_env(environ)
    expected = role_models_for_stage(stage_id)
    for role, model in roles.items():
        if "qwen" in model.lower():
            errors.append(f"Qwen model {model!r} is forbidden in role {role}")
    if method == "tempo_model_assisted" and roles != expected:
        errors.append(f"role models {roles} do not match stage {stage_id} configuration {expected}")
    if method == "llm_single_prompt_live" and roles.get("diagnose") != expected["diagnose"]:
        errors.append(
            f"baseline diagnose model {roles.get('diagnose')!r} must match "
            f"{expected['diagnose']!r} for a model-matched comparison"
        )
    return errors


def _build_method(method: str, env: Any) -> Any:
    # Imported lazily: these modules belong to the integrated qualification
    # checkout, not to the W7 feature worktree.
    if method == "rules_only":
        from app.eval.rules import RulesOnlyBaseline

        return RulesOnlyBaseline()
    if method == "llm_single_prompt_mock":
        from app.eval.llm_baseline import SinglePromptLLM
        from app.providers.mock import MockLLMClient

        return SinglePromptLLM(MockLLMClient(), model="mock-structured-1")
    if method in ("tempo_rules", "tempo_mock", "tempo_model_assisted"):
        from app.eval.engine_adapter import TempoEngineMethod
        from app.integration import eval_driver

        if method == "tempo_rules":
            driver = eval_driver.build_driver()
        elif method == "tempo_mock":
            driver = eval_driver.build_mock_driver()
        else:
            driver = eval_driver.build_model_assisted_driver()
        return TempoEngineMethod(driver)
    if method == "llm_single_prompt_live":
        from app.eval.llm_baseline import SinglePromptLLM
        from app.providers.adaption import build_adaption_client

        roles = role_models_from_env(env)
        client = build_adaption_client()
        return SinglePromptLLM(client, model=roles["diagnose"])
    raise ValueError(f"unknown method: {method}")


def build_manifest(
    *,
    stage_id: str,
    method: str,
    run_id: str,
    config: Any,
    dataset: Any,
    env: Any,
    approval_id: str,
    phase_cap_credits: float,
    engine_commit: str | None,
    timeout_seconds: float,
    qual_commit: str | None,
) -> dict[str, Any]:
    """Safe provenance sidecar: role models, limits, commits; never a secret."""

    expected = EXPECTED_METHODS[method]
    live = bool(expected["live"])
    roles = role_models_from_env(env) if live else {}
    mode_raw = (env.get("TEMPO_INFERENCE_MODE") or "rules_only").strip().lower()
    provider = "adaption" if live else (config.methods[0].provider if config.methods else "none")
    manifest: dict[str, Any] = {
        "qualification_version": QUALIFICATION_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "stage": stage_id,
        "method": method,
        "live": live,
        "run_id": run_id,
        "dataset_id": dataset.dataset_id,
        "dataset_split": dataset.split.value,
        "dataset_hash": dataset.dataset_hash,
        "scenarios": len(dataset),
        "inference_mode": "model_assisted" if live else mode_raw,
        "provider": provider,
        "role_models": roles,
        "approval_id": str(approval_id) if live else "",
        "phase_cap_credits": float(phase_cap_credits),
        "engine_commit": engine_commit,
        "qualification_commit": qual_commit,
        "timeout_seconds": float(timeout_seconds),
        "provider_timeout_s": env.get("ADAPTION_TIMEOUT_S") if live else None,
        "provider_max_retries": env.get("ADAPTION_MAX_RETRIES") if live else None,
        "usage_ledger": env.get("ADAPTION_USAGE_LEDGER") if live else None,
        "estimates_only": True,
    }
    return manifest


def _git_commit(repo_root: Path) -> str | None:
    try:
        from app.eval.util import git_commit

        return git_commit(repo_root)
    except Exception:  # noqa: BLE001 - provenance is best-effort offline
        return None


def run(args: argparse.Namespace) -> int:
    from app.eval.dataset import load_w3_split
    from app.eval.records import EvalSplit
    from app.eval.report import build_report, write_report
    from app.eval.runners import run_dataset

    backend = Path(__file__).resolve().parents[2]
    repo_root = backend.parent
    stage_id = args.stage
    if stage_id not in STAGES:
        print(f"unknown stage: {stage_id}", file=sys.stderr)
        return 2
    spec = STAGES[stage_id]
    if not spec.w7_executes:
        print(f"stage {stage_id} is W4-owned; W7 never runs it", file=sys.stderr)
        return 2
    method = args.method
    if method not in EXPECTED_METHODS:
        print(f"unknown method: {method}", file=sys.stderr)
        return 2
    if args.dataset not in RUNNABLE_DATASETS:
        print("W7 qualification runs only dev or showcase data", file=sys.stderr)
        return 2
    if args.dataset != spec.corpus:
        print(
            f"stage {stage_id} uses the {spec.corpus} split, not {args.dataset}",
            file=sys.stderr,
        )
        return 2

    data_root = (
        Path(args.data_root).resolve()
        if args.data_root
        else repo_root / "data" / "eval" / "seeds"
    )

    preflight = run_preflight(
        stage_id,
        method,
        environ=os.environ,
        qual_backend=backend,
        data_root=data_root,
        balance_credits=args.balance_credits,
        phase_cap=args.phase_cap,
        authorize_live=args.authorize_live,
        approval_id=args.approval_id or "",
        expect_commit=args.expect_commit,
        allow_dirty=args.allow_dirty,
    )
    if not preflight.ok:
        print(preflight.render(), file=sys.stderr)
        print("refusing to run: preflight failed", file=sys.stderr)
        return 2
    print(preflight.render(), file=sys.stderr)

    gate_errors = live_gate_errors(
        os.environ,
        stage_id=stage_id,
        method=method,
        authorize_live=args.authorize_live,
        approval_id=args.approval_id or "",
    )
    if gate_errors:
        print("refusing to run:\n- " + "\n- ".join(gate_errors), file=sys.stderr)
        return 2

    dataset = load_w3_split(data_root, EvalSplit(args.dataset))
    if dataset.dataset_id != spec.dataset_id:
        print(
            f"dataset id mismatch: {dataset.dataset_id!r} != {spec.dataset_id!r}",
            file=sys.stderr,
        )
        return 2
    method_obj = _build_method(method, os.environ)
    out_root = (
        Path(args.out_root).resolve()
        if args.out_root
        else repo_root / "data" / "eval" / "generated" / "w7" / "runs"
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = args.run_id or f"w7_{stage_id}_{method}_{args.dataset}_{stamp}"
    artifacts = run_dataset(
        dataset,
        [method_obj],
        out_root,
        run_id=run_id,
        timeout_seconds=args.timeout,
        bootstrap_samples=args.bootstrap_samples,
    )
    engine_commit = args.engine_commit or _git_commit(repo_root)
    report = build_report(
        dataset,
        artifacts.config,
        artifacts.stage_plans,
        [item for rows in artifacts.predictions.values() for item in rows],
        eval_code_commit=_git_commit(repo_root),
        engine_commit=engine_commit,
    )
    paths = write_report(report, artifacts.run_dir / "report")
    manifest = build_manifest(
        stage_id=stage_id,
        method=method,
        run_id=run_id,
        config=artifacts.config,
        dataset=dataset,
        env=os.environ,
        approval_id=args.approval_id or "",
        phase_cap_credits=float(preflight.summary.get("effective_cap_credits", spec.cap_credits)),
        engine_commit=engine_commit,
        timeout_seconds=args.timeout,
        qual_commit=_git_commit(repo_root),
    )
    manifest["stages"] = sum(len(plan.stages) for plan in artifacts.stage_plans.values())
    manifest_path = artifacts.run_dir / "w7_run_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    print(f"run_id: {run_id}")
    print(f"run_dir: {artifacts.run_dir}")
    print(f"report_json: {paths['json']}")
    print(f"manifest: {manifest_path}")
    hint = (
        "next: python -m app.qualification.cli gate "
        f"--stage {stage_id} --method {method} --report \"{paths['json']}\" "
        f"--manifest \"{manifest_path}\""
    )
    if method in LIVE_METHODS:
        ledger_hint = os.environ.get("ADAPTION_USAGE_LEDGER") or "<set ADAPTION_USAGE_LEDGER>"
        hint += f" --ledger \"{ledger_hint}\" --ledger-since <stage-start-ISO>"
    print(hint)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.qualification.dev_runner")
    parser.add_argument("command", choices=["run"], nargs="?", default="run")
    parser.add_argument("--stage", required=True, choices=sorted(STAGES))
    parser.add_argument("--method", required=True, choices=sorted(EXPECTED_METHODS))
    parser.add_argument("--dataset", default="dev", choices=["dev", "showcase"])
    parser.add_argument("--data-root", default=None)
    parser.add_argument("--out-root", default=None)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--bootstrap-samples", type=int, default=2000)
    parser.add_argument("--engine-commit", default=None)
    parser.add_argument("--expect-commit", default=None)
    parser.add_argument("--authorize-live", action="store_true")
    parser.add_argument("--approval-id", default="")
    parser.add_argument("--balance-credits", type=float, default=None)
    parser.add_argument("--phase-cap", type=float, default=None)
    parser.add_argument("--allow-dirty", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
