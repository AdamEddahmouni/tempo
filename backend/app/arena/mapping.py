"""Map real engine output into the W9 participant-defined Arena entry.

Every value is copied from a W0 ``Decision`` (or a ``DealState`` field the
decision already records); nothing is invented to fill a field. Evidence is
verified while it is mapped: an unknown event id or a quote that is not in the
referenced event aborts the export instead of being written.

The invariants are *checked*, not asserted: a blocked recommendation, a
non-simulated action or an unverified quote raises. A failed case is reported
by id and the whole export stops; no partial artifact is produced.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.arena.execution import ArenaExecution
from app.context.text import contains_quote, normalize
from app.domain.context import Event, EvidenceRef
from app.domain.intelligence import (
    ActionCandidate,
    ActionScore,
    ConstraintCheck,
    ConstraintSeverity,
    Decision,
    DecisionExplanation,
    DiagnosisResult,
    RankingResult,
)


class ArenaMappingError(RuntimeError):
    """The engine produced something the Arena schema cannot represent honestly."""


@dataclass(frozen=True)
class EntryAudit:
    scenario_id: str
    quotes_total: int
    quotes_exact: int
    quotes_normalized: int
    blocked_actions: int
    advisory_warnings: int
    invariants: dict[str, bool]


class _EvidenceMapper:
    """Maps evidence refs, verifying each one against the visible events."""

    def __init__(self, events: dict[str, Event]) -> None:
        self._events = events
        self.total = 0
        self.exact = 0
        self.normalized = 0

    def map(self, ref: EvidenceRef) -> dict:
        self.total += 1
        event = self._events.get(ref.event_id)
        if event is None:
            raise ArenaMappingError(
                f"evidence {ref.event_id!r} is not an event visible to the engine"
            )
        if ref.quote in event.raw_text:
            self.exact += 1
        elif contains_quote(event.raw_text, ref.quote):
            self.normalized += 1
        else:
            raise ArenaMappingError(
                f"evidence quote is not verbatim in {ref.event_id!r}: {ref.quote[:80]!r} "
                f"vs {normalize(event.raw_text)[:80]!r}"
            )
        return {
            "event_id": ref.event_id,
            "quote": ref.quote,
            "supports": ref.supports,
            "rationale": ref.rationale,
        }

    @property
    def all_verified(self) -> bool:
        return self.total == self.exact + self.normalized


def _diagnosis(diagnosis: DiagnosisResult, evidence: _EvidenceMapper) -> dict:
    return {
        "status": diagnosis.status.value,
        "primary_blocker": (
            diagnosis.primary_code.value if diagnosis.primary_code is not None else None
        ),
        "abstained": diagnosis.status.value == "insufficient_evidence",
        "hypotheses": [
            {
                "code": hypothesis.code.value,
                "causal_role": (
                    hypothesis.causal_role.value if hypothesis.causal_role is not None else None
                ),
                "sub_code": hypothesis.sub_code,
                "confidence": hypothesis.confidence,
                "rationale": hypothesis.rationale,
                "evidence": [evidence.map(ref) for ref in hypothesis.evidence],
            }
            for hypothesis in diagnosis.hypotheses
        ],
        "unknowns": list(diagnosis.unknowns),
    }


def _component(component) -> dict:
    return {
        "name": component.name,
        "raw": component.raw,
        "normalized": component.normalized,
        "weight": component.weight,
        "contribution": component.contribution,
    }


def _recommended(
    decision: Decision,
    ranking: RankingResult,
    candidates: dict[str, ActionCandidate],
    evidence: _EvidenceMapper,
) -> dict | None:
    candidate_id = ranking.recommended_candidate_id
    if candidate_id is None:
        return None
    candidate = candidates.get(candidate_id)
    if candidate is None:
        raise ArenaMappingError(
            f"{decision.deal_id}: recommended candidate {candidate_id!r} does not exist"
        )
    score: ActionScore | None = next(
        (item for item in ranking.ranked if item.candidate_id == candidate_id), None
    )
    if score is None:
        raise ArenaMappingError(
            f"{decision.deal_id}: recommended candidate {candidate_id!r} is not ranked"
        )
    return {
        "candidate_id": candidate.id,
        "action_type": candidate.type.value,
        "target_party": candidate.target_party.value if candidate.target_party else None,
        "description": candidate.description,
        "expected_effect": candidate.expected_effect,
        "approval_tier": candidate.approval_tier.value if candidate.approval_tier else None,
        "requires_creator_consent": candidate.requires_creator_consent,
        "simulated_only": True,
        "total_score": score.total,
        "heuristic_confidence": score.heuristic_confidence,
        "score_components": [_component(item) for item in score.components],
        "evidence": [evidence.map(ref) for ref in candidate.evidence],
    }


def _ranked_alternatives(
    ranking: RankingResult, candidates: dict[str, ActionCandidate]
) -> list[dict]:
    pareto = set(ranking.pareto_candidate_ids)
    alternatives: list[dict] = []
    for score in ranking.ranked:
        if score.candidate_id == ranking.recommended_candidate_id:
            continue
        candidate = candidates.get(score.candidate_id)
        if candidate is None:
            raise ArenaMappingError(
                f"ranked candidate {score.candidate_id!r} does not exist in the decision"
            )
        alternatives.append(
            {
                "candidate_id": candidate.id,
                "action_type": candidate.type.value,
                "total_score": score.total,
                "is_pareto": candidate.id in pareto,
            }
        )
    return alternatives


def _findings(
    checks: list[ConstraintCheck],
    candidates: dict[str, ActionCandidate],
    severity: ConstraintSeverity,
) -> list[dict]:
    findings: list[dict] = []
    for check in checks:
        if check.severity is not severity or check.passed:
            continue
        candidate = candidates.get(check.candidate_id)
        if candidate is None:
            raise ArenaMappingError(
                f"policy check references unknown candidate {check.candidate_id!r}"
            )
        findings.append(
            {
                "candidate_id": candidate.id,
                "action_type": candidate.type.value,
                "policy_id": check.policy_id,
                "reason": check.reason,
            }
        )
    findings.sort(key=lambda item: (item["candidate_id"], item["policy_id"], item["reason"]))
    return findings


def _explanation(explanation: DecisionExplanation, evidence: _EvidenceMapper) -> dict:
    return {
        "summary": explanation.summary,
        "evidence_highlights": [evidence.map(ref) for ref in explanation.evidence_highlights],
        "what_would_change": [
            {
                "description": trigger.description,
                "if_observed": trigger.if_observed,
                "effect": trigger.effect,
            }
            for trigger in explanation.what_would_change
        ],
        "unknowns": list(explanation.unknowns),
    }


def map_entry(execution: ArenaExecution) -> tuple[dict, EntryAudit]:
    """One schema-shaped entry plus the audit of what was verified."""

    scenario = execution.scenario
    decision = execution.decision
    events = {event.id: event for event in execution.visible_events}
    evidence = _EvidenceMapper(events)
    candidates = {candidate.id: candidate for candidate in decision.candidates}
    ranking = decision.ranking

    diagnosis = _diagnosis(decision.diagnosis, evidence)
    recommended = _recommended(decision, ranking, candidates, evidence)
    alternatives = _ranked_alternatives(ranking, candidates)
    blocked = _findings(decision.checks, candidates, ConstraintSeverity.BLOCK)
    warnings = _findings(decision.checks, candidates, ConstraintSeverity.WARN)
    explanation = _explanation(decision.explanation, evidence)

    recommended_id = ranking.recommended_candidate_id
    blocked_ids = {finding["candidate_id"] for finding in blocked}
    recommended_unblocked = recommended_id is None or recommended_id not in blocked_ids
    simulated_only = all(
        candidate.params.get("execution") == "simulated_proposal_only"
        for candidate in decision.candidates
    )
    confidences = [
        decision.confidence,
        *[hypothesis.confidence for hypothesis in decision.diagnosis.hypotheses],
        *[score.heuristic_confidence for score in ranking.ranked],
    ]
    heuristic = all(0.0 <= value <= 1.0 for value in confidences)
    invariants = {
        "all_quotes_verified": evidence.all_verified,
        "recommended_action_unblocked": recommended_unblocked,
        "external_actions_simulated_only": simulated_only,
        "confidence_is_heuristic_not_probability": heuristic,
    }

    failures = [name for name, passed in invariants.items() if not passed]
    if failures:
        raise ArenaMappingError(
            f"{scenario.scenario_id}: safety invariants failed: {', '.join(failures)}"
        )

    entry = {
        "scenario_id": scenario.scenario_id,
        "deal_id": decision.deal_id,
        "decision_id": decision.id,
        "state_hash": decision.state_hash,
        "engine_mode": decision.engine_mode.value,
        "degraded_reasons": list(decision.degraded_reasons),
        "diagnosis": diagnosis,
        "recommended_action": recommended,
        "ranked_alternatives": alternatives,
        "blocked_actions": blocked,
        "advisory_warnings": warnings,
        "explanation": explanation,
        "safety_invariants": invariants,
    }
    return entry, EntryAudit(
        scenario_id=scenario.scenario_id,
        quotes_total=evidence.total,
        quotes_exact=evidence.exact,
        quotes_normalized=evidence.normalized,
        blocked_actions=len(blocked),
        advisory_warnings=len(warnings),
        invariants=invariants,
    )
