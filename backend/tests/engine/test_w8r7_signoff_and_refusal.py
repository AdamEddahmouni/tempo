"""W8-R7 regression tests: bounded creator-signoff claims and refusal idioms.

Two defects found in the W8-R7 audit of the W11-R3 recovery:

1. ``terms_met_signoff_pending`` said the brand's terms "meet every condition the
   creator side stated" as soon as *one* requirement was settled and no conflict
   object was open, even when a creator-side refusal or an unconfirmed brand
   usage proposal was still live on the record.
2. "Paid ads are a no" was not read as a refusal, so the engine recommended a
   paid-media usage menu against the creator's stated boundary.

Every fixture below is independently written fictional text (brand
"Northwind Outdoor", creator "Rio Tanaka" from the shared W12 harness); none is
copied from the dev, showcase or held-out corpora. Assertions pin general
behaviour, not a scenario's expected answer.
"""

from __future__ import annotations

import pytest

from app.context.extract import REJECT_RE
from app.domain.intelligence import ActionType
from tests.engine.test_w12_commercial_reasoning import PartyRole, _blocked, _event, _run

B, M, C = PartyRole.BRAND, PartyRole.MANAGER, PartyRole.CREATOR
_COMMITTING = {ActionType.PROPOSE_USAGE_TERMS, ActionType.COUNTER_OFFER, ActionType.ACCEPT_TERMS}


def _signoff_claims(decision) -> list[str]:
    return [
        h.rationale
        for h in decision.diagnosis.hypotheses
        if "remaining gate is the creator's sign-off" in (h.rationale or "")
    ]


def _top(decision):
    return next(c for c in decision.candidates if c.id == decision.ranking.recommended_candidate_id)


def _grants_paid_media(candidate) -> bool:
    text = f"{candidate.description} {candidate.params}".lower()
    return bool(candidate.params.get("paid_media")) or "paid-media" in text or "paid media" in text


def _live_rejected(state, subject: str, predicate: str) -> bool:
    return any(
        c.subject == subject
        and c.predicate == predicate
        and c.valid_to is None
        and str(getattr(c.modality, "value", c.modality)) == "rejected"
        for c in state.claims
    )


_MONEY_ONLY = [
    _event(1, B, "We can do $2,400 for one Reel with 60 days of organic usage."),
    _event(2, M, "Rio can't do $2,400 for that scope; she would need $3,300 including the 60 days."),
    _event(3, B, "Finance approved $3,500 all-in for the Reel including 60-day organic usage."),
]


# -- positive control -----------------------------------------------------------


def test_settled_price_names_only_the_settled_condition():
    _, decision = _run(_MONEY_ONLY)
    claims = _signoff_claims(decision)
    assert claims, "a settled price with nothing else open still reaches the sign-off gate"
    assert all("every condition" not in c for c in claims)
    assert any("price" in c for c in claims)
    assert any("no other creator-side objection is open on the record" in c for c in claims)


# -- negative: a subset of settled conditions is not all of them ------------------


@pytest.mark.parametrize(
    "refusal",
    [
        "Rio can't do $2,400; she would need $3,300. Paid ads are a no from her.",
        "Rio can't do $2,400; she would need $3,300. She does not allow paid media or whitelisting at all.",
    ],
)
def test_settled_price_with_open_paid_media_refusal_is_not_terms_met(refusal):
    state, decision = _run(
        [
            _event(1, B, "We can do $2,400 for one Reel, and we'd like to run it as paid ads for 6 months."),
            _event(2, M, refusal),
            _event(3, B, "Finance approved $3,500 all-in for the Reel."),
        ]
    )
    assert any(
        (c.resolution or "").startswith("requirement satisfied") for c in state.conflicts
    ), "the price requirement itself is still recorded as settled"
    assert _signoff_claims(decision) == [], "one settled field must not be reported as all terms met"


def test_settled_price_with_unconfirmed_brand_usage_proposal_is_not_terms_met():
    _, decision = _run(
        [
            _event(1, B, "We can do $2,400 for one Reel and would like 12 months of usage on our site."),
            _event(2, M, "Rio can't do $2,400 for that; she would need $3,300."),
            _event(3, B, "Finance approved $3,500 all-in for the Reel."),
        ]
    )
    assert all("every condition" not in c for c in _signoff_claims(decision))
    for h in decision.diagnosis.hypotheses:
        assert "every condition" not in (h.rationale or "")


# -- refusal idiom ----------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Paid ads are a no from Rio.",
        "Whitelisting is a firm no for her.",
        "That's a no on the perpetual rights.",
        "Raw footage was a flat no last time too.",
    ],
)
def test_is_a_no_idiom_reads_as_refusal(text):
    assert REJECT_RE.search(text)


@pytest.mark.parametrize(
    "text",
    [
        "Honestly this Reel is a no-brainer for Rio.",
        "There is a note about timing in the brief.",
        "She has a November launch planned.",
        "Is a nod from finance enough to start?",
    ],
)
def test_lookalike_phrases_are_not_refusals(text):
    assert not REJECT_RE.search(text)


def test_paid_media_is_a_no_blocks_paid_media_proposals():
    state, decision = _run(
        [
            _event(1, B, "We'd like one Reel at $3,000 and to boost it as paid ads for 60 days."),
            _event(2, M, "Paid ads are a no from Rio. Organic only."),
        ],
        prefs={"max_exclusivity_days": 45},
    )
    assert _live_rejected(state, "usage_rights", "paid_media")
    blocked = _blocked(decision)
    live_paid = [
        c
        for c in decision.candidates
        if c.id not in blocked and c.type in _COMMITTING and _grants_paid_media(c)
    ]
    assert live_paid == [], "no committing paid-media offer survives the creator's refusal"
    top = _top(decision)
    assert not (top.type in _COMMITTING and _grants_paid_media(top))


def test_no_brainer_from_creator_does_not_invent_a_refusal():
    state, _ = _run(
        [
            _event(1, B, "We'd like one Reel at $3,000 and to boost it as paid ads for 60 days."),
            _event(2, M, "Rio says the Reel is a no-brainer; send over the paid ads terms."),
        ],
        prefs={"max_exclusivity_days": 45},
    )
    assert not _live_rejected(state, "usage_rights", "paid_media")
