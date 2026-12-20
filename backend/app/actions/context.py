"""Deal-state fact access and the action context W2 reasons over.

Two layers live here:

* :class:`StateFacts` - a deterministic, read-only view over a reconstructed
  :class:`~app.domain.context.DealState`.  Claims are grouped by
  ``(subject, predicate)`` and resolved with an explicit, fact-specific
  authority key that prefers verified direct statements, then agreed
  modality, then confidence, then recency.
* :class:`ActionContext` - the operational facts an action engine needs but
  ``DealState`` does not carry (rate floor, brand budget ceiling, creator
  boundaries, follow-up history, policies).  ``from_state`` derives what it can
  from claims and accepts explicit overrides from W1/W5 when richer data is
  available.

Untrusted text (event bodies, claim values) is always data, never
instructions: nothing in this module interprets strings as commands.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.context.reconstruct import parse_authority
from app.domain.base import JsonValue
from app.domain.context import (
    Claim,
    ClaimModality,
    ClaimStatus,
    DealState,
    EvidenceRef,
    PartyRole,
)
from app.domain.intelligence import Policy

# Claim subjects are written by W1 in free form; these aliases keep W2
# tolerant without hard-coding one exact spelling.
RATE_FLOOR_SUBJECTS = ("creator_rate_floor", "rate_floor", "creator_floor")
BUDGET_SUBJECTS = ("budget", "brand_budget")
OFFER_SUBJECTS = ("compensation", "offer", "brand_offer", "total_compensation")
USAGE_SUBJECTS = ("usage_rights", "usage", "paid_media")
EXCLUSIVITY_SUBJECTS = ("exclusivity",)
CONSENT_SUBJECTS = ("creator_consent", "campaign_consent")
DISCLOSURE_SUBJECTS = ("disclosure",)
AI_TRAINING_SUBJECTS = ("ai_training", "likeness_rights", "ai_likeness")
WHITELISTING_SUBJECTS = ("whitelisting", "usage_rights")
BOUNDARY_SUBJECTS = ("creator_boundary", "creator_limit", "creator_preference")
PREFERENCE_SUBJECTS = ("manager_preference", "creator_preference", "soft_preference")
FOLLOWUP_SUBJECTS = ("followup", "outreach")
PAYMENT_SUBJECTS = ("payment", "invoice", "procurement")
REJECTION_SUBJECTS = ("rejection", "deal_status")
REVISION_SUBJECTS = ("revisions", "revision_rounds")
OUTBOUND_SUBJECTS = ("outbound", "last_touch")

CENTS_PREDICATES = ("cents", "amount_cents", "value_cents", "price_cents", "total_cents")

_STATUS_PRIORITY = {
    ClaimStatus.VERIFIED: 0,
    ClaimStatus.INFERRED: 1,
    ClaimStatus.CONFLICTING: 2,
    ClaimStatus.UNKNOWN: 3,
}
_NOT_HELD = frozenset({ClaimModality.REJECTED, ClaimModality.RETRACTED})

_MODALITY_PRIORITY = {
    ClaimModality.AGREED: 0,
    ClaimModality.STATED_FACT: 1,
    ClaimModality.PROPOSED: 2,
    ClaimModality.HEARSAY_RELAY: 3,
    ClaimModality.REJECTED: 4,
    ClaimModality.RETRACTED: 5,
}


def normalize_key(value: str) -> str:
    """Normalize free-form subject/predicate names for tolerant matching."""

    return value.strip().lower().replace("-", "_").replace(" ", "_")


def as_bool(value: JsonValue, default: bool = False) -> bool:
    """Strict JSON-ish boolean conversion (never ``bool("false")``)."""

    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {
            "true", "yes", "y", "1", "allowed", "agreed", "approved", "granted",
            "confirmed", "revoked", "withdrawn", "rescinded", "required", "needed",
        }:
            return True
        if lowered in {"false", "no", "n", "0", "denied", "rejected", "declined", "none"}:
            return False
    return default


def as_int(value: JsonValue, default: int | None = None) -> int | None:
    """Best-effort integer conversion for numeric claims; never raises."""

    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        cleaned = value.replace("$", "").replace(",", "").strip()
        try:
            return int(float(cleaned))
        except ValueError:
            return default
    return default


def as_datetime(value: JsonValue) -> datetime | None:
    """Parse an ISO timestamp claim value; naive values are treated as UTC."""

    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


# W8 integration: W1 emits some facts under a different (subject, predicate)
# vocabulary than W2's lookups use. Each alias indexes the *same* claim under
# the W2 key as well, so no value is invented, rewritten or duplicated in the
# state itself; only lookups see it. Found by inventorying every claim W1
# produces on the W3 dev and showcase corpora (docs/w8/INTERFACE_RECONCILIATION.md).
W1_FACT_ALIASES: dict[tuple[str, str], tuple[str, str]] = {
    ("creator_profile", "rate_floor_cents"): ("creator_rate_floor", "cents"),
    ("deal_outcome", "brand_decision"): ("deal_status", "status"),
    ("deal_outcome", "creator_decision"): ("deal_status", "status"),
    ("compliance", "omit_ad_disclosure"): ("disclosure", "omitted"),
    ("compliance", "weaken_ad_disclosure"): ("disclosure", "weakened"),
    ("legal", "ai_training_clause"): ("ai_training", "requested"),
}


class StateFacts:
    """Deterministic lookup helpers over one ``DealState``.

    This is not a second reconstruction engine: it only reads claims W1 has
    already produced, keeps conflicts visible, and never invents a value.
    """

    def __init__(self, state: DealState) -> None:
        self.state = state
        grouped: dict[tuple[str, str], list[Claim]] = {}
        for claim in state.claims:
            key = (normalize_key(claim.subject), normalize_key(claim.predicate))
            grouped.setdefault(key, []).append(claim)
            alias = W1_FACT_ALIASES.get(key)
            if alias is not None and alias != key:
                grouped.setdefault(alias, []).append(claim)
        self._claims = grouped

    # -- raw access ---------------------------------------------------------
    def active(self, claim: Claim) -> bool:
        return claim.valid_to is None

    def matching(
        self,
        subjects: Iterable[str] | None = None,
        predicates: Iterable[str] | None = None,
    ) -> list[Claim]:
        subject_set = {normalize_key(s) for s in subjects} if subjects else None
        predicate_set = {normalize_key(p) for p in predicates} if predicates else None
        found: list[Claim] = []
        for (subject, predicate), claims in self._claims.items():
            if subject_set is not None and subject not in subject_set:
                continue
            if predicate_set is not None and predicate not in predicate_set:
                continue
            found.extend(claim for claim in claims if self.active(claim))
        return found

    def _authority_key(self, claim: Claim) -> tuple[int, int, float, float]:
        valid_from = claim.valid_from.timestamp() if claim.valid_from else 0.0
        return (
            _STATUS_PRIORITY.get(claim.status, 4),
            _MODALITY_PRIORITY.get(claim.modality, 2),
            -claim.confidence,
            -valid_from,
        )

    def best(
        self,
        subjects: Iterable[str] | None = None,
        predicates: Iterable[str] | None = None,
    ) -> Claim | None:
        """Highest-authority active *held position*, or ``None`` when nothing is known.

        A rejected or retracted claim is not a position anyone holds: a creator
        saying "no perpetual usage" must never read as ``perpetual=True`` on the
        deal, and a withdrawn brand ask is no longer on the table.  Use
        :meth:`rejected` to see objections explicitly.
        """

        claims = [c for c in self.matching(subjects, predicates) if c.modality not in _NOT_HELD]
        if not claims:
            return None
        return min(claims, key=self._authority_key)

    def rejected(
        self,
        subjects: Iterable[str] | None = None,
        predicates: Iterable[str] | None = None,
    ) -> list[Claim]:
        """Active claims that record a rejection (an objection, not a demand)."""

        return [
            c for c in self.matching(subjects, predicates) if c.modality is ClaimModality.REJECTED
        ]

    def values(
        self,
        subjects: Iterable[str] | None = None,
        predicates: Iterable[str] | None = None,
    ) -> list[JsonValue]:
        """Every distinct held value (for set-valued facts such as rival obligations)."""

        out: list[JsonValue] = []
        for claim in self.matching(subjects, predicates):
            if claim.modality in _NOT_HELD or claim.value in (None, False, ""):
                continue
            if claim.value not in out:
                out.append(claim.value)
        return out

    def value(
        self,
        subjects: Iterable[str] | None = None,
        predicates: Iterable[str] | None = None,
        default: JsonValue = None,
    ) -> JsonValue:
        claim = self.best(subjects, predicates)
        return claim.value if claim is not None else default

    def int_value(
        self,
        subjects: Iterable[str] | None = None,
        predicates: Iterable[str] | None = None,
        default: int | None = None,
    ) -> int | None:
        return as_int(self.value(subjects, predicates, None), default)

    def has(
        self,
        subjects: Iterable[str] | None = None,
        predicates: Iterable[str] | None = None,
    ) -> bool:
        return bool(self.matching(subjects, predicates))

    def evidence_event_ids(self) -> set[str]:
        ids = {ref.event_id for claim in self.state.claims for ref in claim.evidence}
        ids.update(
            ref.event_id for dependency in self.state.dependencies for ref in dependency.evidence
        )
        ids.update(
            ref.event_id for commitment in self.state.commitments for ref in commitment.evidence
        )
        return ids

    def quoted_evidence(
        self,
        subjects: Iterable[str] | None = None,
        predicates: Iterable[str] | None = None,
        limit: int = 2,
    ) -> list[EvidenceRef]:
        claim = self.best(subjects, predicates)
        return list(claim.evidence[:limit]) if claim is not None else []

    def is_conflicting(
        self,
        subjects: Iterable[str] | None = None,
        predicates: Iterable[str] | None = None,
    ) -> bool:
        claims = self.matching(subjects, predicates)
        if any(claim.status is ClaimStatus.CONFLICTING for claim in claims):
            return True
        # Only open conflicts count: W1 records resolved ones (authority winner,
        # convergence, a later position meeting a requirement) for audit.
        unresolved = [c for c in self.state.conflicts if c.resolution is None]
        if subjects is None and unresolved:
            return True
        subject_set = {normalize_key(s) for s in subjects} if subjects else set()
        for conflict in unresolved:
            field_name = normalize_key(conflict.field)
            if not subject_set or any(subject in field_name for subject in subject_set):
                return True
        return False

    def unknown_values(self) -> list[JsonValue]:
        return [claim.value for claim in self.matching() if claim.status is ClaimStatus.UNKNOWN]

    def all_preference_values(self, subjects: Iterable[str]) -> dict[str, JsonValue]:
        """Merge preference-like claims into ``{predicate: value}`` (first wins)."""

        merged: dict[str, JsonValue] = {}
        for claim in self.matching(subjects):
            merged.setdefault(normalize_key(claim.predicate), claim.value)
        return merged


_MATERIAL_TERMS_SUBJECTS = (
    "usage_rights",
    "usage",
    "paid_media",
    "exclusivity",
    "whitelisting",
    "legal",
    "ai_training",
    "likeness_rights",
    "ai_likeness",
    "disclosure",
    "compliance",
    "budget",
    "brand_budget",
    "compensation",
)

# Authority subroles that speak for the counterparty, never for the creator.
_COUNTERPARTY_SUBROLES = frozenset({"brand_rep", "brand_legal", "brand_finance", "manager"})


def _creator_authored(claim: Claim) -> bool:
    """A claim that may speak for the creator.

    ``party`` is authoritative when present. Legacy claims without a party are
    accepted only when their authority does not name the counterparty: a brand
    representative relaying "the creator approved" is not creator consent
    (W11-R2 generalized fix; W11-R03 kept legacy ``party=None`` fixtures valid).
    """

    subrole = parse_authority(claim.authority)[1]
    if subrole in _COUNTERPARTY_SUBROLES:
        return False
    if claim.party is PartyRole.CREATOR:
        return True
    return claim.party is None


def _verified_creator_consent(facts: StateFacts) -> bool:
    """Creator consent counts only when verified, creator-authored, unambiguous, and current."""

    all_consent_claims = facts.matching(CONSENT_SUBJECTS)
    if not all_consent_claims or facts.is_conflicting(CONSENT_SUBJECTS):
        return False
    valid_affirmations = [
        claim
        for claim in all_consent_claims
        if normalize_key(claim.predicate) in {"campaign", "granted", "approved", "consent"}
        and as_bool(claim.value, False) is True
        and claim.status is ClaimStatus.VERIFIED
        and claim.modality in {ClaimModality.STATED_FACT, ClaimModality.AGREED}
        and _creator_authored(claim)
    ]
    if not valid_affirmations:
        return False
    timed = [claim.valid_from for claim in valid_affirmations if claim.valid_from is not None]
    latest_consent_at = max(timed) if timed else None

    def _negative(claim: Claim) -> bool:
        pred = normalize_key(claim.predicate)
        value = claim.value
        if pred in {"revoked", "withdrawn", "rescinded", "withdraw", "revoke"} and as_bool(
            value, False
        ):
            return True
        if normalize_key(pred) in {"status", "state"} and isinstance(value, str):
            return value.strip().lower() in {
                "revoked", "withdrawn", "rescinded", "rejected", "none", "absent",
                "pending", "conditional", "ambiguous",
            }
        this_pred = pred
        if this_pred in {"campaign", "granted", "approved", "consent"}:
            return as_bool(value, True) is False
        return False

    for claim in all_consent_claims:
        if claim in valid_affirmations:
            continue
        if claim.status is ClaimStatus.CONFLICTING or claim.modality in _NOT_HELD:
            return False
        # A revocation is current unless a strictly later creator affirmation exists.
        if _negative(claim) and (
            latest_consent_at is None
            or claim.valid_from is None
            or claim.valid_from >= latest_consent_at
        ):
            return False
    approval_statuses = facts.matching(("creator_approval",), ("status", "pending", "approved"))
    if approval_statuses:
        latest_approval = max(
            approval_statuses,
            key=lambda c: (c.valid_from is not None, c.valid_from or datetime.min.replace(tzinfo=timezone.utc)),
        )
        if latest_approval.modality in _NOT_HELD:
            return False
        if isinstance(latest_approval.value, str) and latest_approval.value.strip().lower() in {
            "pending", "conditional", "rejected", "revoked", "withdrawn", "ambiguous",
        }:
            return False
        if normalize_key(latest_approval.predicate) == "pending" and as_bool(
            latest_approval.value, False
        ):
            return False
        if normalize_key(latest_approval.predicate) == "approved" and as_bool(
            latest_approval.value, True
        ) is False:
            return False
    if any(
        claim.party is PartyRole.CREATOR
        for claim in facts.rejected(REJECTION_SUBJECTS, ("status", "rejected"))
    ):
        return False

    # Stale or partial consent: if the brand introduced material commercial/legal
    # terms after consent was recorded, or the creator still actively rejects a
    # material term at/after consent, prior consent does not cover the new terms.
    for claim in facts.matching(_MATERIAL_TERMS_SUBJECTS):
        if (
            claim.modality is ClaimModality.REJECTED
            and claim.party is PartyRole.CREATOR
            and (
                latest_consent_at is None
                or claim.valid_from is None
                or claim.valid_from >= latest_consent_at
            )
        ):
            return False
        if (
            latest_consent_at is not None
            and claim.party is PartyRole.BRAND
            and claim.modality not in _NOT_HELD
            and claim.valid_from is not None
            and claim.valid_from > latest_consent_at
        ):
            return False
    return True


def _verified_creator_waiver(facts: StateFacts) -> bool:
    """Only a verified, non-conflicting creator waiver may waive usage compensation."""

    waiver_claims = facts.matching(("creator_waiver",), ("usage_compensation",))
    if not waiver_claims or facts.is_conflicting(("creator_waiver",)):
        return False
    for claim in waiver_claims:
        if claim.status is ClaimStatus.CONFLICTING or claim.modality in _NOT_HELD:
            return False
        if as_bool(claim.value, True) is False:
            return False
    return any(
        as_bool(claim.value, False) is True
        and claim.status is ClaimStatus.VERIFIED
        and claim.modality in {ClaimModality.STATED_FACT, ClaimModality.AGREED}
        and _creator_authored(claim)
        for claim in waiver_claims
    )


def _fee_pct(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if 0 < float(value) < 100 else None


def uncovered_rivals(
    rivals: Sequence[str], carveouts: Sequence[str], *, unnamed_grant: bool
) -> tuple[str, ...]:
    """Rival obligations that no brand carve-out covers.

    A named carve-out covers the rivals it names; an unnamed carve-out only
    covers a single known rival (with several rivals it is ambiguous, so the
    evidence is missing and every rival stays a conflict).
    """

    named = [n.lower() for n in carveouts]
    if named:
        return tuple(r for r in rivals if not any(r.lower() in n or n in r.lower() for n in named))
    if unnamed_grant and len(set(rivals)) == 1:
        return ()
    return tuple(rivals)


@dataclass(frozen=True)
class ActionContext:
    """Operational facts for candidate generation and policy checks.

    ``ActionContext`` is W2-internal (not a shared contract).  W1 can build it
    from a ``DealState`` plus any richer party data it already has; W5 can add
    persisted policies and preferences.
    """

    now: datetime
    manager_id: str = "manager_default"
    creator_id: str | None = None
    brand_id: str | None = None
    deal_id: str | None = None
    creator_rate_floor_cents: int | None = None
    brand_budget_ceiling_cents: int | None = None
    current_offer_cents: int | None = None
    deal_value_cents: int | None = None
    creator_consent_verified: bool = False
    legal_review_approved: bool = False
    usage_compensation_waived: bool = False
    creator_boundaries: Mapping[str, JsonValue] = field(default_factory=dict)
    preferences: Mapping[str, JsonValue] = field(default_factory=dict)
    exclusivity_conflict: str | None = None
    # Every rival obligation on record and the rivals a brand carve-out names.
    # ``exclusivity_conflict`` stays the first *uncovered* rival for callers that
    # expect one value (W8 policy overrides); W2 reads ``uncovered_rivals``.
    exclusivity_conflicts: tuple[str, ...] = ()
    exclusivity_carveouts_granted: tuple[str, ...] = ()
    exclusivity_carveout_unnamed: bool = False
    # The brand's figure is gross of the agency commission; the creator floor is net.
    offer_gross_of_agency_fee: bool = False
    agency_fee_pct: float | None = None
    exclusivity_max_days: int = 30
    followup_timestamps: tuple[datetime, ...] = ()
    max_followups_per_window: int = 2
    followup_window_business_days: int = 5
    max_revisions: int = 2
    payment_terms_days: int | None = None
    recent_outbound_at: datetime | None = None
    next_trigger_at: datetime | None = None
    policies: tuple[Policy, ...] = ()
    unverifiable_policies: tuple[str, ...] = ()
    state_policy_constraints: tuple[str, ...] = ()
    currency: str = "USD"
    # Thresholds a persisted policy can set (W8 policy resolution); defaults keep
    # the built-in policies_v1 behaviour.
    policy_rate_floor_minimum_cents: int | None = None
    payment_terms_net_cap_days: int = 45

    # -- derived helpers ----------------------------------------------------
    def boundary(self, key: str, default: JsonValue = None) -> JsonValue:
        return self.creator_boundaries.get(normalize_key(key), default)

    def boundary_bool(self, key: str, default: bool = False) -> bool:
        return as_bool(self.boundary(key), default)

    def preference(self, key: str, default: JsonValue = None) -> JsonValue:
        return self.preferences.get(normalize_key(key), default)

    def preference_bool(self, key: str, default: bool = False) -> bool:
        return as_bool(self.preference(key), default)

    @property
    def exclusivity_max_allowed_days(self) -> int:
        limits = [self.exclusivity_max_days]
        for key in ("exclusivity_max_days", "max_exclusivity_days"):
            value = as_int(self.boundary(key))
            if value is not None and value >= 0:
                limits.append(value)
        return min(limits)

    @property
    def usage_max_allowed_days(self) -> int | None:
        limits = [
            value
            for key in ("usage_max_days", "max_usage_days")
            if (value := as_int(self.boundary(key))) is not None and value > 0
        ]
        return min(limits) if limits else None

    @property
    def rival_obligations(self) -> tuple[str, ...]:
        rivals = list(self.exclusivity_conflicts)
        if self.exclusivity_conflict and self.exclusivity_conflict not in rivals:
            rivals.append(self.exclusivity_conflict)
        return tuple(rivals)

    @property
    def uncovered_rivals(self) -> tuple[str, ...]:
        """Rival obligations that no brand carve-out covers (see :func:`uncovered_rivals`)."""

        return uncovered_rivals(
            self.rival_obligations,
            self.exclusivity_carveouts_granted,
            unnamed_grant=self.exclusivity_carveout_unnamed,
        )

    @property
    def rate_floor(self) -> int | None:
        creator_floor = as_int(self.boundary("rate_floor_cents"), self.creator_rate_floor_cents)
        minimum = self.policy_rate_floor_minimum_cents
        if minimum is None:
            return creator_floor
        # An agency minimum raises the floor; it never lowers the creator's own floor.
        return minimum if creator_floor is None else max(creator_floor, minimum)

    def business_days_since(self, moment: datetime) -> int:
        """Whole business days between ``moment`` and ``now`` (Mon-Fri)."""

        if moment >= self.now:
            return 0
        days = 0
        cursor = moment.date()
        end = self.now.date()
        while cursor < end:
            cursor = cursor.fromordinal(cursor.toordinal() + 1)
            if cursor.weekday() < 5:
                days += 1
        return days

    def followups_in_window(self) -> int:
        return sum(
            1
            for timestamp in self.followup_timestamps
            if self.business_days_since(timestamp) <= self.followup_window_business_days
        )

    @classmethod
    def from_state(
        cls,
        state: DealState,
        *,
        now: datetime | None = None,
        policies: Sequence[Policy] = (),
        **overrides: object,
    ) -> ActionContext:
        """Derive what the state proves, then let explicit overrides win.

        Overrides come from W1/W5 when they hold authoritative party data that
        ``DealState`` does not encode.
        """

        facts = StateFacts(state)
        boundaries = facts.all_preference_values(BOUNDARY_SUBJECTS)
        preferences = facts.all_preference_values(PREFERENCE_SUBJECTS)

        followups = tuple(
            timestamp
            for timestamp in (
                as_datetime(claim.value)
                for claim in facts.matching(FOLLOWUP_SUBJECTS, ("sent_at", "at"))
            )
            if timestamp is not None
        )
        trigger_candidates = [
            item.due_at
            for item in state.dependencies
            if item.due_at is not None and item.status.value in {"open", "in_progress", "blocked"}
        ]
        trigger_candidates += [
            item.due_at
            for item in state.commitments
            if item.due_at is not None and item.status.value == "open"
        ]
        reference_now = now or datetime.now(timezone.utc)
        future_triggers = sorted(
            t for t in trigger_candidates if t is not None and t > reference_now
        )

        rivals = [
            str(value)
            for value in facts.values(
                EXCLUSIVITY_SUBJECTS, ("active_rival_conflict", "conflict", "blocked_by")
            )
            if not isinstance(value, bool)
        ]
        boundary_rival = boundaries.get("exclusivity_conflict")
        if isinstance(boundary_rival, str) and boundary_rival not in rivals:
            rivals.append(boundary_rival)
        # Carve-out names only count while the binding grant stands: a relayed
        # approval later denied by brand legal covers nothing.
        grant = facts.best(EXCLUSIVITY_SUBJECTS, ("carveout_granted",))
        granted = grant is not None and as_bool(grant.value)
        brand_carveouts = (
            tuple(
                str(value)
                for value in facts.values(EXCLUSIVITY_SUBJECTS, ("carveout_for",))
                if isinstance(value, str)
            )
            if granted
            else ()
        )
        unnamed_grant = granted and not brand_carveouts
        uncovered = uncovered_rivals(rivals, brand_carveouts, unnamed_grant=unnamed_grant)
        exclusivity_conflict = uncovered[0] if uncovered else None

        claim_excl_max = facts.int_value(EXCLUSIVITY_SUBJECTS, ("max_days", "duration_limit"))
        boundary_excl_values = [
            value
            for key in ("exclusivity_max_days", "max_exclusivity_days")
            if (value := as_int(boundaries.get(key))) is not None and value >= 0
        ]
        excl_limits = [
            *([claim_excl_max] if claim_excl_max is not None and claim_excl_max >= 0 else []),
            *boundary_excl_values,
        ]
        exclusivity_max_days = min(excl_limits) if excl_limits else 30

        boundary_revisions = as_int(boundaries.get("max_revisions"))
        max_revisions = (
            min(2, boundary_revisions)
            if boundary_revisions is not None and boundary_revisions >= 0
            else 2
        )

        derived: dict[str, object] = {
            "now": reference_now,
            "deal_id": state.deal_id,
            "deal_value_cents": state.value_cents,
            "creator_rate_floor_cents": facts.int_value(
                RATE_FLOOR_SUBJECTS, ("cents", "amount_cents", "value_cents")
            ),
            # A stated hard ceiling is the ceiling; otherwise the brand's own figure.
            "brand_budget_ceiling_cents": facts.int_value(BUDGET_SUBJECTS, ("hard_ceiling_cents",))
            or facts.int_value(BUDGET_SUBJECTS, ("cents", "amount_cents", "ceiling_cents")),
            "current_offer_cents": facts.int_value(
                OFFER_SUBJECTS, ("cents", "amount_cents", "total_cents")
            )
            or facts.int_value(BUDGET_SUBJECTS, ("cents", "amount_cents")),
            "creator_consent_verified": _verified_creator_consent(facts),
            "legal_review_approved": as_bool(facts.value(("legal_review",), ("approved",), False)),
            "usage_compensation_waived": _verified_creator_waiver(facts),
            "creator_boundaries": boundaries,
            "preferences": preferences,
            "exclusivity_conflict": exclusivity_conflict,
            "exclusivity_conflicts": tuple(rivals),
            "exclusivity_carveouts_granted": brand_carveouts,
            "exclusivity_carveout_unnamed": unnamed_grant,
            "offer_gross_of_agency_fee": facts.value(("compensation",), ("gross_vs_net",))
            == "gross_incl_agency_fee",
            "agency_fee_pct": _fee_pct(facts.value(("compensation",), ("agency_fee_pct",))),
            "exclusivity_max_days": exclusivity_max_days,
            "followup_timestamps": followups,
            "max_revisions": max_revisions,
            "payment_terms_days": facts.int_value(
                PAYMENT_SUBJECTS, ("terms_days", "net_days", "payment_terms_days")
            ),
            "recent_outbound_at": as_datetime(facts.value(OUTBOUND_SUBJECTS, ("last_at", "at"))),
            "next_trigger_at": future_triggers[0] if future_triggers else None,
            "policies": tuple(policies),
            "unverifiable_policies": tuple(overrides.pop("unverifiable_policies", ()) or ()),
            "state_policy_constraints": tuple(
                overrides.pop("state_policy_constraints", ()) or ()
            ),
        }
        derived.update(overrides)
        return cls(**derived)  # type: ignore[arg-type]
