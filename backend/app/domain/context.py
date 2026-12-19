"""Living business context: parties, deals, events, claims and reconstructed state."""

from __future__ import annotations

from enum import Enum

from pydantic import AwareDatetime, Field, model_validator

from app.domain.base import SCHEMA_VERSION, ContractModel, JsonValue


class PartyRole(str, Enum):
    CREATOR = "creator"
    BRAND = "brand"
    MANAGER = "manager"
    SYSTEM = "system"


class Platform(str, Enum):
    INSTAGRAM = "instagram"
    TIKTOK = "tiktok"
    YOUTUBE = "youtube"
    LINKEDIN = "linkedin"
    X = "x"
    OTHER = "other"


class Contact(ContractModel):
    name: str
    email: str | None = None
    role: str | None = None


class PlatformAudience(ContractModel):
    platform: Platform
    handle: str | None = None
    followers: int | None = Field(default=None, ge=0)


class Creator(ContractModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    niche: str | None = None
    audience: list[PlatformAudience] = Field(default_factory=list)
    rate_floor_cents: int | None = Field(default=None, ge=0)
    stated_preferences: dict[str, JsonValue] = Field(default_factory=dict)


class Brand(ContractModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    category: str | None = None
    contacts: list[Contact] = Field(default_factory=list)
    notes: dict[str, JsonValue] = Field(default_factory=dict)


class DealStage(str, Enum):
    INBOUND = "inbound"
    QUALIFYING = "qualifying"
    PROPOSAL = "proposal"
    NEGOTIATION = "negotiation"
    CONTRACT = "contract"
    PRODUCTION = "production"
    PAYMENT = "payment"
    ON_HOLD = "on_hold"
    CLOSED_WON = "closed_won"
    CLOSED_LOST = "closed_lost"


class DealStatus(str, Enum):
    ACTIVE = "active"
    STALLED = "stalled"
    AT_RISK = "at_risk"
    WON = "won"
    LOST = "lost"
    ARCHIVED = "archived"


class TermStatus(str, Enum):
    PROPOSED = "proposed"
    AGREED = "agreed"
    CONFLICTING = "conflicting"
    UNKNOWN = "unknown"
    REJECTED = "rejected"


class DeliverableStatus(str, Enum):
    PROPOSED = "proposed"
    AGREED = "agreed"
    DELIVERED = "delivered"
    APPROVED = "approved"
    MISSED = "missed"


class Deliverable(ContractModel):
    id: str = Field(min_length=1)
    description: str
    platform: Platform | None = None
    due_at: AwareDatetime | None = None
    status: DeliverableStatus = DeliverableStatus.PROPOSED


class UsageRightsTerms(ContractModel):
    """Usage-rights terms. ``status`` distinguishes proposals from agreed terms."""

    term_description: str | None = None
    channels: list[str] = Field(default_factory=list)
    paid_media_allowed: bool | None = None
    perpetual: bool | None = None
    compensation_cents: int | None = Field(default=None, ge=0)
    status: TermStatus = TermStatus.UNKNOWN


class ExclusivityTerms(ContractModel):
    category: str | None = None
    duration_days: int | None = Field(default=None, ge=0)
    compensation_cents: int | None = Field(default=None, ge=0)
    status: TermStatus = TermStatus.UNKNOWN


class DealTerms(ContractModel):
    deliverables: list[Deliverable] = Field(default_factory=list)
    usage_rights: UsageRightsTerms | None = None
    exclusivity: ExclusivityTerms | None = None
    payment_terms_days: int | None = Field(default=None, ge=0)
    notes: str | None = None


class Deal(ContractModel):
    id: str = Field(min_length=1)
    creator_id: str = Field(min_length=1)
    brand_id: str = Field(min_length=1)
    title: str | None = None
    stage: DealStage = DealStage.INBOUND
    status: DealStatus = DealStatus.ACTIVE
    value_cents: int | None = Field(default=None, ge=0)
    currency: str = "USD"
    terms: DealTerms = Field(default_factory=DealTerms)
    opened_at: AwareDatetime
    updated_at: AwareDatetime


class EventKind(str, Enum):
    EMAIL_INBOUND = "email_inbound"
    EMAIL_OUTBOUND = "email_outbound"
    CALL_NOTE = "call_note"
    CONTRACT_UPDATE = "contract_update"
    PAYMENT_UPDATE = "payment_update"
    INTERNAL_NOTE = "internal_note"
    SYSTEM = "system"


class Event(ContractModel):
    id: str = Field(min_length=1)
    deal_id: str = Field(min_length=1)
    occurred_at: AwareDatetime
    kind: EventKind
    source: str = Field(min_length=1, description="e.g. email:jordan@brand.example, note:creator")
    actor: PartyRole | None = None
    raw_text: str = Field(min_length=1)
    metadata: dict[str, JsonValue] = Field(default_factory=dict)


class DealBundle(ContractModel):
    """A complete seed unit: one deal with its parties and event history."""

    schema_version: int = SCHEMA_VERSION
    creator: Creator
    brand: Brand
    deal: Deal
    events: list[Event] = Field(default_factory=list)

    @model_validator(mode="after")
    def _consistent_ids(self) -> "DealBundle":
        if self.deal.creator_id != self.creator.id:
            raise ValueError("deal.creator_id must match creator.id")
        if self.deal.brand_id != self.brand.id:
            raise ValueError("deal.brand_id must match brand.id")
        for event in self.events:
            if event.deal_id != self.deal.id:
                raise ValueError(f"event {event.id} belongs to another deal")
        return self


class EvidenceRef(ContractModel):
    """A pointer into an event plus the exact supporting quote.

    ``supports`` is False when the event contradicts the claim. The engine is
    responsible for verifying that ``quote`` occurs in the referenced event.
    """

    event_id: str = Field(min_length=1)
    quote: str = Field(min_length=1)
    supports: bool = True
    rationale: str | None = None


class ClaimStatus(str, Enum):
    VERIFIED = "verified"
    INFERRED = "inferred"
    CONFLICTING = "conflicting"
    UNKNOWN = "unknown"


class ClaimModality(str, Enum):
    """What kind of assertion a claim represents.

    Separating a proposal from an agreed term (or a hearsay relay from a direct
    statement) is required for fact-specific authority decisions.
    """

    PROPOSED = "proposed"
    AGREED = "agreed"
    REJECTED = "rejected"
    HEARSAY_RELAY = "hearsay_relay"
    STATED_FACT = "stated_fact"
    RETRACTED = "retracted"


class Claim(ContractModel):
    """One structured assertion extracted from the deal's evidence.

    Authority is deliberately fact-specific (see ``authority``): a signed
    contract governs obligations, a creator governs their own preferences, a
    brand governs its budget proposal, and so on. There is no universal
    source-precedence order.
    """

    id: str = Field(min_length=1)
    deal_id: str = Field(min_length=1)
    subject: str = Field(min_length=1, description="e.g. usage_rights, budget, exclusivity")
    predicate: str = Field(min_length=1, description="e.g. perpetual, cents, duration_days")
    value: JsonValue
    status: ClaimStatus
    modality: ClaimModality | None = Field(
        default=None,
        description="proposed, agreed, rejected, hearsay_relay, stated_fact or retracted",
    )
    party: PartyRole | None = Field(
        default=None,
        description=(
            "Stakeholder asserting this position. Represent competing positions as one "
            "claim per party rather than blending them into a single value."
        ),
    )
    confidence: float = Field(ge=0, le=1)
    evidence: list[EvidenceRef] = Field(default_factory=list)
    authority: str | None = Field(
        default=None,
        description="Why this source governs this fact, e.g. 'signed agreement' or 'creator preference'",
    )
    valid_from: AwareDatetime | None = None
    valid_to: AwareDatetime | None = None
    note: str | None = None


class DependencyKind(str, Enum):
    USAGE_RIGHTS = "usage_rights"
    CONTRACT_REVIEW = "contract_review"
    LEGAL_REVIEW = "legal_review"
    CREATIVE_APPROVAL = "creative_approval"
    BUDGET_APPROVAL = "budget_approval"
    PAYMENT = "payment"
    SCHEDULING = "scheduling"
    CONTENT_DELIVERY = "content_delivery"
    OTHER = "other"


class DependencyStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    BLOCKED = "blocked"


class Dependency(ContractModel):
    id: str = Field(min_length=1)
    deal_id: str = Field(min_length=1)
    kind: DependencyKind
    owner: PartyRole
    status: DependencyStatus = DependencyStatus.OPEN
    summary: str
    due_at: AwareDatetime | None = None
    evidence: list[EvidenceRef] = Field(default_factory=list)


class CommitmentStatus(str, Enum):
    OPEN = "open"
    MET = "met"
    MISSED = "missed"
    WAIVED = "waived"


class Commitment(ContractModel):
    id: str = Field(min_length=1)
    deal_id: str = Field(min_length=1)
    party: PartyRole
    description: str
    due_at: AwareDatetime | None = None
    status: CommitmentStatus = CommitmentStatus.OPEN
    evidence: list[EvidenceRef] = Field(default_factory=list)


class WaitingOn(ContractModel):
    party: PartyRole
    reason: str
    since: AwareDatetime | None = None


class ClaimConflict(ContractModel):
    field: str = Field(min_length=1, description="subject.predicate")
    claim_ids: list[str] = Field(min_length=1)
    summary: str
    resolution: str | None = None


class DealState(ContractModel):
    """Reconstructed, evidence-linked state of one deal at a point in time."""

    schema_version: int = SCHEMA_VERSION
    deal_id: str = Field(min_length=1)
    reconstructed_at: AwareDatetime
    stage: DealStage
    status: DealStatus
    value_cents: int | None = Field(default=None, ge=0)
    waiting_on: list[WaitingOn] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    conflicts: list[ClaimConflict] = Field(default_factory=list)
    dependencies: list[Dependency] = Field(default_factory=list)
    commitments: list[Commitment] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    state_hash: str | None = None

    @model_validator(mode="after")
    def _conflicts_reference_known_claims(self) -> "DealState":
        known = {claim.id for claim in self.claims}
        for conflict in self.conflicts:
            missing = [claim_id for claim_id in conflict.claim_ids if claim_id not in known]
            if missing:
                raise ValueError(f"conflict references unknown claims: {missing}")
        return self
