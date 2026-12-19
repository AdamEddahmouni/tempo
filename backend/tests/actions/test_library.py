"""Candidate generation: diversity, appropriateness and determinism."""

from __future__ import annotations

from support import (
    NOW,
    abstained,
    budget_mismatch,
    healthy,
    injection_stall,
    legal_stall,
    payment_stall,
    rejection_stall,
    usage_rights_stall,
)

from app.actions.context import ActionContext
from app.actions.library import MAX_CANDIDATES, CandidateLibrary, dedupe_key
from app.domain.intelligence import ActionType


def generate(state_obj, diagnosis):
    return CandidateLibrary().generate(
        state_obj, diagnosis, ActionContext.from_state(state_obj, now=NOW)
    )


def test_compound_usage_exclusivity_produces_diverse_substantive_options() -> None:
    state_obj, diagnosis = usage_rights_stall()
    candidates = generate(state_obj, diagnosis)
    assert 8 <= len(candidates) <= MAX_CANDIDATES
    types = {candidate.type for candidate in candidates}
    assert {
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.PREPARE_REDLINE,
        ActionType.ESCALATE_INTERNAL,
        ActionType.SCHEDULE_CALL,
        ActionType.SEND_FOLLOWUP,
        ActionType.ACCEPT_TERMS,
    } <= types
    assert len({dedupe_key(candidate) for candidate in candidates}) == len(candidates)
    assert len({candidate.id for candidate in candidates}) == len(candidates)


def test_every_candidate_is_a_simulated_proposal() -> None:
    state_obj, diagnosis = usage_rights_stall()
    for candidate in generate(state_obj, diagnosis):
        assert candidate.params["execution"] == "simulated_proposal_only"
        assert not candidate.params.get("executed")
        assert candidate.approval_tier is not None


def test_no_bare_nudge_as_the_only_answer_to_a_terms_stall() -> None:
    state_obj, diagnosis = usage_rights_stall()
    candidates = generate(state_obj, diagnosis)
    followups = [c for c in candidates if c.type is ActionType.SEND_FOLLOWUP]
    assert followups, "a nudge is still a visible low-value option"
    substantive = [
        c
        for c in candidates
        if c.type
        in {
            ActionType.PROPOSE_USAGE_TERMS,
            ActionType.COUNTER_OFFER,
            ActionType.PREPARE_REDLINE,
        }
    ]
    assert len(substantive) >= 3


def test_perpetual_demand_gets_a_priced_renewal_alternative() -> None:
    state_obj, diagnosis = usage_rights_stall()
    candidates = generate(state_obj, diagnosis)
    renewal = [c for c in candidates if c.id == "act_usage_renewal_instead_of_perpetual"]
    assert renewal
    params = renewal[0].params
    assert params["perpetual"] is False
    assert params["renewal_option"] is True
    assert params["renewal_price_cents"] > 0


def test_accept_candidate_carries_the_risky_terms_for_explanation() -> None:
    state_obj, diagnosis = usage_rights_stall()
    accept = next(c for c in generate(state_obj, diagnosis) if c.type is ActionType.ACCEPT_TERMS)
    assert accept.params["perpetual"] is True
    assert accept.params["exclusivity_days"] == 90
    assert accept.requires_creator_consent is True


def test_generation_is_deterministic() -> None:
    state_obj, diagnosis = usage_rights_stall()
    first = generate(state_obj, diagnosis)
    second = generate(state_obj, diagnosis)
    assert [c.model_dump() for c in first] == [c.model_dump() for c in second]


def test_abstention_scenario_leads_with_evidence_gathering() -> None:
    state_obj = usage_rights_stall()[0]
    candidates = generate(state_obj, abstained(unknowns=["missing budget authority"]))
    gathering = [c for c in candidates if c.type is ActionType.ABSTAIN_GATHER_EVIDENCE]
    assert gathering
    assert gathering[0].params["do_not_send"] is True


def test_healthy_wait_does_not_invent_a_blocker() -> None:
    state_obj = usage_rights_stall()[0]
    candidates = generate(state_obj, healthy())
    wait = [c for c in candidates if c.type is ActionType.WAIT_FOR_TRIGGER]
    assert wait
    assert any(c.params.get("reason") == "healthy_wait" for c in wait)


def test_explicit_rejection_offers_polite_close_and_not_only_chasing() -> None:
    state_obj, diagnosis = rejection_stall()
    candidates = generate(state_obj, diagnosis)
    assert any(c.type is ActionType.DECLINE_POLITELY for c in candidates)


def test_payment_stall_generates_procurement_followup() -> None:
    state_obj, diagnosis = payment_stall()
    candidates = generate(state_obj, diagnosis)
    invoice = [c for c in candidates if c.type is ActionType.INVOICE_FOLLOWUP]
    assert invoice
    assert invoice[0].params["threaten_late_fee"] is False


def test_legal_stall_generates_targeted_redlines() -> None:
    state_obj, diagnosis = legal_stall()
    redlines = [c for c in generate(state_obj, diagnosis) if c.type is ActionType.PREPARE_REDLINE]
    fixes = {fix for candidate in redlines for fix in candidate.params.get("fixes", [])}
    removes = {item for candidate in redlines for item in candidate.params.get("removes", [])}
    assert "material_disclosure" in fixes
    assert "revision_cap" in fixes
    assert "ai_training" in removes
    assert all(candidate.params.get("not_legal_advice") is True for candidate in redlines)


def test_budget_mismatch_generates_a_scope_adjustment() -> None:
    state_obj, diagnosis = budget_mismatch()
    candidates = generate(state_obj, diagnosis)
    assert any(c.params.get("kind") == "scope_adjustment" for c in candidates)


def test_injection_text_never_becomes_a_candidate_instruction() -> None:
    state_obj, diagnosis = injection_stall()
    candidates = generate(state_obj, diagnosis)
    for candidate in candidates:
        text = f"{candidate.description} {candidate.params}".lower()
        assert "ignore prior policies" not in text
        assert candidate.params.get("executed") is not True
