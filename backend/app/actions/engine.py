"""W2 action engine: generate -> validate -> rank -> explain -> learn -> re-evaluate.

The engine is deliberately independent of W1's pipeline: every method takes a
reconstructed :class:`~app.domain.context.DealState` and a
:class:`~app.domain.intelligence.DiagnosisResult`, so W1 can call the pieces in
its own orchestration or use :class:`ActionEngine` end to end.

Adaptation has exactly two modes:

* factual - :meth:`ActionEngine.reevaluate` takes a new state/diagnosis while
  the preference weights stay fixed;
* preference - :meth:`ActionEngine.record_feedback` re-ranks the same facts
  under an updated weight snapshot.

Nothing here sends, signs, pays or commits anything: every candidate is a
simulated proposal behind a human approval tier.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone

from app.actions.context import ActionContext
from app.actions.diff import build_decision_diff
from app.actions.library import CandidateLibrary
from app.actions.policies import PolicySet
from app.actions.preferences import (
    PreferenceManager,
    PreferenceOutcome,
    normalize_weights,
)
from app.actions.proposals import ProposalReport, propose_with_llm
from app.actions.ranking import Ranker, RankingDetail
from app.domain.context import DealState, Event, EvidenceRef
from app.domain.intelligence import (
    ActionCandidate,
    CandidateSource,
    ChangeTrigger,
    ConstraintCheck,
    ConstraintSeverity,
    Decision,
    DecisionDiff,
    DecisionExplanation,
    DecisionFeedback,
    DecisionOptions,
    DecisionStatus,
    DiagnosisResult,
    EngineMode,
    FeedbackVerdict,
    ObjectiveWeights,
    PreferenceSnapshot,
    RankingResult,
    RejectedAction,
)
from app.interfaces.llm import LLMClient
from app.observability import record_rejection

POLICY_VERSION = "policies_v1"

#: Human wording for an approval tier; the enum itself is audit data, not prose.
APPROVAL_TIER_LABELS = {
    "tier_a_internal": "internal review",
    "tier_b_external_info": "external information request",
    "tier_c_commercial_legal": "commercial and legal review",
}


@dataclass(frozen=True)
class DecisionCycle:
    decision: Decision
    context: ActionContext
    llm_report: ProposalReport
    scoring_notes: Mapping[str, Mapping[str, str]]
    blocked_candidate_ids: tuple[str, ...]


@dataclass(frozen=True)
class FeedbackResult:
    outcome: PreferenceOutcome
    decision_before: Decision
    decision_after: Decision | None
    diff: DecisionDiff | None


@dataclass(frozen=True)
class ReEvaluation:
    decision: Decision
    diff: DecisionDiff


def _decision_id(deal_id: str, state_hash: str | None, weights_version: str) -> str:
    digest = (state_hash or "nohash")[:10]
    raw = f"dec_{deal_id}_{digest}_{weights_version}"
    return re.sub(r"[^a-zA-Z0-9_.:-]+", "_", raw)


def _dedupe_refs(refs: Sequence[EvidenceRef], limit: int = 6) -> list[EvidenceRef]:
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


_POLICY_TRIGGERS: dict[str, tuple[str, str]] = {
    "policy_creator_consent_required": (
        "The creator gives explicit consent",
        "acceptance and rights commitments become admissible",
    ),
    "policy_rate_floor": (
        "The offer meets the creator's rate floor",
        "low offers stop being blocked on compensation",
    ),
    "policy_usage_compensation": (
        "The brand prices paid or perpetual usage separately",
        "usage proposals become admissible",
    ),
    "policy_exclusivity_conflict": (
        "A carve-out (or an end date) removes the rival exclusivity overlap",
        "exclusivity-related options become admissible",
    ),
    "policy_exclusivity_limit": (
        "Exclusivity is capped at the creator's maximum",
        "the exclusivity check stops blocking",
    ),
    "policy_disclosure_compliance": (
        "The disclosure is restored above the fold",
        "legal-risk candidates stop being blocked",
    ),
    "policy_account_level_whitelisting": (
        "Creator consent for account-level access is recorded",
        "account-access proposals become admissible",
    ),
    "policy_ai_likeness_training": (
        "Legal review and creator approval for AI-likeness rights are recorded",
        "AI-rights candidates become admissible",
    ),
    "policy_no_post_rejection_chase": (
        "The counterparty reopens the conversation",
        "follow-up and counter options become admissible again",
    ),
    "policy_known_fact_consistency": (
        "The verified figure is corrected or the candidate is re-based on it",
        "the stale-figure block clears",
    ),
    "policy_creator_boundaries": (
        "The creator relaxes the stated boundary in writing",
        "the boundary block clears",
    ),
    "policy_brand_budget_limit": (
        "An authorized budget increase arrives",
        "higher acceptance and counter options become possible",
    ),
}


class ActionEngine:
    """Composable implementation of the W2 stage of the decision cycle."""

    def __init__(
        self,
        *,
        llm: LLMClient | None = None,
        policies: PolicySet | None = None,
        preferences: PreferenceManager | None = None,
        library: CandidateLibrary | None = None,
        ranker: Ranker | None = None,
        now: Callable[[], datetime] | None = None,
        manager_id: str = "manager_default",
        context_provider: Callable[[DealState, datetime], ActionContext] | None = None,
    ) -> None:
        self.llm = llm
        self.context_provider = context_provider
        self.policies = policies or PolicySet()
        self.preferences = preferences or PreferenceManager(manager_id=manager_id)
        self.library = library or CandidateLibrary()
        self.ranker = ranker or Ranker()
        self._clock = now or (lambda: datetime.now(timezone.utc))

    def _now(self) -> datetime:
        return self._clock()

    # -- context ------------------------------------------------------------
    def context_for(self, state: DealState, context: ActionContext | None = None) -> ActionContext:
        if context is not None:
            return context
        if self.context_provider is not None:
            # W8: the integrated engine injects persisted policies and thresholds here.
            return self.context_provider(state, self._now())
        return ActionContext.from_state(state, now=self._now())

    # -- stage 3: candidate generation --------------------------------------
    def propose_actions(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        context: ActionContext | None = None,
        *,
        use_llm: bool = True,
    ) -> list[ActionCandidate]:
        return self._propose_with_report(state, diagnosis, context, use_llm=use_llm)[0]

    def _propose_with_report(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        context: ActionContext | None,
        *,
        use_llm: bool,
    ) -> tuple[list[ActionCandidate], ProposalReport]:
        resolved = self.context_for(state, context)
        candidates = self.library.generate(state, diagnosis, resolved)
        if not use_llm:
            return candidates, ProposalReport(degraded_reason="llm_not_requested")
        return propose_with_llm(self.llm, state, diagnosis, resolved, candidates)

    # -- stage 4: deterministic validation ----------------------------------
    def validate_candidates(
        self,
        state: DealState,
        candidates: Sequence[ActionCandidate],
        context: ActionContext | None = None,
        diagnosis: DiagnosisResult | None = None,
    ) -> list[ConstraintCheck]:
        resolved = self.context_for(state, context)
        return self.policies.validate(state, candidates, resolved, diagnosis)

    # -- stage 5: ranking ----------------------------------------------------
    def rank(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: Sequence[ActionCandidate],
        checks: Sequence[ConstraintCheck],
        weights: ObjectiveWeights | None = None,
        context: ActionContext | None = None,
        weights_version: str = "weights_v1",
    ) -> RankingResult:
        resolved = self.context_for(state, context)
        return self.ranker.rank(
            state, diagnosis, candidates, checks, resolved, weights, weights_version
        )

    # -- full decision ------------------------------------------------------
    def build_cycle(
        self,
        deal_id: str,
        state: DealState,
        diagnosis: DiagnosisResult,
        *,
        context: ActionContext | None = None,
        options: DecisionOptions | None = None,
    ) -> DecisionCycle:
        resolved = self.context_for(state, context)
        use_llm = options.use_llm if options is not None else True
        candidates, report = self._propose_with_report(state, diagnosis, resolved, use_llm=use_llm)
        checks = self.validate_candidates(state, candidates, resolved, diagnosis)
        weights, weights_version = self._weights_for(resolved, options)
        detail: RankingDetail = self.ranker.rank_with_detail(
            state, diagnosis, candidates, checks, resolved, weights, weights_version
        )
        self._annotate_proposal_diagnostics(
            report, candidates, checks, detail.scoring_notes
        )
        ranking = detail.ranking
        explanation = self._explain(state, diagnosis, candidates, checks, ranking, resolved)
        confidence = self._confidence(diagnosis, ranking)
        engine_mode, degraded = self._engine_mode(use_llm, report)
        decision = Decision(
            id=_decision_id(deal_id, state.state_hash, weights_version),
            deal_id=deal_id,
            created_at=self._now(),
            state_hash=state.state_hash,
            diagnosis=diagnosis,
            candidates=candidates,
            checks=checks,
            ranking=ranking,
            explanation=explanation,
            confidence=confidence,
            status=DecisionStatus.PROPOSED,
            engine_mode=engine_mode,
            degraded_reasons=degraded,
            policy_version=POLICY_VERSION,
            weights_version=weights_version,
        )
        return DecisionCycle(
            decision=decision,
            context=resolved,
            llm_report=report,
            scoring_notes=detail.scoring_notes,
            blocked_candidate_ids=detail.blocked_candidate_ids,
        )

    def build_decision(
        self,
        deal_id: str,
        state: DealState,
        diagnosis: DiagnosisResult,
        *,
        context: ActionContext | None = None,
        options: DecisionOptions | None = None,
    ) -> Decision:
        return self.build_cycle(
            deal_id, state, diagnosis, context=context, options=options
        ).decision

    # -- preference adaptation ---------------------------------------------
    def record_feedback(
        self,
        decision: Decision,
        feedback: DecisionFeedback,
        *,
        state: DealState,
        diagnosis: DiagnosisResult,
        context: ActionContext | None = None,
    ) -> FeedbackResult:
        resolved = self.context_for(state, context)

        edited_checks: Sequence[ConstraintCheck] | None = None
        if feedback.verdict is FeedbackVerdict.EDIT and feedback.edited_action is not None:
            edited_checks = self.validate_candidates(
                state, [feedback.edited_action], resolved, diagnosis
            )

        outcome = self.preferences.apply_feedback(
            decision,
            feedback,
            edited_action_checks=edited_checks,
            now=self._now(),
        )
        if not outcome.applied:
            return FeedbackResult(
                outcome=outcome,
                decision_before=decision,
                decision_after=None,
                diff=None,
            )

        candidates = list(decision.candidates)
        checks = list(decision.checks)
        if feedback.verdict is FeedbackVerdict.EDIT and feedback.edited_action is not None:
            edited = feedback.edited_action
            candidates = [candidate for candidate in candidates if candidate.id != edited.id]
            checks = [check for check in checks if check.candidate_id != edited.id]
            candidates.append(edited)
            checks.extend(edited_checks or ())

        snapshot = outcome.snapshot
        detail = self.ranker.rank_with_detail(
            state,
            diagnosis,
            candidates,
            checks,
            resolved,
            snapshot.weights,
            snapshot.version,
        )
        explanation = self._explain(state, diagnosis, candidates, checks, detail.ranking, resolved)
        after = Decision(
            id=_decision_id(decision.deal_id, state.state_hash, snapshot.version),
            deal_id=decision.deal_id,
            created_at=self._now(),
            state_hash=state.state_hash,
            diagnosis=diagnosis,
            candidates=candidates,
            checks=checks,
            ranking=detail.ranking,
            explanation=explanation,
            confidence=self._confidence(diagnosis, detail.ranking),
            status=DecisionStatus.PROPOSED,
            engine_mode=decision.engine_mode,
            degraded_reasons=list(decision.degraded_reasons),
            policy_version=decision.policy_version,
            weights_version=snapshot.version,
        )
        diff = build_decision_diff(decision, after, state_before=state, state_after=state)
        return FeedbackResult(
            outcome=outcome,
            decision_before=decision,
            decision_after=after,
            diff=diff,
        )

    def record_feedback_snapshot(
        self,
        decision: Decision,
        feedback: DecisionFeedback,
        *,
        state: DealState,
        diagnosis: DiagnosisResult,
        context: ActionContext | None = None,
    ) -> PreferenceSnapshot:
        """Protocol-shaped helper: returns only the updated snapshot."""

        return self.record_feedback(
            decision, feedback, state=state, diagnosis=diagnosis, context=context
        ).outcome.snapshot

    # -- factual adaptation -------------------------------------------------
    def reevaluate(
        self,
        previous_decision: Decision,
        previous_state: DealState,
        new_state: DealState,
        new_diagnosis: DiagnosisResult,
        *,
        new_event: Event | None = None,
        context: ActionContext | None = None,
        options: DecisionOptions | None = None,
    ) -> ReEvaluation:
        cycle = self.build_cycle(
            new_state.deal_id, new_state, new_diagnosis, context=context, options=options
        )
        diff = build_decision_diff(
            previous_decision,
            cycle.decision,
            state_before=previous_state,
            state_after=new_state,
        )
        return ReEvaluation(decision=cycle.decision, diff=diff)

    def reevaluate_preferences(
        self,
        previous_decision: Decision,
        state: DealState,
        diagnosis: DiagnosisResult,
        snapshot: PreferenceSnapshot,
        *,
        context: ActionContext | None = None,
    ) -> ReEvaluation:
        """Re-rank the same facts under a new preference snapshot."""

        resolved = self.context_for(state, context)
        detail = self.ranker.rank_with_detail(
            state,
            diagnosis,
            previous_decision.candidates,
            previous_decision.checks,
            resolved,
            snapshot.weights,
            snapshot.version,
        )
        explanation = self._explain(
            state,
            diagnosis,
            previous_decision.candidates,
            previous_decision.checks,
            detail.ranking,
            resolved,
        )
        decision = Decision(
            id=_decision_id(previous_decision.deal_id, state.state_hash, snapshot.version),
            deal_id=previous_decision.deal_id,
            created_at=self._now(),
            state_hash=state.state_hash,
            diagnosis=diagnosis,
            candidates=previous_decision.candidates,
            checks=previous_decision.checks,
            ranking=detail.ranking,
            explanation=explanation,
            confidence=self._confidence(diagnosis, detail.ranking),
            status=DecisionStatus.PROPOSED,
            engine_mode=previous_decision.engine_mode,
            degraded_reasons=list(previous_decision.degraded_reasons),
            policy_version=previous_decision.policy_version,
            weights_version=snapshot.version,
        )
        diff = build_decision_diff(
            previous_decision, decision, state_before=state, state_after=state
        )
        return ReEvaluation(decision=decision, diff=diff)

    # -- helpers ------------------------------------------------------------
    def _weights_for(
        self, context: ActionContext, options: DecisionOptions | None
    ) -> tuple[ObjectiveWeights, str]:
        snapshot = self.preferences.effective_snapshot(
            deal_id=context.deal_id,
            creator_id=context.creator_id,
            brand_id=context.brand_id,
            manager_id=context.manager_id,
            now=self._now(),
        )
        if options is not None and options.weights_override is not None:
            override = normalize_weights(options.weights_override.as_dict())
            return override, f"{snapshot.version}_override"
        return snapshot.weights, snapshot.version

    @staticmethod
    def _annotate_proposal_diagnostics(
        report: ProposalReport,
        candidates: Sequence[ActionCandidate],
        checks: Sequence[ConstraintCheck],
        scoring_notes: Mapping[str, Mapping[str, str]],
    ) -> None:
        """Record downstream policy, consent and scoring outcomes for model candidates.

        Parser-level ProposalReport diagnostics are complete before validation runs;
        this additive pass keeps blocked/warned model candidates and their policy
        reasons visible in the same sanitized diagnostics contract.
        """

        diag = report.diagnostics
        if not isinstance(diag, dict) or not diag:
            return
        model_candidates = [
            candidate for candidate in candidates if candidate.source is CandidateSource.LLM
        ]
        if not model_candidates:
            return
        by_id = {candidate.id: candidate for candidate in model_candidates}
        outcomes: dict[str, dict] = {}
        for candidate in model_candidates:
            outcomes[candidate.id] = {
                "candidate_id": candidate.id,
                "action_type": candidate.type.value,
                "requires_creator_consent": bool(candidate.requires_creator_consent),
                "blocked": False,
                "blocking_policies": [],
                "warning_policies": [],
                "scoring_notes": dict(scoring_notes.get(candidate.id, {})),
            }
        for check in checks:
            if check.candidate_id not in by_id or check.passed:
                continue
            outcome = outcomes[check.candidate_id]
            candidate = by_id[check.candidate_id]
            sample = {
                "candidate_id": check.candidate_id,
                "action_type": candidate.type.value,
            }
            if check.severity is ConstraintSeverity.BLOCK:
                outcome["blocked"] = True
                outcome["blocking_policies"].append(check.policy_id)
                record_rejection(
                    diag, f"policy_blocked:{check.policy_id}", sample=sample
                )
            elif check.severity is ConstraintSeverity.WARN:
                outcome["warning_policies"].append(check.policy_id)
                record_rejection(diag, f"policy_warned:{check.policy_id}", sample=sample)
        rows = list(outcomes.values())[:5]
        diag["downstream_outcomes"] = rows
        diag["blocked_model_candidates"] = sum(1 for row in rows if row["blocked"])
        diag["consent_blocked_model_candidates"] = sum(
            1
            for row in rows
            if "policy_creator_consent_required" in row["blocking_policies"]
        )

    def _engine_mode(self, use_llm: bool, report: ProposalReport) -> tuple[EngineMode, list[str]]:
        # Semantics: a successfully completed proposal call is FULL even when it
        # returns an empty list or only valid duplicates of deterministic
        # candidates; only provider failure, malformed output or all-invalid
        # proposals trigger partial/rules-only degradation.
        if not use_llm:
            return EngineMode.RULES_ONLY, ["llm_not_requested: deterministic library only"]
        if report.degraded_reason == "llm_unavailable":
            return EngineMode.RULES_ONLY, ["llm_unavailable: deterministic library only"]
        if report.degraded_reason in {"llm_error", "llm_unexpected_error"}:
            return EngineMode.PARTIAL, [f"llm_failure: {report.degraded_reason}"]
        if report.degraded_reason:
            return EngineMode.PARTIAL, [f"llm_proposals: {report.degraded_reason}"]
        return EngineMode.FULL, []

    def _confidence(self, diagnosis: DiagnosisResult, ranking: RankingResult) -> float:
        diagnosis_confidence = diagnosis.hypotheses[0].confidence if diagnosis.hypotheses else 0.30
        top_evidence = ranking.ranked[0].heuristic_confidence if ranking.ranked else 0.20
        coverage = 1.0 if ranking.ranked else 0.0
        return round(
            max(0.0, min(1.0, 0.45 * diagnosis_confidence + 0.40 * top_evidence + 0.15 * coverage)),
            3,
        )

    def _explain(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: Sequence[ActionCandidate],
        checks: Sequence[ConstraintCheck],
        ranking: RankingResult,
        context: ActionContext,
    ) -> DecisionExplanation:
        by_id = {candidate.id: candidate for candidate in candidates}
        scores = {score.candidate_id: score for score in ranking.ranked}
        recommended = by_id.get(ranking.recommended_candidate_id or "")

        if recommended is not None and recommended.id in scores:
            score = scores[recommended.id]
            top = sorted(score.components, key=lambda item: -item.contribution)[:3]
            contributions = ", ".join(
                f"{component.name.replace('_', ' ')} {component.contribution:.2f}"
                for component in top
            )
            blocker_text = (
                f"It targets the diagnosed {diagnosis.primary_code.value.replace('_', ' ')} blocker."
                if diagnosis.primary_code
                else "No single blocker is confirmed; the action is chosen for evidence value."
            )
            tier = (
                APPROVAL_TIER_LABELS.get(recommended.approval_tier, "review")
                if recommended.approval_tier
                else "unassigned review"
            )
            summary = (
                f"Recommended next step: {recommended.type.value.replace('_', ' ')} - "
                f"{recommended.description} "
                f"Strongest reasons: {contributions}. {blocker_text} "
                f"Approval: {tier}"
                f"{'; creator consent required' if recommended.requires_creator_consent else ''}. "
                "Scores are heuristic, not probabilities."
            )
        else:
            summary = (
                "No candidate is admissible: every proposed intervention violates a hard policy. "
                "Gather evidence or change the underlying deal facts before acting."
            )

        evidence: list[EvidenceRef] = list(recommended.evidence) if recommended else []
        if diagnosis.hypotheses:
            evidence.extend(diagnosis.hypotheses[0].evidence)
        evidence_highlights = _dedupe_refs(evidence, limit=6)

        blocking_by_candidate: dict[str, list[ConstraintCheck]] = {}
        for check in checks:
            if not check.passed and check.severity is ConstraintSeverity.BLOCK:
                blocking_by_candidate.setdefault(check.candidate_id, []).append(check)
        rejected_actions = [
            RejectedAction(
                candidate_id=candidate_id,
                reason="; ".join(f"{check.policy_id}: {check.reason}" for check in blocking),
            )
            for candidate_id, blocking in sorted(blocking_by_candidate.items())
        ]

        triggers: list[ChangeTrigger] = []
        seen_policies: set[str] = set()
        for candidate_id, blocking in sorted(blocking_by_candidate.items()):
            for check in blocking:
                if check.policy_id in seen_policies:
                    continue
                seen_policies.add(check.policy_id)
                description, effect = _POLICY_TRIGGERS.get(
                    check.policy_id,
                    (
                        f"The {check.policy_id} condition changes",
                        "the blocked candidate can be reconsidered",
                    ),
                )
                triggers.append(
                    ChangeTrigger(
                        description=description,
                        if_observed=f"{check.policy_id} no longer fails for {candidate_id}",
                        effect=f"{candidate_id}: {effect}",
                    )
                )
        if state.conflicts:
            triggers.append(
                ChangeTrigger(
                    description="An unresolved claim conflict is resolved by an authoritative source",
                    if_observed=", ".join(conflict.field for conflict in state.conflicts[:3]),
                    effect="The diagnosis and its candidate set are recomputed.",
                )
            )
        if len(ranking.ranked) >= 2:
            gap = ranking.ranked[0].total - ranking.ranked[1].total
            if gap <= 0.05:
                triggers.append(
                    ChangeTrigger(
                        description="The top two candidates are within one bounded step",
                        if_observed=f"score gap {gap:.3f}",
                        effect="A single new fact or a bounded preference update can reorder them.",
                    )
                )
        if not triggers:
            triggers.append(
                ChangeTrigger(
                    description="New deal evidence arrives",
                    if_observed="A new event changes a claim, dependency or consent",
                    effect="The decision is recomputed and diffed against this one.",
                )
            )

        unknowns: list[str] = []
        for item in list(state.unknowns) + list(diagnosis.unknowns):
            if item not in unknowns:
                unknowns.append(item)

        return DecisionExplanation(
            summary=summary,
            evidence_highlights=evidence_highlights,
            rejected_actions=rejected_actions,
            what_would_change=triggers[:6],
            unknowns=unknowns[:8],
        )
