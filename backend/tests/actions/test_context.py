"""Tests for the deal-state fact bridge and the action context."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from support import NOW, claim, state

from app.actions.context import ActionContext, StateFacts, as_bool, as_datetime, as_int
from app.domain.context import ClaimModality, ClaimStatus


def test_verified_claim_beats_newer_inferred_claim() -> None:
    claims = [
        claim(
            "budget",
            "cents",
            500000,
            status=ClaimStatus.INFERRED,
            confidence=0.9,
            valid_from=datetime(2026, 12, 17, tzinfo=timezone.utc),
        ),
        claim(
            "budget",
            "cents",
            420000,
            status=ClaimStatus.VERIFIED,
            confidence=0.6,
            valid_from=datetime(2026, 12, 10, tzinfo=timezone.utc),
        ),
    ]
    facts = StateFacts(state(claims))
    assert facts.best(("budget",), ("cents",)).value == 420000
    assert facts.int_value(("budget",), ("cents",)) == 420000


def test_agreed_modality_beats_proposed_at_equal_status() -> None:
    claims = [
        claim("usage_rights", "term_days", 90, modality=ClaimModality.PROPOSED, confidence=0.9),
        claim("usage_rights", "term_days", 60, modality=ClaimModality.AGREED, confidence=0.5),
    ]
    facts = StateFacts(state(claims))
    assert facts.value(("usage_rights",), ("term_days",)) == 60


def test_superseded_claim_is_ignored() -> None:
    old = claim(
        "budget",
        "cents",
        400000,
        claim_id="clm_old",
        valid_to=datetime(2026, 12, 15, tzinfo=timezone.utc),
    )
    new = claim("budget", "cents", 420000, claim_id="clm_new")
    facts = StateFacts(state([old, new]))
    assert facts.value(("budget",), ("cents",)) == 420000


def test_conflict_is_preserved_not_resolved() -> None:
    claims = [
        claim("budget", "cents", 420000, claim_id="clm_a"),
        claim("budget", "cents", 500000, claim_id="clm_b", status=ClaimStatus.CONFLICTING),
    ]
    facts = StateFacts(state(claims))
    assert facts.is_conflicting(("budget",)) is True


def test_jsonish_parsing_never_coerces_strings_to_true() -> None:
    assert as_bool("false") is False
    assert as_bool("yes") is True
    assert as_bool(None, default=True) is True
    assert as_int("$4,200") == 4200
    assert as_int("not a number", 7) == 7
    assert as_int(True, 3) == 3
    assert as_datetime("2026-12-15T09:00:00-05:00") == datetime(
        2026, 12, 15, 9, 0, tzinfo=timezone(timedelta(hours=-5))
    )
    assert as_datetime("garbage") is None


def test_context_derives_operational_facts_from_claims() -> None:
    claims = [
        claim("creator_rate_floor", "cents", 400000),
        claim("budget", "cents", 420000),
        claim("compensation", "cents", 420000),
        claim("creator_consent", "campaign", True),
        claim("creator_boundary", "exclusivity_max_days", 21),
        claim("exclusivity", "active_rival_conflict", "Northpeak Gear"),
        claim("followup", "sent_at", "2026-12-16T09:00:00-05:00"),
    ]
    deal = state(claims)
    context = ActionContext.from_state(deal, now=NOW)
    assert context.rate_floor == 400000
    assert context.brand_budget_ceiling_cents == 420000
    assert context.current_offer_cents == 420000
    assert context.creator_consent_verified is True
    assert context.exclusivity_max_allowed_days == 21
    assert context.exclusivity_conflict == "Northpeak Gear"
    assert len(context.followup_timestamps) == 1


def test_explicit_override_wins_over_derived_value() -> None:
    deal = state([claim("budget", "cents", 420000)])
    context = ActionContext.from_state(deal, now=NOW, brand_budget_ceiling_cents=660000)
    assert context.brand_budget_ceiling_cents == 660000


def test_business_days_skip_weekends() -> None:
    context = ActionContext.from_state(state(), now=NOW)  # Friday 2026-12-18
    assert context.business_days_since(datetime(2026, 12, 15, tzinfo=timezone.utc)) == 3
    assert context.business_days_since(datetime(2026, 12, 14, tzinfo=timezone.utc)) == 4
    assert context.business_days_since(NOW) == 0


def test_followups_in_window_counts_recent_only() -> None:
    context = ActionContext.from_state(
        state(),
        now=NOW,
        followup_timestamps=(
            datetime(2026, 12, 17, tzinfo=timezone.utc),
            datetime(2026, 12, 16, tzinfo=timezone.utc),
            datetime(2026, 11, 1, tzinfo=timezone.utc),
        ),
    )
    assert context.followups_in_window() == 2


def test_boundary_helpers_are_strict() -> None:
    context = ActionContext.from_state(
        state(), now=NOW, creator_boundaries={"account_level_whitelisting": False}
    )
    assert context.boundary_bool("account_level_whitelisting") is False
    assert context.boundary_bool("paid_media", default=True) is True
