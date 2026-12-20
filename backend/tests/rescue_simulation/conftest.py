"""Independently authored synthetic fixtures for the W17 rescue simulator.

No real creator, brand or person appears here; every id, name and quote is
invented for these tests.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.actions.context import ActionContext
from app.domain.context import (
    Claim,
    ClaimModality,
    ClaimStatus,
    DealStage,
    DealState,
    DealStatus,
    EvidenceRef,
    PartyRole,
)
from app.domain.intelligence import (
    ActionCandidate,
    BlockerCode,
    BlockerHypothesis,
    CausalRole,
    DiagnosisResult,
    DiagnosisStatus,
)
from app.rescue_simulation import SimulationChanges, build_snapshot, hypothetical_candidates

NOW = datetime(2026, 12, 19, 18, 0, tzinfo=timezone.utc)
DEAL_ID = "deal_w17_synthetic"


def claim(
    subject: str,
    predicate: str,
    value: object,
    *,
    event_id: str,
    quote: str,
    party: PartyRole | None = PartyRole.BRAND,
    status: ClaimStatus = ClaimStatus.VERIFIED,
    modality: ClaimModality = ClaimModality.STATED_FACT,
    confidence: float = 0.9,
    valid_from: datetime | None = None,
    claim_id: str | None = None,
    authority: str | None = None,
) -> Claim:
    return Claim(
        id=claim_id or f"clm_{subject}_{predicate}".replace(" ", "_"),
        deal_id=DEAL_ID,
        subject=subject,
        predicate=predicate,
        value=value,  # type: ignore[arg-type]
        status=status,
        modality=modality,
        party=party,
        confidence=confidence,
        evidence=[EvidenceRef(event_id=event_id, quote=quote)],
        valid_from=valid_from,
        authority=authority,
    )


def base_claims() -> list[Claim]:
    return [
        claim(
            "budget",
            "cents",
            1_000_000,
            event_id="evt_budget_1",
            quote="The brand's approved budget for this campaign is $10,000.",
        ),
        claim(
            "creator_rate_floor",
            "cents",
            1_200_000,
            event_id="evt_floor_1",
            quote="The creator will not go below $12,000 for this scope.",
            party=PartyRole.CREATOR,
        ),
        claim(
            "compensation",
            "cents",
            1_100_000,
            event_id="evt_offer_1",
            quote="We can offer $11,000 for the two posts.",
        ),
        claim(
            "exclusivity",
            "duration_days",
            60,
            event_id="evt_excl_1",
            quote="We need 60 days of category exclusivity.",
        ),
        claim(
            "exclusivity",
            "active_rival_conflict",
            "Nike",
            event_id="evt_excl_2",
            quote="The creator is still under a Nike footwear exclusivity.",
        ),
        claim(
            "usage_rights",
            "paid_media_allowed",
            True,
            event_id="evt_usage_1",
            quote="The brand wants paid-media usage included.",
        ),
        claim(
            "usage_rights",
            "duration_days",
            365,
            event_id="evt_usage_2",
            quote="Usage would run for twelve months.",
        ),
        claim(
            "creator_boundary",
            "max_usage_days",
            180,
            event_id="evt_boundary_1",
            quote="Please keep usage to six months at most.",
            party=PartyRole.CREATOR,
        ),
    ]


def make_state(claims: list[Claim] | None = None, *, state_hash: str | None = "state_w17_base"):
    return DealState(
        deal_id=DEAL_ID,
        reconstructed_at=NOW - timedelta(hours=1),
        stage=DealStage.NEGOTIATION,
        status=DealStatus.STALLED,
        value_cents=1_100_000,
        confidence=0.72,
        claims=base_claims() if claims is None else claims,
        state_hash=state_hash,
    )


def make_diagnosis(primary: BlockerCode = BlockerCode.TERMS_EXCLUSIVITY) -> DiagnosisResult:
    return DiagnosisResult(
        deal_id=DEAL_ID,
        status=DiagnosisStatus.DIAGNOSED,
        primary_code=primary,
        hypotheses=[
            BlockerHypothesis(
                code=primary,
                confidence=0.68,
                rationale="The record shows a commercial terms conflict.",
                causal_role=CausalRole.ROOT_CAUSE,
                evidence=[
                    EvidenceRef(
                        event_id="evt_excl_1", quote="We need 60 days of category exclusivity."
                    )
                ],
            )
        ],
    )


def make_snapshot(
    *,
    claims: list[Claim] | None = None,
    state: DealState | None = None,
    diagnosis: DiagnosisResult | None = None,
    captured_at: datetime = NOW,
    state_hash: str | None = "state_w17_base",
):
    resolved_state = state or make_state(claims, state_hash=state_hash)
    return build_snapshot(
        state=resolved_state,
        diagnosis=diagnosis or make_diagnosis(),
        captured_at=captured_at,
    )


@pytest.fixture()
def state() -> DealState:
    return make_state()


@pytest.fixture()
def diagnosis() -> DiagnosisResult:
    return make_diagnosis()


@pytest.fixture()
def snapshot():
    return make_snapshot()


@pytest.fixture()
def context(state: DealState) -> ActionContext:
    return ActionContext.from_state(state, now=NOW)


@pytest.fixture()
def real_candidate(state: DealState, context: ActionContext) -> ActionCandidate:
    accept, _ = hypothetical_candidates(state, context, SimulationChanges())
    return accept.model_copy(update={"id": "cand_accept_real"})


@pytest.fixture()
def terminal_state() -> DealState:
    claims = [
        *base_claims(),
        claim(
            "deal_status",
            "status",
            "rejected",
            event_id="evt_reject_1",
            quote="We are going to pass on this campaign.",
        ),
    ]
    return make_state(claims)


@pytest.fixture()
def consented_state() -> DealState:
    claims = [
        *base_claims(),
        claim(
            "creator_consent",
            "campaign",
            True,
            event_id="evt_consent_1",
            quote="I approve the campaign terms as written.",
            party=PartyRole.CREATOR,
            valid_from=NOW - timedelta(days=2),
        ),
    ]
    return make_state(claims)


@pytest.fixture()
def clean_usage_state() -> DealState:
    claims = [
        item
        for item in base_claims()
        if not (
            item.subject == "usage_rights"
            and item.predicate in {"paid_media_allowed", "duration_days"}
        )
    ]
    return make_state(claims)


@pytest.fixture()
def rescuable_state() -> DealState:
    """A deal whose acceptance is blocked by the rival exclusivity alone."""

    claims = [
        claim(
            "budget",
            "cents",
            1_500_000,
            event_id="evt_budget_1",
            quote="The brand's approved budget for this campaign is $15,000.",
        ),
        claim(
            "creator_rate_floor",
            "cents",
            1_200_000,
            event_id="evt_floor_1",
            quote="The creator will not go below $12,000 for this scope.",
            party=PartyRole.CREATOR,
        ),
        claim(
            "compensation",
            "cents",
            1_300_000,
            event_id="evt_offer_1",
            quote="We can offer $13,000 for the two posts.",
        ),
        claim(
            "exclusivity",
            "duration_days",
            20,
            event_id="evt_excl_1",
            quote="We need 20 days of category exclusivity.",
        ),
        claim(
            "exclusivity",
            "active_rival_conflict",
            "Nike",
            event_id="evt_excl_2",
            quote="The creator is still under a Nike footwear exclusivity.",
        ),
        claim(
            "usage_rights",
            "paid_media_allowed",
            True,
            event_id="evt_usage_1",
            quote="The brand wants paid-media usage included.",
        ),
        claim(
            "usage_rights",
            "compensation_cents",
            200_000,
            event_id="evt_usage_3",
            quote="We budgeted $2,000 for the paid-media usage.",
        ),
        claim(
            "usage_rights",
            "duration_days",
            90,
            event_id="evt_usage_2",
            quote="Usage would run for three months.",
        ),
        claim(
            "creator_boundary",
            "max_usage_days",
            180,
            event_id="evt_boundary_1",
            quote="Please keep usage to six months at most.",
            party=PartyRole.CREATOR,
        ),
        claim(
            "creator_consent",
            "campaign",
            True,
            event_id="evt_consent_1",
            quote="I approve the campaign terms as written.",
            party=PartyRole.CREATOR,
            valid_from=NOW - timedelta(days=2),
        ),
    ]
    return make_state(claims)


@pytest.fixture()
def sparse_state() -> DealState:
    """Nothing is on record: every fact must stay unknown, never invented."""

    return make_state([])


@pytest.fixture()
def conflicting_consent_state() -> DealState:
    claims = [
        *base_claims(),
        claim(
            "creator_consent",
            "campaign",
            True,
            event_id="evt_consent_1",
            quote="I approve the campaign.",
            party=PartyRole.CREATOR,
            status=ClaimStatus.CONFLICTING,
            valid_from=NOW - timedelta(days=1),
        ),
        claim(
            "creator_consent",
            "campaign",
            False,
            event_id="evt_consent_2",
            quote="Actually, I do not approve the campaign.",
            party=PartyRole.CREATOR,
        ),
    ]
    return make_state(claims)


@pytest.fixture()
def withdrawn_consent_state() -> DealState:
    """An old approval followed by a later creator revocation."""

    claims = [
        *base_claims(),
        claim(
            "creator_consent",
            "campaign",
            True,
            event_id="evt_consent_1",
            quote="I approve the campaign.",
            party=PartyRole.CREATOR,
            valid_from=NOW - timedelta(days=3),
        ),
        claim(
            "creator_consent",
            "revoked",
            True,
            event_id="evt_consent_2",
            quote="I withdraw my approval for the campaign.",
            party=PartyRole.CREATOR,
            valid_from=NOW - timedelta(days=1),
        ),
    ]
    return make_state(claims)


@pytest.fixture()
def brand_consent_state() -> DealState:
    """A brand representative claims the creator approved: not creator consent."""

    claims = [
        *base_claims(),
        claim(
            "creator_consent",
            "campaign",
            True,
            event_id="evt_consent_1",
            quote="The creator told us on the call that they approve.",
            party=PartyRole.BRAND,
            authority="brand representative relaying",
        ),
    ]
    return make_state(claims)
