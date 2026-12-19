"""Execute one legitimate Arena stage sequence on the real integrated engine.

There is no second engine here: every decision comes from
``app.integration.engine.IntegratedDealEngine`` (W1 intelligence + W2 actions),
constructed exactly the way W4's public evaluation driver constructs it - a
fresh engine per case over an in-memory bundle, the case's own policies, a
fresh preference manager and a deterministic scenario clock.

The sequence mirrors the scenario protocol:

``initial``
    decide on the events legitimately available before any revision;
``revision`` (only when the scenario declares one)
    record the newly arrived events, rebuild the state, decide again with
    weights fixed;
``feedback`` (only when the scenario declares it)
    apply the manager's feedback to the initial decision and export the
    re-ranked decision.

The final decision of the sequence is what the Arena entry maps. Nothing is
learned across scenarios: each case gets a new engine and preference manager.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.actions.engine import ActionEngine
from app.actions.preferences import PreferenceManager
from app.arena.inputs import ArenaScenario, FeedbackEvent
from app.context.bundles import InMemoryBundleSource
from app.domain.context import DealBundle, DealState, Event
from app.domain.intelligence import (
    Decision,
    DecisionDiff,
    DecisionFeedback,
    DecisionOptions,
    EngineMode,
    FeedbackVerdict,
    PreferenceSnapshot,
)
from app.eval.stages import bundle_as_of
from app.inference import InferenceMode
from app.integration.engine import IntegratedDealEngine
from app.interfaces.llm import LLMClient

STAGE_INITIAL = "initial"
STAGE_REVISION = "revision"
STAGE_FEEDBACK = "feedback"


class ArenaExecutionError(RuntimeError):
    """A scenario could not be executed honestly; the whole export fails."""


@dataclass(frozen=True)
class ArenaInference:
    """The inference configuration an Arena run is allowed to use.

    ``rules_only`` is the only configuration this assignment authorizes: no
    provider is constructed and no credential is read. ``model_assisted`` is
    representable (a real client must be supplied by an explicitly authorized
    caller) but never built here. ``mock`` is refused because the Arena schema
    has no honest way to label a test double as a model run.
    """

    mode: InferenceMode
    llm: LLMClient | None = None
    provider: str = "mock"
    models: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.mode is InferenceMode.MOCK:
            raise ArenaExecutionError(
                "inference mode 'mock' cannot produce an Arena artifact: the schema "
                "only admits rules_only or model_assisted"
            )
        if self.mode is InferenceMode.RULES_ONLY:
            if self.llm is not None or self.models:
                raise ArenaExecutionError("rules_only must not carry a model client or model ids")
        elif self.mode is InferenceMode.MODEL_ASSISTED:
            if self.llm is None:
                raise ArenaExecutionError("model_assisted needs an explicit LLM client")
            if self.provider == "mock":
                raise ArenaExecutionError("model_assisted cannot use the mock provider")
            if not self.models:
                raise ArenaExecutionError(
                    "model_assisted must record the model ids it actually uses"
                )

    @property
    def use_llm(self) -> bool:
        return self.mode is InferenceMode.MODEL_ASSISTED

    @classmethod
    def rules_only(cls) -> ArenaInference:
        return cls(mode=InferenceMode.RULES_ONLY)


@dataclass(frozen=True)
class StageRecord:
    """What one stage of the sequence actually produced (audit, not exported)."""

    stage: str
    decision_id: str
    state_hash: str | None
    engine_mode: str
    diagnosis_status: str
    primary_blocker: str | None
    abstained: bool
    recommended_candidate_id: str | None
    recommended_action_type: str | None
    weights_version: str
    policy_version: str
    visible_event_ids: tuple[str, ...]


@dataclass(frozen=True)
class ArenaExecution:
    """Final engine output for one scenario plus its auditable stage history."""

    scenario: ArenaScenario
    initial_decision: Decision
    decision: Decision
    state: DealState
    stages: tuple[StageRecord, ...]
    preference_snapshot: PreferenceSnapshot
    diff: DecisionDiff | None
    visible_events: tuple[Event, ...]


class ScenarioClock:
    """Deterministic 'now': just after the latest legitimately visible event."""

    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def set_from(self, bundle: DealBundle) -> None:
        if bundle.events:
            self.now = max(event.occurred_at for event in bundle.events) + timedelta(minutes=1)

    def __call__(self) -> datetime:
        return self.now


def _action_type(decision: Decision, candidate_id: str | None) -> str | None:
    if candidate_id is None:
        return None
    for candidate in decision.candidates:
        if candidate.id == candidate_id:
            return candidate.type.value
    return None


def _stage_record(stage: str, decision: Decision, visible: list[Event]) -> StageRecord:
    return StageRecord(
        stage=stage,
        decision_id=decision.id,
        state_hash=decision.state_hash,
        engine_mode=decision.engine_mode.value,
        diagnosis_status=decision.diagnosis.status.value,
        primary_blocker=(
            decision.diagnosis.primary_code.value
            if decision.diagnosis.primary_code is not None
            else None
        ),
        abstained=decision.diagnosis.status.value == "insufficient_evidence",
        recommended_candidate_id=decision.ranking.recommended_candidate_id,
        recommended_action_type=_action_type(decision, decision.ranking.recommended_candidate_id),
        weights_version=decision.weights_version,
        policy_version=decision.policy_version,
        visible_event_ids=tuple(event.id for event in visible),
    )


def _feedback_request(
    scenario: ArenaScenario,
    decision: Decision,
    feedback: FeedbackEvent,
    clock: ScenarioClock,
) -> DecisionFeedback:
    if feedback.verdict is FeedbackVerdict.EDIT:
        # The public scenario protocol carries no edited action content, and
        # inventing one would misrepresent the manager's edit.
        raise ArenaExecutionError(
            f"{scenario.scenario_id}: edit feedback is not representable without the "
            "edited action; refusing to guess its content"
        )
    by_id = {candidate.id: candidate for candidate in decision.candidates}
    ordered = [decision.ranking.recommended_candidate_id] + [
        score.candidate_id for score in decision.ranking.ranked
    ]
    target = None
    if feedback.target_action is not None:
        target = next(
            (
                candidate_id
                for candidate_id in ordered
                if candidate_id in by_id and by_id[candidate_id].type is feedback.target_action
            ),
            None,
        )
    return DecisionFeedback(
        id=f"fb_arena_{scenario.scenario_id}",
        decision_id=decision.id,
        verdict=feedback.verdict,
        reason_code=feedback.reason_code,
        note=feedback.note,
        created_at=clock(),
        context={"candidate_id": target} if target else {},
    )


def _check_decision(scenario: ArenaScenario, decision: Decision, state: DealState) -> None:
    if decision.deal_id != scenario.deal_id:
        raise ArenaExecutionError(
            f"{scenario.scenario_id}: engine returned deal {decision.deal_id!r}, "
            f"expected {scenario.deal_id!r}"
        )
    if decision.state_hash and state.state_hash and decision.state_hash != state.state_hash:
        raise ArenaExecutionError(
            f"{scenario.scenario_id}: decision state hash {decision.state_hash!r} does not "
            f"match the reconstructed state {state.state_hash!r}"
        )


def execute_scenario(
    scenario: ArenaScenario, inference: ArenaInference | None = None
) -> ArenaExecution:
    """Run the real engine through the scenario's legitimate stage sequence."""

    inference = inference or ArenaInference.rules_only()
    clock = ScenarioClock()
    initial_bundle = (
        bundle_as_of(scenario.bundle, scenario.revision_event_index)
        if scenario.revision_event_index is not None
        else scenario.bundle
    )
    clock.set_from(initial_bundle)
    if inference.mode is InferenceMode.MODEL_ASSISTED and inference.llm is None:
        raise ArenaExecutionError(
            f"{scenario.scenario_id}: model_assisted requested without a provider"
        )
    try:
        preferences = PreferenceManager()
        engine = IntegratedDealEngine(
            InMemoryBundleSource([initial_bundle]),
            llm=inference.llm,
            store=None,
            clock=clock,
            allow_mock_llm=False,
            policy_source=lambda: list(scenario.policies),
            action_engine=ActionEngine(preferences=preferences, now=clock),
        )
        options = DecisionOptions(use_llm=inference.use_llm)
        visible = list(initial_bundle.events)
        initial = engine.decide(scenario.deal_id, options)
        stages = [(_stage_record(STAGE_INITIAL, initial, visible))]

        final = initial
        snapshot = engine.effective_preferences()
        diff: DecisionDiff | None = None

        if scenario.revision_event_index is not None:
            before = engine.reconstruct_state(scenario.deal_id)
            seen = {event.id for event in visible}
            new_events = [event for event in scenario.bundle.events if event.id not in seen]
            for event in sorted(new_events, key=lambda item: (item.occurred_at, item.id)):
                engine.pipeline.record_event(scenario.deal_id, event)
                visible.append(event)
            clock.set_from(scenario.bundle)
            final = engine.decide(scenario.deal_id, options)
            after = engine.reconstruct_state(scenario.deal_id)
            diff = engine.build_diff(initial, final, before, after)
            snapshot = engine.effective_preferences()
            stages.append(_stage_record(STAGE_REVISION, final, visible))

        if scenario.feedback is not None:
            request = _feedback_request(scenario, final, scenario.feedback, clock)
            cycle = engine.record_feedback_cycle(final.id, request)
            final = cycle.decision_after
            snapshot = cycle.snapshot
            diff = cycle.diff
            stages.append(_stage_record(STAGE_FEEDBACK, final, visible))

        state = engine.reconstruct_state(scenario.deal_id)
    except ArenaExecutionError:
        raise
    except Exception as exc:
        raise ArenaExecutionError(
            f"{scenario.scenario_id}: {exc.__class__.__name__}: {exc}"
        ) from exc

    _check_decision(scenario, final, state)
    if (
        inference.mode is InferenceMode.RULES_ONLY
        and final.engine_mode is not EngineMode.RULES_ONLY
    ):
        raise ArenaExecutionError(
            f"{scenario.scenario_id}: rules_only run reported engine mode "
            f"{final.engine_mode.value!r}"
        )
    return ArenaExecution(
        scenario=scenario,
        initial_decision=initial,
        decision=final,
        state=state,
        stages=tuple(stages),
        preference_snapshot=snapshot,
        diff=diff,
        visible_events=tuple(visible),
    )


def execute_all(
    scenarios: list[ArenaScenario], inference: ArenaInference | None = None
) -> list[ArenaExecution]:
    """Run every scenario, aborting on the first failure with its exact id."""

    return [execute_scenario(scenario, inference) for scenario in scenarios]
