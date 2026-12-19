"""Bounded, scoped, versioned preference adaptation from explicit feedback.

The learning target is only the six soft objective weights.  Hard constraints
are enforced by :mod:`app.actions.policies` and are never touched here.

Update protocol (from the W3 constraint/preference model):

* Strict reason routing: only ``too_passive``, ``too_aggressive`` and an
  explicit ``preference_changed`` direction move weights.  ``wrong_blocker``,
  ``insufficient_evidence``, ``policy_concern``, ``wrong_action`` and ``other``
  record an audit note with a zero weight delta.
* Per-event step cap ``|delta| <= 0.05`` (default 0.03), simplex bounds
  ``[0.05, 0.45]`` and an exact sum of 1.0 after every update.
* Every update is attributable (feedback id, scope, before/after, explanation)
  and every snapshot is versioned and kept in history for rollback.
* Scoped updates (deal/temporary) start from the effective parent snapshot and
  never mutate the persistent manager/agency baseline.
"""

from __future__ import annotations

import re
import threading
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone

from app.actions.ranking import DEFAULT_WEIGHTS
from app.actions.scoring import WEIGHT_KEYS
from app.domain.base import JsonValue
from app.domain.intelligence import (
    ConstraintCheck,
    ConstraintSeverity,
    Decision,
    DecisionFeedback,
    FeedbackReason,
    FeedbackVerdict,
    ObjectiveWeights,
    PreferenceScope,
    PreferenceSnapshot,
    PreferenceUpdate,
)

MIN_WEIGHT = 0.05
MAX_WEIGHT = 0.45
DEFAULT_STEP = 0.03
MAX_STEP = 0.05
CONFIRMATION_THRESHOLD = 2
# Each earlier consistent (same objectives, same signs) feedback event in the
# same scope adds this much to the next default step, never past MAX_STEP.
CORROBORATION_INCREMENT = 0.01

# Structured directions a caller (W5/W8) may pass as ``context["direction"]``
# for ``preference_changed``: (raise, lower) objective pairs.
DIRECTIONS: dict[str, tuple[str, str]] = {
    "faster": ("expected_progress", "relationship_risk"),
    "more_decisive": ("expected_progress", "relationship_risk"),
    "sooner": ("time_to_effect", "relationship_risk"),
    "protect_relationship": ("relationship_risk", "revenue_impact"),
    "more_revenue": ("revenue_impact", "relationship_risk"),
    "more_evidence": ("evidence_confidence", "expected_progress"),
    "creator_fit": ("preference_fit", "revenue_impact"),
}

# Deterministic cue lexicon for an unstructured ``preference_changed`` note.
# A note moves weights only when exactly one direction wins on cue count and
# no matched direction pulls an objective the opposite way.
_NOTE_CUES: dict[str, tuple[str, ...]] = {
    "sooner": (
        r"\bdeadline",
        r"\bquick",
        r"\blive call",
        r"\bslow\b",
        r"\btime\b",
        r"\basap\b",
        r"\burgent",
        r"\btoday\b",
        r"\btomorrow\b",
    ),
    "faster": (
        r"\bfaster\b",
        r"\bspeed",
        r"\bclos(?:e|ing)\b",
        r"\bpush\b",
        r"\bdecisive",
        r"\bmove (?:faster|quicker)",
        r"\bprioriti[sz]e (?:closing|speed)",
    ),
    "protect_relationship": (
        r"\bwarm\b",
        r"\brelationship",
        r"\bsoft(?:en|er)\b",
        r"\bgentle",
        r"\bcareful",
        r"\bprotect",
        r"\bless aggressive",
    ),
    "more_revenue": (r"\brevenue", r"\bmaximi[sz]e", r"\bhigher fee", r"\bmore money"),
    "more_evidence": (r"\bverify", r"\bevidence", r"\bconfirm first", r"\bbe sure"),
}

_NO_LEARNING_REASONS: dict[FeedbackReason, str] = {
    FeedbackReason.WRONG_BLOCKER: (
        "Diagnosis feedback: correct the underlying facts with a new event; "
        "objective weights are unchanged."
    ),
    FeedbackReason.INSUFFICIENT_EVIDENCE: (
        "Evidence feedback: abstain or gather evidence and review the confidence "
        "threshold; objective weights are unchanged."
    ),
    FeedbackReason.POLICY_CONCERN: (
        "Policy concern: propose a deterministic policy for manager confirmation; "
        "objective weights are unchanged."
    ),
    FeedbackReason.WRONG_ACTION: (
        "Action feedback without a stated direction: not reliable preference "
        "evidence, so no weight moves."
    ),
    FeedbackReason.OTHER: "Unclassified feedback carries no reliable preference signal.",
}


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def normalize_weights(values: Mapping[str, float]) -> ObjectiveWeights:
    """Validate keys, reject negatives and normalize to an exact sum of 1."""

    unknown = set(values) - set(WEIGHT_KEYS)
    if unknown:
        raise ValueError(f"unknown objective weight keys: {sorted(unknown)}")
    merged = {key: float(values.get(key, 0.0)) for key in WEIGHT_KEYS}
    if any(value < 0 for value in merged.values()):
        raise ValueError("objective weights cannot be negative")
    total = sum(merged.values())
    if total <= 0:
        raise ValueError("at least one objective weight must be positive")
    scaled = {key: value / total for key, value in merged.items()}
    rounded = {key: round(value, 6) for key, value in scaled.items()}
    residual = round(1.0 - sum(rounded.values()), 6)
    largest = max(rounded, key=lambda key: rounded[key])
    rounded[largest] = round(rounded[largest] + residual, 6)
    return ObjectiveWeights(**rounded)


def _renormalize_bounded(values: dict[str, float]) -> dict[str, float]:
    """Keep the simplex exact while respecting ``[MIN, MAX]`` per weight."""

    for _ in range(5):
        for key, value in values.items():
            values[key] = clamp(value, MIN_WEIGHT, MAX_WEIGHT)
        residual = 1.0 - sum(values.values())
        if abs(residual) < 1e-9:
            break
        if residual > 0:
            eligible = [key for key, value in values.items() if value < MAX_WEIGHT]
        else:
            eligible = [key for key, value in values.items() if value > MIN_WEIGHT]
        if not eligible:
            break
        share = residual / len(eligible)
        for key in eligible:
            values[key] += share
    residual = 1.0 - sum(values.values())
    if abs(residual) > 1e-12:
        largest = max(values, key=lambda key: values[key])
        values[largest] += residual
    rounded = {key: round(value, 6) for key, value in values.items()}
    residual = round(1.0 - sum(rounded.values()), 6)
    largest = max(rounded, key=lambda key: rounded[key])
    rounded[largest] = round(rounded[largest] + residual, 6)
    return rounded


def _bounded_step(weights: dict[str, float], key: str, delta: float) -> float:
    before = weights[key]
    weights[key] = clamp(before + delta, MIN_WEIGHT, MAX_WEIGHT)
    return weights[key] - before


@dataclass(frozen=True)
class WeightIntent:
    """What a feedback event is allowed to mean for the weights."""

    deltas: tuple[tuple[str, float], ...] = ()
    narrative: str = ""
    ignored_reason: str | None = None
    # Default-step intents grow with consistent corroboration; explicit
    # caller-supplied deltas are applied exactly as given (within the cap).
    strengthen: bool = False


def direction_from_note(note: str | None) -> tuple[str | None, str]:
    """Map a free-text ``preference_changed`` note to one direction, or none.

    Returns ``(direction, why)``.  Ambiguous or contradictory notes return
    ``None`` so no weight moves on a guess.
    """

    if not note:
        return None, "no note"
    text = note.lower()
    scores = {
        name: sum(1 for cue in cues if re.search(cue, text)) for name, cues in _NOTE_CUES.items()
    }
    matched = {name: score for name, score in scores.items() if score}
    if not matched:
        return None, "the note names no recognizable direction"
    raised = {DIRECTIONS[name][0] for name in matched}
    lowered = {DIRECTIONS[name][1] for name in matched}
    if raised & lowered:
        return None, "the note pulls the same objective both ways (" + ", ".join(
            sorted(matched)
        ) + ")"
    best = max(matched.values())
    winners = [name for name, score in matched.items() if score == best]
    if len(winners) > 1:
        return None, "the note is ambiguous between " + " and ".join(sorted(winners))
    return winners[0], f"note cues matched '{winners[0]}'"


@dataclass(frozen=True)
class PreferenceOutcome:
    snapshot: PreferenceSnapshot
    applied: bool
    updates: tuple[PreferenceUpdate, ...] = ()
    notes: tuple[str, ...] = ()
    blocked_checks: tuple[ConstraintCheck, ...] = ()
    scope: PreferenceScope | None = None
    scope_id: str | None = None


@dataclass
class _ScopedState:
    snapshot: PreferenceSnapshot
    history: list[PreferenceSnapshot]
    expires_at: datetime | None = None


@dataclass(frozen=True)
class PreferenceManagerState:
    """Immutable copy of PreferenceManager internals for atomic rollback."""

    version_counter: int
    update_counter: int
    direction_counts: dict[tuple[str, str, str], int]
    states: dict[tuple[PreferenceScope, str], tuple[PreferenceSnapshot, tuple[PreferenceSnapshot, ...], datetime | None]]


def _parse_valid_to(value: JsonValue) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


class PreferenceManager:
    """Holds scoped preference snapshots and applies bounded updates."""

    def __init__(
        self,
        default_weights: ObjectiveWeights | None = None,
        *,
        manager_id: str = "manager_default",
        agency_id: str = "agency_default",
        now: datetime | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self.manager_id = manager_id
        self.agency_id = agency_id
        self._version_counter = 0
        self._update_counter = 0
        self._direction_counts: Counter[tuple[str, str, str]] = Counter()
        self._states: dict[tuple[PreferenceScope, str], _ScopedState] = {}
        seed_time = now or datetime.now(timezone.utc)
        agency_snapshot = PreferenceSnapshot(
            version=self._next_version(),
            weights=default_weights or DEFAULT_WEIGHTS,
            updates=[],
            updated_at=seed_time,
        )
        self._states[(PreferenceScope.AGENCY, agency_id)] = _ScopedState(
            snapshot=agency_snapshot,
            history=[agency_snapshot],
        )

    def capture_state(self) -> PreferenceManagerState:
        """Capture an atomic snapshot of internal state for rollback on DB failure."""
        with self._lock:
            return PreferenceManagerState(
                version_counter=self._version_counter,
                update_counter=self._update_counter,
                direction_counts=dict(self._direction_counts),
                states={
                    key: (state.snapshot, tuple(state.history), state.expires_at)
                    for key, state in self._states.items()
                },
            )

    def restore_state(self, saved: PreferenceManagerState) -> None:
        """Restore a previously captured state after a failed/rolled-back transaction."""
        with self._lock:
            self._version_counter = saved.version_counter
            self._update_counter = saved.update_counter
            self._direction_counts = Counter(saved.direction_counts)
            self._states = {
                key: _ScopedState(snapshot=snap, history=list(hist), expires_at=expires)
                for key, (snap, hist, expires) in saved.states.items()
            }

    # -- versioning ---------------------------------------------------------
    def _next_version(self) -> str:
        self._version_counter += 1
        return f"weights_v{self._version_counter}"

    def _next_update_id(self) -> str:
        self._update_counter += 1
        return f"update_{self._update_counter:03d}"

    # -- scoped snapshots ---------------------------------------------------
    def _live(self, scope: PreferenceScope, scope_id: str, now: datetime) -> _ScopedState | None:
        state = self._states.get((scope, scope_id))
        if state is None:
            return None
        if state.expires_at is not None and state.expires_at <= now:
            return None
        return state

    def _parent(
        self,
        scope: PreferenceScope,
        *,
        deal_id: str | None,
        creator_id: str | None,
        brand_id: str | None,
        now: datetime,
    ) -> PreferenceSnapshot:
        chain: list[tuple[PreferenceScope, str | None]] = []
        if scope is PreferenceScope.DEAL:
            chain = [
                (PreferenceScope.CREATOR, creator_id),
                (PreferenceScope.BRAND, brand_id),
                (PreferenceScope.MANAGER, self.manager_id),
            ]
        elif scope is PreferenceScope.CREATOR:
            chain = [(PreferenceScope.BRAND, brand_id), (PreferenceScope.MANAGER, self.manager_id)]
        elif scope is PreferenceScope.BRAND:
            chain = [(PreferenceScope.MANAGER, self.manager_id)]
        elif scope is PreferenceScope.MANAGER:
            chain = []
        for candidate_scope, candidate_id in chain:
            if candidate_id:
                state = self._live(candidate_scope, candidate_id, now)
                if state is not None:
                    return state.snapshot
        agency = self._states[(PreferenceScope.AGENCY, self.agency_id)].snapshot
        if scope is PreferenceScope.MANAGER:
            return agency
        manager = self._live(PreferenceScope.MANAGER, self.manager_id, now)
        return manager.snapshot if manager is not None else agency

    def snapshot_for(
        self,
        scope: PreferenceScope,
        scope_id: str,
        *,
        now: datetime | None = None,
        deal_id: str | None = None,
        creator_id: str | None = None,
        brand_id: str | None = None,
    ) -> PreferenceSnapshot:
        with self._lock:
            moment = now or datetime.now(timezone.utc)
            existing = self._live(scope, scope_id, moment)
            if existing is not None:
                return existing.snapshot
            parent = self._parent(
                scope,
                deal_id=deal_id,
                creator_id=creator_id,
                brand_id=brand_id,
                now=moment,
            )
            snapshot = PreferenceSnapshot(
                version=self._next_version(),
                weights=parent.weights,
                updates=[],
                updated_at=moment,
            )
            self._states[(scope, scope_id)] = _ScopedState(snapshot=snapshot, history=[snapshot])
            return snapshot

    def effective_snapshot(
        self,
        *,
        deal_id: str | None = None,
        creator_id: str | None = None,
        brand_id: str | None = None,
        manager_id: str | None = None,
        now: datetime | None = None,
    ) -> PreferenceSnapshot:
        with self._lock:
            moment = now or datetime.now(timezone.utc)
            chain: list[tuple[PreferenceScope, str | None]] = [
                (PreferenceScope.DEAL, deal_id),
                (PreferenceScope.CREATOR, creator_id),
                (PreferenceScope.BRAND, brand_id),
                (PreferenceScope.MANAGER, manager_id or self.manager_id),
                (PreferenceScope.AGENCY, self.agency_id),
            ]
            for scope, scope_id in chain:
                if not scope_id:
                    continue
                state = self._live(scope, scope_id, moment)
                if state is not None:
                    return state.snapshot
            return self._states[(PreferenceScope.AGENCY, self.agency_id)].snapshot

    def effective_weights(self, **kwargs: object) -> ObjectiveWeights:
        return self.effective_snapshot(**kwargs).weights  # type: ignore[arg-type]

    def history(self, scope: PreferenceScope, scope_id: str) -> tuple[PreferenceSnapshot, ...]:
        with self._lock:
            state = self._states.get((scope, scope_id))
            return tuple(state.history) if state is not None else ()

    # -- feedback routing ---------------------------------------------------
    def _scope_and_id(
        self, feedback: DecisionFeedback, decision: Decision
    ) -> tuple[PreferenceScope, str]:
        context = feedback.context
        raw_scope = context.get("scope")
        try:
            scope = (
                PreferenceScope(raw_scope)
                if isinstance(raw_scope, str)
                else PreferenceScope.MANAGER
            )
        except ValueError:
            scope = PreferenceScope.MANAGER
        raw_id = context.get("scope_id")
        scope_id = raw_id if isinstance(raw_id, str) and raw_id else None
        if scope is PreferenceScope.DEAL:
            return scope, scope_id or decision.deal_id
        if scope is PreferenceScope.MANAGER:
            return scope, scope_id or self.manager_id
        if scope is PreferenceScope.AGENCY:
            return scope, scope_id or self.agency_id
        if scope_id:
            return scope, scope_id
        # Creator/brand scoped feedback without an id falls back to the manager.
        return PreferenceScope.MANAGER, self.manager_id

    def _route(self, feedback: DecisionFeedback) -> WeightIntent:
        reason = feedback.reason_code
        context = feedback.context
        raw_step = context.get("step")
        step = DEFAULT_STEP
        explicit_step = isinstance(raw_step, (int, float)) and not isinstance(raw_step, bool)
        if explicit_step:
            step = clamp(float(raw_step), 0.0, MAX_STEP)

        if feedback.verdict is FeedbackVerdict.APPROVE:
            return WeightIntent(
                narrative=(
                    "Approval corroborates but does not redefine preferences; a single approval "
                    "does not move weights."
                ),
                ignored_reason="approval_is_not_definitive_preference_evidence",
            )
        if reason is FeedbackReason.TOO_PASSIVE:
            return WeightIntent(
                strengthen=not explicit_step,
                deltas=(("expected_progress", step), ("relationship_risk", -step)),
                narrative=(
                    "Manager asked for more decisive progress: raise expected-progress weight by "
                    f"one bounded step (+{step:.2f}) and lower relationship-safety weight by the "
                    "same amount so the simplex stays normalized."
                ),
            )
        if reason is FeedbackReason.TOO_AGGRESSIVE:
            return WeightIntent(
                strengthen=not explicit_step,
                deltas=(("relationship_risk", step), ("revenue_impact", -step)),
                narrative=(
                    "Manager asked to protect the relationship: raise relationship-safety weight "
                    f"by one bounded step (+{step:.2f}) and lower revenue-impact weight by the same "
                    "amount."
                ),
            )
        if reason is FeedbackReason.PREFERENCE_CHANGED:
            raw_deltas = context.get("weight_deltas")
            deltas: list[tuple[str, float]] = []
            notes: list[str] = []
            if isinstance(raw_deltas, dict):
                for key, value in raw_deltas.items():
                    if key not in WEIGHT_KEYS:
                        notes.append(f"ignored unknown weight key '{key}'")
                        continue
                    if not isinstance(value, (int, float)) or isinstance(value, bool):
                        notes.append(f"ignored non-numeric delta for '{key}'")
                        continue
                    bounded = clamp(float(value), -MAX_STEP, MAX_STEP)
                    if bounded != float(value):
                        notes.append(f"clamped '{key}' delta to the {MAX_STEP:.2f} per-event cap")
                    if bounded:
                        deltas.append((key, bounded))
            else:
                prefer = context.get("prefer")
                over = context.get("over")
                if isinstance(prefer, str) and isinstance(over, str):
                    if prefer in WEIGHT_KEYS and over in WEIGHT_KEYS:
                        deltas = [(prefer, step), (over, -step)]
                    else:
                        notes.append("prefer/over named an unknown objective")
            interpreted = ""
            if not deltas and not isinstance(raw_deltas, dict):
                # Engine-level interpretation: a structured direction wins; else
                # the note is read with a conservative, deterministic lexicon.
                raw_direction = context.get("direction")
                direction: str | None = None
                if isinstance(raw_direction, str) and raw_direction in DIRECTIONS:
                    direction, why = raw_direction, f"structured direction '{raw_direction}'"
                elif isinstance(raw_direction, str):
                    why = f"unknown direction '{raw_direction}'"
                else:
                    direction, why = direction_from_note(feedback.note)
                if direction is not None:
                    raise_key, lower_key = DIRECTIONS[direction]
                    deltas = [(raise_key, step), (lower_key, -step)]
                    interpreted = f" (direction read from {why})"
                else:
                    notes.append(why)
            if deltas:
                return WeightIntent(
                    deltas=tuple(deltas),
                    strengthen=bool(interpreted) and not explicit_step,
                    narrative=(
                        "Manager explicitly changed a preference"
                        + interpreted
                        + "; applied "
                        + ", ".join(f"{key} {delta:+.2f}" for key, delta in deltas)
                        + " within the bounded simplex."
                    ),
                )
            return WeightIntent(
                narrative="Explicit preference change without a usable direction; no weight moved.",
                ignored_reason="no_direction_given" + (": " + "; ".join(notes) if notes else ""),
            )
        no_learning = _NO_LEARNING_REASONS.get(reason)
        return WeightIntent(
            narrative=no_learning or "No reliable preference signal in this feedback.",
            ignored_reason=reason.value,
        )

    # -- apply --------------------------------------------------------------
    def apply_feedback(
        self,
        decision: Decision,
        feedback: DecisionFeedback,
        *,
        edited_action_checks: Sequence[ConstraintCheck] | None = None,
        now: datetime | None = None,
    ) -> PreferenceOutcome:
        with self._lock:
            return self._apply_feedback_locked(
                decision,
                feedback,
                edited_action_checks=edited_action_checks,
                now=now,
            )

    def _apply_feedback_locked(
        self,
        decision: Decision,
        feedback: DecisionFeedback,
        *,
        edited_action_checks: Sequence[ConstraintCheck] | None = None,
        now: datetime | None = None,
    ) -> PreferenceOutcome:
        moment = now or datetime.now(timezone.utc)
        scope, scope_id = self._scope_and_id(feedback, decision)
        existing = self._live(scope, scope_id, moment)
        if existing is not None:
            current = existing.snapshot
        else:
            current = self._parent(
                scope,
                deal_id=decision.deal_id,
                creator_id=None,
                brand_id=None,
                now=moment,
            )

        blocked = [
            check
            for check in (edited_action_checks or ())
            if not check.passed and check.severity is ConstraintSeverity.BLOCK
        ]
        if feedback.verdict is FeedbackVerdict.EDIT:
            if edited_action_checks is None:
                return PreferenceOutcome(
                    snapshot=current,
                    applied=False,
                    notes=(
                        (
                            "Edited action was not revalidated against the hard policies, so no "
                            "preference learning is applied."
                        ),
                    ),
                    scope=scope,
                    scope_id=scope_id,
                )
            if blocked:
                return PreferenceOutcome(
                    snapshot=current,
                    applied=False,
                    notes=(
                        "Edited action violates hard policy "
                        + ", ".join(sorted({check.policy_id for check in blocked}))
                        + "; no preference learning is applied and the edit needs an explicit "
                        "attributed waiver.",
                    ),
                    blocked_checks=tuple(blocked),
                    scope=scope,
                    scope_id=scope_id,
                )

        intent = self._route(feedback)
        if not intent.deltas:
            notes = [intent.narrative]
            if intent.ignored_reason:
                notes.append(f"no weight change: {intent.ignored_reason}")
            return PreferenceOutcome(
                snapshot=current,
                applied=False,
                notes=tuple(notes),
                scope=scope,
                scope_id=scope_id,
            )

        direction = ",".join(
            f"{key}{'+' if delta > 0 else '-'}" for key, delta in sorted(intent.deltas)
        )
        counter_key = (scope.value, scope_id, direction)
        prior = self._direction_counts[counter_key]
        deltas = intent.deltas
        if intent.strengthen and prior:
            # Consistent repeated feedback strengthens the step, within the cap.
            deltas = tuple(
                (
                    key,
                    (1 if delta > 0 else -1)
                    * min(abs(delta) + CORROBORATION_INCREMENT * prior, MAX_STEP),
                )
                for key, delta in intent.deltas
            )

        before_weights = current.weights.as_dict()
        weights = dict(before_weights)
        for key, delta in deltas:
            if key not in weights:
                continue
            _bounded_step(weights, key, delta)
        weights = _renormalize_bounded(weights)

        changed = [key for key in WEIGHT_KEYS if abs(weights[key] - before_weights[key]) > 1e-9]
        if not changed:
            return PreferenceOutcome(
                snapshot=current,
                applied=False,
                notes=("The bounded update could not move any weight (all at their limits).",),
                scope=scope,
                scope_id=scope_id,
            )

        # Opposite-sign feedback on the same objectives is not corroboration:
        # it resets the consistent streak for that scope.
        objectives = {key for key, _ in intent.deltas}
        for other in list(self._direction_counts):
            same_scope = other[:2] == (scope.value, scope_id) and other[2] != direction
            if same_scope and objectives & {k.rstrip("+-") for k in other[2].split(",")}:
                del self._direction_counts[other]
        self._direction_counts[counter_key] += 1
        corroborations = self._direction_counts[counter_key]
        confidence_note = (
            f"confirmed by {corroborations} consistent feedback events"
            if corroborations >= CONFIRMATION_THRESHOLD
            else "provisional: a single feedback event is not definitive"
        )

        updates: list[PreferenceUpdate] = []
        for key in changed:
            updates.append(
                PreferenceUpdate(
                    id=self._next_update_id(),
                    feedback_id=feedback.id,
                    scope=scope,
                    scope_id=scope_id,
                    key=key,
                    before=before_weights[key],
                    after=weights[key],
                    bounded=True,
                    explanation=(
                        f"{intent.narrative} Reason '{feedback.reason_code.value}' routed to "
                        f"weights; step bound {MAX_STEP:.2f}, simplex [0.05, 0.45] enforced; "
                        f"update is {confidence_note}."
                    ),
                )
            )

        snapshot = PreferenceSnapshot(
            version=self._next_version(),
            weights=ObjectiveWeights(**weights),
            updates=updates,
            updated_at=moment,
        )
        state = self._states.get((scope, scope_id))
        history = list(state.history) if state is not None else []
        history.append(snapshot)
        expires_at = _parse_valid_to(feedback.context.get("valid_to"))
        self._states[(scope, scope_id)] = _ScopedState(
            snapshot=snapshot,
            history=history,
            expires_at=expires_at,
        )
        return PreferenceOutcome(
            snapshot=snapshot,
            applied=True,
            updates=tuple(updates),
            notes=(intent.narrative, confidence_note),
            scope=scope,
            scope_id=scope_id,
        )

    # -- persistence rehydration (W8 integration hook) -----------------------
    def restore_snapshot(
        self,
        snapshot: PreferenceSnapshot,
        *,
        scope: PreferenceScope = PreferenceScope.MANAGER,
        scope_id: str | None = None,
    ) -> None:
        """Install a persisted snapshot as the live state for ``scope`` (default: manager).

        Used after an application restart so learned weights, and the version
        sequence, continue from what W5 persisted instead of restarting at
        ``weights_v1``. The version counter only ever moves forward, so a later
        update can never reuse a persisted version id. Idempotent.
        """
        with self._lock:
            resolved_id = scope_id or (
                self.manager_id if scope is PreferenceScope.MANAGER else self.agency_id
            )
            match = re.search(r"(\d+)$", snapshot.version)
            if match:
                self._version_counter = max(self._version_counter, int(match.group(1)))
            current = self._states.get((scope, resolved_id))
            if current is not None and current.snapshot.version == snapshot.version:
                return
            history = list(current.history) if current is not None else []
            history.append(snapshot)
            self._states[(scope, resolved_id)] = _ScopedState(snapshot=snapshot, history=history)

    # -- rollback -----------------------------------------------------------
    def rollback(
        self,
        scope: PreferenceScope,
        scope_id: str,
        *,
        version: str | None = None,
        now: datetime | None = None,
    ) -> PreferenceSnapshot:
        """Restore a previous snapshot as a *new* version (history is immutable)."""
        with self._lock:
            return self._rollback_locked(scope, scope_id, version=version, now=now)

    def _rollback_locked(
        self,
        scope: PreferenceScope,
        scope_id: str,
        *,
        version: str | None = None,
        now: datetime | None = None,
    ) -> PreferenceSnapshot:

        moment = now or datetime.now(timezone.utc)
        state = self._states.get((scope, scope_id))
        if state is None or not state.history:
            raise ValueError(f"no preference history for {scope.value}:{scope_id}")
        current = state.snapshot
        if version is None:
            candidates = [snap for snap in state.history if snap.version != current.version]
            if not candidates:
                return current
            target = candidates[-1]
        else:
            matches = [snap for snap in state.history if snap.version == version]
            if not matches:
                raise ValueError(f"unknown preference version {version}")
            target = matches[0]
        if target.version == current.version:
            return current

        before = current.weights.as_dict()
        after = target.weights.as_dict()
        updates = [
            PreferenceUpdate(
                id=self._next_update_id(),
                feedback_id=f"rollback_to_{target.version}",
                scope=scope,
                scope_id=scope_id,
                key=key,
                before=before[key],
                after=after[key],
                bounded=True,
                explanation=f"Rollback to {target.version}; weights restored and audited.",
            )
            for key in WEIGHT_KEYS
            if abs(after[key] - before[key]) > 1e-9
        ]
        snapshot = PreferenceSnapshot(
            version=self._next_version(),
            weights=target.weights,
            updates=updates,
            updated_at=moment,
        )
        state.history.append(snapshot)
        state.snapshot = snapshot
        return snapshot
