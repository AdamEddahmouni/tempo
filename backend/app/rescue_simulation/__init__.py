"""W17 - rescue simulator: hypothetical negotiation previews without touching the deal.

Public surface::

    from app.rescue_simulation import (
        SimulationChanges, SimulationSnapshot, build_snapshot, simulate,
    )

    snapshot = build_snapshot(state=state, diagnosis=decision.diagnosis, captured_at=now,
                              candidates=decision.candidates, source_decision_id=decision.id)
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=1_500_000), now)
    result.conditions_affected   # what the assumption resolved or worsened
    result.engine_result         # real policy verdicts before/after, or None

Every run is read-only: no event, decision, preference or database row is
created, and all external actions remain simulated proposals.
"""

from app.rescue_simulation.agreement import (
    MAX_AGREEMENT_COMBINATIONS,
    AgreementAlternative,
    AgreementAnalysis,
    AgreementOutcome,
    derive_search_axes,
    find_minimum_agreements,
)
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
    ConditionId,
    ConditionOutcome,
    ConditionStatus,
    compare_conditions,
    evaluate_conditions,
    unresolved,
)
from app.rescue_simulation.replay import (
    HYPOTHETICAL_ACCEPT_ID,
    HYPOTHETICAL_PROPOSAL_ID,
    CandidateRankingReplay,
    EngineCheck,
    PolicyReplay,
    ReplayScore,
    Sandbox,
    build_sandbox,
    hypothetical_candidates,
    replay_candidates_and_ranking,
    replay_policies,
)
from app.rescue_simulation.sensitivity import (
    SensitivityAnalysis,
    SensitivityMove,
    analyze_sensitivity,
)
from app.rescue_simulation.simulation import (
    RecommendationComparison,
    SimulationGuards,
    SimulationInvariantError,
    SimulationMode,
    SimulationResult,
    StalePreviewError,
    apply_changes,
    ensure_preview_current,
    preview_is_current,
    simulate,
)
from app.rescue_simulation.snapshot import (
    PolicySnapshot,
    SimulationSnapshot,
    build_snapshot,
    canonical_state_hash,
)

__all__ = [
    "HYPOTHETICAL_ACCEPT_ID",
    "HYPOTHETICAL_PROPOSAL_ID",
    "MAX_AGREEMENT_COMBINATIONS",
    "AgreementAlternative",
    "AgreementAnalysis",
    "AgreementOutcome",
    "AppliedChange",
    "CandidateRankingReplay",
    "CompensationPosition",
    "ConditionDelta",
    "ConditionId",
    "ConditionOutcome",
    "ConditionStatus",
    "EngineCheck",
    "PaidUsageChange",
    "PolicyParity",
    "PolicyReplay",
    "PolicySnapshot",
    "RecommendationComparison",
    "ReplayScore",
    "Sandbox",
    "SensitivityAnalysis",
    "SensitivityMove",
    "SimulationChanges",
    "SimulationField",
    "SimulationGuards",
    "SimulationInvariantError",
    "SimulationMode",
    "SimulationResult",
    "SimulationSnapshot",
    "StalePreviewError",
    "analyze_sensitivity",
    "apply_changes",
    "assess_policy_parity",
    "build_sandbox",
    "build_snapshot",
    "canonical_state_hash",
    "compare_conditions",
    "derive_compensation",
    "derive_search_axes",
    "ensure_preview_current",
    "evaluate_conditions",
    "find_minimum_agreements",
    "hypothetical_candidates",
    "preview_is_current",
    "replay_candidates_and_ranking",
    "replay_policies",
    "simulate",
    "unresolved",
]
