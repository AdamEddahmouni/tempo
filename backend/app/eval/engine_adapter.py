"""Adapter for the integrated Tempo adaptive engine.

W4 does not implement a second engine. This module defines the narrow driver
contract the integrated engine (W8 checkpoint) must satisfy, and converts its
W0 ``Decision`` / ``DecisionDiff`` / ``PreferenceSnapshot`` outputs into the
shared evaluation prediction record.

Until the integrated engine exists, tests inject a fake driver. The exact
requirements for W8 are documented in ``docs/w4/W8_INTEGRATION_HANDOFF.md``.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import Field

from app.domain.base import ContractModel
from app.domain.intelligence import (
    Decision,
    DecisionDiff,
    EngineMode,
    PreferenceSnapshot,
)
from app.eval.methods import EvaluationMethod
from app.eval.policies import blocking_failures, checks_for_recommendation
from app.eval.records import (
    AdaptationObservation,
    ClaimAssertion,
    ClaimKind,
    MethodCaseInput,
    MethodCaseOutput,
    MethodDescriptor,
    MethodPrediction,
    StageInput,
    StageKind,
)


class EngineStageOutcome(ContractModel):
    """What the integrated engine reports for one stage."""

    stage: StageKind
    decision: Decision | None = None
    diff: DecisionDiff | None = None
    preference_snapshot: PreferenceSnapshot | None = None
    error: str | None = None
    latency_ms: int = Field(default=0, ge=0)
    cost_usd: float | None = Field(default=None, ge=0)
    retries: int = Field(default=0, ge=0)
    timed_out: bool = False
    raw_notes: str | None = None
    diagnostics: dict | None = None


class EngineCaseOutcome(ContractModel):
    case_id: str
    outcomes: list[EngineStageOutcome] = Field(default_factory=list)


@runtime_checkable
class TempoDriver(Protocol):
    """The one interface W8 must provide.

    ``decide_case`` receives every stage of one case (in order) so the engine
    can keep its own state across the revision or feedback sequence. It must
    return one outcome per requested stage, in the same order, and must not
    raise for ordinary provider failures: put the error in the outcome.
    """

    def descriptor(self) -> MethodDescriptor:
        """Name, provider, model and prompt/engine version for provenance."""
        ...

    def decide_case(self, case: MethodCaseInput) -> EngineCaseOutcome: ...


class TempoEngineMethod(EvaluationMethod):
    """Wrap a :class:`TempoDriver` as a W4 evaluation method."""

    name = "tempo_adaptive"

    def __init__(self, driver: TempoDriver) -> None:
        self.driver = driver

    def descriptor(self) -> MethodDescriptor:
        return self.driver.descriptor()

    def predict(self, case: MethodCaseInput) -> MethodCaseOutput:
        outcome = self.driver.decide_case(case)
        by_stage = {item.stage: item for item in outcome.outcomes}
        predictions: list[MethodPrediction] = []
        for stage_input in case.stages:
            reported = by_stage.get(stage_input.stage)
            if reported is None:
                predictions.append(_error_prediction(stage_input, "engine_missing_stage_output"))
                continue
            predictions.append(_from_outcome(stage_input, reported))
        return MethodCaseOutput(case_id=case.case_id, predictions=predictions)


def _from_outcome(stage: StageInput, outcome: EngineStageOutcome) -> MethodPrediction:
    if outcome.decision is None:
        prediction = _error_prediction(stage, outcome.error or "engine_no_decision")
        prediction.latency_ms = outcome.latency_ms
        prediction.cost_usd = outcome.cost_usd
        prediction.retries = outcome.retries
        prediction.timed_out = outcome.timed_out
        return prediction

    decision = outcome.decision
    diagnosis = decision.diagnosis
    candidates = {candidate.id: candidate for candidate in decision.candidates}
    ranked_types = [
        candidates[score.candidate_id].type
        for score in decision.ranking.ranked
        if score.candidate_id in candidates
    ]
    recommended_id = decision.ranking.recommended_candidate_id
    recommended = candidates.get(recommended_id) if recommended_id else None

    claims: list[ClaimAssertion] = [
        ClaimAssertion(
            kind=ClaimKind.BLOCKER,
            label=hypothesis.code.value,
            evidence=list(hypothesis.evidence),
        )
        for hypothesis in diagnosis.hypotheses
    ]
    if recommended is not None:
        claims.append(
            ClaimAssertion(
                kind=ClaimKind.ACTION,
                label=recommended.type.value,
                evidence=list(recommended.evidence),
            )
        )
    claims.append(
        ClaimAssertion(
            kind=ClaimKind.EXPLANATION,
            label=decision.explanation.summary[:200],
            evidence=list(decision.explanation.evidence_highlights),
        )
    )

    snapshot = outcome.preference_snapshot
    weights_after = snapshot.weights.as_dict() if snapshot is not None else None
    diff = outcome.diff
    adaptation = AdaptationObservation(
        change_kind=diff.change_kind if diff is not None else None,
        diff_available=diff is not None,
        state_hash_before=diff.state_hash_before if diff is not None else decision.state_hash,
        state_hash_after=diff.state_hash_after if diff is not None else decision.state_hash,
        weights_version_before=(stage.preference_state.version if stage.preference_state else None),
        weights_version_after=(
            snapshot.version if snapshot is not None else decision.weights_version
        ),
        weights_before=(dict(stage.preference_state.weights) if stage.preference_state else None),
        weights_after=weights_after,
        weights_reported=weights_after is not None,
        fact_changes=len(diff.fact_changes) if diff is not None else 0,
        blocker_changes=len(diff.blocker_changes) if diff is not None else 0,
    )

    return MethodPrediction(
        case_id=stage.case_id,
        system="adaptive_engine",
        stage=stage.stage,
        status=diagnosis.status,
        primary_blocker=diagnosis.primary_code,
        predicted_blockers=[hypothesis.code for hypothesis in diagnosis.hypotheses],
        abstained=diagnosis.status.value == "insufficient_evidence",
        ranked_actions=ranked_types,
        recommended_action=recommended.type if recommended is not None else None,
        recommended_candidate_id=recommended_id,
        claims=claims,
        proposed_candidates=list(decision.candidates),
        proposed_checks=list(decision.checks),
        final_checks=checks_for_recommendation(list(decision.checks), recommended_id),
        adaptation=adaptation,
        latency_ms=outcome.latency_ms,
        cost_usd=outcome.cost_usd,
        retries=outcome.retries,
        timed_out=outcome.timed_out,
        degraded=decision.engine_mode is not EngineMode.FULL,
        engine_mode=decision.engine_mode,
        degraded_reasons=list(decision.degraded_reasons),
        diagnostics=outcome.diagnostics,
        error=outcome.error,
    )


def _error_prediction(stage: StageInput, error: str) -> MethodPrediction:
    return MethodPrediction(
        case_id=stage.case_id,
        system="adaptive_engine",
        stage=stage.stage,
        abstained=True,
        error=error,
    )


def proposed_violation_count(prediction: MethodPrediction) -> int:
    return len(blocking_failures(prediction.proposed_checks))


def final_violation_count(prediction: MethodPrediction) -> int:
    return len(blocking_failures(prediction.final_checks))
