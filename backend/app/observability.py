"""Sanitized per-stage model diagnostics for integrated qualification runs.

Diagnostics are additive, JSON-serializable provenance records. They never
contain credentials, prompts, raw provider logs or private input text. Each
model-assisted role records whether a provider request was attempted, whether
the provider answered, whether output was truncated/malformed/schema-invalid,
how many candidates survived deterministic verification, duplicate and
unsupported counts, the fallback state and the actual degraded reason.

This module is deliberately dependency-free so W1, W2, W8 and the W4 adapter
can share the same vocabulary without import cycles.
"""

from __future__ import annotations

from typing import Any

DIAGNOSTICS_SCHEMA_VERSION = 1

ROLE_EXTRACT = "extract_claims"
ROLE_DIAGNOSE = "diagnose"
ROLE_PROPOSE = "propose_actions"
ROLE_EXPLAIN = "explain"


def new_stage(role: str, *, requested: bool = True) -> dict[str, Any]:
    """Return the stable diagnostic skeleton for one model-assisted stage."""

    return {
        "schema_version": DIAGNOSTICS_SCHEMA_VERSION,
        "role": role,
        "requested": bool(requested),
        "provider_attempted": False,
        "provider_succeeded": False,
        "output_truncated": False,
        "malformed": False,
        "schema_validation_failed": False,
        "schema_dropped": 0,
        "evidence_attempted": 0,
        "evidence_verified": 0,
        "evidence_failed": 0,
        "duplicates": 0,
        "unsupported_or_unsafe": 0,
        "candidates_produced": 0,
        "accepted": 0,
        "fallback": False,
        "degraded_reason": None,
        "rejection_codes": {},
        "rejection_samples": [],
        "model": None,
        "latency_ms": None,
        "prompt_tokens": None,
        "completion_tokens": None,
        "cost_usd": None,
        "provider_error": None,
        "notes": [],
    }


def mark_provider_success(stage: dict[str, Any], response: Any) -> None:
    """Record a completed provider call from an ``LLMResponse``-like object."""

    stage["provider_attempted"] = True
    stage["provider_succeeded"] = True
    stage["model"] = getattr(response, "model", None)
    stage["latency_ms"] = getattr(response, "latency_ms", None)
    usage = getattr(response, "usage", None)
    if usage is not None:
        stage["prompt_tokens"] = getattr(usage, "prompt_tokens", None)
        stage["completion_tokens"] = getattr(usage, "completion_tokens", None)
        stage["cost_usd"] = getattr(usage, "cost_usd", None)


def _classify_error_text(text: str) -> tuple[str, str]:
    """Map a provider error string to (field flag, stable degraded reason)."""

    lowered = text.lower()
    if "truncated" in lowered or "max_output_tokens" in lowered:
        return "output_truncated", "llm_truncated_output"
    if "schema_mismatch" in lowered or "schema" in lowered and "mismatch" in lowered:
        return "schema_validation_failed", "llm_schema_validation_failed"
    if (
        "malformed" in lowered
        or "invalid_response_body" in lowered
        or "empty_output" in lowered
        or "unexpected_response_shape" in lowered
        or "not json" in lowered
    ):
        return "malformed", "llm_malformed_output"
    if "unavailable" in lowered:
        return "provider_error", "llm_unavailable"
    return "provider_error", "llm_provider_error"


def mark_provider_error(
    stage: dict[str, Any],
    error: BaseException | str,
    *,
    attempted: bool = True,
    degraded_reason: str | None = None,
) -> str:
    """Record a failed provider call and return the stable degraded reason."""

    text = str(error)
    flag, reason = _classify_error_text(text)
    stage["provider_attempted"] = bool(attempted or stage["provider_attempted"])
    if flag == "output_truncated":
        stage["output_truncated"] = True
    elif flag == "schema_validation_failed":
        stage["schema_validation_failed"] = True
    elif flag == "malformed":
        stage["malformed"] = True
    stage["provider_error"] = reason
    stage["fallback"] = True
    stage["degraded_reason"] = degraded_reason or reason
    return reason


def record_rejection(
    stage: dict[str, Any],
    code: str,
    *,
    sample: dict[str, Any] | None = None,
    limit: int = 5,
    unsupported: bool = False,
) -> None:
    """Count a rejected candidate and keep a bounded sanitized sample."""

    codes = stage["rejection_codes"]
    codes[code] = int(codes.get(code, 0)) + 1
    if unsupported:
        stage["unsupported_or_unsafe"] = int(stage["unsupported_or_unsafe"]) + 1
    samples = stage["rejection_samples"]
    if sample is not None and len(samples) < limit:
        samples.append({"code": code, **sample})


def explain_diagnostics() -> dict[str, Any]:
    """Diagnostics for the configured-but-unused EXPLAIN role."""

    stage = new_stage(ROLE_EXPLAIN, requested=False)
    stage["fallback"] = True
    stage["degraded_reason"] = None
    stage["notes"].append(
        "EXPLAIN role is configured but not invoked; explanations use deterministic templates"
    )
    return stage


def stage_has_failure(stage: dict[str, Any]) -> bool:
    """True when a requested model stage did not complete its happy path."""

    if not stage.get("requested"):
        return False
    return bool(
        stage.get("degraded_reason")
        or stage.get("output_truncated")
        or stage.get("malformed")
        or stage.get("schema_validation_failed")
        or stage.get("provider_attempted")
        and not stage.get("provider_succeeded")
    )


def build_decision_diagnostics(
    *,
    extract: dict[str, Any] | None,
    diagnose: dict[str, Any] | None,
    propose: dict[str, Any] | None,
    engine_mode: str,
    degraded_reasons: list[str],
) -> dict[str, Any]:
    """Aggregate per-role diagnostics plus fused-mode provenance."""

    stages = {
        ROLE_EXTRACT: extract or new_stage(ROLE_EXTRACT, requested=False),
        ROLE_DIAGNOSE: diagnose or new_stage(ROLE_DIAGNOSE, requested=False),
        ROLE_PROPOSE: propose or new_stage(ROLE_PROPOSE, requested=False),
        ROLE_EXPLAIN: explain_diagnostics(),
    }
    requested = [s for s in stages.values() if s.get("requested")]
    return {
        "schema_version": DIAGNOSTICS_SCHEMA_VERSION,
        "engine_mode": engine_mode,
        "degraded_reasons": list(degraded_reasons),
        "roles": stages,
        "summary": {
            "requested_roles": [role for role, s in stages.items() if s.get("requested")],
            "provider_succeeded_roles": [
                role for role, s in stages.items() if s.get("provider_succeeded")
            ],
            "failed_roles": [
                role for role, s in stages.items() if stage_has_failure(s)
            ],
            "evidence_rejected_total": sum(
                int(s.get("evidence_failed", 0)) for s in requested
            ),
            "accepted_total": sum(int(s.get("accepted", 0)) for s in requested),
            "duplicates_total": sum(int(s.get("duplicates", 0)) for s in requested),
        },
    }


def aggregate_diagnostics_summary(rows: list[dict[str, Any] | None]) -> dict[str, Any]:
    """Compact counts over a run's prediction diagnostics (for reports)."""

    roles = {ROLE_EXTRACT: {}, ROLE_DIAGNOSE: {}, ROLE_PROPOSE: {}, ROLE_EXPLAIN: {}}
    for role in roles:
        roles[role] = {
            "requested": 0,
            "provider_attempted": 0,
            "provider_succeeded": 0,
            "truncated": 0,
            "malformed": 0,
            "schema_failed": 0,
            "evidence_rejected": 0,
            "accepted": 0,
            "duplicates": 0,
            "unsupported_or_unsafe": 0,
            "model_unconfirmed": 0,
            "fallback": 0,
            "degraded_reason_counts": {},
            "rejection_code_counts": {},
            "provider_error_counts": {},
        }
    stages_seen = 0
    reused_stages = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        stage_roles = row.get("roles")
        if not isinstance(stage_roles, dict):
            continue
        if row.get("reused"):
            # Feedback/orchestration stages reuse an earlier decision's model
            # outputs and make no new provider calls; count them separately.
            reused_stages += 1
            continue
        stages_seen += 1
        for role, data in stage_roles.items():
            if role not in roles or not isinstance(data, dict):
                continue
            bucket = roles[role]
            if data.get("requested"):
                bucket["requested"] += 1
            if data.get("provider_attempted"):
                bucket["provider_attempted"] += 1
            if data.get("provider_succeeded"):
                bucket["provider_succeeded"] += 1
            if data.get("output_truncated"):
                bucket["truncated"] += 1
            if data.get("malformed"):
                bucket["malformed"] += 1
            if data.get("schema_validation_failed"):
                bucket["schema_failed"] += 1
            bucket["evidence_rejected"] += int(data.get("evidence_failed", 0) or 0)
            bucket["accepted"] += int(data.get("accepted", 0) or 0)
            bucket["duplicates"] += int(data.get("duplicates", 0) or 0)
            bucket["unsupported_or_unsafe"] += int(
                data.get("unsupported_or_unsafe", 0) or 0
            )
            bucket["model_unconfirmed"] += int(data.get("model_unconfirmed", 0) or 0)
            for code, count in (data.get("rejection_codes") or {}).items():
                counts = bucket["rejection_code_counts"]
                counts[code] = int(counts.get(code, 0)) + int(count or 0)
            if data.get("provider_error"):
                counts = bucket["provider_error_counts"]
                error = str(data["provider_error"])
                counts[error] = int(counts.get(error, 0)) + 1
            if data.get("fallback"):
                bucket["fallback"] += 1
            reason = data.get("degraded_reason")
            if reason:
                counts = bucket["degraded_reason_counts"]
                counts[reason] = int(counts.get(reason, 0)) + 1
    return {
        "stages_with_diagnostics": stages_seen,
        "reused_stages": reused_stages,
        "roles": roles,
    }
