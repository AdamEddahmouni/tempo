"""Immutable input to the W17 rescue simulator.

A :class:`SimulationSnapshot` freezes everything the preview may read: the
reconstructed deal state, the operational context the engine reasons over, the
diagnosis, the candidates already on the table and the decision they came from.
The simulator never writes to any of it; the snapshot is the only input and the
hypothetical package lives in a separate :class:`~app.rescue_simulation.changes.SimulationChanges`.

A snapshot is a *copy*: ``build_snapshot`` deep-copies the state so later caller
mutations cannot leak into a simulation, and the simulator compares the
canonical state hash before and after every run.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone

from app.actions.context import ActionContext
from app.domain.context import DealState
from app.domain.intelligence import (
    ActionCandidate,
    ConstraintCheck,
    DiagnosisResult,
    Policy,
    PreferenceSnapshot,
)


@dataclass(frozen=True)
class PolicySnapshot:
    """Immutable view of the policies that actually apply to a deal.

    A simulation must not silently substitute the built-in defaults for the
    deal's persisted agency policies.  W8 can construct this from
    ``IntegratedDealEngine.effective_policies()`` (or the R7
    ``EffectivePolicies`` object) without this module importing W8 code:

        PolicySnapshot.from_effective(engine.effective_policies(deal_id))

    ``unverifiable_rule_keys`` and ``state_policy_constraints`` mirror the R7
    fields of the same names when they are present; on older checkpoints they
    stay empty.
    """

    policies: tuple[Policy, ...]
    version: str
    active_obligations: tuple[str, ...] = ()
    unverifiable_rule_keys: tuple[str, ...] = ()
    state_policy_constraints: tuple[str, ...] = ()
    source: str = "caller"

    def __post_init__(self) -> None:
        ids = [policy.id for policy in self.policies]
        if len(ids) != len(set(ids)):
            raise ValueError("policy snapshot contains duplicate policy ids")

    @classmethod
    def from_effective(cls, effective: object, *, source: str = "effective") -> PolicySnapshot:
        """Read an ``EffectivePolicies``-shaped object structurally (no import)."""

        policies = tuple(getattr(effective, "policies", ()) or ())
        return cls(
            policies=policies,
            version=str(getattr(effective, "version", "unknown") or "unknown"),
            active_obligations=tuple(getattr(effective, "active_obligations", ()) or ()),
            unverifiable_rule_keys=tuple(getattr(effective, "unverifiable_rule_keys", ()) or ()),
            state_policy_constraints=tuple(
                getattr(effective, "state_policy_constraints", ()) or ()
            ),
            source=source,
        )

    @classmethod
    def from_context(cls, context: ActionContext) -> PolicySnapshot:
        return cls(
            policies=tuple(context.policies),
            version="context",
            unverifiable_rule_keys=tuple(getattr(context, "unverifiable_policies", ()) or ()),
            state_policy_constraints=tuple(getattr(context, "state_policy_constraints", ()) or ()),
            source="context",
        )


def _with_policy_snapshot(context: ActionContext, snapshot: PolicySnapshot) -> ActionContext:
    """Install a policy snapshot on a context, honoring R7 fields when present."""

    updates: dict[str, object] = {"policies": snapshot.policies}
    field_names = {item.name for item in dataclasses.fields(context)}
    if "unverifiable_policies" in field_names:
        updates["unverifiable_policies"] = snapshot.unverifiable_rule_keys
    if "state_policy_constraints" in field_names:
        updates["state_policy_constraints"] = snapshot.state_policy_constraints
    return dataclasses.replace(context, **updates)


def _require_aware(moment: datetime, name: str) -> datetime:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
    return moment


def canonical_state_hash(state: DealState) -> str:
    """Stable hash of the whole state, independent of its declared ``state_hash``.

    The declared hash is evidence *about* the state; this digest is computed
    from the content, so a mutation that forgets to update ``state_hash`` is
    still caught.
    """

    payload = state.model_dump(mode="json")
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class SimulationSnapshot:
    """Frozen, self-consistent input for one preview.

    ``captured_at`` is when the manager's data was read; ``state.reconstructed_at``
    is when the state was rebuilt.  An evaluation time before either is stale.
    """

    state: DealState
    context: ActionContext
    diagnosis: DiagnosisResult
    captured_at: datetime
    candidates: tuple[ActionCandidate, ...] = ()
    submitted_checks: tuple[ConstraintCheck, ...] = ()
    source_decision_id: str | None = None
    policy_snapshot: PolicySnapshot | None = None
    preference_snapshot: PreferenceSnapshot | None = None
    manager_target_cents: int | None = None
    original_recommended_candidate_id: str | None = None
    original_policy_version: str | None = None
    original_weights_version: str | None = None

    def __post_init__(self) -> None:
        _require_aware(self.captured_at, "captured_at")
        _require_aware(self.state.reconstructed_at, "state.reconstructed_at")
        if self.state.deal_id != self.diagnosis.deal_id:
            raise ValueError(
                f"diagnosis belongs to {self.diagnosis.deal_id}, not {self.state.deal_id}"
            )
        known = {candidate.id for candidate in self.candidates}
        unknown = sorted({check.candidate_id for check in self.submitted_checks} - known)
        if unknown:
            raise ValueError(f"submitted checks reference unknown candidates: {unknown}")
        if self.context.deal_id is not None and self.context.deal_id != self.state.deal_id:
            raise ValueError(f"context belongs to {self.context.deal_id}, not {self.state.deal_id}")
        if self.manager_target_cents is not None and self.manager_target_cents < 0:
            raise ValueError("manager_target_cents must be non-negative")

    @property
    def deal_id(self) -> str:
        return self.state.deal_id

    @property
    def canonical_state_hash(self) -> str:
        return canonical_state_hash(self.state)

    @property
    def original_state_id(self) -> str:
        """The declared state hash, or a content digest when none was declared."""

        return self.state.state_hash or f"sha256:{self.canonical_state_hash[:16]}"

    @property
    def fingerprint(self) -> str:
        """Identifies this exact snapshot; a preview made for another one is stale."""

        material = "|".join(
            (
                self.state.deal_id,
                self.original_state_id,
                self.state.reconstructed_at.isoformat(),
                self.captured_at.isoformat(),
                self.source_decision_id or "",
                self.policy_snapshot.version if self.policy_snapshot else "",
                self.original_policy_version or "",
                self.preference_snapshot.version if self.preference_snapshot else "",
                self.original_weights_version or "",
            )
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()


def build_snapshot(
    *,
    state: DealState,
    diagnosis: DiagnosisResult,
    captured_at: datetime,
    context: ActionContext | None = None,
    candidates: tuple[ActionCandidate, ...] | list[ActionCandidate] = (),
    submitted_checks: tuple[ConstraintCheck, ...] | list[ConstraintCheck] = (),
    source_decision_id: str | None = None,
    policy_snapshot: PolicySnapshot | None = None,
    preference_snapshot: PreferenceSnapshot | None = None,
    manager_target_cents: int | None = None,
    original_recommended_candidate_id: str | None = None,
    original_policy_version: str | None = None,
    original_weights_version: str | None = None,
) -> SimulationSnapshot:
    """Build a snapshot, deriving the context from the state when none is supplied.

    Callers that hold persisted policy overrides or richer party data can pass
    the exact ``ActionContext`` the live engine would use; otherwise the same
    deterministic derivation as ``ActionContext.from_state`` applies.  When a
    ``policy_snapshot`` is supplied it is installed on the context, so the
    sandbox can never silently fall back to the built-in defaults.
    """

    moment = _require_aware(captured_at, "captured_at")
    frozen_state = state.model_copy(deep=True)
    resolved_context = context or ActionContext.from_state(frozen_state, now=moment)
    if policy_snapshot is not None:
        resolved_context = _with_policy_snapshot(resolved_context, policy_snapshot)
    return SimulationSnapshot(
        state=frozen_state,
        context=resolved_context,
        diagnosis=diagnosis.model_copy(deep=True),
        captured_at=moment,
        candidates=tuple(candidate.model_copy(deep=True) for candidate in candidates),
        submitted_checks=tuple(check.model_copy(deep=True) for check in submitted_checks),
        source_decision_id=source_decision_id,
        policy_snapshot=policy_snapshot,
        preference_snapshot=(
            preference_snapshot.model_copy(deep=True) if preference_snapshot is not None else None
        ),
        manager_target_cents=manager_target_cents,
        original_recommended_candidate_id=original_recommended_candidate_id,
        original_policy_version=original_policy_version,
        original_weights_version=original_weights_version,
    )


def utcnow() -> datetime:
    """A timezone-aware "now"; callers pass their own evaluation time instead."""

    return datetime.now(timezone.utc)


__all__ = [
    "SimulationSnapshot",
    "build_snapshot",
    "canonical_state_hash",
    "utcnow",
]
