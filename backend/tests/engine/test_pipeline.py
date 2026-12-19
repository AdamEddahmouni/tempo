"""Pipeline wiring: engine protocol, W2 injection boundary, decisions and re-evaluation diffs."""

from __future__ import annotations

import pytest

from app.context import compat
from app.context.bundles import InMemoryBundleSource, UnknownDealError
from app.domain.context import Event
from app.domain.intelligence import Decision, DecisionDiff, DecisionFeedback, DecisionOptions
from app.interfaces.engine import DealIntelligenceEngine
from app.pipeline import DealIntelligencePipeline, DecisionStages, DecisionStagesUnavailable
from tests.engine.doubles import TEST_DOUBLE_LABEL, LabelledTestDecisionStages
from tests.engine.helpers import DEAL, bundle, ev

STALL = bundle(
    ev(1, "We can do $3,200 for one Reel with perpetual paid usage.", actor="brand"),
    ev(
        2,
        "Ava can't grant perpetual usage; paid usage needs a finite 90-day license.",
        actor="manager",
    ),
    prefs={"max_usage_days": 90},
)


def _pipeline(stages=True):
    return DealIntelligencePipeline(
        InMemoryBundleSource([STALL]), stages=LabelledTestDecisionStages() if stages else None
    )


def test_pipeline_satisfies_the_engine_protocol():
    assert isinstance(_pipeline(), DealIntelligenceEngine)
    assert isinstance(LabelledTestDecisionStages(), DecisionStages)


def test_w1_stages_work_without_w2():
    p = _pipeline(stages=False)
    state = p.reconstruct_state(DEAL)
    diagnosis = p.diagnose(state)
    assert diagnosis.primary_code is not None


def test_w2_stages_are_never_faked_when_missing():
    p = _pipeline(stages=False)
    with pytest.raises(DecisionStagesUnavailable):
        p.decide(DEAL)
    state = p.reconstruct_state(DEAL)
    with pytest.raises(DecisionStagesUnavailable):
        p.propose_actions(state, p.diagnose(state))


def test_unknown_deal_raises():
    with pytest.raises(UnknownDealError):
        _pipeline().reconstruct_state("nope")


def test_decide_builds_a_valid_auditable_decision():
    p = _pipeline()
    decision = p.decide(DEAL, DecisionOptions(use_llm=False))
    Decision.model_validate(decision.model_dump(mode="json"))
    assert decision.state_hash and decision.diagnosis.primary_code is not None
    assert decision.weights_version == TEST_DOUBLE_LABEL  # visibly a test double, not W2
    assert decision.explanation.summary.startswith("Primary blocker")
    assert decision.explanation.evidence_highlights
    assert (
        decision.created_at == p.reconstruct_state(DEAL).reconstructed_at
    )  # deterministic, no wall clock
    if compat.HAS_ENGINE_MODE:
        assert decision.engine_mode.value == "rules_only" and decision.degraded_reasons


def test_decisions_are_reproducible():
    a = _pipeline().decide(DEAL)
    b = _pipeline().decide(DEAL)
    assert a.model_dump() == b.model_dump()


def test_reevaluate_reports_fact_and_blocker_changes():
    p = _pipeline()
    p.decide(DEAL)
    new_event = Event.model_validate(
        ev(
            3,
            "Update: legal retracted the perpetual ask and finance approved $3,550 total for 90 days paid "
            "usage only!",
            actor="brand",
        )
    )
    diff = p.reevaluate(DEAL, new_event)
    DecisionDiff.model_validate(diff.model_dump(mode="json"))
    assert diff.fact_changes and diff.previous_decision_id != diff.new_decision_id
    assert any("budget.cents" in f.field for f in diff.fact_changes)
    again = p.reevaluate(DEAL, new_event)  # idempotent: same event twice is a no-op
    assert not again.fact_changes and "No material change" in again.summary


def test_reevaluate_rejects_foreign_events():
    p = _pipeline()
    event = Event.model_validate({**ev(3, "hello", actor="brand"), "deal_id": "other"})
    with pytest.raises(ValueError):
        p.reevaluate(DEAL, event)


def test_feedback_is_delegated_to_injected_stages_only_for_known_decisions():
    p = _pipeline()
    decision = p.decide(DEAL)
    feedback = DecisionFeedback(
        id="fb_1",
        decision_id=decision.id,
        verdict="approve",
        reason_code="other",
        created_at=decision.created_at,
    )
    snapshot = p.record_feedback(decision.id, feedback)
    assert snapshot.version == TEST_DOUBLE_LABEL
    with pytest.raises(KeyError):
        p.record_feedback("dec_unknown", feedback)
