"""W4 ``TempoDriver`` backed by the real integrated engine (W8).

W4's adapter (``app.eval.engine_adapter``) scores whatever a ``TempoDriver``
returns. This driver runs the *actual* integrated W1+W2 engine
(``IntegratedDealEngine``), never W5's engine double and never a re-implementation.

Isolation: every ``decide_case`` call builds a brand-new engine over an
in-memory copy of that case's bundle, with no database, the case's own policy
list, and a fresh preference manager seeded from the delivered preference
state. Nothing learned in one case can reach another.

Leakage: the driver only reads ``MethodCaseInput`` (sliced bundles, policies,
preference state, the feedback view). It has no handle on truth, revision
indices, expected actions or future events; the scenario "now" is the latest
event the stage legitimately shows.

Usage (W4 CLI)::

    python -m app.eval.cli run --dataset dev --methods tempo_adaptive \\
        --engine-driver app.integration.eval_driver:build_driver
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from app.actions.engine import ActionEngine
from app.actions.preferences import PreferenceManager
from app.context.bundles import InMemoryBundleSource
from app.domain.context import DealBundle
from app.domain.intelligence import (
    Decision,
    DecisionFeedback,
    DecisionOptions,
    FeedbackVerdict,
    ObjectiveWeights,
    PreferenceSnapshot,
)
from app.eval.engine_adapter import EngineCaseOutcome, EngineStageOutcome
from app.eval.records import MethodCaseInput, MethodDescriptor, StageInput, StageKind
from app.integration.engine import ENGINE_NAME, IntegratedDealEngine
from app.interfaces.llm import LLMClient

DRIVER_VERSION = "tempo-eval-driver-v1"
DEFAULT_WEIGHTS_VERSION = "weights_v1"
PRIOR_STAGE_FAILED = "engine_prior_stage_failed"


def _diagnostics_cost(diagnostics: dict | None) -> float | None:
    """Sum reported costs for requested roles; None if any requested cost is unknown."""
    roles = (diagnostics or {}).get("roles") or {}
    requested = [role for role in roles.values() if role.get("requested")]
    if not requested:
        return 0.0
    costs = [role.get("cost_usd") for role in requested]
    if any(cost is None for cost in costs):
        return None
    return round(sum(float(cost) for cost in costs), 9)


class _ScenarioClock:
    """Deterministic 'now' for a case: just after the latest visible event."""

    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def set_from(self, bundle: DealBundle) -> None:
        if bundle.events:
            self.now = max(event.occurred_at for event in bundle.events) + timedelta(minutes=1)

    def __call__(self) -> datetime:
        return self.now


class IntegratedTempoDriver:
    """Implements W4's ``TempoDriver`` protocol over ``IntegratedDealEngine``."""

    def __init__(
        self,
        *,
        llm_factory: Callable[[], LLMClient] | None = None,
        use_llm: bool = False,
        allow_mock_llm: bool = False,
        provider: str = "none",
        model: str | None = None,
    ) -> None:
        if use_llm and llm_factory is None:
            raise ValueError("use_llm=True needs an llm_factory (model-assisted mode is explicit)")
        self._llm_factory = llm_factory
        self._use_llm = use_llm
        self._allow_mock = allow_mock_llm
        self._provider = provider
        self._model = model

    # ------------------------------------------------------------------ protocol
    def descriptor(self) -> MethodDescriptor:
        model_assisted = self._use_llm
        capabilities = [
            "w1_verified_state_reconstruction",
            "w1_blocker_diagnosis_with_abstention",
            "w2_candidate_generation",
            "w2_policy_validation",
            "case_policy_enforcement",
            "w2_ranking",
            "w2_bounded_preference_learning",
            "factual_reevaluation_with_fixed_weights",
            "exact_quote_grounding",
            "model_assisted" if model_assisted else "rules_only",
        ]
        return MethodDescriptor(
            name="tempo_adaptive",
            system="adaptive_engine",
            provider=self._provider if model_assisted else "none",
            model=self._model if model_assisted else None,
            prompt_version=f"{ENGINE_NAME}/{DRIVER_VERSION}"
            + ("/model-assisted" if model_assisted else "/rules-only"),
            is_mock=bool(model_assisted and self._provider == "mock"),
            capabilities=capabilities,
        )

    def decide_case(self, case: MethodCaseInput) -> EngineCaseOutcome:
        outcomes: list[EngineStageOutcome] = []
        if not case.stages:
            return EngineCaseOutcome(case_id=case.case_id, outcomes=outcomes)
        clock = _ScenarioClock()
        try:
            engine = self._engine_for(case.stages[0], clock)
        except Exception as exc:  # noqa: BLE001 - never raise for one broken case
            error = f"engine_setup_failed: {exc.__class__.__name__}: {exc}"[:300]
            return EngineCaseOutcome(
                case_id=case.case_id,
                outcomes=[EngineStageOutcome(stage=s.stage, error=error) for s in case.stages],
            )

        initial: Decision | None = None
        seen_events: set[str] = set()
        deal_id = case.stages[0].deal_bundle.deal.id
        for stage in case.stages:
            started = time.perf_counter()
            try:
                if stage.stage is StageKind.INITIAL:
                    clock.set_from(stage.deal_bundle)
                    seen_events = {event.id for event in stage.deal_bundle.events}
                    initial = engine.decide(deal_id, self._options())
                    diagnostics = engine.decision_diagnostics(initial.id)
                    outcome = EngineStageOutcome(
                        stage=stage.stage,
                        decision=initial,
                        diagnostics=diagnostics,
                        cost_usd=_diagnostics_cost(diagnostics),
                    )
                elif initial is None:
                    outcome = EngineStageOutcome(stage=stage.stage, error=PRIOR_STAGE_FAILED)
                elif stage.stage is StageKind.REVISION:
                    outcome = self._revision(engine, clock, stage, initial, seen_events)
                elif stage.stage is StageKind.FEEDBACK:
                    outcome = self._feedback(engine, clock, stage, initial)
                else:
                    outcome = EngineStageOutcome(
                        stage=stage.stage, error=f"unsupported_stage: {stage.stage}"
                    )
            except Exception as exc:  # noqa: BLE001 - errors are returned, not raised
                outcome = EngineStageOutcome(
                    stage=stage.stage,
                    error=f"engine_error: {exc.__class__.__name__}: {exc}"[:300],
                )
            outcome = outcome.model_copy(
                update={
                    "latency_ms": int((time.perf_counter() - started) * 1000),
                    "cost_usd": 0.0 if not self._use_llm else outcome.cost_usd,
                }
            )
            outcomes.append(outcome)
        return EngineCaseOutcome(case_id=case.case_id, outcomes=outcomes)

    # ------------------------------------------------------------------ stages
    def _revision(
        self,
        engine: IntegratedDealEngine,
        clock: _ScenarioClock,
        stage: StageInput,
        initial: Decision,
        seen: set[str],
    ) -> EngineStageOutcome:
        before = engine.reconstruct_state(initial.deal_id)
        new_events = [event for event in stage.deal_bundle.events if event.id not in seen]
        for event in sorted(new_events, key=lambda e: (e.occurred_at, e.id)):
            engine.pipeline.record_event(initial.deal_id, event)
            seen.add(event.id)
        clock.set_from(stage.deal_bundle)
        current = engine.decide(initial.deal_id, self._options())
        after = engine.reconstruct_state(initial.deal_id)
        diff = engine.build_diff(initial, current, before, after)
        # The weights actually in force (fixed during factual revision), so W4 can
        # check preservation instead of seeing no weights at all.
        diagnostics = engine.decision_diagnostics(current.id)
        return EngineStageOutcome(
            stage=stage.stage,
            decision=current,
            diff=diff,
            preference_snapshot=engine.effective_preferences(),
            diagnostics=diagnostics,
            cost_usd=_diagnostics_cost(diagnostics),
        )

    def _feedback(
        self,
        engine: IntegratedDealEngine,
        clock: _ScenarioClock,
        stage: StageInput,
        initial: Decision,
    ) -> EngineStageOutcome:
        view = stage.feedback
        if view is None:
            return EngineStageOutcome(stage=stage.stage, error="feedback_stage_without_feedback")
        target = None
        if view.target_action is not None:
            by_id = {candidate.id: candidate for candidate in initial.candidates}
            ordered = [initial.ranking.recommended_candidate_id] + [
                score.candidate_id for score in initial.ranking.ranked
            ]
            target = next(
                (cid for cid in ordered if cid in by_id and by_id[cid].type is view.target_action),
                None,
            )
        edited = None
        if view.verdict is FeedbackVerdict.EDIT:
            # W4's feedback view carries no edit content (only the targeted action
            # type). W0 requires an edited action, so the driver passes the targeted
            # candidate itself, unchanged: W2 revalidates it against the hard
            # policies and learns from the verdict and reason only. Nothing is
            # invented. Reported to W4 as an interface gap (W8 W4_HANDOFF).
            fallback = target or initial.ranking.recommended_candidate_id
            edited = next((c for c in initial.candidates if c.id == fallback), None)
            if edited is None:
                return EngineStageOutcome(
                    stage=stage.stage, error="edit_feedback_without_editable_candidate"
                )
            target = edited.id
        feedback = DecisionFeedback(
            id=f"fb_eval_{uuid.uuid4().hex[:10]}",
            decision_id=initial.id,
            verdict=view.verdict,
            reason_code=view.reason_code,
            note=view.note,
            edited_action=edited,
            created_at=clock(),
            context={"candidate_id": target} if target else {},
        )
        cycle = engine.record_feedback_cycle(initial.id, feedback)
        return EngineStageOutcome(
            stage=stage.stage,
            decision=cycle.decision_after,
            diff=cycle.diff,
            preference_snapshot=cycle.snapshot,
            diagnostics=engine.decision_diagnostics(cycle.decision_after.id)
            or engine.decision_diagnostics(initial.id),
            # Feedback reuses the initial decision; it makes no new model calls.
            cost_usd=0.0,
        )

    # ------------------------------------------------------------------ construction
    def _options(self) -> DecisionOptions:
        return DecisionOptions(use_llm=self._use_llm)

    def _engine_for(self, first: StageInput, clock: _ScenarioClock) -> IntegratedDealEngine:
        llm = self._llm_factory() if (self._use_llm and self._llm_factory) else None
        policies = tuple(first.policies)
        preferences = PreferenceManager()
        state = first.preference_state
        if state is not None and state.version != DEFAULT_WEIGHTS_VERSION:
            preferences.restore_snapshot(
                PreferenceSnapshot(
                    version=state.version,
                    weights=ObjectiveWeights(**state.weights),
                    updated_at=clock(),
                )
            )
        # Match IntegratedDealEngine's client gate: only pass a usable client
        # into the W2 action engine, so ``use_llm`` reaches propose_actions.
        usable_llm = None
        if llm is not None:
            try:
                if self._allow_mock or (llm.available and llm.provider != "mock"):
                    usable_llm = llm
            except Exception:  # noqa: BLE001 - provider boundary
                usable_llm = None
        engine = IntegratedDealEngine(
            InMemoryBundleSource([first.deal_bundle]),
            llm=llm,
            store=None,
            clock=clock,
            allow_mock_llm=self._allow_mock,
            policy_source=lambda: policies,
            action_engine=ActionEngine(
                llm=usable_llm, preferences=preferences, now=clock
            ),
        )
        return engine


def build_driver() -> IntegratedTempoDriver:
    """Factory for ``--engine-driver``: deterministic rules-only, no provider, no cost.

    Model-assisted evaluation is a separate, explicit configuration
    (``build_model_assisted_driver``) and needs owner authorization for paid runs.
    """
    return IntegratedTempoDriver()


def build_mock_driver() -> IntegratedTempoDriver:
    """Drives the model-assisted code path with W0's deterministic mock (offline).

    Reported as ``is_mock=True``; never a measure of real model intelligence.
    """
    from app.providers.mock import MockLLMClient

    return IntegratedTempoDriver(
        llm_factory=MockLLMClient,
        use_llm=True,
        allow_mock_llm=True,
        provider="mock",
        model="mock-structured-1",
    )


def build_model_assisted_driver() -> IntegratedTempoDriver:
    """Real W7 Adaption provider. Refuses to build unless explicitly enabled.

    Requires ``TEMPO_INFERENCE_MODE=model_assisted`` (see ``app.inference``):
    a credential alone never enables paid inference.
    """
    from app.inference import require_model_assisted

    require_model_assisted("model-assisted evaluation")
    from app.providers.adaption import build_adaption_client

    probe = build_adaption_client()
    return IntegratedTempoDriver(
        llm_factory=build_adaption_client,
        use_llm=True,
        provider=getattr(probe, "provider", "adaption"),
        model=_configured_role_model_summary(),
    )


def _configured_role_model_summary() -> str:
    """Honest descriptor model string for a per-role configured provider."""

    from app.interfaces.llm import LLMRole
    from app.providers.adaption import model_for_role

    roles = (
        LLMRole.EXTRACT_CLAIMS,
        LLMRole.DIAGNOSE,
        LLMRole.PROPOSE_ACTIONS,
    )
    resolved = [(role.value, model_for_role(role)) for role in roles]
    models = {model for _, model in resolved}
    if len(models) == 1:
        return next(iter(models))
    return "per-role:" + ",".join(f"{role}={model}" for role, model in resolved)
