"""Preflight guard for integrated qualification runs (no network, no spend).

The guard refuses a run unless the configuration is explicit and safe:

* live model-assisted runs need ``TEMPO_INFERENCE_MODE=model_assisted``,
  ``ADI_LLM_PROVIDER=adaption``, a credential, an approval id, the
  ``--authorize-live`` flag, a declared balance and enough room above the
  500-credit reserve;
* the stage's model configuration must match the approved matrix (no Qwen,
  no disqualified model, matched model for the baseline);
* provider timeout/retry settings must be bounded and explicit;
* the dataset must be the public W3 dev/showcase split (never held-out);
* the qualification checkout must exist and, when pinned, match the commit.

This module only reads local files and environment variables. It never prints
a credential value.
"""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.qualification.catalog import STAGES, estimate_condition
from app.qualification.gate import EXPECTED_METHODS
from app.qualification.ledger import read_ledger
from app.qualification.pricing import (
    ALLOWED_QUALIFICATION_MODELS,
    is_forbidden_model,
    role_models_for_stage,
    role_models_from_env,
)

RESERVE_FLOOR_CREDITS = 500.0
MAX_QUALIFICATION_TIMEOUT_S = 45.0
MAX_QUALIFICATION_RETRIES = 2

@dataclass
class PreflightResult:
    stage: str
    method: str
    checks: list[dict[str, Any]] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)

    def add(self, name: str, ok: bool, detail: str, severity: str = "error") -> None:
        self.checks.append(
            {"name": name, "ok": bool(ok), "severity": severity, "detail": detail}
        )

    @property
    def errors(self) -> list[dict[str, Any]]:
        return [c for c in self.checks if not c["ok"] and c["severity"] == "error"]

    @property
    def warnings(self) -> list[dict[str, Any]]:
        return [c for c in self.checks if not c["ok"] and c["severity"] == "warning"]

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
            "checks": self.checks,
            "summary": self.summary,
        }

    def render(self) -> str:
        lines = [
            (
                f"preflight: stage={self.stage} method={self.method} -> "
                f"{'PASS' if self.ok else 'FAIL'} "
                f"({len(self.errors)} errors, {len(self.warnings)} warnings)"
            )
        ]
        for check in self.checks:
            marker = "PASS" if check["ok"] else check["severity"].upper()
            lines.append(f"  [{marker}] {check['name']}: {check['detail']}")
        if self.summary:
            lines.append("  summary: " + json.dumps(self.summary, sort_keys=True))
        return "\n".join(lines)


def _parse_mode(raw: str | None) -> tuple[str, str | None]:
    if raw is None or not raw.strip():
        return "rules_only", None
    value = raw.strip().lower()
    if value not in {"rules_only", "mock", "model_assisted"}:
        return value, f"TEMPO_INFERENCE_MODE must be rules_only, mock or model_assisted (got {raw!r})"
    return value, None


def _git(backend: Path, *args: str) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            ["git", "-C", str(backend), *args],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _dataset_counts(seeds_root: Path, split: str) -> tuple[dict[str, Any] | None, str | None]:
    split_dir = seeds_root / split
    manifest_path = split_dir / "manifest.json"
    if not manifest_path.exists():
        return None, f"missing manifest at {manifest_path}"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"cannot read {manifest_path}: {exc}"
    ids = manifest.get("scenario_ids") or []
    missing_bundles = [
        sid for sid in ids if not (split_dir / "bundles" / f"{sid}.json").exists()
    ]
    return {
        "split": split,
        "dataset_id": manifest.get("dataset_id"),
        "scenarios": len(ids),
        "missing_bundles": missing_bundles[:5],
        "missing_bundle_count": len(missing_bundles),
        "frozen": bool(manifest.get("frozen")),
    }, None


def _find_condition(stage_id: str, method: str) -> Any:
    spec = STAGES[stage_id]
    for condition in spec.conditions:
        if condition.method == method:
            return condition
    return None


def run_preflight(
    stage_id: str,
    method: str,
    *,
    environ: Mapping[str, str] | None = None,
    qual_backend: str | Path | None = None,
    data_root: str | Path | None = None,
    balance_credits: float | None = None,
    phase_cap: float | None = None,
    authorize_live: bool = False,
    approval_id: str = "",
    expect_commit: str | None = None,
    allow_dirty: bool = False,
) -> PreflightResult:
    env = os.environ if environ is None else environ
    result = PreflightResult(stage=stage_id, method=method)
    if stage_id not in STAGES:
        result.add("stage:known", False, f"unknown stage {stage_id!r}")
        return result
    spec = STAGES[stage_id]
    if not spec.w7_executes:
        result.add(
            "stage:w7_owned",
            False,
            f"stage {stage_id} is W4-owned; W7 does not preflight or run it",
        )
        return result
    if method not in EXPECTED_METHODS:
        result.add("method:known", False, f"unknown method {method!r}")
        return result
    condition = _find_condition(stage_id, method)
    if condition is None:
        result.add(
            "method:in_stage",
            False,
            f"method {method!r} is not part of stage {stage_id}; "
            f"allowed={[c.method for c in spec.conditions]}",
        )
        return result

    expected = EXPECTED_METHODS[method]
    live = bool(expected["live"])
    backend = Path(qual_backend).resolve() if qual_backend else Path.cwd().resolve()
    repo_root = backend.parent
    result.summary.update(
        {
            "stage": stage_id,
            "method": method,
            "live": live,
            "qual_backend": str(backend),
            "cap_credits": spec.cap_credits,
            "reserve_floor_credits": RESERVE_FLOOR_CREDITS,
        }
    )

    # ---- inference mode and credential ------------------------------------------
    mode, mode_error = _parse_mode(env.get("TEMPO_INFERENCE_MODE"))
    result.add("env:inference_mode_valid", mode_error is None, mode_error or f"mode={mode}")
    result.add(
        "env:heldout_guard",
        env.get("W4_QUALIFICATION_RUN") != "1",
        "W4_QUALIFICATION_RUN must not be set for W7 dev/showcase qualification",
    )
    provider = (env.get("ADI_LLM_PROVIDER") or "mock").strip().lower()
    key_present = bool((env.get("ADAPTION_API_KEY") or "").strip())
    result.summary.update(
        {
            "inference_mode": mode,
            "provider": provider,
            "credential_present": key_present,
        }
    )
    result.add(
        "env:no_key_value_logged",
        True,
        "credential presence is checked; the value is never read into output",
        "info",
    )

    # ---- role models ------------------------------------------------------------
    configured_roles = role_models_from_env(env)
    expected_roles = role_models_for_stage(stage_id)
    forbidden_roles = {
        role: model for role, model in configured_roles.items() if is_forbidden_model(model)
    }
    result.add(
        "models:no_qwen",
        not forbidden_roles,
        "no Qwen model configured" if not forbidden_roles else f"forbidden: {forbidden_roles}",
    )
    if live:
        if method == "tempo_model_assisted":
            role_ok = configured_roles == expected_roles
            detail = f"expected={expected_roles} actual={configured_roles}"
        else:
            # Matched-model baseline: the single prompt uses the DIAGNOSE role.
            wanted = expected_roles["diagnose"]
            role_ok = configured_roles["diagnose"] == wanted and not forbidden_roles
            detail = f"diagnose={configured_roles['diagnose']!r} expected {wanted!r}"
        result.add("models:stage_configuration", role_ok, detail)
        unknown = {
            role: model
            for role, model in configured_roles.items()
            if model not in ALLOWED_QUALIFICATION_MODELS
        }
        result.add(
            "models:allowed",
            not unknown,
            "all roles use approved qualification models"
            if not unknown
            else f"not approved: {unknown}",
        )

    # ---- explicit live authorization and spend guard ----------------------------
    effective_cap = spec.cap_credits
    if phase_cap is not None:
        if phase_cap <= 0:
            result.add("budget:phase_cap", False, f"phase cap must be positive (got {phase_cap})")
        else:
            effective_cap = min(spec.cap_credits, float(phase_cap))
    result.summary["effective_cap_credits"] = effective_cap

    if live:
        result.add(
            "live:inference_mode",
            mode == "model_assisted",
            f"TEMPO_INFERENCE_MODE={mode!r}; live runs require 'model_assisted'",
        )
        result.add(
            "live:provider",
            provider == "adaption",
            f"ADI_LLM_PROVIDER={provider!r}; live runs require 'adaption'",
        )
        result.add(
            "live:credential_present",
            key_present,
            "ADAPTION_API_KEY is set" if key_present else "ADAPTION_API_KEY is missing",
        )
        result.add(
            "live:authorize_flag",
            bool(authorize_live),
            "--authorize-live is required for every live model-assisted run",
        )
        result.add(
            "live:approval_id",
            bool(str(approval_id).strip()),
            f"approval_id={approval_id!r}",
        )
        if balance_credits is None:
            result.add(
                "budget:balance_declared",
                False,
                "--balance-credits is required (read the current Adaption balance first)",
            )
        else:
            result.summary["balance_credits"] = float(balance_credits)
            remaining = float(balance_credits) - effective_cap
            result.summary["balance_after_cap_estimate"] = round(remaining, 6)
            result.add(
                "budget:balance_non_negative",
                balance_credits >= 0,
                f"balance={balance_credits}",
            )
            result.add(
                "budget:reserve_floor",
                remaining >= RESERVE_FLOOR_CREDITS - 1e-9,
                f"balance {balance_credits} - cap {effective_cap} = {remaining:.6f} "
                f"(reserve floor {RESERVE_FLOOR_CREDITS})",
            )

        # Bounded provider limits, explicitly configured.
        raw_timeout = env.get("ADAPTION_TIMEOUT_S")
        raw_retries = env.get("ADAPTION_MAX_RETRIES")
        timeout_ok = False
        timeout_detail = "ADAPTION_TIMEOUT_S must be set explicitly"
        if raw_timeout is not None:
            try:
                timeout_value = float(raw_timeout)
            except ValueError:
                timeout_detail = f"ADAPTION_TIMEOUT_S is not a number: {raw_timeout!r}"
            else:
                timeout_ok = 0 < timeout_value <= MAX_QUALIFICATION_TIMEOUT_S
                timeout_detail = (
                    f"timeout={timeout_value}s (allowed (0, {MAX_QUALIFICATION_TIMEOUT_S:g}] s)"
                )
        result.add("limits:timeout", timeout_ok, timeout_detail)
        retries_ok = False
        retries_detail = "ADAPTION_MAX_RETRIES must be set explicitly"
        if raw_retries is not None:
            try:
                retries_value = int(raw_retries)
            except ValueError:
                retries_detail = f"ADAPTION_MAX_RETRIES is not an integer: {raw_retries!r}"
            else:
                retries_ok = 0 <= retries_value <= MAX_QUALIFICATION_RETRIES
                retries_detail = (
                    f"retries={retries_value} (allowed [0, {MAX_QUALIFICATION_RETRIES}])"
                )
        result.add("limits:retries", retries_ok, retries_detail)

        ledger_env = (env.get("ADAPTION_USAGE_LEDGER") or "").strip()
        if not ledger_env:
            result.add(
                "ledger:explicit_path",
                False,
                "ADAPTION_USAGE_LEDGER must be set explicitly for live runs",
            )
            ledger_path = None
        else:
            ledger_path = Path(ledger_env)
            if not ledger_path.is_absolute():
                ledger_path = repo_root / ledger_path
            result.summary["usage_ledger"] = str(ledger_path)
            lowered = str(ledger_path).lower()
            result.add(
                "ledger:location",
                "heldout" not in lowered,
                f"usage ledger path={ledger_path}",
            )
            existing = read_ledger(ledger_path)
            result.summary["ledger_entries_existing"] = existing.entries_total
            result.summary["ledger_worst_case_existing"] = round(
                existing.worst_case_total_usd, 6
            )
    else:
        result.add(
            "offline:no_paid_provider",
            mode != "model_assisted",
            f"TEMPO_INFERENCE_MODE={mode!r}; offline method makes no paid call"
            + (
                " (warning: model_assisted is set, but this method builds no real provider)"
                if mode == "model_assisted"
                else ""
            ),
            "warning" if mode == "model_assisted" else "info",
        )
        result.add(
            "live:not_required",
            True,
            "offline method: no approval id or balance needed",
            "info",
        )

    # ---- qualification checkout and pin -----------------------------------------
    required_files = [
        "app/eval/cli.py",
        "app/eval/runners.py",
        "app/eval/engine_adapter.py",
    ]
    if method.startswith("tempo_"):
        required_files.extend(["app/integration/eval_driver.py", "app/inference.py"])
    if live:
        required_files.append("app/providers/adaption.py")
    missing_files = [rel for rel in required_files if not (backend / rel).exists()]
    result.add(
        "checkout:required_files",
        not missing_files,
        f"backend={backend}" if not missing_files else f"missing: {missing_files}",
    )

    head: str | None = None
    git_head = _git(backend, "rev-parse", "HEAD")
    if git_head is None or git_head.returncode != 0:
        result.add(
            "checkout:git",
            False,
            "qualification backend is not in a readable git worktree",
            "warning" if not expect_commit else "error",
        )
    else:
        head = git_head.stdout.strip()
        result.summary["qual_commit"] = head
        if expect_commit:
            ok_pin = head.lower().startswith(expect_commit.strip().lower())
            result.add(
                "checkout:pinned_commit",
                ok_pin,
                f"HEAD={head} expected prefix={expect_commit}",
            )
        else:
            result.add(
                "checkout:pinned_commit",
                True,
                f"HEAD={head} (no --expect-commit pin supplied)",
                "warning",
            )
        status = _git(backend, "status", "--porcelain")
        dirty = bool(status and status.returncode == 0 and status.stdout.strip())
        result.add(
            "checkout:clean",
            not dirty or allow_dirty,
            "worktree clean" if not dirty else "worktree has local changes; use an isolated clean checkout",
            "warning" if (dirty and allow_dirty) else "error",
        )

    # ---- dataset (dev/showcase only) ---------------------------------------------
    seeds_root = (
        Path(data_root).resolve()
        if data_root is not None
        else repo_root / "data" / "eval" / "seeds"
    )
    result.summary["data_root"] = str(seeds_root)
    result.add(
        "dataset:not_heldout_path",
        "heldout" not in str(seeds_root).lower(),
        f"data root={seeds_root}",
    )
    split = spec.corpus
    if split not in {"dev", "showcase"}:
        result.add("dataset:split", False, f"stage corpus {split!r} is not runnable by W7")
    else:
        counts, error = _dataset_counts(seeds_root, split)
        if error is not None or counts is None:
            result.add("dataset:load", False, error or "dataset load failed")
        else:
            result.summary["dataset"] = counts
            result.add(
                "dataset:id",
                counts["dataset_id"] == spec.dataset_id,
                f"dataset_id={counts['dataset_id']!r} expected {spec.dataset_id!r}",
            )
            result.add(
                "dataset:scenario_count",
                counts["scenarios"] == spec.scenarios,
                f"scenarios={counts['scenarios']} expected {spec.scenarios}",
            )
            result.add(
                "dataset:bundles_present",
                counts["missing_bundle_count"] == 0,
                f"missing bundles={counts['missing_bundle_count']}",
            )

    # ---- estimate carried for the operator --------------------------------------
    estimate = estimate_condition(stage_id, condition)
    result.summary["estimate"] = {
        "calls": estimate.calls,
        "estimated_cost_usd": round(estimate.estimated_cost_usd, 6),
        "conservative_cost_usd": round(estimate.conservative_cost_usd, 6),
        "worst_case_cost_usd": round(estimate.worst_case_cost_usd, 6),
        "estimates_only": True,
    }
    return result
