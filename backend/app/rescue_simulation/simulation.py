"""W17 rescue simulator: hypothetical negotiation preview over a frozen snapshot.

``simulate(snapshot, changes, evaluation_time)`` never touches the actual deal:

* the snapshot (state, context, diagnosis, candidates) is immutable input;
* hypothetical changes live in a separate typed object;
* the only engine instance is a disposable in-memory sandbox
  (:mod:`app.rescue_simulation.replay`) with no LLM, store or database;
* no event, decision, feedback or preference is written anywhere.

The result is a commercial preview backed by a real replay of the deterministic
policy stage.  It is deliberately labelled delivery tier B: policy validation is
genuinely re-run, but reconstruction, diagnosis, proposal generation, ranking and
decision assembly are not.
"""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Mapping
from datetime import datetime
from enum import Enum

from pydantic import AwareDatetime, Field

from app.actions.context import (
    EXCLUSIVITY_SUBJECTS,
    USAGE_SUBJECTS,
    ActionContext,
    StateFacts,
    as_bool,
)
from app.domain.base import ContractModel
from app.domain.context import EvidenceRef
from app.rescue_simulation.changes import (
    AppliedChange,
    PaidUsageChange,
    SimulationChanges,
    SimulationField,
)
from app.rescue_simulation.conditions import (
    ConditionDelta,
    ConditionOutcome,
    compare_conditions,
    evaluate_conditions,
    unresolved,
)
from app.rescue_simulation.replay import (
    HYPOTHETICAL_ACCEPT_ID,
    HYPOTHETICAL_PROPOSAL_ID,
    PolicyReplay,
    build_sandbox,
    hypothetical_candidates,
    replay_policies,
)
from app.rescue_simulation.snapshot import SimulationSnapshot, canonical_state_hash


class SimulationMode(str, Enum):
    """What actually ran, stated plainly.

    ``ISOLATED_POLICY_REPLAY`` means the real deterministic rule set ran in a
    disposable sandbox.  ``COMMERCIAL_PREVIEW`` means only the condition summary
    ran; it is never labelled as an engine replay.
    """

    ISOLATED_POLICY_REPLAY = "isolated_policy_replay"
    COMMERCIAL_PREVIEW = "commercial_preview"


class SimulationInvariantError(RuntimeError):
    """The simulator observed that it changed something it must never change."""


class StalePreviewError(RuntimeError):
    """A preview was computed for a different snapshot than the one on screen."""

    def __init__(self, result_fingerprint: str, snapshot_fingerprint: str) -> None:
        self.result_fingerprint = result_fingerprint
        self.snapshot_fingerprint = snapshot_fingerprint
        super().__init__(
            "This preview was computed for a different snapshot "
            f"({result_fingerprint[:12]} != {snapshot_fingerprint[:12]}); recompute it."
        )


class SimulationGuards(ContractModel):
    """Observable proof that the preview stayed read-only."""

    original_state_hash: str | None
    canonical_state_hash_before: str
    canonical_state_hash_after: str
    state_preserved: bool
    snapshot_context_preserved: bool
    preference_state_unchanged: bool
    llm_attached: bool = False
    database_attached: bool = False
    decision_recorded: bool = False
    external_action_taken: bool = False
    paid_calls: int = 0


class SimulationResult(ContractModel):
    """Everything a manager needs to judge one hypothetical package.

    ``engine_result`` is the actual recalculated engine output (real policy
    verdicts).  It is ``None`` when only the commercial preview ran.
    """

    mode: SimulationMode
    delivery_tier: str = "B"
    stage_scope: str
    original_state_id: str
    original_state_hash: str | None
    snapshot_fingerprint: str
    evaluated_at: AwareDatetime
    stale: bool = False
    stale_reasons: list[str] = Field(default_factory=list)
    changes_requested: list[SimulationField] = Field(default_factory=list)
    changes_applied: list[AppliedChange] = Field(default_factory=list)
    conditions_before: list[ConditionOutcome] = Field(default_factory=list)
    conditions: list[ConditionOutcome] = Field(default_factory=list)
    conditions_affected: list[ConditionDelta] = Field(default_factory=list)
    conditions_unresolved: list[ConditionOutcome] = Field(default_factory=list)
    evidence: list[EvidenceRef] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    engine_result: PolicyReplay | None = None
    guards: SimulationGuards
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


_LIMITATIONS = [
    (
        "Policy-stage replay only: reconstruction, diagnosis, proposal generation, ranking and "
        "decision assembly are not re-run."
    ),
    (
        "The hypothetical package is represented by two synthetic proposals (accept as offered "
        "and a scoped usage proposal); it is not a negotiated contract."
    ),
    (
        "No hypothetical event is injected into the deal, so the reconstructed state and its "
        "hash cannot change by construction."
    ),
    (
        "The sandbox proves isolation from this process's live services; it is not a security "
        "sandbox."
    ),
    "Statuses and confidences are heuristic, not probabilities.",
]

_ASSUMPTIONS = [
    (
        "Hypothetical values are manager assumptions, not deal facts: nothing is written to the "
        "deal and no event is created."
    ),
    (
        "The current offer, creator floor, consent, disclosure and rival obligations are held at "
        "their recorded values unless a supported change says otherwise."
    ),
    "A brand-budget change moves the ceiling only; it does not raise the current offer.",
    (
        "A carve-out is assumed to be granted by the brand in the hypothetical package; it does "
        "not create a real carve-out."
    ),
    (
        "Paid-usage removal is hypothetical: the recorded terms still contain whatever paid "
        "rights they contain."
    ),
    (
        "Policy validation uses the built-in policies_v1 rule set plus any policies already "
        "present in the snapshot context."
    ),
    "No model was called: the sandbox engine has no LLM client and no store.",
]


def _aware(moment: datetime) -> datetime:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("evaluation_time must be timezone-aware")
    return moment


def _recorded_usage_days(snapshot: SimulationSnapshot) -> int | None:
    return StateFacts(snapshot.state).int_value(USAGE_SUBJECTS, ("duration_days", "term_days"))


def _recorded_exclusivity_days(snapshot: SimulationSnapshot) -> int | None:
    return StateFacts(snapshot.state).int_value(EXCLUSIVITY_SUBJECTS, ("duration_days", "days"))


def _recorded_paid_rights(snapshot: SimulationSnapshot) -> bool:
    facts = StateFacts(snapshot.state)
    return any(
        as_bool(facts.value(USAGE_SUBJECTS, (predicate,), False))
        for predicate in ("paid_media_allowed", "paid_media", "perpetual", "raw_footage_included")
    )


def apply_changes(
    snapshot: SimulationSnapshot, changes: SimulationChanges
) -> tuple[ActionContext, list[AppliedChange]]:
    """Return a new context plus the assumptions actually applied.

    The snapshot's context is never mutated: ``dataclasses.replace`` returns a
    new frozen instance, and tuples/dicts are rebuilt rather than edited.
    """

    context = snapshot.context
    updates: dict[str, object] = {}
    applied: list[AppliedChange] = []

    if changes.brand_budget_cents is not None:
        updates["brand_budget_ceiling_cents"] = changes.brand_budget_cents
        applied.append(
            AppliedChange(
                field=SimulationField.BRAND_BUDGET,
                label="Brand budget ceiling",
                before=context.brand_budget_ceiling_cents,
                after=changes.brand_budget_cents,
                unit="USD cents",
                affects=["brand_budget"],
            )
        )
    if changes.usage_duration_days is not None:
        applied.append(
            AppliedChange(
                field=SimulationField.USAGE_DURATION,
                label="Usage duration",
                before=_recorded_usage_days(snapshot),
                after=changes.usage_duration_days,
                unit="days",
                affects=["usage_duration_limit"],
            )
        )
    if changes.paid_usage is not PaidUsageChange.UNCHANGED:
        applied.append(
            AppliedChange(
                field=SimulationField.PAID_USAGE,
                label="Paid-media usage",
                before=_recorded_paid_rights(snapshot),
                after=changes.paid_usage.value,
                affects=["paid_usage_compensation"],
            )
        )
    if changes.exclusivity_duration_days is not None:
        applied.append(
            AppliedChange(
                field=SimulationField.EXCLUSIVITY_DURATION,
                label="Exclusivity duration",
                before=_recorded_exclusivity_days(snapshot),
                after=changes.exclusivity_duration_days,
                unit="days",
                affects=["exclusivity_overlap", "exclusivity_duration_limit"],
            )
        )
    if changes.existing_partner_carveout is not None:
        carveouts = tuple(
            dict.fromkeys(
                (*context.exclusivity_carveouts_granted, changes.existing_partner_carveout)
            )
        )
        updates["exclusivity_carveouts_granted"] = carveouts
        applied.append(
            AppliedChange(
                field=SimulationField.EXISTING_PARTNER_CARVEOUT,
                label="Existing-partner carve-out",
                before=list(context.exclusivity_carveouts_granted),
                after=list(carveouts),
                affects=["exclusivity_overlap"],
            )
        )

    hypothetical = dataclasses.replace(context, **updates) if updates else context
    return hypothetical, applied


def _staleness(snapshot: SimulationSnapshot, evaluation_time: datetime) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if evaluation_time < snapshot.captured_at:
        reasons.append("The evaluation time is before the snapshot was captured.")
    if evaluation_time < snapshot.state.reconstructed_at:
        reasons.append("The evaluation time is before the reconstructed state.")
    if snapshot.state.state_hash is None:
        reasons.append(
            "The snapshot declares no state hash, so freshness cannot be verified from it."
        )
    return bool(reasons), reasons


def _dedupe_evidence(refs: list[EvidenceRef], limit: int = 12) -> list[EvidenceRef]:
    seen: set[tuple[str, str]] = set()
    out: list[EvidenceRef] = []
    for ref in refs:
        key = (ref.event_id, ref.quote)
        if key in seen:
            continue
        seen.add(key)
        out.append(ref)
        if len(out) >= limit:
            break
    return out


def _warnings(
    *,
    snapshot: SimulationSnapshot,
    changes: SimulationChanges,
    stale_reasons: list[str],
    deltas: list[ConditionDelta],
    replay: PolicyReplay | None,
    paid_rights_recorded: bool,
) -> list[str]:
    warnings = list(stale_reasons)
    context = snapshot.context
    if changes.brand_budget_cents is not None:
        if context.current_offer_cents is None:
            warnings.append(
                "The budget assumption cannot be compared with an offer that is not on record."
            )
        if context.rate_floor is not None and changes.brand_budget_cents < context.rate_floor:
            warnings.append(
                "Even the assumed budget is below the creator's rate floor; the floor condition "
                "stays blocked."
            )
    if changes.paid_usage is PaidUsageChange.REMOVED and paid_rights_recorded:
        warnings.append(
            "Paid-right removal is hypothetical: the recorded terms still grant paid rights, so "
            "the acceptance replay can still fail usage compensation."
        )
    exclusivity_days = (
        changes.exclusivity_duration_days
        if changes.exclusivity_duration_days is not None
        else _recorded_exclusivity_days(snapshot)
    )
    if (
        changes.existing_partner_carveout is not None
        and exclusivity_days is not None
        and exclusivity_days > context.exclusivity_max_allowed_days
    ):
        warnings.append(
            "The carve-out can resolve the rival overlap but not the exclusivity duration limit."
        )
    if replay is not None and replay.baseline_matches_submitted is False:
        warnings.append(
            "The submitted decision's checks differ from this sandbox replay; the snapshot "
            "context may not carry every persisted policy. Treat the comparison as indicative."
        )
    if not changes.is_empty() and not deltas:
        warnings.append("No commercial condition changed under these assumptions.")
    if context.policies:
        warnings.append(
            f"{len(context.policies)} configured policy object(s) from the snapshot context are "
            "applied by the replay."
        )
    return warnings


def simulate(
    snapshot: SimulationSnapshot,
    changes: SimulationChanges | Mapping[str, object],
    evaluation_time: datetime,
    *,
    enable_engine_replay: bool = True,
) -> SimulationResult:
    """Preview one hypothetical package without touching the actual deal.

    Set ``enable_engine_replay=False`` only when a caller cannot run the policy
    stage; the result is then honestly labelled ``commercial_preview`` and
    carries no ``engine_result``.
    """

    typed_changes = (
        changes
        if isinstance(changes, SimulationChanges)
        else SimulationChanges.model_validate(dict(changes))
    )
    moment = _aware(evaluation_time)

    context_before = copy.deepcopy(snapshot.context)
    state_hash_before = canonical_state_hash(snapshot.state)
    declared_hash_before = snapshot.state.state_hash

    hypothetical_context, applied = apply_changes(snapshot, typed_changes)
    stale, stale_reasons = _staleness(snapshot, moment)

    conditions_before = evaluate_conditions(
        snapshot.state, snapshot.context, snapshot.diagnosis, SimulationChanges()
    )
    conditions_after = evaluate_conditions(
        snapshot.state, hypothetical_context, snapshot.diagnosis, typed_changes
    )
    deltas = compare_conditions(conditions_before, conditions_after)

    replay: PolicyReplay | None = None
    preferences_unchanged = True
    mode = SimulationMode.COMMERCIAL_PREVIEW
    if enable_engine_replay:
        synthetic_ids = {HYPOTHETICAL_ACCEPT_ID, HYPOTHETICAL_PROPOSAL_ID}
        if {candidate.id for candidate in snapshot.candidates} & synthetic_ids:
            raise ValueError("snapshot candidates collide with the simulator's synthetic ids")
        baseline_candidates = (
            *snapshot.candidates,
            *hypothetical_candidates(snapshot.state, snapshot.context, SimulationChanges()),
        )
        hypothetical_candidate_set = (
            *snapshot.candidates,
            *hypothetical_candidates(snapshot.state, hypothetical_context, typed_changes),
        )
        sandbox = build_sandbox(evaluation_time=moment, context=hypothetical_context)
        replay, preferences_unchanged = replay_policies(
            sandbox=sandbox,
            state=snapshot.state,
            diagnosis=snapshot.diagnosis,
            baseline_context=snapshot.context,
            hypothetical_context=hypothetical_context,
            baseline_candidates=baseline_candidates,
            hypothetical_candidates_=hypothetical_candidate_set,
            submitted_checks=snapshot.submitted_checks,
        )
        mode = SimulationMode.ISOLATED_POLICY_REPLAY

    state_hash_after = canonical_state_hash(snapshot.state)
    context_preserved = snapshot.context == context_before
    state_preserved = state_hash_after == state_hash_before
    if not state_preserved:
        raise SimulationInvariantError("the deal state changed during a simulation")
    if not context_preserved:
        raise SimulationInvariantError("the snapshot context changed during a simulation")
    if not preferences_unchanged:
        raise SimulationInvariantError("the sandbox preference state changed during a simulation")

    guards = SimulationGuards(
        original_state_hash=declared_hash_before,
        canonical_state_hash_before=state_hash_before,
        canonical_state_hash_after=state_hash_after,
        state_preserved=state_preserved,
        snapshot_context_preserved=context_preserved,
        preference_state_unchanged=preferences_unchanged,
        llm_attached=bool(replay and replay.llm_attached),
        database_attached=bool(replay and replay.store_attached),
        decision_recorded=False,
        external_action_taken=False,
        paid_calls=0,
    )

    evidence = _dedupe_evidence(
        [
            *(ref for outcome in conditions_after for ref in outcome.evidence),
            *(ref for hypothesis in snapshot.diagnosis.hypotheses for ref in hypothesis.evidence),
        ]
    )

    return SimulationResult(
        mode=mode,
        stage_scope=(
            "W2 stage 4 policy validation on a frozen snapshot (accept-as-offered and scoped "
            "usage proposals)"
            if enable_engine_replay
            else "commercial condition summary only"
        ),
        original_state_id=snapshot.original_state_id,
        original_state_hash=declared_hash_before,
        snapshot_fingerprint=snapshot.fingerprint,
        evaluated_at=moment,
        stale=stale,
        stale_reasons=stale_reasons,
        changes_requested=list(typed_changes.active_fields()),
        changes_applied=applied,
        conditions_before=conditions_before,
        conditions=conditions_after,
        conditions_affected=deltas,
        conditions_unresolved=unresolved(conditions_after),
        evidence=evidence,
        assumptions=list(_ASSUMPTIONS),
        engine_result=replay,
        guards=guards,
        warnings=_warnings(
            snapshot=snapshot,
            changes=typed_changes,
            stale_reasons=stale_reasons,
            deltas=deltas,
            replay=replay,
            paid_rights_recorded=_recorded_paid_rights(snapshot),
        ),
        limitations=list(_LIMITATIONS),
    )


def preview_is_current(result: SimulationResult, snapshot: SimulationSnapshot) -> bool:
    return result.snapshot_fingerprint == snapshot.fingerprint


def ensure_preview_current(result: SimulationResult, snapshot: SimulationSnapshot) -> None:
    """Reject a preview made for another snapshot (stale-preview invalidation)."""

    if not preview_is_current(result, snapshot):
        raise StalePreviewError(result.snapshot_fingerprint, snapshot.fingerprint)


__all__ = [
    "SimulationGuards",
    "SimulationInvariantError",
    "SimulationMode",
    "SimulationResult",
    "StalePreviewError",
    "apply_changes",
    "ensure_preview_current",
    "preview_is_current",
    "simulate",
]
