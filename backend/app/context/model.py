"""W1-internal working types for extraction and reconstruction.

These are not shared contracts. They carry richer provenance than the W0
``Claim`` (extractor, source profile, authority level) and are projected onto
contract models at the end of reconstruction.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum

from app.context.sources import SourceProfile
from app.domain.base import JsonValue
from app.domain.context import ClaimStatus

# Mirrors W0 ``ClaimModality`` values (kept as strings for contract compatibility).
PROPOSED = "proposed"
AGREED = "agreed"
REJECTED = "rejected"
HEARSAY = "hearsay_relay"
STATED = "stated_fact"
RETRACTED = "retracted"
MODALITIES = (PROPOSED, AGREED, REJECTED, HEARSAY, STATED, RETRACTED)


class AuthorityLevel(IntEnum):
    NONE = 0
    HEARSAY = 1
    SECONDARY = 2
    GOVERNING = 3
    EXECUTED = 4


@dataclass(frozen=True)
class ClaimDraft:
    """A candidate claim before verification. Nothing here is trusted yet."""

    subject: str
    predicate: str
    value: JsonValue
    modality: str
    party: str | None
    event_id: str | None
    quote: str | None
    extractor: str = "rules"  # rules | llm | record
    rationale: str = ""
    supports: bool = True

    @property
    def key(self) -> tuple[str, str]:
        return (self.subject, self.predicate)


@dataclass
class RejectedClaim:
    draft: ClaimDraft
    reasons: list[str]


@dataclass
class LedgerEntry:
    """One verified claim in the reconstruction ledger (history is never deleted)."""

    claim_id: str
    draft: ClaimDraft
    occurred_at: datetime | None
    profile: SourceProfile | None
    authority_level: AuthorityLevel
    authority_reason: str
    status: ClaimStatus
    confidence: float
    evidence: list[tuple[str, str, bool, str]] = field(
        default_factory=list
    )  # (event, quote, supports, why)
    valid_to: datetime | None = None
    superseded_by: str | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def key(self) -> tuple[str, str]:
        return self.draft.key

    @property
    def party(self) -> str | None:
        return self.draft.party

    @property
    def modality(self) -> str:
        return self.draft.modality

    @property
    def active(self) -> bool:
        return self.valid_to is None

    @property
    def subrole(self) -> str:
        return self.profile.subrole if self.profile else "record"
