"""W12 regression tests: commercial reasoning remediation (AUD-004/006/007/008/014-016).

Every scenario here is synthetic and differs from the dev/showcase corpus
wording on purpose: the assertions pin the *general* behavior (revision
resolves satisfied requirements, rejected terms are not demands, approvals
gate counters, carve-outs are tracked per rival, abstention beats speculative
asks, net floors, disclosure remediation), not any one scenario's answer.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.actions.context import ActionContext, StateFacts, uncovered_rivals
from app.actions.engine import ActionEngine
from app.actions.preferences import PreferenceManager
from app.context.bundles import InMemoryBundleSource
from app.domain.context import (
    Brand,
    Creator,
    Deal,
    DealBundle,
    DealStage,
    DealStatus,
    Event,
    EventKind,
    PartyRole,
)
from app.domain.intelligence import (
    ActionType,
    BlockerCode,
    DecisionOptions,
    DiagnosisStatus,
)
from app.integration.engine import IntegratedDealEngine

T0 = datetime(2027, 3, 1, 10, 0, tzinfo=timezone.utc)
_SOURCES = {
    PartyRole.BRAND: "email:partnerships@northwind.example",
    PartyRole.CREATOR: "note:creator",
    PartyRole.MANAGER: "email:talent@agency.example",
    PartyRole.SYSTEM: "system:crm",
}
_OUTBOUND = {PartyRole.MANAGER, PartyRole.CREATOR}


def _event(
    idx: int, actor: PartyRole, text: str, *, hours: int | None = None, source: str | None = None
):
    kind = EventKind.EMAIL_OUTBOUND if actor in _OUTBOUND else EventKind.EMAIL_INBOUND
    if actor is PartyRole.CREATOR:
        kind = EventKind.INTERNAL_NOTE
    return Event(
        id=f"evt_w12_{idx:02d}",
        deal_id="deal_w12",
        occurred_at=T0 + timedelta(hours=hours if hours is not None else idx * 20),
        kind=kind,
        source=source or _SOURCES[actor],
        actor=actor,
        raw_text=text,
    )


def _run(events: list[Event], *, floor: int = 300_000, prefs: dict | None = None):
    deal_id = "deal_w12"
    creator = Creator(
        id="cr_w12",
        name="Rio Tanaka",
        niche="trail running",
        rate_floor_cents=floor,
        stated_preferences=prefs
        if prefs is not None
        else {"max_exclusivity_days": 45, "allow_perpetual_usage": False},
    )
    brand = Brand(id="br_w12", name="Northwind Outdoor", category="outdoor apparel")
    events = [e.model_copy(update={"id": f"evt_{deal_id}_{i:02d}"}) for i, e in enumerate(events)]
    deal = Deal(
        id=deal_id,
        creator_id=creator.id,
        brand_id=brand.id,
        title="W12 regression deal",
        stage=DealStage.NEGOTIATION,
        status=DealStatus.STALLED,
        opened_at=T0 - timedelta(days=7),
        updated_at=events[-1].occurred_at,
    )
    bundle = DealBundle(deal=deal, creator=creator, brand=brand, events=events)
    now = max(e.occurred_at for e in events) + timedelta(hours=2)
    engine = IntegratedDealEngine(
        InMemoryBundleSource([bundle]),
        llm=None,
        store=None,
        clock=lambda: now,
        allow_mock_llm=False,
        policy_source=lambda: (),
        action_engine=ActionEngine(preferences=PreferenceManager(), now=lambda: now),
    )
    state = engine.reconstruct_state(deal_id)
    decision = engine.decide(deal_id, DecisionOptions(use_llm=False))
    return state, decision


def _top(decision):
    return next(c for c in decision.candidates if c.id == decision.ranking.recommended_candidate_id)


def _blocked(decision) -> set[str]:
    return {
        chk.candidate_id
        for chk in decision.checks
        if not chk.passed and chk.severity.value == "block"
    }


# -- AUD-004: factual revision resolves satisfied requirements ----------------


def test_a_revision_that_meets_every_creator_condition_resolves_the_old_objection():
    state, decision = _run(
        [
            _event(
                1, PartyRole.BRAND, "We can do $2,400 for one Reel with 60 days of organic usage."
            ),
            _event(
                2,
                PartyRole.MANAGER,
                "Rio can't do $2,400 for that scope; she would need $3,300 including the 60 days.",
            ),
            _event(
                3,
                PartyRole.BRAND,
                "Finance approved $3,500 all-in for the Reel including 60-day organic usage.",
            ),
        ]
    )
    resolved = [c for c in state.conflicts if (c.resolution or "").startswith("requirement")]
    assert resolved, "the met money requirement is recorded as resolved, with its reason"
    assert decision.diagnosis.primary_code is BlockerCode.INTERNAL_APPROVAL
    top = _top(decision)
    assert top.type not in {ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS}
    # Consent is still required: accepting on the creator's behalf stays blocked.
    accept = [c.id for c in decision.candidates if c.type is ActionType.ACCEPT_TERMS]
    assert all(cid in _blocked(decision) or cid != top.id for cid in accept)


def test_a_revision_that_falls_short_keeps_the_commercial_blocker_open():
    state, decision = _run(
        [
            _event(
                1, PartyRole.BRAND, "We can do $2,400 for one Reel with 60 days of organic usage."
            ),
            _event(
                2,
                PartyRole.MANAGER,
                "Rio can't do $2,400 for that scope; she would need $3,300 including the 60 days.",
            ),
            _event(3, PartyRole.BRAND, "Best we can stretch to is $2,800 all-in for the Reel."),
        ]
    )
    assert not [c for c in state.conflicts if (c.resolution or "").startswith("requirement")]
    assert decision.diagnosis.primary_code is not BlockerCode.INTERNAL_APPROVAL


def test_an_unconditional_perpetual_refusal_is_not_resolved_by_more_money():
    state, _ = _run(
        [
            _event(1, PartyRole.CREATOR, "I won't grant perpetual usage to any brand, full stop."),
            _event(
                2,
                PartyRole.BRAND,
                "We'll pay $6,000 for the Reel and we agree to perpetual usage rights.",
            ),
        ]
    )
    perpetual_resolutions = [
        c
        for c in state.conflicts
        if (c.resolution or "").startswith("requirement") and "perpetual" in c.field
    ]
    assert not perpetual_resolutions, "no priced path was offered, so the refusal stands"


# -- AUD-007: claim modality --------------------------------------------------


@pytest.mark.parametrize(
    "refusal",
    [
        "To be clear, I do not agree to perpetual usage for this campaign.",
        "I won't accept perpetual rights on my content.",
        "Not willing to sign over perpetual usage.",
    ],
)
def test_a_rejected_term_is_never_read_as_a_demand(refusal):
    state, _ = _run(
        [
            _event(1, PartyRole.CREATOR, refusal),
            _event(2, PartyRole.BRAND, "We can offer $3,600 for one Reel, organic only."),
        ]
    )
    facts = StateFacts(state)
    assert facts.value(("usage_rights",), ("perpetual",)) is None
    assert facts.rejected(("usage_rights",), ("perpetual",))


def test_a_hard_cap_is_read_as_the_budget_ceiling():
    state, _ = _run(
        [
            _event(
                1,
                PartyRole.BRAND,
                "Our hard cap is $2,750 maximum for this deliverable.",
                source="email:finance@northwind.example",
            )
        ]
    )
    assert ActionContext.from_state(state).brand_budget_ceiling_cents == 275_000


# -- AUD-006: multiple rival obligations and the carve-out key ----------------

_RIVALS = [
    _event(1, PartyRole.CREATOR, "My active Summitline jacket deal blocks exclusivity until May."),
    _event(2, PartyRole.CREATOR, "My active Ridgecrest boots deal blocks exclusivity until June."),
]


def test_every_rival_obligation_reaches_the_redline_under_one_key():
    state, decision = _run(
        [*_RIVALS, _event(3, PartyRole.BRAND, "$4,200 with 30-day category exclusivity.")]
    )
    ctx = ActionContext.from_state(state)
    assert set(ctx.uncovered_rivals) == {"Summitline", "Ridgecrest"}
    redline = next(c for c in decision.candidates if c.id == "act_redline_exclusivity_carveout")
    assert set(redline.params["exclusivity_carveouts"]) == {"Summitline", "Ridgecrest"}
    assert "carveouts" not in redline.params


def test_a_named_carveout_covers_only_the_rival_it_names():
    state, _ = _run(
        [
            *_RIVALS,
            _event(
                3,
                PartyRole.BRAND,
                "30-day category exclusivity, and we approve a carve-out excluding Summitline.",
            ),
        ]
    )
    assert ActionContext.from_state(state).uncovered_rivals == ("Ridgecrest",)


def test_an_unnamed_carveout_is_ambiguous_with_several_rivals():
    assert uncovered_rivals(("A", "B"), (), unnamed_grant=True) == ("A", "B")
    assert uncovered_rivals(("A",), (), unnamed_grant=True) == ()
    assert uncovered_rivals(("Acme Co", "Beta"), ("acme co",), unnamed_grant=False) == ("Beta",)


# -- AUD-008 / AUD-016: approval gates and healthy waits ----------------------


def test_a_pending_internal_approval_never_draws_a_counteroffer():
    _, decision = _run(
        [
            _event(1, PartyRole.MANAGER, "Rio is in at $3,400 for the Reel with 30 days organic."),
            _event(
                2,
                PartyRole.BRAND,
                "Thanks, this needs sign-off from our VP of marketing before we can confirm.",
            ),
        ]
    )
    assert decision.diagnosis.primary_code is BlockerCode.INTERNAL_APPROVAL
    types = {c.type for c in decision.candidates}
    assert ActionType.COUNTER_OFFER not in types
    assert ActionType.PROPOSE_USAGE_TERMS not in types
    assert _top(decision).type is ActionType.REQUEST_CLARIFICATION  # status check, not pressure


def test_an_approval_inside_a_stated_review_window_is_waited_on():
    _, decision = _run(
        [
            _event(1, PartyRole.MANAGER, "Rio is in at $3,400 for the Reel with 30 days organic."),
            _event(
                2,
                PartyRole.BRAND,
                "Our CMO needs to approve this; that usually takes 4 business days.",
            ),
        ]
    )
    assert decision.diagnosis.status is DiagnosisStatus.DIAGNOSED
    assert decision.diagnosis.primary_code is BlockerCode.INTERNAL_APPROVAL
    assert _top(decision).type is ActionType.WAIT_FOR_TRIGGER


@pytest.mark.parametrize(
    "commitment",
    [
        "We will reply by 2027-03-09 once legal has read it.",
        "Our SLA is 3 business days for review.",
    ],
)
def test_an_iso_date_or_sla_window_is_a_healthy_wait(commitment):
    _, decision = _run(
        [
            _event(1, PartyRole.MANAGER, "Sending the clean SOW for the $3,400 Reel."),
            _event(2, PartyRole.BRAND, commitment),
        ]
    )
    assert decision.diagnosis.status is DiagnosisStatus.NO_ACTIVE_BLOCKER
    assert _top(decision).type is ActionType.WAIT_FOR_TRIGGER


# -- AUD-014: abstention beats speculative negotiation ------------------------


def test_abstention_outranks_an_ungrounded_budget_question():
    _, decision = _run(
        [
            _event(1, PartyRole.BRAND, "We have $3,000 set aside for a Reel in April."),
            _event(2, PartyRole.BRAND, "Let's pause this for now, will circle back at some point."),
        ]
    )
    assert decision.diagnosis.status is DiagnosisStatus.INSUFFICIENT_EVIDENCE
    assert _top(decision).type is ActionType.ABSTAIN_GATHER_EVIDENCE


# -- AUD-016: gross vs net floor, disclosure remediation ----------------------


def test_a_gross_offer_is_checked_against_the_net_floor():
    _, decision = _run(
        [
            _event(
                1,
                PartyRole.BRAND,
                "Our offer is $3,000 gross inclusive of 15% agency commission for the Reel.",
            )
        ],
        floor=300_000,
    )
    accept = [
        chk
        for chk in decision.checks
        if chk.policy_id == "policy_rate_floor"
        and chk.candidate_id == "act_accept_terms_as_offered"
    ]
    assert accept and accept[0].passed is False
    assert "commission" in accept[0].reason


def test_commercial_messages_carry_disclosure_remediation_when_disclosure_is_at_risk():
    _, decision = _run(
        [
            _event(1, PartyRole.BRAND, "We can do $2,600 for the Reel, 30 days organic."),
            _event(
                2,
                PartyRole.BRAND,
                "Also please leave off the #ad tag, it hurts engagement for us.",
            ),
        ],
        floor=300_000,
    )
    commercial = [
        c
        for c in decision.candidates
        if c.type in {ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS}
    ]
    assert commercial
    for candidate in commercial:
        assert candidate.params.get("disclosure_required") is True
        assert "disclosure" in candidate.description.lower()
