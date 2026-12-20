"""Multi-objective ranking with hard-block exclusion and a Pareto view.

* Only candidates with no failed ``BLOCK`` check are eligible for ranking and
  recommendation; blocked candidates stay visible in the decision's checks and
  rejected-actions explanation.
* Scores use the fixed anchors from :mod:`app.actions.scoring`, never a local
  min-max over the current candidate set.
* Ties break deterministically by candidate id, so the same inputs always
  produce the same ordering.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from app.actions.context import ActionContext
from app.actions.policies import PolicySet
from app.actions.scoring import ScoringDetail, component_values, score_candidate
from app.domain.context import DealState
from app.domain.intelligence import (
    ActionCandidate,
    ActionScore,
    ConstraintCheck,
    DiagnosisResult,
    ObjectiveWeights,
    RankingResult,
)

DEFAULT_WEIGHTS = ObjectiveWeights(
    expected_progress=0.30,
    revenue_impact=0.20,
    relationship_risk=0.15,
    time_to_effect=0.10,
    evidence_confidence=0.15,
    preference_fit=0.10,
)


@dataclass(frozen=True)
class RankingDetail:
    """Ranking plus the per-objective rationale kept out of the shared contract."""

    ranking: RankingResult
    scoring_notes: Mapping[str, Mapping[str, str]]
    blocked_candidate_ids: tuple[str, ...]


def pareto_candidate_ids(scores: Sequence[ActionScore]) -> list[str]:
    """Ids on the Pareto frontier (all objectives maximize, ties kept)."""

    vectors = {score.candidate_id: component_values(score) for score in scores}
    frontier: list[str] = []
    for candidate_id, vector in vectors.items():
        dominated = False
        for other_id, other in vectors.items():
            if other_id == candidate_id:
                continue
            if all(other[key] >= vector[key] for key in vector) and any(
                other[key] > vector[key] for key in vector
            ):
                dominated = True
                break
        if not dominated:
            frontier.append(candidate_id)
    return sorted(frontier)


class Ranker:
    """Scores and orders admissible candidates."""

    @staticmethod
    def _admission_checks(
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: Sequence[ActionCandidate],
        checks: Iterable[ConstraintCheck],
        context: ActionContext,
    ) -> list[ConstraintCheck]:
        """Final independent deterministic admission: re-run every hard rule fresh.

        Callers may pass subset/stale/forged checks, ranking overrides, model
        suggestions or preference re-evaluations. None of those can remove a
        candidate that fails a current policy check from the blocked set.
        """

        supplied = list(checks)
        fresh = PolicySet().validate(state, candidates, context, diagnosis)
        return supplied + fresh

    def score_candidates(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: Iterable[ActionCandidate],
        checks: Iterable[ConstraintCheck],
        context: ActionContext,
        weights: ObjectiveWeights,
        *,
        _precomputed_checks: Sequence[ConstraintCheck] | None = None,
    ) -> list[ScoringDetail]:
        candidate_list = list(candidates)
        merged = (
            list(_precomputed_checks)
            if _precomputed_checks is not None
            else self._admission_checks(state, diagnosis, candidate_list, checks, context)
        )
        blocked = PolicySet.blocked_candidate_ids(merged)
        details = [
            score_candidate(candidate, state, diagnosis, context, weights)
            for candidate in candidate_list
            if candidate.id not in blocked
        ]
        return sorted(details, key=lambda detail: (-detail.score.total, detail.score.candidate_id))

    def rank_with_detail(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: Sequence[ActionCandidate],
        checks: Sequence[ConstraintCheck],
        context: ActionContext,
        weights: ObjectiveWeights | None = None,
        weights_version: str = "weights_v1",
    ) -> RankingDetail:
        effective_weights = weights or DEFAULT_WEIGHTS
        candidate_list = list(candidates)
        merged_checks = self._admission_checks(
            state, diagnosis, candidate_list, checks, context
        )
        blocked = PolicySet.blocked_candidate_ids(merged_checks)
        details = self.score_candidates(
            state,
            diagnosis,
            candidate_list,
            merged_checks,
            context,
            effective_weights,
            _precomputed_checks=merged_checks,
        )
        scores = [detail.score for detail in details]
        ranking = RankingResult(
            ranked=scores,
            recommended_candidate_id=scores[0].candidate_id if scores else None,
            pareto_candidate_ids=pareto_candidate_ids(scores),
            weights=effective_weights,
            weights_version=weights_version,
        )
        notes = {detail.score.candidate_id: detail.notes for detail in details}
        return RankingDetail(
            ranking=ranking,
            scoring_notes=notes,
            blocked_candidate_ids=tuple(sorted(blocked)),
        )

    def rank(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: Sequence[ActionCandidate],
        checks: Sequence[ConstraintCheck],
        context: ActionContext,
        weights: ObjectiveWeights | None = None,
        weights_version: str = "weights_v1",
    ) -> RankingResult:
        return self.rank_with_detail(
            state, diagnosis, candidates, checks, context, weights, weights_version
        ).ranking
