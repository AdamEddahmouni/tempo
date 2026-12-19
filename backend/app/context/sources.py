"""Who said it, through which channel, and in what capacity.

A ``SourceProfile`` is derived deterministically from an event's structured
fields (``kind``, ``source``, ``actor``) plus a few self-identifying phrases at
the very start of the body ("Legal review note:", "AP reminder:"). Sub-roles
matter because authority is fact-specific: brand legal governs legal
acceptability, brand AP governs payment status, a marketing rep relaying
"legal said" is hearsay.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.domain.context import Event, EventKind, PartyRole

_EXECUTED_RE = re.compile(
    r"\b(fully executed|executed|countersigned|signed sow|sow signed|signed)\b", re.IGNORECASE
)
_UNSIGNED_RE = re.compile(
    r"\b(for signature|draft|redline|template|unsigned|attached|attaching)\b", re.IGNORECASE
)

_LOCAL_ROLE = (
    (re.compile(r"^(legal|counsel|contracts?)$"), "brand_legal"),
    (re.compile(r"^(finance|treasury|cfo|budget)$"), "brand_finance"),
    (re.compile(r"^(ap|accounts?|payables?|billing|invoices?|vendor)$"), "brand_ap"),
    (re.compile(r"^(compliance)$"), "brand_compliance"),
)
_OPENING_ROLE = (
    (re.compile(r"^\s*legal (review )?note\b", re.IGNORECASE), "brand_legal"),
    (re.compile(r"^\s*(ap|accounts payable) (reminder|note)\b", re.IGNORECASE), "brand_ap"),
    (
        re.compile(
            r"^\s*(good news from [\w ]{0,30}finance|[\w ]{0,20}finance (team )?here)\b",
            re.IGNORECASE,
        ),
        "brand_finance",
    ),
    (re.compile(r"^\s*treasury\b", re.IGNORECASE), "brand_finance"),
    (re.compile(r"^\s*auto-?reply\b", re.IGNORECASE), "brand_autoreply"),
)


@dataclass(frozen=True)
class SourceProfile:
    event_id: str
    party: PartyRole | None
    subrole: str
    channel: str
    contract_state: str | None  # "executed" | "draft" | None
    address: str

    @property
    def is_contract(self) -> bool:
        return self.contract_state is not None

    @property
    def label(self) -> str:
        if self.contract_state:
            return f"{self.contract_state} contract document"
        return self.subrole.replace("_", " ")


def _address(source: str) -> str:
    return source.split(":", 1)[1] if ":" in source else source


def profile_event(event: Event) -> SourceProfile:
    address = _address(event.source)
    local = address.split("@", 1)[0].lower() if "@" in address else ""
    party = event.actor
    if party is None:
        prefix = event.source.split(":", 1)[0].lower()
        party = {
            "system": PartyRole.SYSTEM,
        }.get(prefix)
        if party is None and event.source.lower().startswith("note:creator"):
            party = PartyRole.CREATOR

    channel = {
        EventKind.EMAIL_INBOUND: "email",
        EventKind.EMAIL_OUTBOUND: "email",
        EventKind.CALL_NOTE: "call_note",
        EventKind.CONTRACT_UPDATE: "contract",
        EventKind.PAYMENT_UPDATE: "payment",
        EventKind.INTERNAL_NOTE: "note",
        EventKind.SYSTEM: "system",
    }[event.kind]
    if event.source.lower().startswith("note:call"):
        channel = "call_note"

    contract_state: str | None = None
    if event.kind is EventKind.CONTRACT_UPDATE:
        head = event.raw_text[:240]
        executed = _EXECUTED_RE.search(head) and not re.search(
            r"for signature", head, re.IGNORECASE
        )
        contract_state = "executed" if executed else "draft"
        if not executed and not _UNSIGNED_RE.search(head):
            contract_state = "draft"

    subrole = "unknown"
    if party is PartyRole.BRAND:
        subrole = "brand_rep"
        for pattern, role in _LOCAL_ROLE:
            if pattern.match(local):
                subrole = role
                break
        for pattern, role in _OPENING_ROLE:
            if pattern.search(event.raw_text[:80]):
                subrole = role
                break
        if event.kind is EventKind.SYSTEM:
            subrole = "brand_autoreply"
    elif party is PartyRole.CREATOR:
        subrole = "creator"
    elif party is PartyRole.MANAGER:
        subrole = "manager"
    elif party is PartyRole.SYSTEM:
        subrole = "system"

    return SourceProfile(
        event_id=event.id,
        party=party,
        subrole=subrole,
        channel=channel,
        contract_state=contract_state,
        address=address,
    )
