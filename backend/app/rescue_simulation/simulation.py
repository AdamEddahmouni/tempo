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
from app.domain.intelligence import ConstraintSeverity
from app.rescue_simulation.changes import (
    AppliedChange,
    PaidUsageChange,
    SimulationChanges,
    SimulationField,
)
from app.rescue_simulation.commercial import (
    CompensationPosition,
    PolicyParity,
    assess_policy_parity,
    derive_compensation,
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
    CandidateRankingReplay,
    PolicyReplay,
    build_sandbox,
    hypothetical_candidates,
    replay_candidates_and_ranking,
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


class RecommendationComparison(ContractModel):
    """Actual versus hypothetical decision outcomes, with the basis stated.

    The diagnosis is not recomputed: hypothetical commercial controls never
    rewrite recorded evidence, so ``hypothetical_primary_blocker`` stays empty
    and ``blocker_basis`` says why.
    """

    original_recommended_candidate_id: str | None = None
    baseline_recommended_candidate_id: str | None = None
    hypothetical_recommended_candidate_id: str | None = None
    recommendation_changed: bool = False
    original_primary_blocker: str | None = None
    hypothetical_primary_blocker: str | None = None
    blocker_basis: str = "not_recomputed: the recorded state is unchanged"
    newly_admissible: list[str] = Field(default_factory=list)
    newly_blocked: list[str] = Field(default_factory=list)
    unchanged_hard_constraints: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)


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
    simulation_tier: str = "isolated_policy_replay"
    capabilities: list[str] = Field(default_factory=list)
    policy_parity: PolicyParity | None = None
    compensation: CompensationPosition | None = None
    ranked_replay: CandidateRankingReplay | None = None
    recommendation_comparison: RecommendationComparison | None = None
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


def _recorded_usage_compensation(snapshot: SimulationSnapshot) -> int | None:
    return StateFacts(snapshot.state).int_value(
        USAGE_SUBJECTS, ("compensation_cents", "paid_media_compensation_cents")
    )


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
    if changes.brand_offer_cents is not None:
        updates["current_offer_cents"] = changes.brand_offer_cents
        applied.append(
            AppliedChange(
                field=SimulationField.BRAND_OFFER,
                label="Brand offer",
                before=context.current_offer_cents,
                after=changes.brand_offer_cents,
                unit="USD cents",
                affects=["brand_budget", "creator_rate_floor", "compensation"],
            )
        )
    if changes.usage_compensation_cents is not None:
        applied.append(
            AppliedChange(
                field=SimulationField.USAGE_COMPENSATION,
                label="Additional usage compensation",
                before=_recorded_usage_compensation(snapshot),
                after=changes.usage_compensation_cents,
                unit="USD cents",
                affects=["paid_usage_compensation"],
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
    parity: PolicyParity | None = None,
    ranked: CandidateRankingReplay | None = None,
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
    if parity is not None:
        if parity.restricted:
            warnings.append(parity.detail)
        if parity.unverifiable_rule_keys:
            warnings.append(
                "Enabled but unverifiable conditions are present ("
                + ", ".join(parity.unverifiable_rule_keys)
                + "); the engine restricts admission for them and the preview does not assume "
                "they pass."
            )
    if ranked is not None:
        if ranked.weights_source != "snapshot":
            warnings.append(
                "No read-only preference snapshot was supplied; the sandbox used documented "
                "default weights, not the deal's learned preferences."
            )
        if ranked.unchanged_inputs and ranked.candidate_set_matches_original is False:
            warnings.append(
                "Even with unchanged inputs, the sandbox candidate set differs from the "
                "submitted decision; replay parity is partial, not exact."
            )
    return warnings


def _compare_recommendations(
    snapshot: SimulationSnapshot,
    baseline: CandidateRankingReplay,
    hypothetical: CandidateRankingReplay,
    policy_replay: PolicyReplay,
    changes: SimulationChanges,
) -> RecommendationComparison:
    """Deterministically explain how the hypothetical replay differs from the baseline."""

    newly_admissible = sorted(set(hypothetical.admissible) - set(baseline.admissible))
    newly_blocked = sorted(set(hypothetical.blocked) - set(baseline.blocked))
    before_hard = {
        check.policy_id
        for check in policy_replay.checks_before
        if check.candidate_id == HYPOTHETICAL_ACCEPT_ID
        and not check.passed
        and check.severity is ConstraintSeverity.BLOCK
    }
    after_hard = {
        check.policy_id
        for check in policy_replay.checks_after
        if check.candidate_id == HYPOTHETICAL_ACCEPT_ID
        and not check.passed
        and check.severity is ConstraintSeverity.BLOCK
    }

    reasons: list[str] = []
    if changes.is_empty():
        reasons.append(
            "No assumptions were applied: this is an unchanged-input parity replay of the same "
            "snapshot."
        )
    if changes.brand_budget_cents is not None and changes.brand_offer_cents is None:
        reasons.append(
            "The budget changed but the offer did not; budget headroom alone cannot resolve "
            "compensation requirements."
        )
    if changes.brand_offer_cents is not None:
        reasons.append(
            "The hypothetical offer changed, which can move rate-floor and budget checks."
        )
    for policy_id in sorted(before_hard - after_hard):
        reasons.append(f"Acceptance is no longer blocked by {policy_id}.")
    for policy_id in sorted(after_hard - before_hard):
        reasons.append(f"Acceptance is now blocked by {policy_id}.")
    if baseline.recommended_candidate_id != hypothetical.recommended_candidate_id:
        reasons.append(
            "The top-ranked option changed from "
            f"{baseline.recommended_candidate_id or 'none'} to "
            f"{hypothetical.recommended_candidate_id or 'none'}."
        )
    if not reasons:
        reasons.append("No replayed outcome changed under these assumptions.")

    return RecommendationComparison(
        original_recommended_candidate_id=snapshot.original_recommended_candidate_id,
        baseline_recommended_candidate_id=baseline.recommended_candidate_id,
        hypothetical_recommended_candidate_id=hypothetical.recommended_candidate_id,
        recommendation_changed=(
            baseline.recommended_candidate_id != hypothetical.recommended_candidate_id
        ),
        original_primary_blocker=(
            snapshot.diagnosis.primary_code.value
            if snapshot.diagnosis.primary_code is not None
            else None
        ),
        hypothetical_primary_blocker=None,
        blocker_basis=(
            "not_recomputed: hypothetical commercial controls never rewrite recorded evidence"
        ),
        newly_admissible=newly_admissible,
        newly_blocked=newly_blocked,
        unchanged_hard_constraints=sorted(before_hard & after_hard),
        reasons=reasons,
    )


def simulate(
    snapshot: SimulationSnapshot,
    changes: SimulationChanges | Mapping[str, object],
    evaluation_time: datetime,
    *,
    enable_engine_replay: bool = True,
    enable_ranked_replay: bool = True,
) -> SimulationResult:
    """Preview one hypothetical package without touching the actual deal.

    Set ``enable_engine_replay=False`` only when a caller cannot run the engine;
    the result is then honestly labelled ``commercial_preview`` and carries no
    ``engine_result``.  ``enable_ranked_replay`` additionally re-runs candidate
    generation and ranking (stages 3-5); diagnosis and reconstruction are never
    re-run, because hypothetical commercial controls do not rewrite evidence.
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
    parity = assess_policy_parity(snapshot)
    compensation = derive_compensation(snapshot, typed_changes)

    conditions_before = evaluate_conditions(
        snapshot.state, snapshot.context, snapshot.diagnosis, SimulationChanges()
    )
    conditions_after = evaluate_conditions(
        snapshot.state, hypothetical_context, snapshot.diagnosis, typed_changes
    )
    deltas = compare_conditions(conditions_before, conditions_after)

    replay: PolicyReplay | None = None
    ranked_replay: CandidateRankingReplay | None = None
    comparison: RecommendationComparison | None = None
    preferences_unchanged = True
    mode = SimulationMode.COMMERCIAL_PREVIEW
    tier = "commercial_preview"
    capabilities: list[str] = []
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
        tier = "isolated_policy_replay"
        capabilities = ["isolated_policy_replay"]
        if enable_ranked_replay:
            weights = (
                snapshot.preference_snapshot.weights
                if snapshot.preference_snapshot is not None
                else None
            )
            weights_version = (
                snapshot.preference_snapshot.version
                if snapshot.preference_snapshot is not None
                else "sandbox_default_weights"
            )
            weights_source = (
                "snapshot" if snapshot.preference_snapshot is not None else "sandbox_default"
            )
            original_ids = [candidate.id for candidate in snapshot.candidates]
            baseline_ranked = replay_candidates_and_ranking(
                sandbox=sandbox,
                state=snapshot.state,
                diagnosis=snapshot.diagnosis,
                context=snapshot.context,
                weights=weights,
                weights_version=weights_version,
                weights_source=weights_source,
                original_candidate_ids=original_ids,
                original_recommended_candidate_id=(snapshot.original_recommended_candidate_id),
                unchanged_inputs=typed_changes.is_empty(),
            )
            hypothetical_ranked = replay_candidates_and_ranking(
                sandbox=sandbox,
                state=snapshot.state,
                diagnosis=snapshot.diagnosis,
                context=hypothetical_context,
                weights=weights,
                weights_version=weights_version,
                weights_source=weights_source,
                original_candidate_ids=original_ids,
                original_recommended_candidate_id=(snapshot.original_recommended_candidate_id),
                unchanged_inputs=typed_changes.is_empty(),
            )
            preferences_unchanged = preferences_unchanged and (
                sandbox.preferences.capture_state() == sandbox.preference_state_before
            )
            ranked_replay = hypothetical_ranked
            comparison = _compare_recommendations(
                snapshot, baseline_ranked, hypothetical_ranked, replay, typed_changes
            )
            tier = "isolated_ranked_replay"
            capabilities += ["isolated_candidate_replay", "isolated_ranked_replay"]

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
            (
                "W2 stages 3-5: candidate generation, policy validation and ranking on a frozen "
                "snapshot; reconstruction and diagnosis are not recomputed"
                if ranked_replay is not None
                else "W2 stage 4 policy validation on a frozen snapshot (accept-as-offered and "
                "scoped usage proposals)"
            )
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
        simulation_tier=tier,
        capabilities=capabilities,
        policy_parity=parity,
        compensation=compensation,
        ranked_replay=ranked_replay,
        recommendation_comparison=comparison,
        guards=guards,
        warnings=_warnings(
            snapshot=snapshot,
            changes=typed_changes,
            stale_reasons=stale_reasons,
            deltas=deltas,
            replay=replay,
            paid_rights_recorded=_recorded_paid_rights(snapshot),
            parity=parity,
            ranked=ranked_replay,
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
