"""Isolated, rules-only replay of Tempo's deterministic policy stage.

Isolation mechanism (documented in ``docs/w17/W17_REPORT.md``):

* a fresh :class:`~app.actions.engine.ActionEngine` is constructed per call with
  ``llm=None`` and a brand-new in-memory
  :class:`~app.actions.preferences.PreferenceManager` (no store, no database,
  no settings, no provider);
* the clock is frozen at the caller's ``evaluation_time``;
* the only context the engine can see is the caller's frozen snapshot context
  or a ``dataclasses.replace`` copy of it;
* the sandbox is discarded when the call returns and its preference state is
  compared before/after, so nothing can leak into the live application.

The replay runs W2 stage 4 (``ActionEngine.validate_candidates``) over two
synthetic, clearly-labelled candidates plus any candidates already on the
snapshot's decision.  It does not propose, rank, decide, record feedback or
persist anything.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from app.actions.context import (
    EXCLUSIVITY_SUBJECTS,
    USAGE_SUBJECTS,
    ActionContext,
    StateFacts,
    as_bool,
)
from app.actions.engine import ActionEngine
from app.actions.library import CandidateLibrary
from app.actions.policies import PolicySet
from app.actions.preferences import PreferenceManager, PreferenceManagerState
from app.actions.ranking import Ranker
from app.domain.base import ContractModel
from app.domain.context import DealState
from app.domain.intelligence import (
    ActionCandidate,
    ActionType,
    ApprovalTier,
    ConstraintCheck,
    ConstraintSeverity,
    DiagnosisResult,
    PartyRole,
)
from app.rescue_simulation.changes import PaidUsageChange, SimulationChanges

SANDBOX_MANAGER_ID = "w17_simulation_sandbox"
SANDBOX_ENGINE_NAME = "tempo-w2-policy-sandbox"

HYPOTHETICAL_ACCEPT_ID = "sim_accept_hypothetical"
HYPOTHETICAL_PROPOSAL_ID = "sim_propose_hypothetical"

CANDIDATE_LABELS: dict[str, str] = {
    HYPOTHETICAL_ACCEPT_ID: "Hypothetical: accept the current package",
    HYPOTHETICAL_PROPOSAL_ID: "Hypothetical: propose a scoped usage package",
}


@dataclass(frozen=True)
class Sandbox:
    """One disposable engine instance and the preference state it started from."""

    engine: ActionEngine
    preferences: PreferenceManager
    preference_state_before: PreferenceManagerState
    evaluation_time: datetime


def build_sandbox(*, evaluation_time: datetime, context: ActionContext) -> Sandbox:
    """Construct the isolated rules-only engine (no LLM, store or persistence)."""

    preferences = PreferenceManager(manager_id=SANDBOX_MANAGER_ID, now=evaluation_time)
    engine = ActionEngine(
        llm=None,
        policies=PolicySet(),
        preferences=preferences,
        library=CandidateLibrary(),
        ranker=Ranker(),
        now=lambda: evaluation_time,
        context_provider=lambda state, now: context,
    )
    return Sandbox(
        engine=engine,
        preferences=preferences,
        preference_state_before=preferences.capture_state(),
        evaluation_time=evaluation_time,
    )


def _effective_paid_media(facts: StateFacts, changes: SimulationChanges) -> bool:
    if changes.paid_usage is PaidUsageChange.INCLUDED:
        return True
    if changes.paid_usage is PaidUsageChange.REMOVED:
        return False
    return any(
        as_bool(facts.value(USAGE_SUBJECTS, (predicate,), False))
        for predicate in ("paid_media_allowed", "paid_media")
    )


def hypothetical_candidates(
    state: DealState,
    context: ActionContext,
    changes: SimulationChanges,
) -> tuple[ActionCandidate, ActionCandidate]:
    """Two simulated proposals that encode the hypothetical package.

    They are proposals only: every candidate carries a human approval tier and
    ``execution=simulated_proposal_only``, and no event or decision is created
    for them.  The accept candidate is displayed so the manager can see exactly
    why accepting would be premature; the scoped proposal models a narrower
    package.
    """

    facts = StateFacts(state)
    paid_media = _effective_paid_media(facts, changes)
    usage_compensation = (
        facts.int_value(USAGE_SUBJECTS, ("compensation_cents", "paid_media_compensation_cents"))
        or 0
    )
    exclusivity_days = (
        changes.exclusivity_duration_days
        if changes.exclusivity_duration_days is not None
        else facts.int_value(EXCLUSIVITY_SUBJECTS, ("duration_days", "days"))
    )
    carveouts = list(context.exclusivity_carveouts_granted)
    offer = context.current_offer_cents

    accept_params: dict[str, object] = {
        "execution": "simulated_proposal_only",
        "executed": False,
        "perpetual": as_bool(facts.value(USAGE_SUBJECTS, ("perpetual",), False)),
        "paid_media": paid_media,
        "usage_compensation_cents": usage_compensation,
        "exclusivity_days": exclusivity_days,
        "exclusivity_carveouts": carveouts,
        "disclosure_required": True,
    }
    if offer is not None:
        accept_params["value_cents"] = offer
    if changes.usage_duration_days is not None:
        accept_params["term_days"] = changes.usage_duration_days
    accept = ActionCandidate(
        id=HYPOTHETICAL_ACCEPT_ID,
        type=ActionType.ACCEPT_TERMS,
        target_party=PartyRole.BRAND,
        params=accept_params,
        description=(
            "Hypothetical: accept the current package under the assumed commercial terms. "
            "Not a real proposal."
        ),
        expected_effect=("Shows which hard requirements an acceptance would still violate."),
        approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
        requires_creator_consent=True,
        rationale="Simulation only: no decision is recorded and nothing is sent.",
    )

    proposal_params: dict[str, object] = {
        "execution": "simulated_proposal_only",
        "kind": "scope_adjustment",
        "paid_media": paid_media,
        "exclusivity_days": exclusivity_days,
        "exclusivity_carveouts": carveouts,
        "disclosure_required": True,
    }
    if offer is not None:
        proposal_params["base_fee_cents"] = offer
        proposal_params["total_value_cents"] = offer
    if usage_compensation > 0:
        proposal_params["usage_compensation_cents"] = usage_compensation
    if changes.usage_duration_days is not None:
        proposal_params["term_days"] = changes.usage_duration_days
    proposal = ActionCandidate(
        id=HYPOTHETICAL_PROPOSAL_ID,
        type=ActionType.PROPOSE_USAGE_TERMS,
        target_party=PartyRole.BRAND,
        params=proposal_params,
        description=(
            "Hypothetical: propose a scoped usage package under the assumed terms. "
            "Not a real proposal."
        ),
        expected_effect="Shows whether a narrower package clears the hard requirements.",
        approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
        requires_creator_consent=True,
        rationale="Simulation only: no decision is recorded and nothing is sent.",
    )
    return accept, proposal


class EngineCheck(ContractModel):
    """One deterministic rule verdict from the sandbox, with candidate context."""

    candidate_id: str
    candidate_label: str
    policy_id: str
    severity: ConstraintSeverity
    passed: bool
    reason: str


class PolicyReplay(ContractModel):
    """The recalculated engine result: real rule verdicts before and after."""

    engine_name: str = SANDBOX_ENGINE_NAME
    stage_scope: str = "policy_validation"
    policy_version: str = "policies_v1"
    rule_ids: list[str]
    checks_before: list[EngineCheck]
    checks_after: list[EngineCheck]
    blocked_before: list[str]
    blocked_after: list[str]
    newly_blocked: list[str]
    newly_unblocked: list[str]
    baseline_matches_submitted: bool | None = None
    llm_attached: bool = False
    store_attached: bool = False


def _label(candidate_id: str, candidates: Sequence[ActionCandidate]) -> str:
    if candidate_id in CANDIDATE_LABELS:
        return CANDIDATE_LABELS[candidate_id]
    for candidate in candidates:
        if candidate.id == candidate_id:
            return f"{candidate.type.value}: {candidate.description}"[:160]
    return candidate_id


def _engine_checks(
    checks: Sequence[ConstraintCheck], candidates: Sequence[ActionCandidate]
) -> list[EngineCheck]:
    return [
        EngineCheck(
            candidate_id=check.candidate_id,
            candidate_label=_label(check.candidate_id, candidates),
            policy_id=check.policy_id,
            severity=check.severity,
            passed=check.passed,
            reason=check.reason,
        )
        for check in checks
    ]


def _blocked(checks: Sequence[ConstraintCheck]) -> list[str]:
    return sorted(
        {
            check.candidate_id
            for check in checks
            if not check.passed and check.severity is ConstraintSeverity.BLOCK
        }
    )


def _matches_submitted(
    replayed: Sequence[ConstraintCheck], submitted: Sequence[ConstraintCheck]
) -> bool | None:
    if not submitted:
        return None
    submitted_map = {
        (check.candidate_id, check.policy_id): (check.passed, check.severity) for check in submitted
    }
    replayed_map = {
        (check.candidate_id, check.policy_id): (check.passed, check.severity)
        for check in replayed
        if (check.candidate_id, check.policy_id) in submitted_map
    }
    return bool(submitted_map) and submitted_map == replayed_map


def replay_policies(
    *,
    sandbox: Sandbox,
    state: DealState,
    diagnosis: DiagnosisResult,
    baseline_context: ActionContext,
    hypothetical_context: ActionContext,
    baseline_candidates: Sequence[ActionCandidate],
    hypothetical_candidates_: Sequence[ActionCandidate],
    submitted_checks: Sequence[ConstraintCheck] = (),
) -> tuple[PolicyReplay, bool]:
    """Run the real rule set twice on the same state and compare the verdicts.

    Returns the replay and whether the sandbox's preference state is unchanged.
    """

    checks_before = sandbox.engine.validate_candidates(
        state,
        list(baseline_candidates),
        context=baseline_context,
        diagnosis=diagnosis,
    )
    checks_after = sandbox.engine.validate_candidates(
        state,
        list(hypothetical_candidates_),
        context=hypothetical_context,
        diagnosis=diagnosis,
    )
    preferences_unchanged = sandbox.preferences.capture_state() == sandbox.preference_state_before
    blocked_before = _blocked(checks_before)
    blocked_after = _blocked(checks_after)
    replayed_submitted = [
        check
        for check in checks_before
        if check.candidate_id in {candidate.id for candidate in baseline_candidates}
    ]
    replay = PolicyReplay(
        rule_ids=PolicySet().rule_ids(),
        checks_before=_engine_checks(checks_before, baseline_candidates),
        checks_after=_engine_checks(checks_after, hypothetical_candidates_),
        blocked_before=blocked_before,
        blocked_after=blocked_after,
        newly_blocked=sorted(set(blocked_after) - set(blocked_before)),
        newly_unblocked=sorted(set(blocked_before) - set(blocked_after)),
        baseline_matches_submitted=_matches_submitted(replayed_submitted, submitted_checks),
        llm_attached=sandbox.engine.llm is not None,
        store_attached=hasattr(sandbox.engine, "_store"),
    )
    return replay, preferences_unchanged


__all__ = [
    "CANDIDATE_LABELS",
    "HYPOTHETICAL_ACCEPT_ID",
    "HYPOTHETICAL_PROPOSAL_ID",
    "SANDBOX_ENGINE_NAME",
    "SANDBOX_MANAGER_ID",
    "EngineCheck",
    "PolicyReplay",
    "Sandbox",
    "build_sandbox",
    "hypothetical_candidates",
    "replay_policies",
]
