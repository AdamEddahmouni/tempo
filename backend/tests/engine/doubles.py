"""TEST DOUBLE ONLY - this is NOT the W2 decision layer.

``LabelledTestDecisionStages`` satisfies the ``DecisionStages`` protocol with
the smallest possible deterministic behaviour so W1's pipeline wiring can be
tested. It proposes one fixed candidate, passes every check and ranks it first.
It must never be used outside tests or presented as W2 functionality.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.domain.context import DealState
from app.domain.intelligence import (
    ActionCandidate,
    ActionScore,
    ActionType,
    ConstraintCheck,
    ConstraintSeverity,
    DecisionFeedback,
    DiagnosisResult,
    ObjectiveWeights,
    PreferenceSnapshot,
    RankingResult,
)

TEST_DOUBLE_LABEL = "w1-test-double-not-w2"
_WEIGHTS = ObjectiveWeights(
    expected_progress=0.3,
    revenue_impact=0.2,
    relationship_risk=0.15,
    time_to_effect=0.1,
    evidence_confidence=0.15,
    preference_fit=0.1,
)


class LabelledTestDecisionStages:
    label = TEST_DOUBLE_LABEL

    def __init__(self) -> None:
        self.calls: list[str] = []

    def propose_actions(
        self, state: DealState, diagnosis: DiagnosisResult
    ) -> list[ActionCandidate]:
        self.calls.append("propose")
        primary = diagnosis.primary_code.value if diagnosis.primary_code else "none"
        return [
            ActionCandidate(
                id=f"act_test_{primary}",
                type=ActionType.REQUEST_CLARIFICATION,
                description=f"[{TEST_DOUBLE_LABEL}] placeholder for blocker {primary}",
                expected_effect="test-only placeholder",
            )
        ]

    def validate_candidates(
        self, state: DealState, candidates: list[ActionCandidate]
    ) -> list[ConstraintCheck]:
        self.calls.append("validate")
        return [
            ConstraintCheck(
                candidate_id=c.id,
                policy_id="test_double",
                severity=ConstraintSeverity.INFO,
                passed=True,
                reason=TEST_DOUBLE_LABEL,
            )
            for c in candidates
        ]

    def rank(self, state, diagnosis, candidates, checks, weights=None) -> RankingResult:
        self.calls.append("rank")
        ranked = [
            ActionScore(candidate_id=c.id, total=0.0, heuristic_confidence=0.1) for c in candidates
        ]
        return RankingResult(
            ranked=ranked,
            recommended_candidate_id=ranked[0].candidate_id if ranked else None,
            weights=weights or _WEIGHTS,
            weights_version=TEST_DOUBLE_LABEL,
        )

    def record_feedback(self, decision_id: str, feedback: DecisionFeedback) -> PreferenceSnapshot:
        self.calls.append("feedback")
        return PreferenceSnapshot(
            version=TEST_DOUBLE_LABEL,
            weights=_WEIGHTS,
            updated_at=datetime(2026, 12, 18, tzinfo=timezone.utc),
        )
