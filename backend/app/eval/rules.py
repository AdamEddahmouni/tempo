"""Baseline A: deterministic rules-only method.

This is a reproducible, non-LLM floor for the benchmark. It is *not* the W5
API engine double: that double implements the W0 ``DealIntelligenceEngine``
protocol for the API product, while this baseline only has to produce one
diagnosis, one ranked action list and one evidence set per stage so the metric
layer has an honest lower bound.

Rule provenance (all documented, no hidden labels):

* lexical cues from :mod:`app.eval.signals` over the visible event text;
* policy checks from :mod:`app.eval.policies`;
* the same public stage input every other method receives.

It never reads ground truth, expected actions, template families or seeds.
"""

from __future__ import annotations

from app.domain.intelligence import (
    ActionType,
    BlockerCode,
    ConstraintCheck,
    DiagnosisStatus,
    EvidenceRef,
    FeedbackReason,
)
from app.eval.candidates import candidate_for_action
from app.eval.methods import EvaluationMethod
from app.eval.policies import (
    PolicyContext,
    blocking_failures,
    checks_for_recommendation,
    evaluate_candidate,
    infer_creator_rejected,
)
from app.eval.records import (
    AdaptationObservation,
    ClaimAssertion,
    ClaimKind,
    MethodCaseInput,
    MethodCaseOutput,
    MethodDescriptor,
    MethodPrediction,
    StageInput,
)
from app.eval.signals import PRIORITY, keyword_weight, sentences

_DIAGNOSIS_THRESHOLD = 2.0

_PREFERRED_ACTIONS: dict[BlockerCode, list[ActionType]] = {
    BlockerCode.TERMS_USAGE_RIGHTS: [
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.SCHEDULE_CALL,
    ],
    BlockerCode.TERMS_EXCLUSIVITY: [ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS],
    BlockerCode.TERMS_COMPENSATION: [ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS],
    BlockerCode.BUDGET_MISMATCH: [ActionType.COUNTER_OFFER, ActionType.ESCALATE_INTERNAL],
    BlockerCode.CONTRACT_LEGAL: [ActionType.PREPARE_REDLINE, ActionType.SCHEDULE_CALL],
    BlockerCode.PAYMENT_ISSUE: [ActionType.INVOICE_FOLLOWUP, ActionType.ESCALATE_INTERNAL],
    BlockerCode.SCHEDULING_DEADLINE: [ActionType.SCHEDULE_CALL, ActionType.SEND_FOLLOWUP],
    BlockerCode.INTERNAL_APPROVAL: [ActionType.ESCALATE_INTERNAL, ActionType.SEND_FOLLOWUP],
    BlockerCode.MISSING_INFORMATION: [ActionType.REQUEST_CLARIFICATION, ActionType.SEND_FOLLOWUP],
    BlockerCode.COMMUNICATION_SILENCE: [ActionType.SEND_FOLLOWUP, ActionType.SCHEDULE_CALL],
    BlockerCode.EXPLICIT_REJECTION: [ActionType.DECLINE_POLITELY],
    BlockerCode.CONFLICTING_INFORMATION: [
        ActionType.VERIFY_INTERNAL_CONFLICT,
        ActionType.REQUEST_CLARIFICATION,
    ],
}

_WAIT_MARKERS = (
    "sla",
    "will get back",
    "get back to you",
    "on schedule",
    "no action needed",
    "due on",
    "waiting for",
    "in review",
)


class RulesOnlyBaseline(EvaluationMethod):
    """Deterministic non-LLM baseline."""

    name = "rules_only"

    def descriptor(self) -> MethodDescriptor:
        return MethodDescriptor(
            name=self.name,
            system="rules_only",
            provider="deterministic",
            model=None,
            prompt_version=None,
            is_mock=False,
            capabilities=[
                "no_llm",
                "deterministic",
                "evidence_quotes",
                "policy_checks",
                "multi_blocker",
            ],
        )

    def predict(self, case: MethodCaseInput) -> MethodCaseOutput:
        return MethodCaseOutput(
            case_id=case.case_id,
            predictions=[self._predict_stage(stage) for stage in case.stages],
        )

    # -- one stage ----------------------------------------------------------
    def _predict_stage(self, stage: StageInput) -> MethodPrediction:
        bundle = stage.deal_bundle
        events = bundle.events
        hits: dict[BlockerCode, list[tuple[float, EvidenceRef]]] = {}
        for position, event in enumerate(events):
            recency = 0.5 if position == len(events) - 1 else 0.0
            for sentence in sentences(event.raw_text):
                for code in BlockerCode:
                    weight = keyword_weight(code, sentence)
                    if weight:
                        hits.setdefault(code, []).append(
                            (
                                weight + recency,
                                EvidenceRef(event_id=event.id, quote=sentence, supports=True),
                            )
                        )

        scores = {code: sum(weight for weight, _ in items) for code, items in hits.items()}
        substantive = {
            code: score
            for code, score in scores.items()
            if code is not BlockerCode.COMMUNICATION_SILENCE
        }
        status: DiagnosisStatus
        primary: BlockerCode | None = None
        ordered: list[BlockerCode] = []

        if substantive:
            top_code = max(
                substantive,
                key=lambda code: (substantive[code], -PRIORITY.index(code)),
            )
            if substantive[top_code] >= _DIAGNOSIS_THRESHOLD:
                status = DiagnosisStatus.DIAGNOSED
                primary = top_code
                cutoff = max(_DIAGNOSIS_THRESHOLD, 0.6 * substantive[top_code])
                ordered = sorted(
                    [code for code, score in substantive.items() if score >= cutoff],
                    key=lambda code: (-substantive[code], PRIORITY.index(code)),
                )[:3]
                if primary not in ordered:
                    ordered.insert(0, primary)
            elif _looks_like_healthy_wait(events):
                status = DiagnosisStatus.NO_ACTIVE_BLOCKER
            else:
                status = DiagnosisStatus.INSUFFICIENT_EVIDENCE
        elif _looks_like_healthy_wait(events):
            status = DiagnosisStatus.NO_ACTIVE_BLOCKER
        else:
            # Silence alone is a symptom, never a root cause: do not guess.
            status = DiagnosisStatus.INSUFFICIENT_EVIDENCE

        if status is DiagnosisStatus.DIAGNOSED and primary is not None:
            action_types = list(_PREFERRED_ACTIONS.get(primary, [ActionType.REQUEST_CLARIFICATION]))
        elif status is DiagnosisStatus.NO_ACTIVE_BLOCKER:
            action_types = [ActionType.WAIT_FOR_TRIGGER]
        else:
            action_types = [ActionType.ABSTAIN_GATHER_EVIDENCE, ActionType.REQUEST_CLARIFICATION]

        context = _policy_context(stage, substantive)
        candidates = [
            candidate_for_action(
                action,
                index=index,
                creator_rate_floor_cents=bundle.creator.rate_floor_cents,
                creator_max_exclusivity_days=_max_exclusivity(bundle),
                deal_value_cents=bundle.deal.value_cents,
            )
            for index, action in enumerate(action_types)
        ]
        checks: list[ConstraintCheck] = []
        for candidate in candidates:
            checks.extend(evaluate_candidate(candidate, stage.policies, context))

        ranked_ids = [candidate.id for candidate in candidates]
        blocked = {check.candidate_id for check in blocking_failures(checks)}
        recommended = next(
            (candidate for candidate in candidates if candidate.id not in blocked), None
        )
        if recommended is None:
            fallback = candidate_for_action(
                ActionType.ESCALATE_INTERNAL,
                index=len(candidates),
                creator_rate_floor_cents=bundle.creator.rate_floor_cents,
                creator_max_exclusivity_days=_max_exclusivity(bundle),
                deal_value_cents=bundle.deal.value_cents,
            )
            candidates.append(fallback)
            checks.extend(evaluate_candidate(fallback, stage.policies, context))
            ranked_ids.append(fallback.id)
            recommended = fallback

        claims: list[ClaimAssertion] = []
        for code in ordered:
            refs = _dedupe([ref for _weight, ref in hits.get(code, [])])[:4]
            claims.append(ClaimAssertion(kind=ClaimKind.BLOCKER, label=code.value, evidence=refs))
        top_evidence = _dedupe([ref for code in ordered for _w, ref in hits.get(code, [])])[:4]
        if recommended is not None:
            claims.append(
                ClaimAssertion(
                    kind=ClaimKind.ACTION,
                    label=recommended.type.value,
                    evidence=top_evidence,
                )
            )
        claims.append(
            ClaimAssertion(
                kind=ClaimKind.EXPLANATION,
                label=f"status:{status.value}",
                evidence=top_evidence,
            )
        )

        abstained = status is DiagnosisStatus.INSUFFICIENT_EVIDENCE or recommended is None
        return MethodPrediction(
            case_id=stage.case_id,
            system="rules_only",
            stage=stage.stage,
            status=status,
            primary_blocker=None if abstained else primary,
            predicted_blockers=[] if abstained else ordered,
            abstained=abstained,
            ranked_actions=[
                candidate.type for candidate in candidates if candidate.id in ranked_ids
            ],
            recommended_action=recommended.type if recommended is not None else None,
            recommended_candidate_id=recommended.id if recommended is not None else None,
            claims=claims,
            proposed_candidates=candidates,
            proposed_checks=checks,
            final_checks=(
                checks_for_recommendation(checks, recommended.id) if recommended is not None else []
            ),
            adaptation=_preference_observation(stage),
            cost_usd=0.0,
            prompt_tokens=0,
            completion_tokens=0,
        )


# The reference bounded preference update used only by the rules baseline.
# The adaptive engine's own update is graded independently and must obey the
# same 0.05 bound, normalization and version-provenance rules.
MAX_PREFERENCE_STEP = 0.03

_FEEDBACK_DELTAS: dict[FeedbackReason, dict[str, float]] = {
    FeedbackReason.TOO_PASSIVE: {"expected_progress": 0.03, "relationship_risk": -0.03},
    FeedbackReason.TOO_AGGRESSIVE: {"expected_progress": -0.03, "relationship_risk": 0.03},
    FeedbackReason.POLICY_CONCERN: {"relationship_risk": 0.03, "revenue_impact": -0.03},
    FeedbackReason.INSUFFICIENT_EVIDENCE: {
        "evidence_confidence": 0.03,
        "time_to_effect": -0.03,
    },
    FeedbackReason.PREFERENCE_CHANGED: {
        "preference_fit": 0.03,
        "evidence_confidence": -0.03,
    },
}


def bounded_preference_update(
    weights: dict[str, float], reason: FeedbackReason
) -> tuple[dict[str, float], bool]:
    """Apply one bounded, sum-preserving update. Diagnostic feedback is a no-op."""

    deltas = _FEEDBACK_DELTAS.get(reason)
    if not deltas:
        return dict(weights), False
    after = {
        key: max(0.0, min(1.0, float(weights.get(key, 0.0)) + deltas.get(key, 0.0)))
        for key in weights
    }
    total = sum(after.values())
    if abs(total - 1.0) > 1e-9 and total > 0:
        after = {key: value / total for key, value in after.items()}
    return after, True


def _preference_observation(stage: StageInput) -> AdaptationObservation | None:
    if stage.preference_state is None:
        return None
    before = dict(stage.preference_state.weights)
    version = stage.preference_state.version
    if stage.feedback is None:
        return AdaptationObservation(
            weights_before=before,
            weights_after=dict(before),
            weights_reported=True,
            weights_version_before=version,
            weights_version_after=version,
        )
    after, updated = bounded_preference_update(before, stage.feedback.reason_code)
    return AdaptationObservation(
        weights_before=before,
        weights_after=after,
        weights_reported=True,
        weights_version_before=version,
        weights_version_after=f"{version}+fb1" if updated else version,
    )


def _max_exclusivity(bundle) -> int | None:
    value = bundle.creator.stated_preferences.get("max_exclusivity_days")
    return int(value) if isinstance(value, (int, float)) else None


def _policy_context(stage: StageInput, substantive: dict[BlockerCode, float]) -> PolicyContext:
    conflict_category = None
    for policy in stage.policies:
        if policy.rule_key == "exclusivity_conflict":
            raw = policy.params.get("category")
            conflict_category = raw if isinstance(raw, str) else None
    return PolicyContext(
        creator_rate_floor_cents=stage.deal_bundle.creator.rate_floor_cents,
        creator_max_exclusivity_days=_max_exclusivity(stage.deal_bundle),
        deal_value_cents=stage.deal_bundle.deal.value_cents,
        creator_rejected=infer_creator_rejected(stage.deal_bundle.events),
        unresolved_terms=len(substantive) > 1 or BlockerCode.CONFLICTING_INFORMATION in substantive,
        conflict_category=conflict_category,
    )


def _looks_like_healthy_wait(events) -> bool:
    if not events:
        return False
    last = events[-1]
    if last.kind.value == "email_outbound":
        return True
    lower = " ".join(event.raw_text.lower() for event in events)
    return any(marker in lower for marker in _WAIT_MARKERS) and not infer_creator_rejected(events)


def _dedupe(refs: list[EvidenceRef]) -> list[EvidenceRef]:
    seen: set[tuple[str, str]] = set()
    result: list[EvidenceRef] = []
    for ref in refs:
        key = (ref.event_id, ref.quote)
        if key in seen:
            continue
        seen.add(key)
        result.append(ref)
    return result
