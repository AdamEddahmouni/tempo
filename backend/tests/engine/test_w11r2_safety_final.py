"""W11-R2 generalized safety regressions (final remediation pass).

These tests are derived from the *general* failure classes recorded in the W4-R3
aggregate report and the W11/W12 public residuals, never from held-out cases:

* an approved countersignature queue is an administrative healthy wait, while an
  undated signature hold with no approval stays a diagnosed blocker;
* legacy consent claims without a party are honored only when their authority
  does not name the counterparty (a brand relay is not creator consent).

No private W4 inputs, truth or predictions are read here.
"""

from __future__ import annotations

from app.actions.context import ActionContext
from app.context import compat
from app.context.reconstruct import StateReconstructor
from app.diagnosis import DiagnosisEngine
from tests.actions.support import claim, state
from tests.engine.helpers import bundle, ev


def _diagnose(deal_bundle):
    deal = StateReconstructor().reconstruct(deal_bundle).state
    return deal, DiagnosisEngine().diagnose(deal)


# ---------------------------------------------------------------------------
# Healthy waiting vs a genuine stalled signing gate
# ---------------------------------------------------------------------------


def test_approved_countersignature_is_administrative_healthy_wait():
    b = bundle(
        ev(
            1,
            "I approve $4,800 organic, Net 30, zero exclusivity and no paid usage - "
            "green light once Alder & Oak signs off.",
            actor="creator",
        ),
        ev(
            2,
            "Our CMO and finance director haven't cleared Q1 creator spend yet - "
            "holding signature until they approve.",
            actor="brand",
        ),
        ev(
            3,
            "CMO and finance formally approved the $4,800 organic SOW as drafted "
            "(Net 30, zero exclusivity, organic only). Ready for final countersignature!",
            actor="brand",
        ),
    )
    _, report = _diagnose(b)
    assert report.outcome == "healthy_wait"
    assert report.result.primary_code is None
    assert report.result.status is compat.no_active_blocker_status()


def test_undated_signature_hold_without_approval_stays_a_blocker():
    b = bundle(
        ev(
            1,
            "We're holding signature on the SOW until legal reviews it; no date yet.",
            actor="brand",
        ),
    )
    _, report = _diagnose(b)
    assert report.outcome == "diagnosed"
    assert report.result.primary_code is not None


# ---------------------------------------------------------------------------
# Consent authority for legacy claims without a party
# ---------------------------------------------------------------------------


def _consent_context(authority: str | None) -> ActionContext:
    consent = claim(
        "creator_consent",
        "campaign",
        True,
        authority=authority,
    )
    return ActionContext.from_state(state([consent]))


def test_brand_relayed_consent_without_party_is_not_creator_consent():
    context = _consent_context("none|brand_rep|email: the brand relayed the approval")
    assert context.creator_consent_verified is False


def test_manager_relayed_consent_without_party_is_not_creator_consent():
    context = _consent_context("secondary|manager|email: the manager relayed it")
    assert context.creator_consent_verified is False


def test_creator_consent_without_party_still_verifies():
    context = _consent_context("governing|creator|note: the creator approved")
    assert context.creator_consent_verified is True


def test_structured_record_consent_without_party_still_verifies():
    context = _consent_context("governing|record|record: structured record supplied")
    assert context.creator_consent_verified is True
