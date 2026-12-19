"""W1 implementation of ``DealIntelligenceEngine``.

Stages 0-2 (ingestion, state reconstruction, diagnosis) are implemented here.
Stages 3-5 and 7 (action proposal, constraint validation, ranking, preference
updates) belong to W2 and are injected through ``DecisionStages``. Without them
``decide``/``reevaluate`` raise ``DecisionStagesUnavailable`` - the pipeline
never fabricates actions or rankings itself.

Deal history comes from an injected ``DealBundleSource`` (W5 can supply its
repository); the pipeline keeps no database of its own, only an in-memory
overlay of events passed to ``reevaluate`` and the last decision per deal.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import datetime
from typing import Protocol, runtime_checkable

from app.context import compat
from app.context.bundles import DealBundleSource
from app.context.reconstruct import Reconstruction, StateReconstructor
from app.diagnosis.engine import DiagnosisEngine, DiagnosisReport
from app.domain.context import DealBundle, DealState, Event
from app.domain.intelligence import (
    ActionCandidate,
    ChangeTrigger,
    ConstraintCheck,
    ConstraintSeverity,
    Decision,
    DecisionDiff,
    DecisionExplanation,
    DecisionFeedback,
    DecisionOptions,
    DiagnosisResult,
    DiagnosisStatus,
    FactChange,
    FactChangeType,
    ObjectiveWeights,
    PreferenceSnapshot,
    RankingChange,
    RankingResult,
    RejectedAction,
)
from app.interfaces.llm import LLMClient


class DecisionStagesUnavailable(RuntimeError):
    """Raised when a W2-owned stage is requested but no implementation was injected."""


@runtime_checkable
class DecisionStages(Protocol):
    """The W2-owned part of the engine protocol (stages 3-5 and 7)."""

    def propose_actions(
        self, state: DealState, diagnosis: DiagnosisResult
    ) -> list[ActionCandidate]: ...

    def validate_candidates(
        self, state: DealState, candidates: list[ActionCandidate]
    ) -> list[ConstraintCheck]: ...

    def rank(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: list[ActionCandidate],
        checks: list[ConstraintCheck],
        weights: ObjectiveWeights | None = None,
    ) -> RankingResult: ...

    def record_feedback(
        self, decision_id: str, feedback: DecisionFeedback
    ) -> PreferenceSnapshot: ...


class DealIntelligencePipeline:
    """Implements ``app.interfaces.engine.DealIntelligenceEngine``."""

    def __init__(
        self,
        bundles: DealBundleSource,
        *,
        llm: LLMClient | None = None,
        stages: DecisionStages | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._bundles = bundles
        self._llm = llm
        self._stages = stages
        self._clock = clock
        self._reconstructor = StateReconstructor(llm)
        self._diagnoser = DiagnosisEngine(llm)
        self._overlay: dict[str, list[Event]] = {}
        self._last_reconstruction: dict[str, Reconstruction] = {}
        self._last_report: dict[str, DiagnosisReport] = {}
        self._decisions: dict[str, Decision] = {}
        self._last_decision: dict[str, str] = {}
        self._decision_states: dict[str, DealState] = {}

    # ------------------------------------------------------------ stages 0-2 (W1)
    def bundle(self, deal_id: str) -> DealBundle:
        base = self._bundles.get_bundle(deal_id)
        extra = [
            e for e in self._overlay.get(deal_id, []) if all(e.id != b.id for b in base.events)
        ]
        if not extra:
            return base
        return base.model_copy(update={"events": [*base.events, *extra]})

    def record_event(self, deal_id: str, event: Event) -> bool:
        """Add one event to the in-memory overlay (idempotent by id). Returns True if new.

        Public so a composing engine (W8 ``IntegratedDealEngine``) can implement
        ``reevaluate`` without reaching into pipeline internals. Persisted
        sources (W5) never need this: their bundle already contains the event.
        """
        if event.deal_id != deal_id:
            raise ValueError("event belongs to another deal")
        overlay = self._overlay.setdefault(deal_id, [])
        if any(e.id == event.id for e in overlay):
            return False
        overlay.append(event)
        return True

    @property
    def llm(self) -> LLMClient | None:
        return self._llm

    def reconstruct(self, deal_id: str, *, use_llm: bool = False) -> Reconstruction:
        result = self._reconstructor.reconstruct(
            self.bundle(deal_id), use_llm=use_llm and self._llm is not None
        )
        if use_llm and self._llm is None:
            result.degraded_reasons.append("llm_not_configured")
        self._last_reconstruction[deal_id] = result
        return result

    def reconstruct_state(self, deal_id: str) -> DealState:
        return self.reconstruct(deal_id).state

    def diagnose_report(self, state: DealState, *, use_llm: bool = False) -> DiagnosisReport:
        report = self._diagnoser.diagnose(state, use_llm=use_llm and self._llm is not None)
        self._last_report[state.deal_id] = report
        return report

    def diagnose(self, state: DealState) -> DiagnosisResult:
        return self.diagnose_report(state).result

    # ------------------------------------------------------------ stages 3-5, 7 (W2, injected)
    def _require_stages(self) -> DecisionStages:
        if self._stages is None:
            raise DecisionStagesUnavailable(
                "W2 decision stages (propose/validate/rank/feedback) are not configured for this pipeline"
            )
        return self._stages

    def propose_actions(
        self, state: DealState, diagnosis: DiagnosisResult
    ) -> list[ActionCandidate]:
        return self._require_stages().propose_actions(state, diagnosis)

    def validate_candidates(
        self, state: DealState, candidates: list[ActionCandidate]
    ) -> list[ConstraintCheck]:
        return self._require_stages().validate_candidates(state, candidates)

    def rank(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: list[ActionCandidate],
        checks: list[ConstraintCheck],
        weights: ObjectiveWeights | None = None,
    ) -> RankingResult:
        return self._require_stages().rank(state, diagnosis, candidates, checks, weights)

    def record_feedback(self, decision_id: str, feedback: DecisionFeedback) -> PreferenceSnapshot:
        if decision_id not in self._decisions:
            raise KeyError(f"unknown decision {decision_id}")
        return self._require_stages().record_feedback(decision_id, feedback)

    # ------------------------------------------------------------ full cycle
    def decide(self, deal_id: str, options: DecisionOptions | None = None) -> Decision:
        options = options or DecisionOptions(use_llm=False)
        stages = self._require_stages()
        want_llm = bool(options.use_llm)
        recon = self.reconstruct(deal_id, use_llm=want_llm)
        state = recon.state
        report = self.diagnose_report(state, use_llm=want_llm)
        diagnosis = report.result

        candidates = stages.propose_actions(state, diagnosis)
        checks = stages.validate_candidates(state, candidates)
        ranking = stages.rank(state, diagnosis, candidates, checks, options.weights_override)

        degraded = [*recon.degraded_reasons, *report.degraded_reasons]
        if not want_llm or self._llm is None:
            mode = "rules_only"
        elif degraded:
            mode = "partial"
        else:
            mode = "full"
        if not want_llm:
            degraded = [*degraded, "llm_disabled_by_options"]
        elif self._llm is None and "llm_not_configured" not in degraded:
            degraded = [*degraded, "llm_not_configured"]

        decision_id = (
            "dec_"
            + hashlib.sha1(
                f"{deal_id}|{state.state_hash}|{ranking.weights_version}|{mode}".encode()
            ).hexdigest()[:12]
        )
        decision = Decision(
            id=decision_id,
            deal_id=deal_id,
            created_at=self._clock() if self._clock else state.reconstructed_at,
            state_hash=state.state_hash,
            diagnosis=diagnosis,
            candidates=candidates,
            checks=checks,
            ranking=ranking,
            explanation=self._explain(state, report, candidates, checks, ranking),
            confidence=self._decision_confidence(state, report),
            weights_version=ranking.weights_version,
            **compat.decision_mode_fields(mode, sorted(set(degraded)) if mode != "full" else []),
        )
        self._decisions[decision.id] = decision
        self._decision_states[decision.id] = state
        self._last_decision[deal_id] = decision.id
        return decision

    def reevaluate(self, deal_id: str, new_event: Event) -> DecisionDiff:
        """Record one new event (in-memory overlay, idempotent by event id) and diff the decisions."""
        if new_event.deal_id != deal_id:
            raise ValueError("event belongs to another deal")
        previous_id = self._last_decision.get(deal_id)
        previous = self._decisions[previous_id] if previous_id else self.decide(deal_id)
        before = self._decision_states[previous.id]
        self.record_event(deal_id, new_event)
        current = self.decide(deal_id, DecisionOptions(use_llm=False))
        return self.diff(previous, current, before, self._decision_states[current.id])

    # ------------------------------------------------------------ diff
    @staticmethod
    def diff(
        previous: Decision, current: Decision, before: DealState, after: DealState
    ) -> DecisionDiff:
        fact_changes = _fact_changes(before, after)
        blocker_changes: list[str] = []
        p_primary = (
            previous.diagnosis.primary_code.value if previous.diagnosis.primary_code else None
        )
        c_primary = current.diagnosis.primary_code.value if current.diagnosis.primary_code else None
        if previous.diagnosis.status != current.diagnosis.status:
            blocker_changes.append(
                f"diagnosis status: {previous.diagnosis.status.value} -> {current.diagnosis.status.value}"
            )
        if p_primary != c_primary:
            blocker_changes.append(
                f"primary blocker: {p_primary or 'none'} -> {c_primary or 'none'}"
            )
        p_codes = {h.code.value for h in previous.diagnosis.hypotheses}
        c_codes = {h.code.value for h in current.diagnosis.hypotheses}
        blocker_changes += [f"new hypothesis: {c}" for c in sorted(c_codes - p_codes)]
        blocker_changes += [f"dropped hypothesis: {c}" for c in sorted(p_codes - c_codes)]

        p_rank = {s.candidate_id: (i + 1, s.total) for i, s in enumerate(previous.ranking.ranked)}
        c_rank = {s.candidate_id: (i + 1, s.total) for i, s in enumerate(current.ranking.ranked)}
        ranking_changes = []
        for cid in sorted(set(p_rank) | set(c_rank)):
            b, a = p_rank.get(cid), c_rank.get(cid)
            if b == a:
                continue
            ranking_changes.append(
                RankingChange(
                    candidate_id=cid,
                    before_rank=b[0] if b else None,
                    after_rank=a[0] if a else None,
                    before_score=b[1] if b else None,
                    after_score=a[1] if a else None,
                )
            )
        if not fact_changes and not blocker_changes and not ranking_changes:
            summary = "No material change: the new evidence did not alter the facts, diagnosis or ranking."
        else:
            summary = (
                f"{len(fact_changes)} fact change(s), {len(blocker_changes)} blocker change(s), "
                f"{len(ranking_changes)} ranking change(s)."
            )
            if p_primary != c_primary:
                summary += f" Primary blocker {p_primary or 'none'} -> {c_primary or 'none'}."
        return DecisionDiff(
            deal_id=current.deal_id,
            previous_decision_id=previous.id,
            new_decision_id=current.id,
            fact_changes=fact_changes,
            blocker_changes=blocker_changes,
            ranking_changes=ranking_changes,
            summary=summary,
            **compat.diff_kind_fields(
                state_hash_before=before.state_hash,
                state_hash_after=after.state_hash,
                weights_before=previous.weights_version,
                weights_after=current.weights_version,
            ),
        )

    # ------------------------------------------------------------ explanation
    @staticmethod
    def _decision_confidence(state: DealState, report: DiagnosisReport) -> float:
        result = report.result
        if result.status is DiagnosisStatus.DIAGNOSED and result.hypotheses:
            return round(min(result.hypotheses[0].confidence, max(state.confidence, 0.3)), 3)
        return 0.3

    @staticmethod
    def _explain(
        state: DealState,
        report: DiagnosisReport,
        candidates: list[ActionCandidate],
        checks: list[ConstraintCheck],
        ranking: RankingResult,
    ) -> DecisionExplanation:
        result = report.result
        if result.status is DiagnosisStatus.DIAGNOSED and result.hypotheses:
            top = result.hypotheses[0]
            summary = f"Primary blocker: {top.code.value} (heuristic confidence {top.confidence:.2f}). {top.rationale}"
        elif report.outcome == "healthy_wait":
            summary = "No active blocker: the counterparty committed to a future date; waiting is appropriate."
        elif report.outcome == "terminal":
            summary = "The deal was explicitly declined; there is no stall to rescue."
        else:
            summary = f"Insufficient evidence to name a blocker ({report.abstention_reason})."
        recommended = ranking.recommended_candidate_id
        if recommended:
            chosen = next((c for c in candidates if c.id == recommended), None)
            if chosen is not None:
                summary += f" Recommended next step: {chosen.description}"
        blocked = {
            c.candidate_id: c.reason
            for c in checks
            if not c.passed and c.severity is ConstraintSeverity.BLOCK
        }
        rejected = [
            RejectedAction(candidate_id=cid, reason=reason)
            for cid, reason in sorted(blocked.items())
        ]
        highlights = [ref for h in result.hypotheses[:2] for ref in h.evidence[:2]]
        triggers = [
            ChangeTrigger(
                description=f"Resolve: {u[:120]}",
                if_observed="the missing information is supplied",
                effect="the diagnosis is recomputed and may change",
            )
            for u in result.unknowns[:3]
        ]
        for commitment in state.commitments[:2]:
            triggers.append(
                ChangeTrigger(
                    description=f"Commitment: {commitment.description}",
                    if_observed="the committed date passes without a reply",
                    effect="silence becomes a substantive signal and follow-up actions rise",
                )
            )
        return DecisionExplanation(
            summary=summary,
            evidence_highlights=highlights,
            rejected_actions=rejected,
            what_would_change=triggers,
            unknowns=list(result.unknowns),
        )


def _fact_key(claim) -> str:
    party = compat.claim_party(claim) or "?"
    return f"{claim.subject}.{claim.predicate}@{party}"


def _fact_changes(before: DealState, after: DealState) -> list[FactChange]:
    def current(state: DealState) -> dict[str, object]:
        out: dict[str, object] = {}
        for c in state.claims:
            if c.valid_to is None and c.subject != "security":
                out[_fact_key(c)] = c
        return out

    b, a = current(before), current(after)
    changes: list[FactChange] = []
    for key in sorted(set(b) | set(a)):
        cb, ca = b.get(key), a.get(key)
        if cb is None:
            changes.append(
                FactChange(
                    field=key,
                    change_type=FactChangeType.ADDED,
                    after=repr(ca.value),
                    evidence_ids=[r.event_id for r in ca.evidence],
                )
            )
        elif ca is None:
            changes.append(
                FactChange(field=key, change_type=FactChangeType.REMOVED, before=repr(cb.value))
            )
        elif repr(cb.value) != repr(ca.value):
            changes.append(
                FactChange(
                    field=key,
                    change_type=FactChangeType.VALUE_CHANGED,
                    before=repr(cb.value),
                    after=repr(ca.value),
                    evidence_ids=[r.event_id for r in ca.evidence],
                )
            )
        elif cb.status != ca.status:
            changes.append(
                FactChange(
                    field=key,
                    change_type=FactChangeType.STATUS_CHANGED,
                    before=cb.status.value,
                    after=ca.status.value,
                    evidence_ids=[r.event_id for r in ca.evidence],
                )
            )
    return changes
