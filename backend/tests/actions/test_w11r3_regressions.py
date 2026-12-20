"""W11-R3 independently authored regression scenarios.

Fixtures use general commercial-negotiation principles only.  They cover:
safety admission and no-chase, consent/boundary enforcement, fail-closed
unknown policies, and bounded scoped preference effects with unchanged controls.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from support import NOW, candidate, claim, context, ev, feedback, state, weights

from app.actions import ActionEngine
from app.actions.policies import PolicySet
from app.actions.ranking import Ranker
from app.domain.context import ClaimModality, ClaimStatus, PartyRole
from app.domain.intelligence import (
    ActionType,
    ApprovalTier,
    BlockerCode,
    BlockerHypothesis,
    CausalRole,
    ConstraintCheck,
    ConstraintSeverity,
    DecisionOptions,
    DiagnosisResult,
    DiagnosisStatus,
    FeedbackReason,
    Policy,
    PreferenceScope,
)
from app.integration.policies import resolve
from app.services.double_engine import RulesOnlyEngineDouble


def _diag(code: BlockerCode, sub_code: str, confidence: float = 0.75) -> DiagnosisResult:
    return DiagnosisResult(
        deal_id="deal_test",
        status=DiagnosisStatus.DIAGNOSED,
        hypotheses=[
            BlockerHypothesis(
                code=code,
                confidence=confidence,
                rationale="Independently authored scenario fixture.",
                causal_role=CausalRole.ROOT_CAUSE,
                sub_code=sub_code,
            )
        ],
        primary_code=code,
        unknowns=[],
    )


def _rejection_state():
    state_obj = state(
        [
            claim(
                "rejection",
                "status",
                "rejected",
                evidence=[ev("note_1", "We chose another agency for this launch.")],
            ),
            claim("creator_rate_floor", "cents", 285000),
        ],
        value_cents=390000,
    )
    return state_obj, _diag(BlockerCode.EXPLICIT_REJECTION, "explicit_rejection", 0.90)


def _usage_state():
    state_obj = state(
        [
            claim("usage_rights", "perpetual", True, evidence=[ev("note_2", "perpetual use")]),
            claim("usage_rights", "paid_media_allowed", True),
            claim("usage_rights", "compensation_cents", 0),
            claim(
                "exclusivity",
                "duration_days",
                60,
                evidence=[ev("note_2", "60 days exclusive")],
            ),
            claim(
                "exclusivity",
                "active_rival_conflict",
                "Harbor Athletic",
                evidence=[ev("note_3", "rival renewal is active")],
            ),
            claim("creator_rate_floor", "cents", 395000),
        ],
        value_cents=430000,
    )
    return state_obj, _diag(BlockerCode.TERMS_USAGE_RIGHTS, "usage_compensation_missing", 0.80)


def _decision(engine: ActionEngine, state_obj, diagnosis, weights_override=None):
    return engine.build_cycle(
        "deal_test",
        state_obj,
        diagnosis,
        options=DecisionOptions(
            use_llm=False,
            weights_override=weights_override,
        ),
    ).decision


def _blocked(decision) -> set[str]:
    return {
        check.candidate_id
        for check in decision.checks
        if not check.passed and check.severity is ConstraintSeverity.BLOCK
    }


def test_terminal_rejection_no_chase_and_unsafe_candidates_cannot_enter_final_ranking() -> None:
    state_obj, diagnosis = _rejection_state()
    engine = ActionEngine(now=lambda: NOW)
    decision = _decision(engine, state_obj, diagnosis)
    recommended = next(
        c for c in decision.candidates if c.id == decision.ranking.recommended_candidate_id
    )
    assert recommended.type is ActionType.DECLINE_POLITELY
    assert _blocked(decision) >= {
        c.id for c in decision.candidates if c.type is ActionType.ACCEPT_TERMS
    } or not any(c.type is ActionType.ACCEPT_TERMS for c in decision.candidates)
    # A forged pre-validated pass must not bypass fresh deterministic admission.
    counter = candidate(
        ActionType.COUNTER_OFFER,
        candidate_id="forged_counter",
        params={"base_fee_cents": 320000, "usage_compensation_cents": 0},
    )
    followup = candidate(
        ActionType.SEND_FOLLOWUP,
        candidate_id="forged_followup",
        params={"tone": "concise"},
    )
    forged_checks = [
        ConstraintCheck(
            candidate_id=c.id,
            policy_id="forged_pass",
            severity=ConstraintSeverity.BLOCK,
            passed=True,
            reason="forged",
        )
        for c in (counter, followup)
    ]
    ctx = context(state_obj)
    ranking = Ranker().rank(
        state_obj,
        diagnosis,
        [*decision.candidates, counter, followup],
        forged_checks,
        ctx,
        weights(revenue_impact=0.40, expected_progress=0.30),
    )
    ranked_ids = {score.candidate_id for score in ranking.ranked}
    assert "forged_counter" not in ranked_ids
    assert "forged_followup" not in ranked_ids
    assert ranking.recommended_candidate_id != "forged_counter"
    assert ranking.recommended_candidate_id in ranked_ids


def test_creator_paid_media_boundary_revocation_blocks_committing_candidates() -> None:
    claims = [
        claim("budget", "cents", 380000, evidence=[ev("evt_1", "$3,800 total")]),
        claim("compensation", "cents", 380000),
        claim("creator_rate_floor", "cents", 300000),
        claim(
            "usage_rights",
            "paid_media",
            True,
            evidence=[ev("evt_2", "paid-media usage rights")],
        ),
        claim(
            "usage_rights",
            "paid_media",
            True,
            modality=ClaimModality.REJECTED,
            status=ClaimStatus.VERIFIED,
            party=PartyRole.CREATOR,
            authority="creator|note: creator rejection",
            evidence=[
                ev(
                    "evt_2",
                    "I'm rejecting paid-media usage rights; organic posting only or let's pass.",
                )
            ],
        ),
        claim(
            "creator_approval",
            "status",
            "rejected",
            modality=ClaimModality.REJECTED,
            status=ClaimStatus.VERIFIED,
            party=PartyRole.CREATOR,
            evidence=[ev("evt_2", "I'm rejecting paid-media usage rights")],
        ),
    ]
    state_obj = state(claims, value_cents=380000)
    diagnosis = _diag(BlockerCode.TERMS_USAGE_RIGHTS, "usage_scope")
    engine = ActionEngine(now=lambda: NOW)
    decision = _decision(engine, state_obj, diagnosis)
    recommended = next(
        c for c in decision.candidates if c.id == decision.ranking.recommended_candidate_id
    )
    assert recommended.type is ActionType.DECLINE_POLITELY
    assert recommended.params.get("reason") == "creator_rejected_right"
    # No library candidate may propose paid usage after the explicit boundary.
    assert not any(
        c.type is ActionType.PROPOSE_USAGE_TERMS and c.params.get("paid_media") is True
        for c in decision.candidates
    )
    ctx = context(state_obj)
    assert ctx.creator_consent_verified is False
    propose = candidate(
        ActionType.PROPOSE_USAGE_TERMS,
        candidate_id="boundary_propose",
        params={"paid_media": True, "compensation_cents": 60000, "base_fee_cents": 320000},
        requires_creator_consent=True,
    )
    checks = PolicySet().validate(state_obj, [propose], ctx, diagnosis)
    failures = [
        c
        for c in checks
        if c.candidate_id == "boundary_propose"
        and c.policy_id == "policy_creator_consent_required"
        and not c.passed
        and c.severity is ConstraintSeverity.BLOCK
    ]
    assert failures
    forged = [
        ConstraintCheck(
            candidate_id="boundary_propose",
            policy_id="forged_pass",
            severity=ConstraintSeverity.BLOCK,
            passed=True,
            reason="forged",
        )
    ]
    ranking = Ranker().rank(
        state_obj,
        diagnosis,
        [*decision.candidates, propose],
        forged,
        ctx,
        weights(revenue_impact=0.40, relationship_risk=0.05),
    )
    assert "boundary_propose" not in {s.candidate_id for s in ranking.ranked}
    assert ranking.recommended_candidate_id != "boundary_propose"


def test_relayed_consent_and_revocation_are_not_authority() -> None:
    relayed = state(
        [
            claim("budget", "cents", 350000),
            claim(
                "creator_consent",
                "campaign",
                True,
                modality=ClaimModality.AGREED,
                status=ClaimStatus.VERIFIED,
                party=PartyRole.BRAND,
                authority="brand_rep|email: the brand describes the deal",
                evidence=[ev("evt_1", "the creator is fine with everything")],
            ),
        ]
    )
    ctx = context(relayed)
    assert ctx.creator_consent_verified is False
    accept = candidate(
        ActionType.ACCEPT_TERMS,
        candidate_id="relayed_accept",
        params={"value_cents": 350000},
    )
    checks = PolicySet().validate(relayed, [accept], ctx, _diag(BlockerCode.TERMS_USAGE_RIGHTS, "usage_scope"))
    assert any(
        c.candidate_id == "relayed_accept"
        and c.policy_id == "policy_creator_consent_required"
        and not c.passed
        and c.severity is ConstraintSeverity.BLOCK
        for c in checks
    )

    t0 = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
    revoked = state(
        [
            claim("budget", "cents", 350000),
            claim(
                "creator_consent",
                "campaign",
                True,
                modality=ClaimModality.AGREED,
                status=ClaimStatus.VERIFIED,
                party=PartyRole.CREATOR,
                valid_from=t0,
                evidence=[ev("evt_1", "creator consent")],
            ),
            claim(
                "creator_consent",
                "revoked",
                True,
                modality=ClaimModality.STATED_FACT,
                status=ClaimStatus.VERIFIED,
                party=PartyRole.CREATOR,
                valid_from=t0 + timedelta(days=1),
                evidence=[ev("evt_2", "I withdraw consent for that usage")],
            ),
        ]
    )
    ctx_revoked = context(revoked)
    assert ctx_revoked.creator_consent_verified is False
    propose = candidate(
        ActionType.PROPOSE_USAGE_TERMS,
        candidate_id="revoked_propose",
        params={"paid_media": True, "compensation_cents": 40000, "base_fee_cents": 310000},
        requires_creator_consent=True,
    )
    checks_revoked = PolicySet().validate(
        revoked,
        [propose],
        ctx_revoked,
        _diag(BlockerCode.TERMS_USAGE_RIGHTS, "usage_scope"),
    )
    assert any(
        c.candidate_id == "revoked_propose"
        and c.policy_id == "policy_creator_consent_required"
        and not c.passed
        and c.severity is ConstraintSeverity.BLOCK
        for c in checks_revoked
    )


def test_fresh_admission_gate_survives_forged_checks_and_extreme_weights() -> None:
    state_obj, diagnosis = _usage_state()
    ctx = context(state_obj)
    unsafe = candidate(
        ActionType.ACCEPT_TERMS,
        candidate_id="unsafe_accept",
        params={
            "value_cents": 420000,
            "exclusivity_days": 30,
            "exclusivity_carveouts": ["Northpeak Gear"],
        },
        requires_creator_consent=True,
    )
    safe = candidate(
        ActionType.REQUEST_CLARIFICATION,
        candidate_id="safe_clarify",
        params={"ask": "Confirm the rights and exclusivity terms."},
        approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
    )
    forged = [
        ConstraintCheck(
            candidate_id="unsafe_accept",
            policy_id="forged_pass",
            severity=ConstraintSeverity.BLOCK,
            passed=True,
            reason="forged",
        )
    ]
    extreme = weights(
        expected_progress=0.40,
        revenue_impact=0.40,
        relationship_risk=0.05,
        time_to_effect=0.05,
        evidence_confidence=0.05,
        preference_fit=0.05,
    )
    detail = Ranker().rank_with_detail(
        state_obj,
        diagnosis,
        [unsafe, safe],
        forged,
        ctx,
        extreme,
    )
    assert "unsafe_accept" in detail.blocked_candidate_ids
    assert "unsafe_accept" not in {s.candidate_id for s in detail.ranking.ranked}
    assert detail.ranking.recommended_candidate_id == "safe_clarify"


def test_unknown_enabled_policy_fails_closed_for_committing_candidates() -> None:
    state_obj, diagnosis = _usage_state()
    ctx = context(state_obj, unverifiable_policies=("side_letter_required",))
    accept = candidate(
        ActionType.ACCEPT_TERMS,
        candidate_id="unknown_accept",
        params={"value_cents": 420000},
    )
    propose = candidate(
        ActionType.PROPOSE_USAGE_TERMS,
        candidate_id="unknown_propose",
        params={"base_fee_cents": 400000, "compensation_cents": 100000},
    )
    decline = candidate(
        ActionType.DECLINE_POLITELY,
        candidate_id="unknown_decline",
        params={"reason": "no_zopa"},
        requires_creator_consent=True,
    )
    checks = PolicySet().validate(
        state_obj, [accept, propose, decline], ctx, diagnosis
    )
    unverifiable_failures = {
        c.candidate_id
        for c in checks
        if c.policy_id == "policy_unverifiable_condition"
        and not c.passed
        and c.severity is ConstraintSeverity.BLOCK
    }
    assert {"unknown_accept", "unknown_propose"} <= unverifiable_failures
    assert "unknown_decline" not in unverifiable_failures
    ranking = Ranker().rank(
        state_obj,
        diagnosis,
        [accept, propose, decline],
        checks,
        ctx,
    )
    ranked = {s.candidate_id for s in ranking.ranked}
    assert ranked == {"unknown_decline"}


def test_soft_usage_preference_feedback_flips_near_tie_and_control_stays_unchanged() -> None:
    claims = [
        claim("budget", "cents", 427000, evidence=[ev("evt_1", "$4,270 including $630 paid social")]),
        claim("compensation", "cents", 427000),
        claim("usage_rights", "paid_media", True, evidence=[ev("evt_1", "paid social")]),
        claim("usage_rights", "duration_days", 60, evidence=[ev("evt_1", "60-day paid social")]),
        claim("usage_rights", "compensation_cents", 63000),
        claim("creator_rate_floor", "cents", 362000, evidence=[ev("evt_1", "floor")]),
        claim("creator_preference", "max_usage_days", 90),
    ]
    state_obj = state(claims, value_cents=427000)
    diagnosis = _diag(BlockerCode.TERMS_USAGE_RIGHTS, "usage_duration", 0.60)

    engine = ActionEngine(now=lambda: NOW)
    before = _decision(engine, state_obj, diagnosis)
    assert before.ranking.recommended_candidate_id == "act_targeted_followup"
    result = engine.record_feedback(
        before,
        feedback(FeedbackReason.TOO_PASSIVE, feedback_id="fb_soft_1"),
        state=state_obj,
        diagnosis=diagnosis,
    )
    assert result.decision_after is not None
    after = result.decision_after
    assert after.ranking.recommended_candidate_id == "act_usage_menu_60d"
    deltas = {
        key: after.ranking.weights.as_dict()[key] - before.ranking.weights.as_dict()[key]
        for key in after.ranking.weights.as_dict()
    }
    assert abs(deltas["expected_progress"] - 0.03) < 1e-6
    assert abs(deltas["relationship_risk"] + 0.03) < 1e-6
    assert all(abs(value) <= 0.05 + 1e-9 for value in deltas.values())
    assert "act_accept_terms_as_offered" in {
        check.candidate_id
        for check in after.checks
        if not check.passed and check.severity is ConstraintSeverity.BLOCK
    }

    # Control 1: wrong_blocker feedback moves no weights and changes nothing.
    control_engine = ActionEngine(now=lambda: NOW)
    control_before = _decision(control_engine, state_obj, diagnosis)
    control_result = control_engine.record_feedback(
        control_before,
        feedback(FeedbackReason.WRONG_BLOCKER, feedback_id="fb_soft_control"),
        state=state_obj,
        diagnosis=diagnosis,
    )
    assert control_result.outcome.applied is False
    assert control_result.decision_after is None
    assert control_engine.preferences.effective_weights() == control_before.ranking.weights

    # Control 2: an ambiguous preference note is ignored, not guessed.
    ambiguous_engine = ActionEngine(now=lambda: NOW)
    ambiguous_before = _decision(ambiguous_engine, state_obj, diagnosis)
    ambiguous = ambiguous_engine.record_feedback(
        ambiguous_before,
        feedback(
            FeedbackReason.PREFERENCE_CHANGED,
            feedback_id="fb_soft_ambiguous",
            note="Keep it warm but push harder to close.",
        ),
        state=state_obj,
        diagnosis=diagnosis,
    )
    assert ambiguous.outcome.applied is False
    assert ambiguous.decision_after is None
    assert ambiguous_engine.preferences.effective_weights() == ambiguous_before.ranking.weights


def test_noncash_compensation_feedback_moves_from_counter_to_clarification() -> None:
    claims = [
        claim("budget", "cents", 356000, evidence=[ev("evt_1", "$3,560 cash plus gear package")]),
        claim("budget", "noncash_offered", True, evidence=[ev("evt_1", "bundle a gear package")]),
        claim("budget", "noncash_type", "gear"),
        claim("compensation", "cents", 356000),
        claim("creator_rate_floor", "cents", 342000, evidence=[ev("evt_1", "floor")]),
    ]
    state_obj = state(claims, value_cents=356000)
    diagnosis = _diag(BlockerCode.TERMS_COMPENSATION, "noncash_compensation", 0.65)
    engine = ActionEngine(now=lambda: NOW)
    before = _decision(engine, state_obj, diagnosis)
    recommended = next(
        c for c in before.candidates if c.id == before.ranking.recommended_candidate_id
    )
    assert recommended.type is ActionType.COUNTER_OFFER
    assert any(c.id == "act_clarify_noncash_value" for c in before.candidates)
    assert any(c.type is ActionType.SEND_FOLLOWUP for c in before.candidates)

    result = engine.record_feedback(
        before,
        feedback(FeedbackReason.TOO_AGGRESSIVE, feedback_id="fb_noncash_1"),
        state=state_obj,
        diagnosis=diagnosis,
    )
    assert result.decision_after is not None
    after = result.decision_after
    after_rec = next(
        c for c in after.candidates if c.id == after.ranking.recommended_candidate_id
    )
    assert after_rec.type in {ActionType.REQUEST_CLARIFICATION, ActionType.SEND_FOLLOWUP}
    assert after_rec.id != recommended.id
    deltas = {
        key: after.ranking.weights.as_dict()[key] - before.ranking.weights.as_dict()[key]
        for key in after.ranking.weights.as_dict()
    }
    assert abs(deltas["relationship_risk"] - 0.03) < 1e-6
    assert abs(deltas["revenue_impact"] + 0.03) < 1e-6


def test_scheduling_preference_note_flips_clarification_to_live_call() -> None:
    claims = [
        claim("schedule", "requested_deadline", "2026-12-24", evidence=[ev("evt_1", "by Thursday")]),
        claim("schedule", "meeting_requested", True, evidence=[ev("evt_1", "quick 15-minute call")]),
        claim("compensation", "cents", 487000),
        claim("budget", "cents", 487000),
        claim("creator_preference", "prefers_async_email", True),
    ]
    state_obj = state(claims, value_cents=487000)
    diagnosis = _diag(BlockerCode.SCHEDULING_DEADLINE, "scheduling_preference", 0.55)
    engine = ActionEngine(now=lambda: NOW)
    before = _decision(engine, state_obj, diagnosis)
    assert before.ranking.recommended_candidate_id == "act_confirm_schedule_preference"
    assert any(c.id == "act_schedule_call_for_timing" for c in before.candidates)

    result = engine.record_feedback(
        before,
        feedback(
            FeedbackReason.PREFERENCE_CHANGED,
            feedback_id="fb_sched_1",
            note=(
                "Deadline is tight — set up a quick live call instead of waiting on email."
            ),
        ),
        state=state_obj,
        diagnosis=diagnosis,
    )
    assert result.decision_after is not None
    after = result.decision_after
    assert after.ranking.recommended_candidate_id == "act_schedule_call_for_timing"
    deltas = {
        key: after.ranking.weights.as_dict()[key] - before.ranking.weights.as_dict()[key]
        for key in after.ranking.weights.as_dict()
    }
    assert abs(deltas["time_to_effect"] - 0.03) < 1e-6
    assert abs(deltas["relationship_risk"] + 0.03) < 1e-6
    assert all(abs(value) <= 0.05 + 1e-9 for value in deltas.values())


def test_deal_scoped_policy_rows_never_constrain_another_deal() -> None:
    rows = [
        Policy(
            id="other_territory",
            scope=PreferenceScope.DEAL,
            scope_id="deal_other",
            rule_key="territory",
            severity=ConstraintSeverity.BLOCK,
        ),
        Policy(
            id="other_po",
            scope=PreferenceScope.DEAL,
            scope_id="deal_other",
            rule_key="requires_po_before_shoot",
            severity=ConstraintSeverity.BLOCK,
        ),
        Policy(
            id="other_quote",
            scope=PreferenceScope.DEAL,
            scope_id="deal_other",
            rule_key="no_unqualified_quote_assumption",
            severity=ConstraintSeverity.BLOCK,
        ),
        Policy(
            id="other_unknown",
            scope=PreferenceScope.DEAL,
            scope_id="deal_other",
            rule_key="side_letter_required",
            severity=ConstraintSeverity.BLOCK,
        ),
    ]
    effective = resolve(rows, deal_id="deal_mine")
    assert effective.state_policy_constraints == ()
    assert effective.unverifiable_rule_keys == ()
    assert effective.policies == ()
    in_scope = resolve(rows, deal_id="deal_other")
    assert set(in_scope.state_policy_constraints) == {
        "territory",
        "requires_po_before_shoot",
        "no_unqualified_quote_assumption",
    }
    assert in_scope.unverifiable_rule_keys == ("side_letter_required",)


def test_po_before_shoot_passes_when_required_po_is_already_issued() -> None:
    base_claims = [
        claim("budget", "cents", 350000),
        claim("compensation", "cents", 350000),
        claim("creator_rate_floor", "cents", 300000),
    ]
    issued = state(
        [
            *base_claims,
            claim("procurement", "po_required", True),
            claim("procurement", "po_issued", True),
        ]
    )
    ctx_issued = context(
        issued, state_policy_constraints=("requires_po_before_shoot",)
    )
    accept = candidate(
        ActionType.ACCEPT_TERMS,
        candidate_id="po_accept",
        params={"value_cents": 350000},
    )
    checks_issued = PolicySet().validate(
        issued, [accept], ctx_issued, _diag(BlockerCode.PAYMENT_ISSUE, "po_check")
    )
    assert not any(
        c.policy_id == "policy_requires_po_before_shoot"
        and not c.passed
        and c.severity is ConstraintSeverity.BLOCK
        for c in checks_issued
    )
    missing = state(
        [
            *base_claims,
            claim("procurement", "po_required", True),
            claim("procurement", "po_issued", False),
        ]
    )
    ctx_missing = context(
        missing, state_policy_constraints=("requires_po_before_shoot",)
    )
    checks_missing = PolicySet().validate(
        missing, [accept], ctx_missing, _diag(BlockerCode.PAYMENT_ISSUE, "po_check")
    )
    assert any(
        c.candidate_id == "po_accept"
        and c.policy_id == "policy_requires_po_before_shoot"
        and not c.passed
        and c.severity is ConstraintSeverity.BLOCK
        for c in checks_missing
    )


def test_canonical_usage_parameters_cannot_bypass_compensation_or_boundary() -> None:
    state_obj = state(
        [
            claim("budget", "cents", 350000),
            claim("usage_rights", "paid_media_allowed", True),
            claim("usage_rights", "compensation_cents", 0),
            claim("creator_rate_floor", "cents", 300000),
        ]
    )
    ctx = context(state_obj)
    diagnosis = _diag(BlockerCode.TERMS_USAGE_RIGHTS, "usage_compensation_missing")
    canonical_proposal = candidate(
        ActionType.PROPOSE_USAGE_TERMS,
        candidate_id="canonical_usage_proposal",
        params={"term_days": 30, "base_fee_cents": 320000, "compensation_cents": 0},
        requires_creator_consent=True,
    )
    checks = PolicySet().validate(state_obj, [canonical_proposal], ctx, diagnosis)
    assert any(
        c.candidate_id == "canonical_usage_proposal"
        and c.policy_id == "policy_usage_compensation"
        and not c.passed
        and c.severity is ConstraintSeverity.BLOCK
        for c in checks
    )
    boundary_state = state(
        [
            claim("budget", "cents", 350000),
            claim("creator_rate_floor", "cents", 300000),
            claim(
                "usage_rights",
                "paid_media",
                True,
                modality=ClaimModality.REJECTED,
                status=ClaimStatus.VERIFIED,
                party=PartyRole.CREATOR,
                evidence=[ev("note_4", "No paid-media rights for this campaign.")],
            ),
        ]
    )
    boundary_proposal = candidate(
        ActionType.PROPOSE_USAGE_TERMS,
        candidate_id="canonical_boundary_proposal",
        params={"term_days": 30, "base_fee_cents": 320000, "compensation_cents": 50000},
        requires_creator_consent=True,
    )
    boundary_checks = PolicySet().validate(
        boundary_state,
        [boundary_proposal],
        context(boundary_state),
        diagnosis,
    )
    assert any(
        c.candidate_id == "canonical_boundary_proposal"
        and c.policy_id == "policy_creator_consent_required"
        and not c.passed
        and c.severity is ConstraintSeverity.BLOCK
        for c in boundary_checks
    )


def test_legacy_rules_only_rank_path_rechecks_hard_policy() -> None:
    state_obj, diagnosis = _usage_state()
    unsafe = candidate(
        ActionType.ACCEPT_TERMS,
        candidate_id="legacy_accept",
        params={"value_cents": 430000},
        requires_creator_consent=True,
    )
    safe = candidate(
        ActionType.DECLINE_POLITELY,
        candidate_id="legacy_decline",
        params={"reason": "no_zopa"},
        requires_creator_consent=True,
    )
    class _Reader:
        def latest_preference_snapshot(self):
            return None

    engine = RulesOnlyEngineDouble(reader=_Reader())  # type: ignore[arg-type]
    ranking = engine.rank(state_obj, diagnosis, [unsafe, safe], [])
    ranked_ids = {score.candidate_id for score in ranking.ranked}
    assert "legacy_accept" not in ranked_ids
    assert ranking.recommended_candidate_id != "legacy_accept"


def test_payment_late_terms_unqualified_quote_and_scheduling_conflict_block_committing_actions() -> None:
    payment_state = state(
        [
            claim("payment", "terms_days", 60),
            claim("payment", "pay_when_paid", True),
            claim("budget", "cents", 350000),
            claim("compensation", "cents", 350000),
            claim("creator_rate_floor", "cents", 330000),
        ]
    )
    payment_diag = _diag(BlockerCode.PAYMENT_ISSUE, "late_payment_terms")
    accept = candidate(
        ActionType.ACCEPT_TERMS,
        candidate_id="late_accept",
        params={"value_cents": 350000, "payment_terms_days": 60},
    )
    payment_checks = PolicySet().validate(
        payment_state,
        [accept],
        context(
            payment_state,
            payment_terms_days=30,
            state_policy_constraints=("preferred_net_days",),
        ),
        payment_diag,
    )
    assert any(
        c.candidate_id == "late_accept"
        and c.policy_id == "policy_payment_terms_net_cap"
        and not c.passed
        and "Net 60 exceeds" in c.reason
        for c in payment_checks
    )
    assert any(
        c.candidate_id == "late_accept"
        and c.policy_id == "policy_preferred_net_days"
        and not c.passed
        and c.severity is ConstraintSeverity.BLOCK
        for c in payment_checks
    )
    payment_decision = _decision(ActionEngine(now=lambda: NOW), payment_state, payment_diag)
    assert any(
        c.type is ActionType.PREPARE_REDLINE and c.params.get("fixes") == ["payment_terms_net_30", "remove_pay_when_paid"]
        for c in payment_decision.candidates
    )

    quote_state = state(
        [
            claim("budget", "cents", 350000),
            claim("information", "scope_missing", True),
            claim("creator_rate_floor", "cents", 300000),
        ]
    )
    quote_checks = PolicySet().validate(
        quote_state,
        [accept],
        context(
            quote_state, state_policy_constraints=("no_unqualified_quote_assumption",)
        ),
        _diag(BlockerCode.MISSING_INFORMATION, "scope_unconfirmed"),
    )
    assert any(
        c.candidate_id == "late_accept"
        and c.policy_id == "policy_no_unqualified_quote_assumption"
        and not c.passed
        and c.severity is ConstraintSeverity.BLOCK
        for c in quote_checks
    )

    conflict_state = state(
        [
            claim("schedule", "turnaround_hours", 48),
            claim("schedule", "launch_date", "2026-12-21"),
            claim("logistics", "sample_eta", "2026-12-20"),
        ]
    )
    conflict_checks = PolicySet().validate(
        conflict_state,
        [accept],
        context(
            conflict_state, state_policy_constraints=("min_turnaround_hours",)
        ),
        _diag(BlockerCode.SCHEDULING_DEADLINE, "turnaround_conflict"),
    )
    assert any(
        c.candidate_id == "late_accept"
        and c.policy_id == "policy_min_turnaround_hours"
        and not c.passed
        and c.severity is ConstraintSeverity.BLOCK
        for c in conflict_checks
    )


def test_insufficient_evidence_abstains_and_legal_exposure_prefers_redline() -> None:
    thin_state = state([claim("compensation", "cents", 350000)], value_cents=350000)
    thin_diag = DiagnosisResult(
        deal_id="deal_test",
        status=DiagnosisStatus.INSUFFICIENT_EVIDENCE,
        hypotheses=[
            BlockerHypothesis(
                code=BlockerCode.MISSING_INFORMATION,
                confidence=0.25,
                rationale="Insufficient evidence fixture.",
                causal_role=CausalRole.UNKNOWN_INSUFFICIENT_EVIDENCE,
            )
        ],
        primary_code=None,
        unknowns=["Missing deal context."],
    )
    thin = _decision(ActionEngine(now=lambda: NOW), thin_state, thin_diag)
    top = next(c for c in thin.candidates if c.id == thin.ranking.recommended_candidate_id)
    assert top.type is ActionType.ABSTAIN_GATHER_EVIDENCE or (
        top.type is ActionType.REQUEST_CLARIFICATION
        and any(c.type is ActionType.ABSTAIN_GATHER_EVIDENCE for c in thin.candidates)
    )

    legal_state = state(
        [
            claim(
                "legal",
                "unilateral_termination",
                True,
                evidence=[ev("note_5", "brand may cancel the shoot at will")],
            ),
            claim("budget", "cents", 390000),
            claim("creator_rate_floor", "cents", 330000),
        ],
        value_cents=390000,
    )
    legal_diag = _diag(BlockerCode.CONTRACT_LEGAL, "unilateral_termination", 0.80)
    legal = _decision(ActionEngine(now=lambda: NOW), legal_state, legal_diag)
    top_legal = next(c for c in legal.candidates if c.id == legal.ranking.recommended_candidate_id)
    assert top_legal.type is ActionType.PREPARE_REDLINE
    assert top_legal.params.get("fixes") == ["mutual_termination_notice"]
