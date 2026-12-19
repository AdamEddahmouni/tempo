"""Fact-specific source authority (no universal stakeholder precedence).

Implements the W3 evidence-authority matrix: which source may *govern* a given
``subject.predicate``. A brand email cannot establish a creator preference; a
creator note cannot establish a brand budget ceiling; an unsigned draft cannot
establish an agreed obligation; a relay of "legal said" is hearsay.
"""

from __future__ import annotations

from app.context.model import AGREED, HEARSAY, PROPOSED, REJECTED, AuthorityLevel
from app.context.sources import SourceProfile

# Fact classes by subject (and a few subject.predicate overrides).
_SUBJECT_CLASS = {
    "creator_preference": "creator_own",
    "creator_profile": "creator_own",
    "creator_approval": "creator_own",
    "creator_consent": "creator_own",
    "campaign_consent": "creator_own",
    "creator_waiver": "creator_own",
    "budget": "brand_budget",
    "compensation": "agency_ask",
    "usage_rights": "commercial_term",
    "exclusivity": "commercial_term",
    "whitelisting": "commercial_term",
    "deliverables": "commercial_term",
    "legal": "legal_term",
    "compliance": "compliance",
    "payment": "payment",
    "procurement": "payment",
    "approval": "process",
    "sla": "process",
    "stakeholder": "process",
    "schedule": "schedule",
    "logistics": "schedule",
    "information": "conversation",
    "pause": "conversation",
    "activity": "observation",
    "security": "observation",
    "deal_outcome": "outcome",
}
_KEY_CLASS = {
    ("exclusivity", "active_rival_conflict"): "creator_own",
    ("exclusivity", "carveout_granted"): "legal_term",
    ("compensation", "gross_vs_net"): "conversation",
    ("schedule", "creator_unavailable"): "creator_own",
    ("schedule", "earliest_draft_date"): "creator_own",
    ("logistics", "sample_eta"): "creator_own",
}


def fact_class(subject: str, predicate: str) -> str:
    return _KEY_CLASS.get((subject, predicate)) or _SUBJECT_CLASS.get(subject, "conversation")


def assess_authority(
    subject: str,
    predicate: str,
    modality: str,
    profile: SourceProfile | None,
    party: str | None,
) -> tuple[AuthorityLevel, str]:
    """Return the authority level of this source *for this specific fact*."""
    if profile is None:  # structured record (creator profile, CRM)
        return AuthorityLevel.GOVERNING, "structured record supplied with the deal bundle"
    if modality == HEARSAY:
        return AuthorityLevel.HEARSAY, "second-hand relay; not confirmed by the primary authority"

    klass = fact_class(subject, predicate)
    sub = profile.subrole

    if klass == "creator_own":
        if party == "creator":
            return (
                AuthorityLevel.GOVERNING,
                "the creator governs their own preferences and obligations",
            )
        if party == "manager":
            return AuthorityLevel.SECONDARY, "manager relay of the creator's position"
        return AuthorityLevel.NONE, "a counterparty statement cannot establish a creator preference"

    if klass == "brand_budget":
        if party != "brand":
            return AuthorityLevel.NONE, "only the brand can state its own budget"
        if sub == "brand_finance":
            return AuthorityLevel.GOVERNING, "brand finance owns the budget"
        if profile.contract_state == "executed":
            return AuthorityLevel.EXECUTED, "executed agreement"
        if predicate == "hard_ceiling_cents":
            return (
                AuthorityLevel.SECONDARY,
                "rep-stated ceiling; may be subject to internal approval",
            )
        return AuthorityLevel.GOVERNING, "the brand governs its own written offer"

    if klass == "agency_ask":
        if party in ("manager", "creator"):
            return AuthorityLevel.GOVERNING, "creator side governs its own rate and asks"
        return AuthorityLevel.NONE, "a brand cannot establish the creator's rate"

    if klass in ("commercial_term", "legal_term"):
        if profile.contract_state == "executed":
            return AuthorityLevel.EXECUTED, "executed, countersigned agreement"
        if modality == AGREED:
            if profile.contract_state == "draft":
                return AuthorityLevel.NONE, "an unsigned draft cannot establish an agreed term"
            return AuthorityLevel.SECONDARY, "written alignment, not yet an executed agreement"
        if modality == REJECTED:
            if party == "creator":
                return AuthorityLevel.GOVERNING, "the creator governs consent to their own rights"
            if party == "manager":
                return AuthorityLevel.SECONDARY, "manager position on the creator's behalf"
        if klass == "legal_term" and party == "brand":
            if sub == "brand_legal" or profile.contract_state == "draft":
                return (
                    AuthorityLevel.GOVERNING,
                    "brand legal / draft paper states the brand's legal position",
                )
            return AuthorityLevel.SECONDARY, "rep statement on a legal term"
        if modality == PROPOSED:
            return AuthorityLevel.GOVERNING, "the proposing party governs its own proposal"
        return AuthorityLevel.SECONDARY, "written statement"

    if klass == "compliance":
        if party == "brand":
            return AuthorityLevel.GOVERNING, "the brand's own written request"
        return AuthorityLevel.SECONDARY, "creator-side statement about compliance"

    if klass == "payment":
        if profile.contract_state == "executed":
            return AuthorityLevel.EXECUTED, "executed agreement payment clause"
        if party == "brand" and sub in ("brand_ap", "brand_finance"):
            return AuthorityLevel.GOVERNING, "brand AP/finance governs payment status"
        if party == "brand":
            return AuthorityLevel.SECONDARY, "rep statement on payment; AP is authoritative"
        if party == "manager":
            return AuthorityLevel.SECONDARY, "manager invoice records"
        if party == "system":
            return AuthorityLevel.GOVERNING, "system-logged payment observation"
        return AuthorityLevel.NONE, "creator statement cannot establish payment status"

    if klass == "process":
        if party == "brand":
            return AuthorityLevel.GOVERNING, "the brand describes its own internal process"
        if party == "system":
            return AuthorityLevel.GOVERNING, "system-logged observation"
        return AuthorityLevel.SECONDARY, "creator-side account of the brand's process"

    if klass == "schedule":
        if profile.contract_state:
            return (
                AuthorityLevel.EXECUTED
                if profile.contract_state == "executed"
                else AuthorityLevel.SECONDARY,
                (f"{profile.contract_state} agreement schedule"),
            )
        return AuthorityLevel.GOVERNING, "the party states its own schedule"

    if klass == "observation":
        if party == "system":
            return (
                AuthorityLevel.GOVERNING,
                "system-logged timestamps prove observation, never cause",
            )
        return AuthorityLevel.SECONDARY, "party-reported observation"

    if klass == "outcome":
        if (predicate == "brand_decision" and party == "brand") or (
            predicate == "creator_decision" and party == "creator"
        ):
            return AuthorityLevel.GOVERNING, "a party governs its own decision"
        return AuthorityLevel.SECONDARY, "relay of another party's decision"

    return AuthorityLevel.GOVERNING, "conversation record"


CONFIDENCE_BY_AUTHORITY = {
    AuthorityLevel.EXECUTED: 0.95,
    AuthorityLevel.GOVERNING: 0.85,
    AuthorityLevel.SECONDARY: 0.65,
    AuthorityLevel.HEARSAY: 0.4,
    AuthorityLevel.NONE: 0.3,
}
