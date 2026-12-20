"""Phase 2 commercial model: budget vs offer, package compensation, parity.

Independent fictional situations with different names, amounts and conditions.
"""

from __future__ import annotations

import dataclasses

from app.actions.context import ActionContext
from app.domain.context import PartyRole
from app.domain.intelligence import ConstraintSeverity, Policy, PreferenceScope
from app.rescue_simulation import (
    ConditionId,
    ConditionStatus,
    PolicySnapshot,
    SimulationChanges,
    apply_changes,
    build_snapshot,
    hypothetical_candidates,
    simulate,
)
from app.rescue_simulation.replay import (
    HYPOTHETICAL_ACCEPT_ID,
    HYPOTHETICAL_PROPOSAL_ID,
)
from tests.rescue_simulation.conftest import (
    NOW,
    base_claims,
    claim,
    make_diagnosis,
    make_snapshot,
    make_state,
)
from tests.rescue_simulation.helpers import by_condition, check_for


def _snapshot_with_context(context: ActionContext):
    return build_snapshot(
        state=make_state(), diagnosis=make_diagnosis(), captured_at=NOW, context=context
    )


def test_budget_increase_does_not_raise_the_offer(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=2_000_000), NOW)
    assert result.compensation.brand_budget_ceiling_cents == 2_000_000
    assert result.compensation.brand_offer_cents == 1_100_000
    assert by_condition(result.conditions, ConditionId.BRAND_BUDGET).status is (
        ConditionStatus.SATISFIED
    )
    # The offer is still below the creator floor: budget headroom is not a raise.
    assert by_condition(result.conditions, ConditionId.CREATOR_RATE_FLOOR).status is (
        ConditionStatus.BLOCKED
    )


def test_offer_increase_without_sufficient_budget(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(brand_offer_cents=1_500_000), NOW)
    assert result.compensation.brand_offer_cents == 1_500_000
    assert result.compensation.brand_budget_ceiling_cents == 1_000_000
    assert by_condition(result.conditions, ConditionId.BRAND_BUDGET).status is (
        ConditionStatus.BLOCKED
    )
    assert by_condition(result.conditions, ConditionId.CREATOR_RATE_FLOOR).status is (
        ConditionStatus.SATISFIED
    )
    accept_budget = check_for(
        result.engine_result.checks_after, HYPOTHETICAL_ACCEPT_ID, "policy_brand_budget_limit"
    )
    assert not accept_budget.passed


def test_offer_meeting_base_rate_but_missing_usage_compensation(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(brand_offer_cents=1_300_000), NOW)
    assert by_condition(result.conditions, ConditionId.CREATOR_RATE_FLOOR).status is (
        ConditionStatus.SATISFIED
    )
    assert by_condition(result.conditions, ConditionId.PAID_USAGE_COMPENSATION).status is (
        ConditionStatus.BLOCKED
    )


def test_manager_target_above_creator_minimum_is_kept_separate() -> None:
    snapshot = build_snapshot(
        state=make_state(),
        diagnosis=make_diagnosis(),
        captured_at=NOW,
        manager_target_cents=1_400_000,
    )
    compensation = simulate(snapshot, SimulationChanges(), NOW).compensation
    assert compensation.manager_target_cents == 1_400_000
    assert compensation.creator_base_rate_cents == 1_200_000
    assert compensation.creator_package_minimum_cents is None
    assert any("at or above" in note for note in compensation.notes)


def test_explicit_all_in_package_minimum_is_stated() -> None:
    claims = [
        *base_claims(),
        claim(
            "creator_package",
            "minimum_cents",
            1_500_000,
            event_id="evt_pkg_1",
            quote="All in, I need $15,000 for this package.",
            party=None,
        ),
    ]
    result = simulate(make_snapshot(claims=claims), SimulationChanges(), NOW)
    compensation = result.compensation
    assert compensation.creator_package_minimum_cents == 1_500_000
    assert compensation.creator_package_minimum_basis == "stated"


def test_additional_usage_compensation_is_not_double_counted(snapshot) -> None:
    changes = SimulationChanges(usage_compensation_cents=300_000)
    hypothetical_context, _ = apply_changes(snapshot, changes)
    accept, proposal = hypothetical_candidates(snapshot.state, hypothetical_context, changes)
    assert proposal.params["base_fee_cents"] == 1_100_000
    assert proposal.params["total_value_cents"] == 1_400_000
    assert proposal.params["usage_compensation_cents"] == 300_000
    # Acceptance models the recorded terms, so it does not inject a new price.
    assert "usage_compensation_cents" not in accept.params
    result = simulate(snapshot, changes, NOW)
    assert result.compensation.additional_usage_compensation_cents == 300_000


def test_recorded_usage_compensation_is_not_added_to_the_total(snapshot) -> None:
    claims = [
        *base_claims(),
        claim(
            "usage_rights",
            "compensation_cents",
            200_000,
            event_id="evt_usage_paid",
            quote="We budgeted $2,000 for the paid-media usage.",
        ),
    ]
    snapshot = make_snapshot(claims=claims)
    _, proposal = hypothetical_candidates(snapshot.state, snapshot.context, SimulationChanges())
    assert proposal.params["base_fee_cents"] == 1_100_000
    assert proposal.params["total_value_cents"] == 1_100_000
    assert proposal.params["usage_compensation_cents"] == 200_000


def test_unknown_currency_is_preserved_not_converted(snapshot) -> None:
    context = dataclasses.replace(snapshot.context, currency="EUR")
    result = simulate(_snapshot_with_context(context), SimulationChanges(), NOW)
    assert result.compensation.currency == "EUR"


def test_missing_prices_stay_missing() -> None:
    result = simulate(make_snapshot(state=make_state([])), SimulationChanges(), NOW)
    compensation = result.compensation
    assert compensation.brand_offer_cents is None
    assert compensation.brand_budget_ceiling_cents is None
    assert compensation.creator_base_rate_cents is None
    assert compensation.creator_package_minimum_cents is None
    assert compensation.missing
    assert by_condition(result.conditions, ConditionId.BRAND_BUDGET).status is (
        ConditionStatus.UNKNOWN
    )


def test_payment_terms_are_read_from_context_not_invented(snapshot) -> None:
    context = dataclasses.replace(snapshot.context, payment_terms_days=60)
    result = simulate(_snapshot_with_context(context), SimulationChanges(), NOW)
    accept_net = check_for(
        result.engine_result.checks_after, HYPOTHETICAL_ACCEPT_ID, "policy_payment_terms_net_cap"
    )
    assert accept_net.severity is ConstraintSeverity.WARN
    assert not accept_net.passed


def test_mutually_exclusive_rights_are_not_summed(snapshot) -> None:
    claims = [
        *base_claims(),
        claim(
            "usage_rights",
            "compensation_cents",
            500_000,
            event_id="evt_usage_high",
            quote="Usage rights would be $5,000.",
            confidence=0.95,
            claim_id="clm_usage_high",
        ),
        claim(
            "usage_rights",
            "compensation_cents",
            200_000,
            event_id="evt_usage_low",
            quote="Or $2,000 for a shorter usage window.",
            confidence=0.5,
            claim_id="clm_usage_low",
        ),
    ]
    result = simulate(make_snapshot(claims=claims), SimulationChanges(), NOW)
    minimum = result.compensation.creator_package_minimum_cents
    assert minimum == 1_200_000 + 500_000
    assert minimum != 1_200_000 + 700_000


def test_policy_parity_defaults_only_is_restricted(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(), NOW)
    assert result.policy_parity.status == "defaults_only"
    assert result.policy_parity.restricted
    assert any("built-in policy rules" in warning for warning in result.warnings)


def test_policy_parity_exact_with_an_effective_snapshot(snapshot) -> None:
    policy_snapshot = PolicySnapshot(policies=(), version="policies_v9")
    snapshot = build_snapshot(
        state=make_state(),
        diagnosis=make_diagnosis(),
        captured_at=NOW,
        policy_snapshot=policy_snapshot,
    )
    parity = simulate(snapshot, SimulationChanges(), NOW).policy_parity
    assert parity.status == "exact"
    assert parity.policy_version == "policies_v9"
    assert not parity.restricted


def test_policy_parity_context_only(snapshot) -> None:
    policy = Policy(
        id="pol_rate_floor",
        scope=PreferenceScope.AGENCY,
        rule_key="policy_rate_floor",
        params={"rate_floor_cents": 1_250_000},
    )
    context = dataclasses.replace(snapshot.context, policies=(policy,))
    parity = simulate(_snapshot_with_context(context), SimulationChanges(), NOW).policy_parity
    assert parity.status == "context_only"
    assert parity.configured_policies == 1
    assert not parity.restricted


def test_unverifiable_policy_restricts_the_result(snapshot) -> None:
    policy_snapshot = PolicySnapshot(
        policies=(),
        version="policies_v10",
        unverifiable_rule_keys=("brand_safety_strict",),
    )
    snapshot = build_snapshot(
        state=make_state(),
        diagnosis=make_diagnosis(),
        captured_at=NOW,
        policy_snapshot=policy_snapshot,
    )
    result = simulate(snapshot, SimulationChanges(), NOW)
    assert result.policy_parity.restricted
    assert any("brand_safety_strict" in warning for warning in result.warnings)


def test_unchanged_input_ranking_parity_is_reported() -> None:
    first = simulate(make_snapshot(), SimulationChanges(), NOW)
    recommended = first.ranked_replay.recommended_candidate_id
    assert recommended is not None
    matched = simulate(
        build_snapshot(
            state=make_state(),
            diagnosis=make_diagnosis(),
            captured_at=NOW,
            original_recommended_candidate_id=recommended,
        ),
        SimulationChanges(),
        NOW,
    )
    assert matched.ranked_replay.recommended_matches_original is True

    mismatched = simulate(
        build_snapshot(
            state=make_state(),
            diagnosis=make_diagnosis(),
            captured_at=NOW,
            original_recommended_candidate_id="dec_a_different_option",
        ),
        SimulationChanges(),
        NOW,
    )
    assert mismatched.ranked_replay.recommended_matches_original is False


def test_carveout_makes_a_blocked_candidate_admissible(rescuable_state) -> None:
    snapshot = make_snapshot(state=rescuable_state)
    baseline = simulate(snapshot, SimulationChanges(), NOW)
    rescuable = simulate(snapshot, SimulationChanges(existing_partner_carveout="Nike"), NOW)
    expected = sorted(
        set(rescuable.ranked_replay.admissible) - set(baseline.ranked_replay.admissible)
    )
    assert expected
    assert rescuable.recommendation_comparison.newly_admissible == expected


def test_usage_compensation_hypothesis_splits_accept_and_proposal(snapshot) -> None:
    changes = SimulationChanges(usage_compensation_cents=300_000)
    result = simulate(snapshot, changes, NOW)
    accept_usage = check_for(
        result.engine_result.checks_after, HYPOTHETICAL_ACCEPT_ID, "policy_usage_compensation"
    )
    proposal_usage = check_for(
        result.engine_result.checks_after, HYPOTHETICAL_PROPOSAL_ID, "policy_usage_compensation"
    )
    assert not accept_usage.passed  # recorded terms still grant usage at $0
    assert proposal_usage.passed  # the assumed package prices it


def test_withdrawn_consent_is_never_reported_as_consent(withdrawn_consent_state) -> None:
    result = simulate(make_snapshot(state=withdrawn_consent_state), SimulationChanges(), NOW)
    consent = by_condition(result.conditions, ConditionId.CREATOR_CONSENT)
    assert consent.status is ConditionStatus.BLOCKED
    assert "revocation" in consent.detail


def test_brand_relayed_consent_is_not_creator_consent(brand_consent_state) -> None:
    result = simulate(make_snapshot(state=brand_consent_state), SimulationChanges(), NOW)
    assert by_condition(result.conditions, ConditionId.CREATOR_CONSENT).status is (
        ConditionStatus.BLOCKED
    )


def test_conditional_consent_is_not_verified() -> None:
    claims = [
        *base_claims(),
        claim(
            "creator_consent",
            "campaign",
            True,
            event_id="evt_consent_1",
            quote="I might approve the campaign.",
            party=PartyRole.CREATOR,
        ),
        claim(
            "creator_consent",
            "status",
            "conditional",
            event_id="evt_consent_2",
            quote="It depends on the exclusivity terms.",
            party=PartyRole.CREATOR,
        ),
    ]
    result = simulate(make_snapshot(claims=claims), SimulationChanges(), NOW)
    consent = by_condition(result.conditions, ConditionId.CREATOR_CONSENT)
    assert consent.status is ConditionStatus.BLOCKED
    assert "conditional" in consent.detail


def test_unknown_policy_key_restricts_parity(snapshot) -> None:
    policy = Policy(
        id="pol_unknown",
        scope=PreferenceScope.AGENCY,
        rule_key="mystery_condition",
        params={},
    )
    context = dataclasses.replace(snapshot.context, policies=(policy,))
    result = simulate(_snapshot_with_context(context), SimulationChanges(), NOW)
    assert result.policy_parity.restricted
    assert "mystery_condition" in result.policy_parity.unverifiable_rule_keys


def test_scoped_policies_are_passed_through_not_re_resolved(snapshot) -> None:
    deal_policy = Policy(
        id="pol_deal",
        scope=PreferenceScope.DEAL,
        scope_id="deal_w17_synthetic",
        rule_key="policy_rate_floor",
        params={"rate_floor_cents": 1_250_000},
    )
    agency_policy = Policy(
        id="pol_agency",
        scope=PreferenceScope.AGENCY,
        rule_key="policy_exclusivity_limit",
        params={},
    )
    context = dataclasses.replace(snapshot.context, policies=(deal_policy, agency_policy))
    result = simulate(_snapshot_with_context(context), SimulationChanges(), NOW)
    assert result.policy_parity.status == "context_only"
    assert result.policy_parity.configured_policies == 2


def test_primary_blocker_is_not_recomputed(snapshot) -> None:
    result = simulate(snapshot, SimulationChanges(brand_budget_cents=2_000_000), NOW)
    comparison = result.recommendation_comparison
    assert comparison.original_primary_blocker == "terms_exclusivity"
    assert comparison.hypothetical_primary_blocker is None
    assert "not_recomputed" in comparison.blocker_basis
