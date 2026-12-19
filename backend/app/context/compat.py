"""Contract-version compatibility for W1.

W0 is landing additive refinements (claim ``modality``/``party``, blocker
``causal_role``/``sub_code``, ``NO_ACTIVE_BLOCKER``, ``EXPLICIT_REJECTION``,
decision ``engine_mode``, diff ``change_kind``). W1 codes against the refined
contracts but must also run against the committed v1 foundation. Every feature
check lives here so reconciliation is a one-file change.

When a refined field is unavailable, the information is never dropped: it is
encoded in an existing free-text field with a parseable ``[w1:key=value]`` tag.
"""

from __future__ import annotations

import re
from typing import Any

from app.domain import context as ctx
from app.domain import intelligence as intel

_CLAIM_FIELDS = set(ctx.Claim.model_fields)
_HYP_FIELDS = set(intel.BlockerHypothesis.model_fields)

HAS_CLAIM_MODALITY = "modality" in _CLAIM_FIELDS and "party" in _CLAIM_FIELDS
HAS_CAUSAL_ROLE = "causal_role" in _HYP_FIELDS and "sub_code" in _HYP_FIELDS
HAS_NO_ACTIVE_BLOCKER = hasattr(intel.DiagnosisStatus, "NO_ACTIVE_BLOCKER")
HAS_EXPLICIT_REJECTION = hasattr(intel.BlockerCode, "EXPLICIT_REJECTION")
HAS_CONFLICTING_INFORMATION = hasattr(intel.BlockerCode, "CONFLICTING_INFORMATION")
HAS_ENGINE_MODE = "engine_mode" in intel.Decision.model_fields
HAS_DIFF_KIND = "change_kind" in intel.DecisionDiff.model_fields
HAS_ABSTAIN_ACTION = hasattr(intel.ActionType, "ABSTAIN_GATHER_EVIDENCE")

_TAG_RE = re.compile(r"\[w1:([a-z_]+)=([^\]]*)\]")


def contract_features() -> dict[str, bool]:
    """Which refined W0 features the loaded contracts provide."""
    return {
        "claim_modality": HAS_CLAIM_MODALITY,
        "causal_role": HAS_CAUSAL_ROLE,
        "no_active_blocker": HAS_NO_ACTIVE_BLOCKER,
        "explicit_rejection": HAS_EXPLICIT_REJECTION,
        "conflicting_information": HAS_CONFLICTING_INFORMATION,
        "engine_mode": HAS_ENGINE_MODE,
        "diff_kind": HAS_DIFF_KIND,
    }


def _tag(key: str, value: str) -> str:
    return f"[w1:{key}={value}]"


def _read_tag(text: str | None, key: str) -> str | None:
    if not text:
        return None
    for found_key, value in _TAG_RE.findall(text):
        if found_key == key:
            return value
    return None


def make_claim(*, modality: str | None, party: str | None, **fields: Any) -> ctx.Claim:
    """Build a contract ``Claim`` carrying modality and party on any contract version."""
    if HAS_CLAIM_MODALITY:
        return ctx.Claim(modality=modality, party=party, **fields)
    tags = ""
    if modality:
        tags += _tag("modality", modality)
    if party:
        tags += _tag("party", party)
    note = fields.pop("note", None)
    fields["note"] = (tags + (" " + note if note else "")).strip() or None
    return ctx.Claim(**fields)


def claim_modality(claim: ctx.Claim) -> str | None:
    value = getattr(claim, "modality", None)
    if value is not None:
        return value.value if hasattr(value, "value") else str(value)
    return _read_tag(claim.note, "modality")


def claim_party(claim: ctx.Claim) -> str | None:
    value = getattr(claim, "party", None)
    if value is not None:
        return value.value if hasattr(value, "value") else str(value)
    return _read_tag(claim.note, "party")


def make_hypothesis(
    *,
    code: intel.BlockerCode,
    confidence: float,
    rationale: str,
    evidence: list[ctx.EvidenceRef],
    rule_signals: list[str],
    causal_role: str | None,
    sub_code: str | None,
) -> intel.BlockerHypothesis:
    if HAS_CAUSAL_ROLE:
        return intel.BlockerHypothesis(
            code=code,
            confidence=confidence,
            rationale=rationale,
            evidence=evidence,
            rule_signals=rule_signals,
            causal_role=causal_role,
            sub_code=sub_code,
        )
    extra = []
    if causal_role:
        extra.append(f"role:{causal_role}")
    if sub_code:
        extra.append(f"sub:{sub_code}")
    return intel.BlockerHypothesis(
        code=code,
        confidence=confidence,
        rationale=rationale,
        evidence=evidence,
        rule_signals=[*rule_signals, *extra],
    )


def hypothesis_role(hypothesis: intel.BlockerHypothesis) -> str | None:
    value = getattr(hypothesis, "causal_role", None)
    if value is not None:
        return value.value if hasattr(value, "value") else str(value)
    for signal in hypothesis.rule_signals:
        if signal.startswith("role:"):
            return signal[5:]
    return None


def hypothesis_sub_code(hypothesis: intel.BlockerHypothesis) -> str | None:
    value = getattr(hypothesis, "sub_code", None)
    if value is not None:
        return value
    for signal in hypothesis.rule_signals:
        if signal.startswith("sub:"):
            return signal[4:]
    return None


def blocker_code(name: str) -> intel.BlockerCode | None:
    """Resolve a blocker code by value, or None when this contract lacks it."""
    try:
        return intel.BlockerCode(name)
    except ValueError:
        return None


def no_active_blocker_status() -> intel.DiagnosisStatus:
    """Healthy-wait status; legacy contracts fall back to insufficient evidence."""
    if HAS_NO_ACTIVE_BLOCKER:
        return intel.DiagnosisStatus("no_active_blocker")
    return intel.DiagnosisStatus.INSUFFICIENT_EVIDENCE


def decision_mode_fields(mode: str, reasons: list[str]) -> dict[str, Any]:
    """Keyword arguments for ``Decision`` describing how much of the stack ran."""
    if not HAS_ENGINE_MODE:
        return {}
    return {"engine_mode": intel.EngineMode(mode), "degraded_reasons": reasons}


def diff_kind_fields(
    *,
    state_hash_before: str | None,
    state_hash_after: str | None,
    weights_before: str | None,
    weights_after: str | None,
) -> dict[str, Any]:
    if not HAS_DIFF_KIND:
        return {}
    facts = state_hash_before != state_hash_after
    prefs = weights_before != weights_after
    if facts and prefs:
        kind = "mixed"
    elif facts:
        kind = "factual"
    elif prefs:
        kind = "preference"
    else:
        kind = "noop"
    return {
        "state_hash_before": state_hash_before,
        "state_hash_after": state_hash_after,
        "weights_version_before": weights_before,
        "weights_version_after": weights_after,
        "change_kind": intel.DiffKind(kind),
    }
