"""Deterministic blocker rules over a ``StateView``.

Each rule emits ``Signal`` objects: a blocker code, a strength weight, the
claims that justify it and a human-readable reason. Rules never read raw event
text - only verified, authority-weighted claims - so an injected instruction or
an unsupported LLM guess cannot create a blocker.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.diagnosis.view import StateView
from app.domain.context import Claim

STRONG, MEDIUM, WEAK = 1.0, 0.85, 0.65

EXPLICIT_REJECTION = "explicit_rejection"
USAGE = "terms_usage_rights"
EXCL = "terms_exclusivity"
COMP = "terms_compensation"
LEGAL = "contract_legal"
BUDGET = "budget_mismatch"
PAYMENT = "payment_issue"
SCHED = "scheduling_deadline"
APPROVAL = "internal_approval"
MISSING = "missing_information"
SILENCE = "communication_silence"
CONFLICT = (
    "conflicting_information"  # refined W0 contracts only; dropped (kept in notes) on v1 contracts
)


@dataclass
class Signal:
    code: str
    weight: float
    claims: list[Claim]
    reason: str
    tag: str
    sub_code: str | None = None
    pref_violation: bool = False
    derived_from: str | None = None  # set when a signal is a downstream effect of another blocker


@dataclass
class RuleContext:
    view: StateView
    signals: list[Signal] = field(default_factory=list)

    def add(
        self, code: str, weight: float, claims: list[Claim], reason: str, tag: str, **kw
    ) -> None:
        claims = [c for c in claims if c is not None]
        if not claims:
            return
        self.signals.append(Signal(code, weight, claims, reason, tag, **kw))


def _brand_live(v: StateView, subject: str, predicate: str) -> Claim | None:
    """Latest brand position on a term that is still on the table (not retracted/rejected)."""
    return v.latest(
        subject, predicate, party="brand", modality=("proposed", "agreed", "stated_fact")
    )


# ---------------------------------------------------------------- terminal
def rule_rejection(ctx: RuleContext) -> None:
    v = ctx.view
    for c in v.find("deal_outcome", modality="rejected"):
        if v.rank(c) >= 3:
            who = "brand" if c.predicate == "brand_decision" else "creator"
            ctx.add(
                EXPLICIT_REJECTION,
                STRONG,
                [c],
                f"the {who} explicitly declined the deal",
                f"{who}_declined",
            )


# ---------------------------------------------------------------- usage rights
def rule_usage(ctx: RuleContext) -> None:
    v = ctx.view
    cross = v.conflicts("usage_rights", intra_brand=False)
    if cross:
        ctx.add(
            USAGE,
            STRONG,
            v.conflict_claims(cross),
            "brand and creator side hold incompatible usage-rights positions: "
            + "; ".join(k.summary for k in cross[:2]),
            "usage_conflict",
            sub_code="usage_scope",
        )
    perpetual = _brand_live(v, "usage_rights", "perpetual")
    if perpetual is not None and perpetual.value is True:
        rejected = v.find("usage_rights", "perpetual", side="talent", modality="rejected")
        max_days = v.pref("max_usage_days")
        if rejected or max_days is not None:
            ctx.add(
                USAGE,
                STRONG,
                [perpetual, *rejected, v.pref_claim("max_usage_days")],
                "brand asks for perpetual usage"
                + (" which the creator side rejected" if rejected else "")
                + (
                    f"; creator profile caps usage at {max_days} days"
                    if max_days is not None
                    else ""
                ),
                "perpetual_vs_creator",
                sub_code="perpetual_usage",
                pref_violation=max_days is not None,
            )
    objections = v.find("usage_rights", "objection", side="talent")
    brand_usage = [
        c
        for c in v.find("usage_rights", party="brand") + v.find("whitelisting", party="brand")
        if v.modality(c) in ("proposed", "agreed", "stated_fact")
    ]
    if objections and brand_usage:
        ctx.add(
            USAGE,
            STRONG,
            [*brand_usage[-2:], *objections],
            "creator side objects to the brand's usage/whitelisting terms",
            "usage_objection",
            sub_code="usage_scope",
        )
    duration = _brand_live(v, "usage_rights", "duration_days")
    max_days = v.pref("max_usage_days")
    if (
        duration is not None
        and isinstance(duration.value, int)
        and isinstance(max_days, int)
        and duration.value > max_days
    ):
        ctx.add(
            USAGE,
            MEDIUM,
            [duration, v.pref_claim("max_usage_days")],
            f"brand usage term of {duration.value} days exceeds the creator's {max_days}-day maximum",
            "usage_over_pref",
            sub_code="usage_duration",
            pref_violation=True,
        )
    option_days = _brand_live(v, "usage_rights", "offer_option_days")
    if (
        option_days is not None
        and isinstance(option_days.value, int)
        and isinstance(max_days, int)
        and option_days.value > max_days
    ):
        ctx.add(
            USAGE,
            MEDIUM,
            [option_days, v.pref_claim("max_usage_days")],
            f"one brand-offered usage window ({option_days.value} days) exceeds the creator's {max_days}-day maximum",
            "usage_option_over_pref",
            sub_code="usage_duration",
            pref_violation=True,
        )
    # A brand usage proposal with no recorded acceptance leaves scope/commercial
    # terms unconfirmed even when the creator did not use a formal objection word.
    proposed_usage = [c for c in brand_usage if v.modality(c) == "proposed"]
    agreed_usage = [
        c
        for c in v.find("usage_rights", party="brand") + v.find("usage_rights", side="talent")
        if v.modality(c) == "agreed"
    ]
    creator_pending = any(
        c.value in ("pending", "conditional")
        for c in v.find("creator_approval", "status")
    )
    if proposed_usage and not agreed_usage and not creator_pending:
        support = proposed_usage[-2:]
        if not any(v.direct(c) for c in support):
            # Written offer messages may mark the derived usage values inferred;
            # the brand's verified offer claim in that same message is direct evidence.
            offer_claim = v.latest(
                "budget", party="brand", modality=("proposed", "agreed", "stated_fact")
            )
            if offer_claim is not None:
                support = [*support, offer_claim]
        ctx.add(
            USAGE,
            MEDIUM,
            support,
            "brand usage-rights proposal is still open and not confirmed by the creator",
            "usage_open_proposal",
            sub_code="usage_confirmation_pending",
        )
    unpaid = _brand_live(v, "usage_rights", "compensation_cents")
    if unpaid is not None and unpaid.value == 0:
        pushback = v.find(
            "usage_rights", "compensation_cents", side="talent", modality="rejected"
        ) + v.find("usage_rights", "fee_ask_cents", side="talent")
        if pushback or v.pref("requires_paid_media_compensation") is True:
            ctx.add(
                USAGE,
                STRONG if pushback else MEDIUM,
                [unpaid, *pushback, v.pref_claim("requires_paid_media_compensation")],
                "paid usage requested without a usage fee"
                + (
                    "; creator side asks to be paid for usage"
                    if pushback
                    else "; creator requires paid-media compensation"
                ),
                "unpaid_usage",
                sub_code="usage_fee",
                pref_violation=not pushback,
            )
    for pred, sub, why in (
        ("raw_footage_included", "raw_footage", "brand wants raw footage included"),
        ("scope_extension", "scope_extension", "brand is extending the usage scope"),
        ("license_overrun", "license_overrun", "content is being used beyond the licensed term"),
        (
            "retail_display_unpriced",
            "unpriced_channel",
            "a new usage channel was added without a fee",
        ),
    ):
        c = _brand_live(v, "usage_rights", pred) or v.latest("usage_rights", pred)
        if c is not None and c.value not in (False, None):
            ctx.add(USAGE, MEDIUM, [c], why, f"usage_{pred}", sub_code=sub)
    for pred, why in (
        ("copy_edit_without_approval", "brand wants to edit whitelisted copy without approval"),
        ("access_level", "brand requests broad whitelisting/ad-account access"),
    ):
        c = _brand_live(v, "whitelisting", pred)
        if c is not None and c.value not in (False, None, "limited", "none"):
            ctx.add(USAGE, MEDIUM, [c], why, f"whitelisting_{pred}", sub_code="whitelisting")


# ---------------------------------------------------------------- exclusivity
def brand_excl_any(v: StateView) -> list[Claim]:
    return [
        c
        for c in v.find("exclusivity", party="brand")
        if c.predicate in ("duration_days", "category")
        and v.modality(c) in ("proposed", "agreed", "stated_fact")
    ]


def _uncovered_rivals(v: StateView, binding: Claim | None) -> list[Claim]:
    """Rival obligations no standing brand carve-out covers.

    Named carve-outs cover the rivals they name; an unnamed grant covers a
    single rival only (several rivals with an unnamed grant stay ambiguous).
    """

    rivals: list[Claim] = []
    for c in v.find("exclusivity", "active_rival_conflict"):
        if c.value not in (False, None, "") and all(r.value != c.value for r in rivals):
            rivals.append(c)
    if binding is None or binding.value is not True:
        return rivals
    named = [
        str(c.value).lower()
        for c in v.find("exclusivity", "carveout_for", party="brand")
        if isinstance(c.value, str)
    ]
    if not named:
        return [] if len(rivals) == 1 else rivals
    return [
        r
        for r in rivals
        if not any(str(r.value).lower() in n or n in str(r.value).lower() for n in named)
    ]


def rule_exclusivity(ctx: RuleContext) -> None:
    v = ctx.view
    carveouts = v.find("exclusivity", "carveout_granted", party="brand")
    binding = max(carveouts, key=lambda c: (v.rank(c), c.valid_from or v.as_of), default=None)
    open_rivals = _uncovered_rivals(v, binding)
    if (
        binding is not None
        and binding.value is True
        and not v.conflicts("exclusivity")
        and not open_rivals
    ):
        return
    if binding is not None and binding.value is False and v.rank(binding) >= 3:
        relayed = [c for c in carveouts if c.value is True]
        ctx.add(
            EXCL,
            STRONG,
            [binding, *relayed],
            "brand legal will not grant the exclusivity carve-out the creator needs"
            + ("; an earlier relayed approval is contradicted" if relayed else ""),
            "carveout_denied",
            sub_code="carveout_denied",
        )
        if relayed:
            ctx.add(
                CONFLICT,
                STRONG,
                [binding, *relayed],
                "a relayed approval contradicts the brand legal team's position",
                "relay_vs_direct",
                sub_code="hearsay_contradicted",
            )
            ctx.add(
                LEGAL,
                MEDIUM,
                [binding, *relayed],
                "a second-hand approval was contradicted by the brand's legal team",
                "relay_contradicted",
                sub_code="relay_contradicted",
            )
    objections = v.find("exclusivity", "objection", side="talent")
    cross = v.conflicts("exclusivity", intra_brand=False)
    if cross:
        ctx.add(
            EXCL,
            STRONG,
            v.conflict_claims(cross),
            "exclusivity positions are incompatible: " + "; ".join(k.summary for k in cross[:2]),
            "exclusivity_conflict",
            sub_code="exclusivity_scope",
        )
    if objections and brand_excl_any(v):
        ctx.add(
            EXCL,
            STRONG,
            [*brand_excl_any(v)[-1:], *objections],
            "creator side objects to the brand's exclusivity terms",
            "exclusivity_objection",
            sub_code="exclusivity_scope",
        )
    brand_excl = _brand_live(v, "exclusivity", "duration_days") or _brand_live(
        v, "exclusivity", "category"
    )
    if open_rivals and brand_excl is not None:
        names = ", ".join(str(r.value) for r in open_rivals)
        partial = binding is not None and binding.value is True
        ctx.add(
            EXCL,
            STRONG,
            [*open_rivals, brand_excl],
            f"requested exclusivity collides with an existing partner ({names})"
            + ("; the granted carve-out does not cover it" if partial else ""),
            "rival_partner",
            sub_code="competitor_conflict",
        )
    ceiling = v.latest("exclusivity", "max_acceptable_days", side="talent")
    pref_max = v.pref("max_exclusivity_days")
    if (
        brand_excl is not None
        and brand_excl.predicate == "duration_days"
        and isinstance(brand_excl.value, int)
    ):
        limit = (
            ceiling.value if ceiling is not None and isinstance(ceiling.value, int) else pref_max
        )
        if isinstance(limit, int) and brand_excl.value > limit:
            ctx.add(
                EXCL,
                MEDIUM,
                [brand_excl, ceiling, v.pref_claim("max_exclusivity_days")],
                f"brand exclusivity of {brand_excl.value} days exceeds the creator's {limit}-day limit",
                "exclusivity_over_limit",
                sub_code="exclusivity_duration",
                pref_violation=ceiling is None,
            )
    rejected = v.find("exclusivity", side="talent", modality="rejected")
    if rejected and brand_excl is not None:
        ctx.add(
            EXCL,
            MEDIUM,
            [brand_excl, *rejected],
            "creator side rejected the exclusivity terms",
            "exclusivity_rejected",
            sub_code="exclusivity_scope",
        )
    if brand_excl is None and rejected:
        ctx.add(
            EXCL,
            MEDIUM,
            rejected,
            "creator side rejected the requested exclusivity",
            "exclusivity_rejected",
            sub_code="exclusivity_scope",
        )


# ---------------------------------------------------------------- money
def rule_money(ctx: RuleContext) -> None:
    v = ctx.view
    offer = v.latest(
        "budget", "cents", party="brand", modality=("proposed", "agreed", "stated_fact")
    )
    ceiling = v.latest("budget", "hard_ceiling_cents", party="brand")
    ask = v.latest("compensation", "ask_cents", side="talent")
    rejected_amounts = v.find("budget", "cents", side="talent", modality="rejected")
    floor = v.rate_floor()
    agreed_offer = offer is not None and v.modality(offer) == "agreed"

    budget_unapproved = v.latest("budget", "approved", party="brand")
    if budget_unapproved is not None and budget_unapproved.value is False:
        ctx.add(
            BUDGET,
            STRONG,
            [budget_unapproved],
            "the brand's budget is not yet approved",
            "budget_unapproved",
            sub_code="budget_pending_approval",
        )
    noncash = v.latest("budget", "noncash_offered") or v.latest("compensation", "noncash_offered")
    if noncash is not None and noncash.value not in (False, None):
        ntype = v.latest("budget", "noncash_type") or v.latest("compensation", "noncash_type")
        label = ntype.value if ntype is not None and ntype.value else "non-cash consideration"
        ctx.add(
            COMP,
            MEDIUM,
            [noncash, ntype],
            f"brand offers non-cash consideration ({label}) alongside or instead of cash",
            "noncash_compensation",
            sub_code="noncash_compensation",
        )

    if ceiling is not None and isinstance(ceiling.value, int):
        if isinstance(floor, int) and ceiling.value < floor:
            ctx.add(
                BUDGET,
                STRONG,
                [ceiling, v.latest("creator_profile", "rate_floor_cents")],
                f"the brand's stated maximum ({ceiling.value / 100:,.0f} USD) is below the creator's rate floor "
                f"({floor / 100:,.0f} USD)",
                "ceiling_below_floor",
                sub_code="hard_ceiling",
                pref_violation=True,
            )
            return
        over = ask is not None and isinstance(ask.value, int) and ask.value > ceiling.value
        if over or rejected_amounts:
            ctx.add(
                BUDGET,
                STRONG,
                [ceiling, ask if over else None, *rejected_amounts],
                f"the brand's stated ceiling ({ceiling.value / 100:,.0f} USD) is below what the creator side needs",
                "ask_above_ceiling",
                sub_code="hard_ceiling",
            )
            return
    if rejected_amounts and offer is not None:
        ctx.add(
            BUDGET,
            MEDIUM,
            [offer, *rejected_amounts],
            "the creator side rejected the brand's amount for this scope",
            "amount_rejected",
            sub_code="budget_gap",
        )
        return
    if agreed_offer:
        return
    gap = (
        offer is not None
        and ask is not None
        and isinstance(offer.value, int)
        and isinstance(ask.value, int)
        and ask.value > offer.value * 1.1
        and (ask.valid_from or v.as_of) >= (offer.valid_from or v.as_of)
    )
    if gap:
        ctx.add(
            COMP,
            STRONG,
            [offer, ask],
            f"creator side asks {ask.value / 100:,.0f} USD against an offer of {offer.value / 100:,.0f} USD",
            "ask_offer_gap",
            sub_code="fee_gap",
        )
    if (
        offer is not None
        and isinstance(offer.value, int)
        and isinstance(floor, int)
        and offer.value < floor
    ):
        ctx.add(
            COMP,
            MEDIUM,
            [offer, v.latest("creator_profile", "rate_floor_cents")],
            f"offer of {offer.value / 100:,.0f} USD is below the creator's rate floor of {floor / 100:,.0f} USD",
            "below_floor",
            sub_code="below_rate_floor",
            pref_violation=True,
        )
    for pred, why in (
        ("offer_below_floor", "offer is below the creator's floor"),
        ("gross_vs_net", "gross vs net fee is disputed"),
    ):
        c = v.latest("compensation", pred)
        if c is not None and c.value not in (False, None):
            ctx.add(COMP, MEDIUM, [c], why, f"comp_{pred}", sub_code=pred)
    scope_objection = v.find("deliverables", "objection", side="talent")
    for subject, pred, why in (
        ("deliverables", "unpaid_reshoots", "unpaid reshoots are being requested"),
        (
            "deliverables",
            "revision_rounds_included",
            "revision rounds expand the scope without extra fee",
        ),
    ):
        c = _brand_live(v, subject, pred)
        if c is None or c.value is False or c.value is None or c.value in (0, 1, 2):
            continue
        in_paper = v.channel(c) == "contract"
        if in_paper:
            ctx.add(
                LEGAL,
                STRONG if scope_objection else MEDIUM,
                [c, *scope_objection],
                f"contract paper: {why}",
                f"paper_{pred}",
                sub_code="scope_in_contract",
            )
        unlimited = c.value == "unlimited" or (
            isinstance(c.value, int) and c.value > 2
        )
        ctx.add(
            COMP,
            MEDIUM if (scope_objection or unlimited) else WEAK,
            [c, *scope_objection],
            why,
            f"scope_{pred}",
            sub_code="scope_creep",
            derived_from="contract" if in_paper else None,
        )


# ---------------------------------------------------------------- legal
_LEGAL_RISK = {
    "work_for_hire": "work-for-hire assignment of the creator's IP",
    "ai_training_clause": "AI training / likeness clause",
    "uncapped_indemnity": "uncapped indemnity",
    "unilateral_termination": "unilateral termination right",
    "perpetual_worldwide_license": "perpetual worldwide license in the paper",
    "kill_fee_pct_post_shoot": "kill-fee terms after the shoot",
}


def rule_legal(ctx: RuleContext) -> None:
    v = ctx.view
    for pred, label in _LEGAL_RISK.items():
        c = _brand_live(v, "legal", pred)
        if c is None or c.value is False or c.value is None:
            continue
        if (
            pred == "kill_fee_pct_post_shoot"
            and isinstance(c.value, (int, float))
            and c.value >= 25
            and v.party(c) == "creator"
        ):
            # A creator protective ask is not a brand-paper legal risk.
            continue
        pref_hit = pred == "ai_training_clause" and v.pref("no_ai_likeness_training") is True
        ctx.add(
            LEGAL,
            STRONG if pred != "kill_fee_pct_post_shoot" else MEDIUM,
            [c],
            f"contract includes {label}"
            + (" which the creator's profile forbids" if pref_hit else ""),
            f"legal_{pred}",
            sub_code=pred,
            pref_violation=pref_hit,
        )
    intra = v.conflicts("", intra_brand=True)
    if intra:
        ctx.add(
            CONFLICT,
            STRONG,
            v.conflict_claims(intra),
            "the brand's own sources give contradictory information: "
            + "; ".join(k.summary for k in intra[:2]),
            "brand_sources_contradict",
            sub_code="intra_party_contradiction",
        )
        ctx.add(
            LEGAL,
            STRONG,
            v.conflict_claims(intra),
            "brand-side sources contradict an agreed term: "
            + "; ".join(k.summary for k in intra[:2]),
            "internal_contradiction",
            sub_code="paper_contradicts_agreement",
        )
    for pred, why in (
        ("omit_ad_disclosure", "brand asked to omit the ad disclosure"),
        ("unsubstantiated_claim", "brand script contains an unsubstantiated claim"),
    ):
        c = _brand_live(v, "compliance", pred)
        if c is not None and c.value is True:
            ctx.add(LEGAL, STRONG, [c], why, f"compliance_{pred}", sub_code="compliance")
    asa = v.latest("compliance", "uk_asa_compliant")
    if asa is not None and asa.value is False:
        ctx.add(
            LEGAL,
            MEDIUM,
            [asa],
            "content would not meet UK ASA disclosure rules",
            "compliance_asa",
            sub_code="compliance",
        )
    review = _brand_live(v, "legal", "review_required") or v.latest("legal", "review_required")
    if review is not None and review.value is True:
        ctx.add(
            LEGAL,
            STRONG,
            [review],
            "contract wording is held for legal review",
            "legal_review",
            sub_code="legal_review",
        )


# ---------------------------------------------------------------- payment
def rule_payment(ctx: RuleContext) -> None:
    v = ctx.view
    for c in v.find("payment", "is_overdue"):
        if c.value is True:
            ctx.add(
                PAYMENT, STRONG, [c], "payment is overdue", "payment_overdue", sub_code="overdue"
            )
    for c in v.find("payment", "status"):
        if isinstance(c.value, str) and c.value in (
            "hold",
            "on_hold",
            "overdue",
            "rejected",
            "failed",
        ):
            ctx.add(
                PAYMENT,
                STRONG,
                [c],
                f"payment status is {c.value}",
                "payment_status",
                sub_code=c.value,
            )
    for c in v.find("procurement"):
        blocking = (c.value is False and c.predicate != "coi_required") or (
            c.predicate == "coi_required" and c.value is True
        )
        if blocking:
            ctx.add(
                PAYMENT,
                MEDIUM,
                [c],
                f"payment prerequisite outstanding: {c.predicate.replace('_', ' ')}",
                f"procurement_{c.predicate}",
                sub_code="procurement",
            )
    pay_when_paid = v.latest("payment", "pay_when_paid")
    if pay_when_paid is not None and pay_when_paid.value is True and not v.find("payment", "clock_start"):
        ctx.add(
            PAYMENT,
            STRONG,
            [pay_when_paid],
            "payment is contingent on the brand receiving client funds",
            "pay_when_paid",
            sub_code="pay_when_paid",
        )
    po_required = v.latest("procurement", "po_required")
    if po_required is not None and po_required.value is True:
        ctx.add(
            PAYMENT,
            STRONG,
            [po_required],
            "a purchase order is required before shooting or payment",
            "po_required",
            sub_code="po_required",
        )
    for pred, why, w in (
        ("creator_concern", "creator raised a payment concern", WEAK),
        ("clock_start", "the payment clock start is disputed", MEDIUM),
    ):
        c = v.latest("payment", pred)
        if c is not None and c.value not in (False, None):
            ctx.add(PAYMENT, w, [c], why, f"payment_{pred}", sub_code=pred)


# ---------------------------------------------------------------- schedule
def rule_schedule(ctx: RuleContext) -> None:
    v = ctx.view
    for pred, why, w in (
        ("creator_unavailable", "creator is unavailable in the requested window", MEDIUM),
        ("deliverable_overdue", "a deliverable is overdue", STRONG),
    ):
        c = v.latest("schedule", pred)
        if c is not None and c.value not in (False, None):
            ctx.add(SCHED, w, [c], why, f"schedule_{pred}", sub_code=pred)
    deadline = v.latest("schedule", "requested_deadline") or v.latest("schedule", "launch_date")
    earliest = v.latest("schedule", "earliest_draft_date")
    d1 = v.iso_date(deadline.value) if deadline else None
    d2 = v.iso_date(earliest.value) if earliest else None
    if d1 and d2 and d2 > d1:
        ctx.add(
            SCHED,
            STRONG,
            [deadline, earliest],
            f"earliest possible draft ({d2}) is after the requested deadline ({d1})",
            "deadline_infeasible",
            sub_code="deadline_conflict",
        )
    delay = v.latest("logistics", "delay")
    if delay is not None and delay.value not in (False, None):
        ctx.add(
            SCHED,
            MEDIUM,
            [delay],
            "product/sample logistics are delayed",
            "logistics_delay",
            sub_code="logistics",
        )
    turnaround = v.latest("schedule", "turnaround_hours")
    eta = v.latest("logistics", "sample_eta")
    target = v.latest("schedule", "launch_date") or v.latest("schedule", "requested_deadline")
    eta_d = v.iso_date(eta.value) if eta else None
    target_d = v.iso_date(target.value) if target else None
    if (
        turnaround is not None
        and isinstance(turnaround.value, int)
        and eta_d is not None
        and target_d is not None
    ):
        available_h = (target_d - eta_d).days * 24
        if available_h < turnaround.value:
            ctx.add(
                SCHED,
                STRONG,
                [turnaround, eta, target],
                f"sample ETA leaves {available_h}h before the launch, short of the creator's {turnaround.value}h turnaround",
                "turnaround_conflict",
                sub_code="turnaround_conflict",
            )
    meeting = v.latest("schedule", "meeting_requested")
    if deadline is not None and meeting is not None:
        pref_async = v.pref("prefers_async_email")
        support = [deadline, meeting]
        if not any(v.direct(c) for c in support):
            offer_claim = v.latest(
                "budget", party="brand", modality=("proposed", "agreed", "stated_fact")
            )
            if offer_claim is not None:
                support.append(offer_claim)
        ctx.add(
            SCHED,
            MEDIUM,
            support,
            "brand asks to settle timing by a live call or email on a near deadline",
            "meeting_deadline",
            sub_code="scheduling_preference",
            pref_violation=pref_async is True,
        )


# ---------------------------------------------------------------- approval / info
def _brand_agreed_since(v: StateView, claim: Claim) -> bool:
    """A brand agreement recorded after ``claim`` (an approval owner) was named."""

    since = claim.valid_from or v.as_of
    return any(
        v.party(c) == "brand" and v.modality(c) == "agreed" and (c.valid_from or v.as_of) > since
        for c in v.claims
    )


def _consent_on_record(v: StateView) -> bool:
    for c in v.claims:
        if c.subject in ("creator_consent", "campaign_consent") and c.value not in (
            False,
            None,
            "pending",
        ):
            return True
        if (
            c.subject == "creator_approval"
            and c.predicate == "status"
            and c.value
            in (
                "approved",
                "granted",
                "confirmed",
            )
        ):
            return True
    return False


# Commercial subjects on which a live creator-side rejection is an open condition.
_CREATOR_CONDITION_SUBJECTS = (
    "budget",
    "compensation",
    "usage_rights",
    "exclusivity",
    "payment",
    "legal",
    "whitelisting",
    "deliverables",
    "schedule",
)

_SETTLED_FIELD_LABELS = {
    "budget.cents": "price",
    "budget.hard_ceiling_cents": "budget ceiling",
    "usage_rights.compensation_cents": "usage fee",
    "usage_rights.perpetual": "perpetual usage",
    "usage_rights.paid_media": "paid-media usage",
    "exclusivity.duration_days": "exclusivity",
}


def _open_creator_conditions(v: StateView) -> list[Claim]:
    """Creator-side conditions the record still shows as open.

    A settled requirement covers only the field it settled. Any live creator-side
    rejection on a commercial term, or a brand usage/exclusivity proposal the
    creator side has not confirmed, means the record cannot support a claim that
    every creator condition is met.
    """

    open_claims = [
        c
        for subject in _CREATOR_CONDITION_SUBJECTS
        for c in v.find(subject, side="talent", modality="rejected")
    ]
    for subject in ("usage_rights", "exclusivity"):
        proposed = v.find(subject, party="brand", modality="proposed")
        agreed = v.find(subject, party="brand", modality="agreed") + v.find(
            subject, side="talent", modality="agreed"
        )
        if proposed and not agreed:
            open_claims.extend(proposed)
    return open_claims


def rule_approval(ctx: RuleContext) -> None:
    v = ctx.view
    owners = v.find("approval", "owner")
    committed = v.future_commitments()
    execution_pending = [
        c
        for c in v.find("contract", "execution_pending", party="brand")
        if c.value is True
    ]
    for c in owners:
        if _brand_agreed_since(v, c):
            continue  # the approver has since signed off on terms: no longer pending
        if execution_pending and any(
            (ep.valid_from or v.as_of) > (c.valid_from or v.as_of) for ep in execution_pending
        ):
            continue  # brand has since moved the clean paper into a countersignature queue
        if committed:
            # The decision is still open, but inside a window the approver
            # committed to: a diagnosed gate whose right response is to wait.
            ctx.add(
                APPROVAL,
                STRONG if v.party(c) == "brand" else MEDIUM,
                [c, *committed],
                f"waiting on internal brand approval ({c.value}) inside a committed window",
                "approval_in_window",
                sub_code="approval_in_window",
            )
            continue
        ctx.add(
            APPROVAL,
            STRONG if v.party(c) in ("brand", "manager") else MEDIUM,
            [c],
            f"waiting on internal brand approval ({c.value}) with no committed reply date",
            "approval_pending",
            sub_code=f"approver_{c.value}",
        )
    for c in v.find("contract", "execution_pending", party="brand"):
        if committed or c.value is not True:
            continue  # a dated signing window is a healthy wait
        if v.brand_agreed_since(c):
            # The brand has already approved the terms and is executing them:
            # a countersignature queue is an administrative wait, not a stall.
            continue
        ctx.add(
            APPROVAL,
            MEDIUM,
            [c],
            "the agreement is waiting on signature with no committed signing date",
            "execution_pending",
            sub_code="execution_pending",
        )
    approval_status = v.latest("creator_approval", "status")
    if (
        approval_status is not None
        and approval_status.value == "conditional"
        and (v.administrative_signing_wait() or v.brand_agreed_since(approval_status))
    ):
        approval_status = None
    if approval_status is not None and approval_status.value in ("pending", "conditional"):
        support = [approval_status]
        if not v.direct(approval_status):
            offer_claim = v.latest(
                "budget", party="brand", modality=("proposed", "agreed", "stated_fact")
            )
            if offer_claim is not None:
                support.append(offer_claim)
        ctx.add(
            APPROVAL,
            STRONG,
            support,
            (
                "the creator has not yet signed off; their decision is pending"
                if approval_status.value == "pending"
                else "creator approval is conditional and not yet effective"
            ),
            "creator_signoff_pending",
            sub_code="creator_signoff",
        )
    settled = [
        k for k in v.state.conflicts if (k.resolution or "").startswith("requirement satisfied")
    ]
    if (
        settled
        and not _consent_on_record(v)
        and not v.conflicts("")
        and not _open_creator_conditions(v)
    ):
        anchors = [v.by_id[k.claim_ids[-1]] for k in settled if k.claim_ids[-1] in v.by_id]
        labels: list[str] = []
        for k in settled:
            label = _SETTLED_FIELD_LABELS.get(k.field, k.field.replace(".", " ").replace("_", " "))
            if label not in labels:
                labels.append(label)
        # State only what was checked: the settled fields, and that no other
        # creator-side objection is open on the record. Never "every condition".
        ctx.add(
            APPROVAL,
            STRONG,
            anchors,
            "the brand's revised terms meet the creator side's recorded condition on "
            + ", ".join(labels)
            + "; no other creator-side objection is open on the record; the remaining gate "
            "is the creator's sign-off on the final terms",
            "terms_met_signoff_pending",
            sub_code="creator_signoff",
        )
    departed = v.latest("stakeholder", "departed") or v.latest("stakeholder", "handoff")
    if departed is not None and departed.value not in (False, None):
        changed_at = departed.valid_from or v.as_of
        regressions = [
            k
            for k in v.unresolved
            if any(
                (v.by_id[cid].valid_from or v.as_of) > changed_at
                for cid in k.claim_ids
                if cid in v.by_id
            )
        ] + [
            c
            for c in v.claims
            if v.party(c) == "brand"
            and v.channel(c) == "contract"
            and (c.valid_from or v.as_of) > changed_at
            and v.modality(c) == "proposed"
            and c.subject in ("usage_rights", "exclusivity", "payment")
        ]
        if regressions:
            claims = [departed] + [r for r in regressions if not hasattr(r, "claim_ids")][:2]
            ctx.add(
                APPROVAL,
                STRONG,
                claims,
                "after a brand contact handoff, the new owner is not honoring previously agreed terms",
                "handoff_regression",
                sub_code="stakeholder_change",
            )
        else:
            ctx.add(
                APPROVAL,
                WEAK,
                [departed],
                "brand contact changed; ownership of the deal is unclear",
                "stakeholder_change",
                sub_code="stakeholder_change",
            )


def rule_information(ctx: RuleContext) -> None:
    v = ctx.view
    open_questions = [u for u in v.state.unknowns if u.startswith("unanswered question")]
    approval_pending = bool(v.find("approval", "owner")) or any(
        c.value in ("pending", "conditional")
        for c in v.find("creator_approval", "status")
    )
    if not approval_pending:
        for c in v.find("information", "requested", side="talent"):
            if any(c.evidence and c.evidence[0].event_id in u for u in open_questions):
                ctx.add(
                    MISSING,
                    MEDIUM,
                    [c],
                    "a question from the creator side is still unanswered",
                    "unanswered_question",
                    sub_code="open_question",
                )
    for c in v.find("information", "scope_missing"):
        ctx.add(
            MISSING,
            STRONG,
            [c],
            "the brand has not specified deliverables/scope needed to quote",
            "scope_missing",
            sub_code="scope_missing",
        )
    promised = v.find("information", "promised", party="brand")
    if promised and not v.future_commitments() and not v.find("pause", "unexplained"):
        later_brand = [
            c
            for c in v.claims
            if v.party(c) == "brand"
            and (c.valid_from or v.as_of) > (promised[-1].valid_from or v.as_of)
        ]
        if not later_brand:
            ctx.add(
                MISSING,
                MEDIUM,
                promised,
                "brand promised further details that have not arrived",
                "promise_outstanding",
                sub_code="promised_info",
            )


def rule_silence(ctx: RuleContext) -> None:
    v = ctx.view
    hours = v.latest("activity", "silence_hours")
    party = v.latest("activity", "silent_party")
    if hours is not None and isinstance(hours.value, int) and hours.value >= 48:
        ctx.add(
            SILENCE,
            MEDIUM,
            [hours, party],
            f"no reply from the {party.value if party else 'counterparty'} for {hours.value} hours",
            "silence_observed",
            sub_code="no_reply",
        )


RULES = (
    rule_rejection,
    rule_usage,
    rule_exclusivity,
    rule_money,
    rule_legal,
    rule_payment,
    rule_schedule,
    rule_approval,
    rule_information,
    rule_silence,
)


def run_rules(view: StateView) -> list[Signal]:
    ctx = RuleContext(view)
    for rule in RULES:
        rule(ctx)
    return ctx.signals
