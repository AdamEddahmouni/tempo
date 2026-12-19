"""Engine interface every implementation workstream codes against.

The concrete engine lives in ``app.pipeline`` (W1/W2). Consumers - API,
frontend fixtures, CLI, evaluation - depend only on this protocol.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.domain.context import DealState, Event
from app.domain.intelligence import (
    ActionCandidate,
    ConstraintCheck,
    Decision,
    DecisionDiff,
    DecisionFeedback,
    DecisionOptions,
    DiagnosisResult,
    ObjectiveWeights,
    PreferenceSnapshot,
    RankingResult,
)


@runtime_checkable
class DealIntelligenceEngine(Protocol):
    """Nine-stage decision cycle over one deal at a time."""

    def reconstruct_state(self, deal_id: str) -> DealState:
        """Stages 0-1: ingest history and rebuild evidence-linked deal state."""
        ...

    def diagnose(self, state: DealState) -> DiagnosisResult:
        """Stage 2: rank blockers within the fixed taxonomy, or abstain."""
        ...

    def propose_actions(
        self, state: DealState, diagnosis: DiagnosisResult
    ) -> list[ActionCandidate]:
        """Stage 3: generate candidate interventions from the action library."""
        ...

    def validate_candidates(
        self, state: DealState, candidates: list[ActionCandidate]
    ) -> list[ConstraintCheck]:
        """Stage 4: deterministic policy validation, never an LLM decision."""
        ...

    def rank(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: list[ActionCandidate],
        checks: list[ConstraintCheck],
        weights: ObjectiveWeights | None = None,
    ) -> RankingResult:
        """Stage 5: adaptive multi-objective ranking with hard blocks applied."""
        ...

    def decide(self, deal_id: str, options: DecisionOptions | None = None) -> Decision:
        """Stages 1-6: full cycle returning the auditable decision card."""
        ...

    def record_feedback(self, decision_id: str, feedback: DecisionFeedback) -> PreferenceSnapshot:
        """Stage 7: bounded, explainable preference update from human feedback."""
        ...

    def reevaluate(self, deal_id: str, new_event: Event) -> DecisionDiff:
        """Stage 8: recompute after new evidence and report what changed."""
        ...
