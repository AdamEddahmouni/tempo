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
)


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
) -> SimulationSnapshot:
    """Build a snapshot, deriving the context from the state when none is supplied.

    Callers that hold persisted policy overrides or richer party data can pass
    the exact ``ActionContext`` the live engine would use; otherwise the same
    deterministic derivation as ``ActionContext.from_state`` applies.
    """

    moment = _require_aware(captured_at, "captured_at")
    frozen_state = state.model_copy(deep=True)
    resolved_context = context or ActionContext.from_state(frozen_state, now=moment)
    return SimulationSnapshot(
        state=frozen_state,
        context=resolved_context,
        diagnosis=diagnosis.model_copy(deep=True),
        captured_at=moment,
        candidates=tuple(candidate.model_copy(deep=True) for candidate in candidates),
        submitted_checks=tuple(check.model_copy(deep=True) for check in submitted_checks),
        source_decision_id=source_decision_id,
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
