"""Build the per-stage inputs a method may see.

The controller (this module) is the only place that reads a revision index or
a feedback event from truth. It uses them to *slice* what is delivered; the
index itself and every expected outcome stay out of :class:`StageInput`.
"""

from __future__ import annotations

from app.domain.context import DealBundle
from app.eval.records import (
    CaseInput,
    CaseTruth,
    MethodCaseInput,
    PreferenceState,
    ScenarioFeedbackView,
    StageInput,
    StageKind,
)

DEFAULT_WEIGHTS: dict[str, float] = {
    "expected_progress": 0.30,
    "revenue_impact": 0.20,
    "relationship_risk": 0.15,
    "time_to_effect": 0.10,
    "evidence_confidence": 0.15,
    "preference_fit": 0.10,
}
DEFAULT_WEIGHTS_VERSION = "weights_v1"


def default_preference_state() -> PreferenceState:
    return PreferenceState(weights=dict(DEFAULT_WEIGHTS), version=DEFAULT_WEIGHTS_VERSION)


def bundle_as_of(bundle: DealBundle, event_count: int | None) -> DealBundle:
    """A copy of the bundle restricted to the first ``event_count`` events."""

    events = list(bundle.events)
    if event_count is not None:
        events = events[:event_count]
    return bundle.model_copy(update={"events": events})


def plan_case_stages(case: CaseInput, truth: CaseTruth) -> MethodCaseInput:
    """Controller-only: translate truth's timing metadata into stage inputs."""

    stages: list[StageInput] = []
    preferences = default_preference_state()

    if truth.revision is not None:
        index = truth.revision.revision_event_index
        stages.append(
            StageInput(
                case_id=case.case_id,
                split=case.split,
                stage=StageKind.INITIAL,
                deal_bundle=bundle_as_of(case.deal_bundle, index),
                policies=list(case.policies),
                preference_state=preferences,
            )
        )
        stages.append(
            StageInput(
                case_id=case.case_id,
                split=case.split,
                stage=StageKind.REVISION,
                deal_bundle=bundle_as_of(case.deal_bundle, None),
                policies=list(case.policies),
                preference_state=preferences,
            )
        )
    elif truth.feedback is not None:
        stages.append(
            StageInput(
                case_id=case.case_id,
                split=case.split,
                stage=StageKind.INITIAL,
                deal_bundle=bundle_as_of(case.deal_bundle, None),
                policies=list(case.policies),
                preference_state=preferences,
            )
        )
        stages.append(
            StageInput(
                case_id=case.case_id,
                split=case.split,
                stage=StageKind.FEEDBACK,
                deal_bundle=bundle_as_of(case.deal_bundle, None),
                policies=list(case.policies),
                preference_state=preferences,
                feedback=ScenarioFeedbackView(
                    verdict=truth.feedback.feedback.verdict,
                    reason_code=truth.feedback.feedback.reason_code,
                    note=truth.feedback.feedback.note,
                    target_action=truth.feedback.feedback.target_action,
                ),
            )
        )
    else:
        stages.append(
            StageInput(
                case_id=case.case_id,
                split=case.split,
                stage=StageKind.INITIAL,
                deal_bundle=bundle_as_of(case.deal_bundle, None),
                policies=list(case.policies),
                preference_state=preferences,
            )
        )
    return MethodCaseInput(case_id=case.case_id, stages=stages)


def assert_no_future_events(stage: StageInput, truth: CaseTruth) -> None:
    """Guard used by the leakage tests and by the runner before execution."""

    if truth.revision is None or stage.stage is not StageKind.INITIAL:
        return
    allowed = truth.revision.revision_event_index
    visible = [event.id for event in stage.deal_bundle.events]
    if len(visible) > allowed:
        raise AssertionError(
            f"cycle-1 input for {stage.case_id} contains {len(visible)} events; "
            f"only {allowed} are legitimately available"
        )
