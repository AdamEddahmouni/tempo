"""The integrated Tempo engine: W1 intelligence + W2 actions behind the W0 protocol.

Why this module exists (W8 integration, see ``docs/w8/INTERFACE_RECONCILIATION.md``):

* W1's ``DealIntelligencePipeline`` implements stages 0-2 and delegates 3-7 to an
  injected ``DecisionStages`` object whose narrow signatures cannot carry what
  W2 needs: ``validate_candidates`` gets no ``DiagnosisResult`` (W2's
  post-rejection and blind-nudge rules need it), ``propose_actions`` gets no
  ``use_llm`` flag (W2 defaults to *using* the LLM) and ``record_feedback``
  gets only an id (W2 needs the decision, its state and its diagnosis).
* W2's ``ActionEngine`` deliberately leaves reconstruction and diagnosis to W1.

``IntegratedDealEngine`` composes the two working implementations without
duplicating either: W1 reconstructs and diagnoses, W2 proposes, validates,
ranks, explains, learns and diffs. This module only adds the glue W8 owns:

* explicit ``use_llm`` propagation and honest engine-mode fusion across stages;
* diagnosis propagation into policy validation;
* unique, immutable decision ids (W1/W2 ids are content hashes, which collide
  with W5's primary key when the same facts are decided twice);
* preference rehydration from persisted snapshots (restart safety);
* decision/state lookup through an optional store so feedback works after a
  restart or in another process;
* a combined explanation: W1's diagnosis narrative (healthy wait, abstention,
  terminal) plus W2's ranking narrative and policy triggers.

Nothing here sends, signs or commits anything; every candidate remains a
simulated proposal behind a human approval tier (W2 policy).
"""

from __future__ import annotations

import hashlib
import itertools
import threading
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Any, Protocol

from app.actions.context import ActionContext
from app.actions.diff import build_decision_diff
from app.actions.engine import ActionEngine
from app.context.bundles import DealBundleSource
from app.diagnosis.engine import DiagnosisReport
from app.domain.context import DealState, Event, EventKind, EvidenceRef, PartyRole
from app.domain.intelligence import (
    ActionCandidate,
    ChangeTrigger,
    ConstraintCheck,
    Decision,
    DecisionDiff,
    DecisionExplanation,
    DecisionFeedback,
    DecisionOptions,
    DiagnosisResult,
    DiagnosisStatus,
    EngineMode,
    ObjectiveWeights,
    Policy,
    PreferenceScope,
    PreferenceSnapshot,
    RankingResult,
)
from app.integration.policies import EffectivePolicies, context_overrides, resolve
from app.interfaces.llm import LLMClient
from app.observability import build_decision_diagnostics
from app.pipeline import DealIntelligencePipeline

ENGINE_NAME = "tempo-integrated-w1w2"

# Degraded-reason vocabulary (stable strings; the UI and W4 may key on prefixes).
REASON_LLM_DISABLED = "llm_disabled_by_options: deterministic rules-only cycle"
REASON_LLM_NOT_CONFIGURED = (
    "llm_not_configured: no external model provider is available; rules-only cycle"
)


class DecisionStore(Protocol):
    """Optional read access to persisted decisions/states/preferences (W5 supplies it)."""

    def get_decision(self, decision_id: str) -> Decision | None: ...

    def latest_decision(self, deal_id: str) -> Decision | None: ...

    def state_for_decision(self, decision: Decision) -> DealState | None: ...

    def latest_preference_snapshot(self) -> PreferenceSnapshot | None: ...


@dataclass(frozen=True)
class FeedbackCycle:
    """Everything a stage-7 call produced, for callers that persist it (W5)."""

    snapshot: PreferenceSnapshot
    applied: bool
    decision_before: Decision
    decision_after: Decision
    diff: DecisionDiff
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class ReevaluationCycle:
    decision: Decision
    diff: DecisionDiff
    state_before: DealState
    state_after: DealState


def _llm_is_real(llm: LLMClient | None) -> bool:
    """A client counts as a real model only if it is available and not the W0 mock."""
    if llm is None:
        return False
    try:
        return bool(llm.available) and llm.provider != "mock"
    except Exception:  # noqa: BLE001 - provider boundary
        return False


class IntegratedDealEngine:
    """Implements ``app.interfaces.engine.DealIntelligenceEngine`` end to end."""

    name = ENGINE_NAME
    # Capability flags W5's workflow inspects (duck-typed, additive).
    manages_preferences = True
    provides_feedback_cycle = True
    provides_diff = True

    def __init__(
        self,
        bundles: DealBundleSource,
        *,
        llm: LLMClient | None = None,
        store: DecisionStore | None = None,
        action_engine: ActionEngine | None = None,
        clock: Callable[[], datetime] | None = None,
        allow_mock_llm: bool = False,
        policy_source: Callable[[], Sequence[Policy]] | None = None,
    ) -> None:
        """``allow_mock_llm`` lets tests drive the LLM code paths with ``MockLLMClient``.

        At runtime it stays False: a deterministic mock must never be reported
        as ``full`` model-assisted intelligence.
        """
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        usable = llm if (allow_mock_llm and llm is not None) or _llm_is_real(llm) else None
        self._llm = usable
        self._pipeline = DealIntelligencePipeline(bundles, llm=usable, clock=self._clock)
        self._bundles = bundles
        self._store = store
        # Persisted policies: explicit source, else the store's (W5), else built-ins only.
        if policy_source is None and store is not None and hasattr(store, "list_policies"):
            policy_source = store.list_policies  # type: ignore[attr-defined]
        self._policy_source = policy_source
        self._actions = action_engine or ActionEngine(
            llm=usable, now=self._clock, context_provider=self._policy_context
        )
        if self._actions.context_provider is None:
            self._actions.context_provider = self._policy_context
        self._decisions: dict[str, Decision] = {}
        self._decision_states: dict[str, DealState] = {}
        self._decision_diagnostics: dict[str, dict] = {}
        self._last_decision: dict[str, str] = {}
        self._diagnoses: dict[str, DiagnosisResult] = {}
        self._seq = itertools.count(1)
        self._lock = threading.RLock()

    @property
    def preference_lock(self) -> threading.RLock:
        return self._lock

    def capture_preference_state(self) -> dict[str, Any]:
        """Capture preference and decision caches so a rolled-back DB transaction can revert them."""
        with self._lock:
            return {
                "preferences": self._actions.preferences.capture_state(),
                "decisions": dict(self._decisions),
                "decision_states": dict(self._decision_states),
                "decision_diagnostics": dict(self._decision_diagnostics),
                "last_decision": dict(self._last_decision),
            }

    def restore_preference_state(self, saved: dict[str, Any]) -> None:
        """Restore preference and decision caches after a rolled-back transaction."""
        with self._lock:
            self._actions.preferences.restore_state(saved["preferences"])
            self._decisions = dict(saved["decisions"])
            self._decision_states = dict(saved["decision_states"])
            self._decision_diagnostics = dict(saved["decision_diagnostics"])
            self._last_decision = dict(saved["last_decision"])

    # ------------------------------------------------------------------ props
    @property
    def llm_available(self) -> bool:
        return self._llm is not None

    @property
    def pipeline(self) -> DealIntelligencePipeline:
        return self._pipeline

    @property
    def actions(self) -> ActionEngine:
        return self._actions

    # ------------------------------------------------------------------ stages 0-2 (W1)
    def reconstruct_state(self, deal_id: str) -> DealState:
        """Deterministic reconstruction (protocol stage calls never spend inference)."""
        return self._pipeline.reconstruct(deal_id, use_llm=False).state

    def diagnose(self, state: DealState) -> DiagnosisResult:
        result = self._pipeline.diagnose_report(state, use_llm=False).result
        self._remember_diagnosis(state, result)
        return result

    # ------------------------------------------------------------------ stages 3-5 (W2)
    def propose_actions(
        self, state: DealState, diagnosis: DiagnosisResult
    ) -> list[ActionCandidate]:
        self._remember_diagnosis(state, diagnosis)
        return self._actions.propose_actions(state, diagnosis, use_llm=False)

    def validate_candidates(
        self, state: DealState, candidates: list[ActionCandidate]
    ) -> list[ConstraintCheck]:
        with self._lock:
            # The protocol omits the diagnosis; W2 needs it, so recover it rather than drop it.
            diagnosis = self._diagnosis_for(state)
            return self._actions.validate_candidates(state, candidates, diagnosis=diagnosis)

    def rank(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        candidates: list[ActionCandidate],
        checks: list[ConstraintCheck],
        weights: ObjectiveWeights | None = None,
    ) -> RankingResult:
        with self._lock:
            self._sync_preferences()
            context = self._actions.context_for(state)
            if weights is None:
                snapshot = self._actions.preferences.effective_snapshot(
                    deal_id=context.deal_id,
                    creator_id=context.creator_id,
                    brand_id=context.brand_id,
                    manager_id=context.manager_id,
                    now=self._clock(),
                )
                return self._actions.rank(
                    state,
                    diagnosis,
                    candidates,
                    checks,
                    snapshot.weights,
                    context,
                    snapshot.version,
                )
            return self._actions.rank(
                state, diagnosis, candidates, checks, weights, context, "weights_override"
            )

    def effective_preferences(
        self,
        *,
        deal_id: str | None = None,
        creator_id: str | None = None,
        brand_id: str | None = None,
    ) -> PreferenceSnapshot:
        """The effective weights ranking applies right now (scoped when ids are supplied)."""
        with self._lock:
            self._sync_preferences()
            resolved_creator = creator_id
            resolved_brand = brand_id
            if deal_id is not None and (resolved_creator is None or resolved_brand is None):
                deal_creator, deal_brand = self._parties(deal_id)
                resolved_creator = resolved_creator or deal_creator
                resolved_brand = resolved_brand or deal_brand
            return self._actions.preferences.effective_snapshot(
                deal_id=deal_id,
                creator_id=resolved_creator,
                brand_id=resolved_brand,
                now=self._clock(),
            )

    # ------------------------------------------------------------------ policies (W8)
    def effective_policies(self, deal_id: str | None = None) -> EffectivePolicies:
        """The persisted policies this engine enforces for ``deal_id`` (global when None)."""

        stored = list(self._policy_source()) if self._policy_source is not None else []
        creator_id = brand_id = None
        if deal_id is not None:
            creator_id, brand_id = self._parties(deal_id)
        return resolve(
            stored,
            deal_id=deal_id,
            creator_id=creator_id,
            brand_id=brand_id,
            manager_id=self._actions.preferences.manager_id,
        )

    def policy_version_for(self, deal_id: str) -> str:
        return self.effective_policies(deal_id).version

    def _parties(self, deal_id: str) -> tuple[str | None, str | None]:
        try:
            deal = self._bundles.get_bundle(deal_id).deal
        except Exception:  # noqa: BLE001 - unknown deal: only global policies can apply
            return None, None
        return deal.creator_id, deal.brand_id

    def _outbound_activity(
        self, deal_id: str, now: datetime
    ) -> tuple[tuple[datetime, ...], datetime | None]:
        """Unanswered manager outbound emails after the latest brand touch (up to ``now``)."""
        try:
            events = [
                event for event in self._bundles.get_bundle(deal_id).events if event.occurred_at <= now
            ]
        except Exception:  # noqa: BLE001 - unknown deal: no event cadence available
            return (), None
        if not events:
            return (), None
        events.sort(key=lambda event: event.occurred_at)
        brand_events = [
            event.occurred_at
            for event in events
            if event.actor is PartyRole.BRAND
            and event.kind
            in {
                EventKind.EMAIL_INBOUND,
                EventKind.CONTRACT_UPDATE,
                EventKind.PAYMENT_UPDATE,
                EventKind.CALL_NOTE,
            }
        ]
        last_brand_at = brand_events[-1] if brand_events else None
        unanswered = tuple(
            event.occurred_at
            for event in events
            if event.kind is EventKind.EMAIL_OUTBOUND
            and event.actor in {PartyRole.MANAGER, None}
            and (last_brand_at is None or event.occurred_at > last_brand_at)
        )
        return unanswered, (unanswered[-1] if unanswered else None)

    def _policy_context(self, state: DealState, now: datetime) -> ActionContext:
        derived = ActionContext.from_state(state, now=now)
        effective = self.effective_policies(state.deal_id)
        creator_id, brand_id = self._parties(state.deal_id)
        overrides = context_overrides(
            effective,
            {
                "exclusivity_max_days": derived.exclusivity_max_days,
                "exclusivity_conflict": derived.exclusivity_conflict,
                "exclusivity_conflicts": derived.exclusivity_conflicts,
                "exclusivity_carveouts_granted": derived.exclusivity_carveouts_granted,
                "exclusivity_carveout_unnamed": derived.exclusivity_carveout_unnamed,
            },
        )
        if effective.unverifiable_rule_keys:
            overrides["unverifiable_policies"] = effective.unverifiable_rule_keys
        if effective.state_policy_constraints:
            overrides["state_policy_constraints"] = effective.state_policy_constraints
        followups, recent_outbound = self._outbound_activity(state.deal_id, now)
        if followups and not derived.followup_timestamps:
            overrides["followup_timestamps"] = followups
        if recent_outbound is not None and derived.recent_outbound_at is None:
            overrides["recent_outbound_at"] = recent_outbound
        return replace(
            derived,
            policies=effective.policies,
            creator_id=derived.creator_id or creator_id,
            brand_id=derived.brand_id or brand_id,
            manager_id=self._actions.preferences.manager_id,
            **overrides,
        )

    # ------------------------------------------------------------------ stage 6: full cycle
    def decide(self, deal_id: str, options: DecisionOptions | None = None) -> Decision:
        with self._lock:
            options = options or DecisionOptions(use_llm=False)
            requested = bool(options.use_llm)
            want_llm = requested and self._llm is not None

            recon = self._pipeline.reconstruct(deal_id, use_llm=want_llm)
            state = recon.state
            report = self._pipeline.diagnose_report(state, use_llm=want_llm)
            diagnosis = report.result
            self._remember_diagnosis(state, diagnosis)

            self._sync_preferences()
            cycle = self._actions.build_cycle(
                deal_id,
                state,
                diagnosis,
                options=DecisionOptions(
                    use_llm=want_llm, weights_override=options.weights_override
                ),
            )
            w2 = cycle.decision
            mode, reasons = self._fuse_mode(
                requested=requested,
                want_llm=want_llm,
                w1_reasons=[*recon.degraded_reasons, *report.degraded_reasons],
                w2_mode=w2.engine_mode,
                w2_reasons=list(w2.degraded_reasons),
            )
            decision = w2.model_copy(
                update={
                    "policy_version": self.policy_version_for(deal_id),
                    "id": self._new_decision_id(
                        deal_id, state.state_hash, w2.weights_version, mode
                    ),
                    "created_at": self._clock(),
                    "engine_mode": mode,
                    "degraded_reasons": reasons,
                    "explanation": self._merge_explanation(state, report, w2.explanation),
                }
            )
            diagnostics = build_decision_diagnostics(
                extract=recon.diagnostics.get("extract_claims"),
                diagnose=report.diagnostics.get("diagnose"),
                propose=cycle.llm_report.diagnostics or None,
                engine_mode=mode.value,
                degraded_reasons=reasons,
            )
            self._decision_diagnostics[decision.id] = diagnostics
            self._remember_decision(decision, state)
            return decision

    def decision_diagnostics(self, decision_id: str) -> dict | None:
        """Sanitized per-role model diagnostics for a decision, when available."""

        return self._decision_diagnostics.get(decision_id)

    # ------------------------------------------------------------------ stage 7: feedback
    def record_feedback(self, decision_id: str, feedback: DecisionFeedback) -> PreferenceSnapshot:
        return self.record_feedback_cycle(decision_id, feedback).snapshot

    def record_feedback_cycle(self, decision_id: str, feedback: DecisionFeedback) -> FeedbackCycle:
        """Bounded preference update plus a re-rank of the *same* facts and candidates.

        The re-rank reuses the decision's own candidates and checks, so a
        preference diff can never be polluted by a different candidate set
        (e.g. an LLM-assisted decision re-decided rules-only).
        """
        with self._lock:
            decision = self._lookup_decision(decision_id)
            if decision is None:
                raise KeyError(f"unknown decision {decision_id}")
            state, notes = self._state_for(decision)
            self._sync_preferences()
            result = self._actions.record_feedback(
                decision, feedback, state=state, diagnosis=decision.diagnosis
            )
            outcome = result.outcome
            if result.decision_after is not None:
                after = result.decision_after
            else:
                # No weight change (e.g. wrong_blocker): record an explicit no-op re-rank.
                after = self._actions.reevaluate_preferences(
                    decision, state, decision.diagnosis, outcome.snapshot
                ).decision
            new_id = self._new_decision_id(
                decision.deal_id,
                state.state_hash,
                after.weights_version,
                decision.engine_mode,
            )
            inherited = self._decision_diagnostics.get(decision.id)
            if inherited is not None:
                copied = dict(inherited)
                copied["stage_note"] = "feedback_rerank_reuses_initial_model_outputs"
                copied["reused"] = True
                copied["reused_from_stage"] = "initial"
                self._decision_diagnostics[new_id] = copied
            after = after.model_copy(
                update={
                    "id": new_id,
                    "created_at": self._clock(),
                    "explanation": after.explanation.model_copy(
                        update={
                            "summary": self._feedback_summary(
                                outcome.applied, after, self._result_sentence(decision.diagnosis)
                            )
                        }
                    ),
                }
            )
            diff = build_decision_diff(decision, after, state_before=state, state_after=state)
            self._remember_decision(after, state)
            return FeedbackCycle(
                snapshot=outcome.snapshot,
                applied=outcome.applied,
                decision_before=decision,
                decision_after=after,
                diff=diff,
                notes=(*outcome.notes, *notes),
            )

    # ------------------------------------------------------------------ stage 8: re-evaluation
    def reevaluate(self, deal_id: str, new_event: Event) -> DecisionDiff:
        return self.reevaluate_cycle(deal_id, new_event).diff

    def reevaluate_cycle(
        self, deal_id: str, new_event: Event, options: DecisionOptions | None = None
    ) -> ReevaluationCycle:
        """Factual adaptation: add evidence, rebuild state, re-decide with weights fixed."""
        if new_event.deal_id != deal_id:
            raise ValueError("event belongs to another deal")
        previous = self._lookup_latest(deal_id) or self.decide(deal_id, options)
        before, _ = self._state_for(previous)
        self._pipeline.record_event(deal_id, new_event)
        current = self.decide(deal_id, options or DecisionOptions(use_llm=False))
        after = self._decision_states[current.id]
        diff = build_decision_diff(previous, current, state_before=before, state_after=after)
        return ReevaluationCycle(
            decision=current, diff=diff, state_before=before, state_after=after
        )

    def build_diff(
        self,
        previous: Decision,
        current: Decision,
        state_before: DealState | None,
        state_after: DealState | None,
    ) -> DecisionDiff:
        """W2's fact-level diff, exposed so W5 persists one canonical diff implementation."""
        return build_decision_diff(
            previous, current, state_before=state_before, state_after=state_after
        )

    def last_decision(self, deal_id: str) -> Decision | None:
        return self._lookup_latest(deal_id)

    # ------------------------------------------------------------------ internals
    def _new_decision_id(
        self, deal_id: str, state_hash: str | None, weights_version: str, mode: EngineMode
    ) -> str:
        content = hashlib.sha1(
            f"{deal_id}|{state_hash}|{weights_version}|{mode.value}".encode()
        ).hexdigest()[:10]
        # Content hash for traceability + unique suffix: decisions are immutable
        # records, and deciding the same facts twice is two distinct decisions.
        return f"dec_{content}_{next(self._seq):04d}{uuid.uuid4().hex[:6]}"

    def _remember_decision(self, decision: Decision, state: DealState) -> None:
        self._decisions[decision.id] = decision
        self._decision_states[decision.id] = state
        self._last_decision[decision.deal_id] = decision.id

    def _remember_diagnosis(self, state: DealState, diagnosis: DiagnosisResult) -> None:
        if state.state_hash:
            self._diagnoses[state.state_hash] = diagnosis

    def _diagnosis_for(self, state: DealState) -> DiagnosisResult:
        cached = self._diagnoses.get(state.state_hash or "")
        return cached if cached is not None else self.diagnose(state)

    def _lookup_decision(self, decision_id: str) -> Decision | None:
        if self._store is not None:
            persisted = self._store.get_decision(decision_id)
            if persisted is not None:
                self._decisions[decision_id] = persisted
                return persisted
        return self._decisions.get(decision_id)

    def _lookup_latest(self, deal_id: str) -> Decision | None:
        if self._store is not None:
            persisted = self._store.latest_decision(deal_id)
            if persisted is not None:
                return persisted
        last = self._last_decision.get(deal_id)
        return self._decisions.get(last) if last else None

    def _state_for(self, decision: Decision) -> tuple[DealState, list[str]]:
        cached = self._decision_states.get(decision.id)
        if cached is not None:
            return cached, []
        if self._store is not None:
            persisted = self._store.state_for_decision(decision)
            if persisted is not None:
                return persisted, []
        state = self.reconstruct_state(decision.deal_id)
        if decision.state_hash and state.state_hash != decision.state_hash:
            return state, ["decision state not found; re-ranked on the current reconstructed state"]
        return state, []

    @staticmethod
    def _snapshot_scope(snapshot: PreferenceSnapshot) -> tuple[PreferenceScope, str | None]:
        if snapshot.updates:
            first = snapshot.updates[0]
            if first.scope in {
                PreferenceScope.CREATOR,
                PreferenceScope.BRAND,
                PreferenceScope.DEAL,
            }:
                return first.scope, first.scope_id
            return first.scope, None
        return PreferenceScope.MANAGER, None

    def _sync_preferences(self) -> None:
        if self._store is None:
            return
        list_snapshots = getattr(self._store, "list_preference_snapshots", None)
        if callable(list_snapshots):
            snapshots = list_snapshots()
            for snapshot in snapshots:
                scope, scope_id = self._snapshot_scope(snapshot)
                self._actions.preferences.restore_snapshot(snapshot, scope=scope, scope_id=scope_id)
            return
        snapshot = self._store.latest_preference_snapshot()
        if snapshot is not None:
            scope, scope_id = self._snapshot_scope(snapshot)
            self._actions.preferences.restore_snapshot(snapshot, scope=scope, scope_id=scope_id)

    @staticmethod
    def _fuse_mode(
        *,
        requested: bool,
        want_llm: bool,
        w1_reasons: Sequence[str],
        w2_mode: EngineMode,
        w2_reasons: Sequence[str],
    ) -> tuple[EngineMode, list[str]]:
        if not requested:
            return EngineMode.RULES_ONLY, [REASON_LLM_DISABLED]
        if not want_llm:
            return EngineMode.RULES_ONLY, [REASON_LLM_NOT_CONFIGURED]
        reasons = sorted({*w1_reasons, *(w2_reasons if w2_mode is not EngineMode.FULL else [])})
        if not reasons and w2_mode is EngineMode.FULL:
            return EngineMode.FULL, []
        if w2_mode is EngineMode.RULES_ONLY and not w1_reasons:
            return EngineMode.PARTIAL, reasons or ["llm_proposals_unavailable"]
        return EngineMode.PARTIAL, reasons or ["partial_llm_assistance"]

    @staticmethod
    def _diagnosis_sentence(report: DiagnosisReport) -> str:
        result = report.result
        if result.status is DiagnosisStatus.DIAGNOSED and result.hypotheses:
            top = result.hypotheses[0]
            return (
                f"Diagnosis: {top.code.value.replace('_', ' ')} "
                f"(heuristic confidence {top.confidence:.2f}, not a probability). {top.rationale}"
            )
        if report.outcome == "healthy_wait":
            return (
                "Diagnosis: no active blocker. The counterparty committed to a future step; "
                "waiting is appropriate and repeated outreach is not recommended."
            )
        if report.outcome == "terminal":
            return "Diagnosis: the deal was explicitly declined; there is no stall to rescue."
        reason = report.abstention_reason or "the evidence does not support a single blocker"
        return f"Diagnosis withheld: insufficient evidence ({reason}). No blocker is invented."

    def _merge_explanation(
        self, state: DealState, report: DiagnosisReport, w2: DecisionExplanation
    ) -> DecisionExplanation:
        summary = f"{self._diagnosis_sentence(report)} {w2.summary}"
        highlights: list[EvidenceRef] = []
        seen: set[tuple[str, str]] = set()
        for ref in [
            *w2.evidence_highlights,
            *(r for h in report.result.hypotheses[:2] for r in h.evidence[:2]),
        ]:
            key = (ref.event_id, ref.quote)
            if key not in seen:
                seen.add(key)
                highlights.append(ref)
        triggers = list(w2.what_would_change)
        descriptions = {t.description for t in triggers}
        extra: list[ChangeTrigger] = []
        for unknown in report.result.unknowns[:3]:
            extra.append(
                ChangeTrigger(
                    description=f"Resolve: {unknown[:120]}",
                    if_observed="the missing information is supplied",
                    effect="the diagnosis is recomputed and may change",
                )
            )
        for commitment in state.commitments[:2]:
            extra.append(
                ChangeTrigger(
                    description=f"Commitment: {commitment.description}",
                    if_observed="the committed date passes without a reply",
                    effect="silence becomes a substantive signal and follow-up actions rise",
                )
            )
        for trigger in extra:
            if trigger.description not in descriptions:
                descriptions.add(trigger.description)
                triggers.append(trigger)
        return w2.model_copy(
            update={
                "summary": summary,
                "evidence_highlights": highlights[:8],
                "what_would_change": triggers[:8],
            }
        )

    @staticmethod
    def _result_sentence(result: DiagnosisResult) -> str:
        if result.status is DiagnosisStatus.DIAGNOSED and result.hypotheses:
            top = result.hypotheses[0]
            return (
                f"Diagnosis: {top.code.value.replace('_', ' ')} "
                f"(heuristic confidence {top.confidence:.2f}, not a probability)."
            )
        if result.status.value == "no_active_blocker":
            return "Diagnosis: no active blocker; waiting is appropriate."
        return "Diagnosis withheld: insufficient evidence. No blocker is invented."

    @staticmethod
    def _feedback_summary(applied: bool, after: Decision, diagnosis_sentence: str) -> str:
        if applied:
            return (
                f"{diagnosis_sentence} Re-ranked the same facts and candidates under preference "
                f"snapshot {after.weights_version}. {after.explanation.summary}"
            )
        return (
            f"{diagnosis_sentence} Feedback recorded without a preference change: its reason "
            "does not route to objective weights, so the ranking is unchanged "
            f"(weights {after.weights_version}). {after.explanation.summary}"
        )
