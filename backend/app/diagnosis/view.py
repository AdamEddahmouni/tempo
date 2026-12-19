"""Read-only query helpers over a contract ``DealState``.

Diagnosis works from ``DealState`` alone (the engine protocol passes only the
state), so anything W5 persists and reloads diagnoses identically.
"""

from __future__ import annotations

from datetime import date, datetime

from app.context import compat
from app.context.reconstruct import parse_authority, parse_channel, side_of
from app.context.text import add_business_days
from app.domain.context import Claim, ClaimConflict, ClaimStatus, DealState, EvidenceRef

LEVEL_RANK = {
    "none": 0,
    "hearsay": 1,
    "secondary": 2,
    "governing": 3,
    "executed": 4,
    "record": 3,
    "unknown": 1,
}


class StateView:
    def __init__(self, state: DealState) -> None:
        self.state = state
        self.as_of: datetime = state.reconstructed_at
        self.all_claims = list(state.claims)
        self.claims = [c for c in state.claims if c.valid_to is None]
        self.by_id = {c.id: c for c in state.claims}
        self.unresolved = [k for k in state.conflicts if k.resolution is None]

    # ----------------------------------------------------------- claim access
    @staticmethod
    def modality(claim: Claim) -> str | None:
        return compat.claim_modality(claim)

    @staticmethod
    def party(claim: Claim) -> str | None:
        return compat.claim_party(claim)

    @staticmethod
    def level(claim: Claim) -> str:
        return parse_authority(claim.authority)[0]

    @staticmethod
    def subrole(claim: Claim) -> str:
        return parse_authority(claim.authority)[1]

    @staticmethod
    def channel(claim: Claim) -> str:
        return parse_channel(claim.authority)

    def pref_claim(self, key: str) -> Claim | None:
        return self.latest("creator_preference", key)

    def rank(self, claim: Claim) -> int:
        return LEVEL_RANK.get(self.level(claim), 1)

    def find(
        self,
        subject: str,
        predicate: str | None = None,
        *,
        party: str | None = None,
        side: str | None = None,
        modality: str | tuple[str, ...] | None = None,
        include_closed: bool = False,
    ) -> list[Claim]:
        pool = self.all_claims if include_closed else self.claims
        mods = (modality,) if isinstance(modality, str) else modality
        out = []
        for c in pool:
            if c.subject != subject or (predicate is not None and c.predicate != predicate):
                continue
            p = self.party(c)
            if party is not None and p != party:
                continue
            if side is not None and side_of(p) != side:
                continue
            if mods is not None and self.modality(c) not in mods:
                continue
            out.append(c)
        return out

    def latest(self, subject: str, predicate: str | None = None, **kw) -> Claim | None:
        found = self.find(subject, predicate, **kw)
        if not found:
            return None
        return max(found, key=lambda c: (c.valid_from or self.as_of, self.all_claims.index(c)))

    def pref(self, key: str):
        c = self.latest("creator_preference", key)
        return c.value if c is not None else None

    def rate_floor(self) -> int | None:
        c = self.latest("creator_profile", "rate_floor_cents")
        return c.value if c is not None and isinstance(c.value, int) else None

    def direct(self, claim: Claim) -> bool:
        return (
            self.modality(claim) != "hearsay_relay"
            and self.rank(claim) >= 2
            and claim.status
            in (
                ClaimStatus.VERIFIED,
                ClaimStatus.CONFLICTING,
            )
        )

    # ----------------------------------------------------------- conflicts
    def conflicts(self, prefix: str, *, intra_brand: bool | None = None) -> list[ClaimConflict]:
        out = []
        for k in self.unresolved:
            if not k.field.startswith(prefix):
                continue
            is_intra = k.summary.startswith("brand sources disagree")
            if intra_brand is not None and is_intra != intra_brand:
                continue
            out.append(k)
        return out

    def conflict_claims(self, conflicts: list[ClaimConflict]) -> list[Claim]:
        seen: list[Claim] = []
        for k in conflicts:
            for cid in k.claim_ids:
                c = self.by_id.get(cid)
                if c is not None and c not in seen:
                    seen.append(c)
        return seen

    # ----------------------------------------------------------- dates
    def iso_date(self, value) -> date | None:
        if not isinstance(value, str):
            return None
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None

    def brand_agreed_since(self, claim: Claim) -> bool:
        """A brand-side agreement recorded at or after ``claim`` was asserted.

        Used to tell an administrative step the counterparty is executing
        (e.g. countersignature after formal approval) from a genuine hold.
        """

        since = claim.valid_from or self.as_of
        return any(
            self.party(c) == "brand"
            and self.modality(c) == "agreed"
            and (c.valid_from or self.as_of) >= since
            for c in self.claims
        )

    def administrative_signing_wait(self) -> bool:
        """The brand has approved the terms and only execution/countersignature remains."""

        return any(
            c.value is True
            and self.modality(c) not in ("rejected", "retracted", "hearsay_relay")
            and self.brand_agreed_since(c)
            for c in self.find("contract", "execution_pending", party="brand")
        )

    def future_commitments(self) -> list[Claim]:
        """Committed reply / reconnect dates that have not yet passed."""
        out = []
        for subject, predicate in (
            ("sla", "expected_reply_date"),
            ("schedule", "next_trigger_date"),
        ):
            for c in self.find(subject, predicate):
                d = self.iso_date(c.value)
                if d is not None and d >= self.as_of.date():
                    out.append(c)
        # A stated review SLA ("5 business days") is a committed window that runs
        # from the message that stated it.
        for subject, predicate in (("sla", "business_days"), ("approval", "sla_business_days")):
            for c in self.find(subject, predicate):
                if not isinstance(c.value, int) or c.valid_from is None or c.value <= 0:
                    continue
                due = add_business_days(c.valid_from.date(), c.value)
                if due >= self.as_of.date():
                    out.append(c)
        return out

    @staticmethod
    def evidence(claims: list[Claim], limit: int = 4) -> list[EvidenceRef]:
        refs: list[EvidenceRef] = []
        seen: set[tuple[str, str]] = set()
        for c in claims:
            for ref in c.evidence[:1]:
                key = (ref.event_id, ref.quote)
                if key in seen:
                    continue
                seen.add(key)
                refs.append(ref)
            if len(refs) >= limit:
                break
        return refs
