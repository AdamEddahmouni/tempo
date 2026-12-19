"""W12 regression tests: preference direction, corroboration and material diffs.

AUD-005/011: ``preference_changed`` is interpreted at engine level (structured
direction first, a conservative note lexicon second, otherwise no move);
repeated consistent feedback strengthens the step within MAX_STEP; opposite
signs never count as corroboration. AUD-017: a revision that changes no
negotiated term, blocker or recommendation is NOOP, not FACTUAL.
"""

from __future__ import annotations

import pytest
from support import NOW, feedback, usage_rights_stall

from app.actions.diff import build_decision_diff, material_fact_changes
from app.actions.engine import ActionEngine
from app.actions.preferences import (
    DEFAULT_STEP,
    MAX_STEP,
    PreferenceManager,
    direction_from_note,
)
from app.domain.context import Claim, ClaimModality, ClaimStatus, PartyRole
from app.domain.intelligence import DecisionOptions, DiffKind, FactChange, FeedbackReason


def _decision():
    state, diagnosis = usage_rights_stall()
    return (
        ActionEngine(now=lambda: NOW)
        .build_cycle("deal_test", state, diagnosis, options=DecisionOptions(use_llm=False))
        .decision
    )


def _deltas(outcome) -> dict[str, float]:
    return {u.key: round(u.after - u.before, 6) for u in outcome.updates}


# -- direction interpretation -------------------------------------------------


@pytest.mark.parametrize(
    ("note", "expected"),
    [
        ("We need to close deals faster this quarter, be more decisive.", "faster"),
        ("Deadline is tight, set up a quick live call instead.", "sooner"),
        ("Keep this one warm, soften the tone with the brand.", "protect_relationship"),
        ("Looks fine to me.", None),
        ("Keep it warm but push harder to close.", None),  # pulls both ways: no guess
    ],
)
def test_preference_notes_map_to_one_direction_or_none(note, expected):
    direction, _why = direction_from_note(note)
    assert direction == expected


def test_a_note_driven_preference_change_moves_the_named_objectives_in_the_right_direction():
    outcome = PreferenceManager(now=NOW).apply_feedback(
        _decision(),
        feedback(
            FeedbackReason.PREFERENCE_CHANGED,
            note="Prioritize closing faster on this one.",
        ),
        now=NOW,
    )
    assert outcome.applied is True
    deltas = _deltas(outcome)
    assert deltas["expected_progress"] == pytest.approx(DEFAULT_STEP)
    assert deltas["relationship_risk"] == pytest.approx(-DEFAULT_STEP)


def test_a_structured_direction_beats_the_note():
    outcome = PreferenceManager(now=NOW).apply_feedback(
        _decision(),
        feedback(
            FeedbackReason.PREFERENCE_CHANGED,
            note="close faster",
            feedback_context={"direction": "protect_relationship"},
        ),
        now=NOW,
    )
    deltas = _deltas(outcome)
    assert deltas["relationship_risk"] > 0
    assert deltas["revenue_impact"] < 0


def test_an_unknown_direction_moves_nothing():
    outcome = PreferenceManager(now=NOW).apply_feedback(
        _decision(),
        feedback(FeedbackReason.PREFERENCE_CHANGED, feedback_context={"direction": "vibes"}),
        now=NOW,
    )
    assert outcome.applied is False


@pytest.mark.parametrize(
    "reason", [FeedbackReason.WRONG_BLOCKER, FeedbackReason.INSUFFICIENT_EVIDENCE]
)
def test_factual_disagreement_never_teaches_preferences(reason):
    outcome = PreferenceManager(now=NOW).apply_feedback(
        _decision(), feedback(reason, note="close faster!"), now=NOW
    )
    assert outcome.applied is False


# -- corroboration and strengthening -----------------------------------------


def test_repeated_consistent_feedback_strengthens_within_the_cap():
    manager = PreferenceManager(now=NOW)
    decision = _decision()
    steps = []
    for index in range(6):
        outcome = manager.apply_feedback(
            decision,
            feedback(FeedbackReason.TOO_PASSIVE, feedback_id=f"fb_{index}"),
            now=NOW,
        )
        if outcome.applied:
            steps.append(_deltas(outcome).get("expected_progress", 0.0))
    assert steps[0] == pytest.approx(DEFAULT_STEP)
    assert steps[1] > steps[0], "a consistent second event strengthens the step"
    assert all(step <= MAX_STEP + 1e-9 for step in steps)
    weights = outcome.snapshot.weights.as_dict()
    assert sum(weights.values()) == pytest.approx(1.0)


def test_opposite_sign_feedback_is_not_corroboration():
    manager = PreferenceManager(now=NOW)
    decision = _decision()
    up = {"weight_deltas": {"revenue_impact": 0.03, "expected_progress": -0.03}}
    down = {"weight_deltas": {"revenue_impact": -0.03, "expected_progress": 0.03}}
    manager.apply_feedback(
        decision,
        feedback(FeedbackReason.PREFERENCE_CHANGED, feedback_id="fb_up", feedback_context=up),
        now=NOW,
    )
    second = manager.apply_feedback(
        decision,
        feedback(FeedbackReason.PREFERENCE_CHANGED, feedback_id="fb_down", feedback_context=down),
        now=NOW,
    )
    assert second.applied is True
    assert not any("confirmed by" in u.explanation for u in second.updates)


# -- AUD-017: material vs immaterial revisions -------------------------------


def _claim(subject: str, predicate: str, value, claim_id: str) -> Claim:
    template = usage_rights_stall()[0].claims[0]
    return template.model_copy(
        update={
            "id": claim_id,
            "subject": subject,
            "predicate": predicate,
            "value": value,
            "party": PartyRole.BRAND,
            "modality": ClaimModality.STATED_FACT,
            "status": ClaimStatus.VERIFIED,
        }
    )


def test_an_immaterial_revision_is_noop_and_a_term_change_is_factual():
    state, _ = usage_rights_stall()
    decision = _decision()
    schedule_only = state.model_copy(
        update={
            "claims": [*state.claims, _claim("schedule", "out_of_office", True, "clm_ooo")],
            "state_hash": "hash_after_schedule",
        }
    )
    diff = build_decision_diff(decision, decision, state_before=state, state_after=schedule_only)
    assert diff.fact_changes, "the new observation is still listed for audit"
    assert diff.change_kind is DiffKind.NOOP

    new_budget = state.model_copy(
        update={
            "claims": [*state.claims, _claim("budget", "hard_ceiling_cents", 550_000, "clm_cap")],
            "state_hash": "hash_after_budget",
        }
    )
    diff = build_decision_diff(decision, decision, state_before=state, state_after=new_budget)
    assert diff.change_kind is DiffKind.FACTUAL


def test_material_fact_changes_filters_by_negotiated_subject():
    changes = [
        FactChange(field="schedule.next_trigger_date[brand]", change_type="added", after="x"),
        FactChange(field="usage_rights.duration_days[brand]", change_type="added", after="90"),
    ]
    assert [c.field for c in material_fact_changes(changes)] == [
        "usage_rights.duration_days[brand]"
    ]
