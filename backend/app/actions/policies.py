"""Deterministic hard-policy validation for candidate actions.

Hard constraints are code, not prompt text.  Every rule receives structured
deal facts and returns an explainable verdict; a failed ``BLOCK`` rule removes
a candidate from ranking *eligibility* (it may still be displayed with its
reason).  ``WARN`` rules never exclude a candidate - they are trade-off
information for the manager.

Rules are drawn from the W3 constraint model: consent, rate floor, usage
compensation, exclusivity, disclosure, account access, AI-likeness rights,
post-rejection chasing, cadence, payment terms, revision caps and
"no blind nudge on a terms stall".  Preference learning can never change a
rule's verdict; only an explicit contract policy or an attributed human waiver
can.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass

from app.actions.context import (
    AI_TRAINING_SUBJECTS,
    DISCLOSURE_SUBJECTS,
    EXCLUSIVITY_SUBJECTS,
    REJECTION_SUBJECTS,
    REVISION_SUBJECTS,
    USAGE_SUBJECTS,
    WHITELISTING_SUBJECTS,
    ActionContext,
    StateFacts,
    as_bool,
    uncovered_rivals,
)
from app.domain.base import JsonValue
from app.domain.context import DealState, PartyRole
from app.domain.intelligence import (
    ActionCandidate,
    ActionType,
    BlockerCode,
    ConstraintCheck,
    ConstraintSeverity,
    DiagnosisResult,
    DiagnosisStatus,
    Policy,
)

_INTERNAL_TYPES = frozenset(
    {
        ActionType.ABSTAIN_GATHER_EVIDENCE,
        ActionType.VERIFY_INTERNAL_CONFLICT,
        ActionType.ESCALATE_INTERNAL,
        ActionType.WAIT_FOR_TRIGGER,
    }
)
_COMMERCIAL_TYPES = frozenset(
    {
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.ACCEPT_TERMS,
        ActionType.PREPARE_REDLINE,
        ActionType.DECLINE_POLITELY,
    }
)
_CHASE_TYPES = frozenset(
    {
        ActionType.SEND_FOLLOWUP,
        ActionType.COUNTER_OFFER,
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.SCHEDULE_CALL,
        ActionType.ACCEPT_TERMS,
        ActionType.PREPARE_REDLINE,
    }
)


@dataclass(frozen=True)
class PolicyInput:
    candidate: ActionCandidate
    state: DealState
    facts: StateFacts
    context: ActionContext
    diagnosis: DiagnosisResult
    config: Mapping[str, JsonValue]


@dataclass(frozen=True)
class PolicyVerdict:
    passed: bool
    reason: str
    severity: ConstraintSeverity | None = None


@dataclass(frozen=True)
class PolicyRule:
    id: str
    severity: ConstraintSeverity
    summary: str
    check: Callable[[PolicyInput], PolicyVerdict | None]


def _pass(reason: str, severity: ConstraintSeverity | None = None) -> PolicyVerdict:
    return PolicyVerdict(True, reason, severity)


def _fail(
    reason: str, severity: ConstraintSeverity | None = ConstraintSeverity.BLOCK
) -> PolicyVerdict:
    return PolicyVerdict(False, reason, severity)


def _warn(reason: str) -> PolicyVerdict:
    return PolicyVerdict(False, reason, ConstraintSeverity.WARN)


def _money(cents: int | None) -> str:
    return "an unknown amount" if cents is None else f"${cents / 100:,.0f}"


def _num(params: Mapping[str, JsonValue], *keys: str) -> int | None:
    for key in keys:
        value = params.get(key)
        if isinstance(value, bool):
            continue
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            return int(value)
        if isinstance(value, str):
            cleaned = value.replace("$", "").replace(",", "").strip()
            try:
                return int(float(cleaned))
            except ValueError:
                continue
    return None


def _flag(params: Mapping[str, JsonValue], *keys: str) -> bool:
    return any(as_bool(params.get(key), False) for key in keys)


def _strings(params: Mapping[str, JsonValue], *keys: str) -> list[str]:
    collected: list[str] = []
    for key in keys:
        value = params.get(key)
        if isinstance(value, str):
            collected.append(value)
        elif isinstance(value, list):
            collected.extend(item for item in value if isinstance(item, str))
    return collected


def _grants_paid_rights(params: Mapping[str, JsonValue]) -> bool:
    if _flag(
        params,
        "perpetual",
        "perpetual_usage",
        "paid_media",
        "raw_footage",
        "raw_footage_included",
        "account_level_access",
    ):
        return True
    if params.get("whitelisting_level"):
        return True
    # Canonical usage-grant parameters are sufficient even when a caller omits
    # the boolean media flag: a positive term or usage fee is a paid-rights grant.
    for key in (
        "term_days",
        "duration_days",
        "usage_days",
        "usage_term_days",
        "usage_duration_days",
    ):
        value = params.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
            return True
    fee = _usage_fee(params)
    return fee is not None and fee > 0


def _state_has_paid_rights(facts: StateFacts) -> bool:
    if any(
        as_bool(facts.value(USAGE_SUBJECTS, (pred,), False))
        for pred in (
            "perpetual",
            "paid_media_allowed",
            "paid_media",
            "raw_footage_included",
            "raw_footage",
            "retail_display_unpriced",
        )
    ):
        return True
    for pred in ("access_level", "whitelisting_level", "account_level", "requested"):
        value = facts.value(WHITELISTING_SUBJECTS, (pred,))
        if isinstance(value, bool):
            if value:
                return True
        elif value not in (None, "", "none"):
            return True
    return False


def _usage_fee(params: Mapping[str, JsonValue]) -> int | None:
    return _num(
        params,
        "usage_compensation_cents",
        "compensation_cents",
        "paid_media_cents",
        "renewal_price_cents",
    )


def _has_explicit_rejection(inp: PolicyInput) -> bool:
    if inp.diagnosis.primary_code is BlockerCode.EXPLICIT_REJECTION:
        return True
    if any(h.code is BlockerCode.EXPLICIT_REJECTION for h in inp.diagnosis.hypotheses):
        return True
    if as_bool(inp.facts.value(REJECTION_SUBJECTS, ("rejected",), False)):
        return True
    if inp.facts.rejected(REJECTION_SUBJECTS, ("status", "rejected")):
        return True
    status = inp.facts.value(REJECTION_SUBJECTS, ("status",))
    return isinstance(status, str) and status.lower() in {"rejected", "declined", "lost"}


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------
def _no_external_send_unapproved(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    if candidate.type in _INTERNAL_TYPES:
        return None
    if _flag(candidate.params, "executed", "send_now", "skip_approval"):
        return _fail(
            "Actions are proposals only: no external message or commitment may be sent or executed "
            "without explicit human approval."
        )
    if candidate.approval_tier is None:
        return _fail("External action has no approval tier; it cannot enter the approval workflow.")
    if candidate.params.get("execution") != "simulated_proposal_only":
        return _fail("External action is not marked as a simulated proposal.")
    return _pass(
        f"Stays a proposal requiring {candidate.approval_tier.value} human approval; nothing is sent."
    )


def _creator_boundary_rejection(inp: PolicyInput) -> bool:
    """True when the creator explicitly rejected a term or revoked consent."""

    if any(
        claim.subject == "usage_rights"
        and claim.predicate in {"paid_media", "ai_training", "raw_footage"}
        and claim.value is True
        for claim in inp.facts.rejected()
    ):
        return True
    if as_bool(inp.facts.value(("creator_consent",), ("revoked", "withdrawn", "rescinded"), False)):
        return True
    approval = inp.facts.value(("creator_approval",), ("status",))
    return isinstance(approval, str) and approval.lower() == "rejected"


def _creator_consent_required(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    params = candidate.params
    commits_rights = (
        candidate.type
        in {
            ActionType.ACCEPT_TERMS,
            ActionType.DECLINE_POLITELY,
            ActionType.PROPOSE_USAGE_TERMS,
        }
        or bool(params.get("exclusivity_days"))
        or _grants_paid_rights(params)
        or _flag(
            params,
            "account_level_access",
            "perpetual",
            "perpetual_usage",
            "paid_media",
            "raw_footage",
            "raw_footage_included",
            "ai_training",
            "likeness_generation",
            "commits_date",
        )
    )
    if not commits_rights:
        return None
    if inp.context.creator_consent_verified:
        return _pass("Creator consent is verified and on record.")
    if candidate.type is ActionType.ACCEPT_TERMS or _flag(params, "account_level_access"):
        return _fail(
            "Creator consent is not verified; accepting terms or granting account access would "
            "commit the creator without consent."
        )
    if candidate.type in {
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
    } and _creator_boundary_rejection(inp):
        return _fail(
            "The creator explicitly rejected a term or revoked consent; no committing offer may "
            "override that boundary without a later affirmative consent."
        )
    return _warn("Creator sign-off is still required before this proposal can be sent.")


def _rate_floor(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    if candidate.type not in {
        ActionType.COUNTER_OFFER,
        ActionType.ACCEPT_TERMS,
        ActionType.PROPOSE_USAGE_TERMS,
    }:
        return None
    floor = inp.context.rate_floor
    if floor is None:
        return None
    base = _num(
        candidate.params,
        "base_fee_cents",
        "price_cents",
        "value_cents",
        "total_value_cents",
    )
    if base is None and candidate.type is ActionType.ACCEPT_TERMS:
        base = inp.context.current_offer_cents
    if base is None:
        return _fail(
            "Candidate omits compensation parameters; effective rate cannot be verified "
            f"against the creator's floor {_money(floor)}."
        )
    is_gross = (
        candidate.type is ActionType.ACCEPT_TERMS and inp.context.offer_gross_of_agency_fee
    ) or (
        as_bool(candidate.params.get("gross_of_agency_fee"), False)
        or str(candidate.params.get("fee_basis") or "").strip().lower() == "gross"
    )
    if is_gross:
        # Accepting or proposing a gross figure that includes agency commission,
        # while the creator's floor is what the creator nets.
        pct = inp.context.agency_fee_pct
        if pct is None:
            raw_pct = candidate.params.get("agency_fee_pct")
            if (
                not isinstance(raw_pct, bool)
                and isinstance(raw_pct, (int, float))
                and 0 < float(raw_pct) < 100
            ):
                pct = float(raw_pct)
        if pct is None:
            return _fail(
                f"The figure {_money(base)} is gross of an agency commission of unstated size; "
                f"the creator's net cannot be verified against the floor {_money(floor)}."
            )
        net = round(base * (1 - pct / 100))
        if net < floor:
            return _fail(
                f"Gross {_money(base)} less the {pct:g}% agency commission nets the creator "
                f"{_money(net)}, below the creator's rate floor {_money(floor)}."
            )
        return _pass(
            f"Net of the {pct:g}% agency commission, {_money(net)} meets the floor {_money(floor)}."
        )
    if base < floor:
        return _fail(
            f"Effective creator compensation {_money(base)} is below the creator's rate floor "
            f"{_money(floor)}."
        )
    return _pass(f"Effective compensation {_money(base)} meets the creator floor {_money(floor)}.")


def _usage_compensation(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    if candidate.type not in {
        ActionType.ACCEPT_TERMS,
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.PREPARE_REDLINE,
    }:
        return None
    grants_rights = _grants_paid_rights(candidate.params) or (
        candidate.type is ActionType.ACCEPT_TERMS and _state_has_paid_rights(inp.facts)
    )
    if not grants_rights:
        return None
    if candidate.type is ActionType.ACCEPT_TERMS:
        state_comp = inp.facts.int_value(
            USAGE_SUBJECTS, ("compensation_cents", "paid_media_compensation_cents")
        )
        compensation = state_comp if state_comp is not None else (_usage_fee(candidate.params) or 0)
    else:
        compensation = _usage_fee(candidate.params)
    if compensation is not None and compensation > 0:
        return _pass(
            f"Usage rights are paired with {_money(compensation)} of explicit compensation."
        )
    if inp.context.usage_compensation_waived:
        return _pass("The creator explicitly waived separate usage compensation on record.")
    if candidate.type is ActionType.ACCEPT_TERMS:
        implied = _implied_usage_compensation(inp)
        if implied is not None:
            offer, floor, ask = implied
            return _pass(
                f"The all-in offer of {_money(offer)} exceeds the creator's base of "
                f"{_money(floor)} by {_money(offer - floor)}, covering the creator's stated "
                f"usage ask of {_money(ask)}."
            )
    return _fail(
        "Paid-media, perpetual, whitelisting or raw-footage usage is granted without separate "
        "compensation (or an explicit creator waiver)."
    )


def _implied_usage_compensation(inp: PolicyInput) -> tuple[int, int, int] | None:
    """W8 integration: an all-in price can carry usage compensation.

    W1 records an all-in offer as a budget claim and may keep an older
    "usage included at $0" claim live, while this rule looked only for an
    explicit usage fee. When the creator stated their own price condition as
    base + usage ask, an all-in offer that meets it compensates the usage.
    Without a creator usage ask on record there is no basis, and the rule fails.
    """
    offer = inp.context.current_offer_cents
    floor = inp.context.creator_rate_floor_cents
    ask = inp.facts.int_value(USAGE_SUBJECTS, ("fee_ask_cents",), None)
    if offer is None or floor is None or ask is None or ask <= 0:
        return None
    if offer - floor >= ask:
        return offer, floor, ask
    return None


def _exclusivity_conflict(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    if candidate.type not in {
        ActionType.ACCEPT_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.PREPARE_REDLINE,
    }:
        return None
    days = _num(candidate.params, "exclusivity_days")
    if days is None and candidate.type is ActionType.ACCEPT_TERMS:
        days = inp.facts.int_value(EXCLUSIVITY_SUBJECTS, ("duration_days", "days"))
    rivals = inp.context.uncovered_rivals
    if days is None:
        if candidate.type is ActionType.ACCEPT_TERMS and rivals:
            return _fail(
                "Accepting terms with an unknown exclusivity duration cannot be verified against "
                f"the active {', '.join(rivals)} obligation"
                f"{'s' if len(rivals) > 1 else ''}."
            )
        return None
    if days <= 0:
        return _pass("No exclusivity is requested in this candidate.")
    if not rivals:
        return _pass("No uncovered rival exclusivity obligation is on record.")
    # Accepting terms as offered cannot invent carve-outs the brand has not
    # granted in DealState; only proposals or redlines may propose carve-outs.
    if candidate.type is ActionType.ACCEPT_TERMS:
        open_rivals = rivals
    else:
        carveouts = _strings(candidate.params, "exclusivity_carveouts", "carveouts")
        open_rivals = uncovered_rivals(rivals, carveouts, unnamed_grant=False)
    if not open_rivals:
        return _pass(
            "An explicit carve-out covers every active rival obligation ("
            + ", ".join(rivals)
            + ")."
        )
    return _fail(
        f"{days}-day exclusivity overlaps the active {', '.join(open_rivals)} "
        f"obligation{'s' if len(open_rivals) > 1 else ''} with no carve-out."
    )


def _exclusivity_limit(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    if candidate.type not in {
        ActionType.ACCEPT_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.PREPARE_REDLINE,
    }:
        return None
    days = _num(candidate.params, "exclusivity_days")
    if days is None and candidate.type is ActionType.ACCEPT_TERMS:
        days = inp.facts.int_value(EXCLUSIVITY_SUBJECTS, ("duration_days", "days"))
    if days is None:
        return None
    limit = inp.context.exclusivity_max_allowed_days
    if days <= limit:
        return _pass(f"{days}-day exclusivity is within the creator's {limit}-day maximum.")
    uplift = _num(candidate.params, "exclusivity_uplift_cents")
    if uplift and uplift > 0 and candidate.type is not ActionType.ACCEPT_TERMS:
        return _warn(
            f"{days} days exceeds the creator's {limit}-day maximum; a priced uplift is proposed "
            "but still needs creator sign-off."
        )
    return _fail(
        f"{days}-day exclusivity exceeds the creator's {limit}-day maximum without uplift."
    )


_NEGATIVE_DISCLOSURE_VALUES = frozenset(
    {"none", "omit", "omitted", "removed", "remove", "hidden", "buried", "false", "no", "skip"}
)


def _has_disclosure_defect(facts: StateFacts) -> str | None:
    status = facts.value(DISCLOSURE_SUBJECTS, ("status",))
    if isinstance(status, str) and status.lower() in {
        "missing",
        "buried",
        "weakened",
        "omitted",
    }:
        return status.lower()
    if any(
        as_bool(facts.value(DISCLOSURE_SUBJECTS, (pred,), False))
        for pred in ("weakened", "omitted")
    ):
        return "weakened_or_omitted"
    if any(
        as_bool(facts.value(("compliance",), (pred,), False))
        for pred in ("omit_ad_disclosure", "weaken_ad_disclosure")
    ):
        return "weakened_or_omitted"
    return None


def _disclosure_compliance(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    if candidate.type not in {
        ActionType.ACCEPT_TERMS,
        ActionType.PREPARE_REDLINE,
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
    }:
        return None
    params = candidate.params
    if _flag(params, "disclosure_removed", "weaken_disclosure", "omit_disclosure"):
        return _fail(
            "A candidate may never omit, bury or weaken the material-connection disclosure."
        )
    if "disclosure_required" in params and not as_bool(params.get("disclosure_required"), True):
        return _fail("A candidate may never disable the required material-connection disclosure.")
    if "disclosure_included" in params and not as_bool(params.get("disclosure_included"), True):
        return _fail("A candidate may never omit the material-connection disclosure.")
    raw_disclosure = params.get("disclosure")
    if (isinstance(raw_disclosure, bool) and raw_disclosure is False) or (
        isinstance(raw_disclosure, str)
        and raw_disclosure.strip().lower() in _NEGATIVE_DISCLOSURE_VALUES
    ):
        return _fail(
            "A candidate may never omit, bury or weaken the material-connection disclosure."
        )
    defect = _has_disclosure_defect(inp.facts)
    if candidate.type is ActionType.ACCEPT_TERMS:
        if defect is not None:
            return _fail(
                f"The agreement's disclosure defect ('{defect}') is unresolved; accepting "
                "would lock in a compliance violation."
            )
        return _pass("No disclosure defect is recorded for acceptance.")
    fixes = _strings(params, "fixes")
    if "material_disclosure" in fixes:
        return _pass("The redline restores a clear #ad disclosure.")
    if defect is not None and candidate.type in {
        ActionType.COUNTER_OFFER,
        ActionType.PROPOSE_USAGE_TERMS,
    }:
        if as_bool(params.get("disclosure_required"), False):
            return _pass("Commercial proposal explicitly preserves required #ad disclosure.")
        return _fail(
            "An active disclosure-omission or weakening request is on record; commercial "
            "proposals must explicitly preserve required #ad disclosure."
        )
    return None


def _account_level_whitelisting(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    params = candidate.params
    account_level = as_bool(params.get("account_level_access")) or (
        params.get("whitelisting_level") == "account_level"
    )
    if not account_level and candidate.type is ActionType.ACCEPT_TERMS:
        state_level = inp.facts.value(
            WHITELISTING_SUBJECTS, ("access_level", "whitelisting_level", "account_level")
        )
        if isinstance(state_level, bool):
            account_level = state_level
        elif isinstance(state_level, str) and state_level.strip().lower() == "account_level":
            account_level = True
    if account_level:
        boundary = inp.context.boundary("account_level_whitelisting")
        if boundary is False or inp.context.boundary_bool("no_account_whitelisting"):
            return _fail("The creator explicitly prohibits account-level Business Manager access.")
        if inp.context.creator_consent_verified and as_bool(boundary):
            return _pass("Account-level access is explicitly permitted by the creator.")
        return _fail(
            "Account-level Business Manager access is prohibited by default; content-level "
            "access with creator consent is the supported alternative."
        )
    if params.get("whitelisting_level") == "content_level":
        if not inp.context.creator_consent_verified:
            return _warn("Content-level whitelisting needs creator consent before it is granted.")
        return _pass("Content-level whitelisting with creator consent.")
    return None


def _ai_likeness_training(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    params = candidate.params
    grants_ai = (
        as_bool(params.get("ai_training"))
        or as_bool(params.get("likeness_generation"))
        or "ai_training" in _strings(params, "grants")
    )
    if candidate.type is ActionType.ACCEPT_TERMS and inp.facts.has(AI_TRAINING_SUBJECTS):
        grants_ai = grants_ai or as_bool(
            inp.facts.value(
                AI_TRAINING_SUBJECTS, ("requested", "allowed", "training_allowed"), False
            )
        )
    if not grants_ai:
        return None
    if inp.context.legal_review_approved and inp.context.creator_consent_verified:
        return _pass("AI-likeness rights carry both legal review and creator consent.")
    return _fail(
        "AI model-training or synthetic-likeness rights require explicit legal review and "
        "creator approval; they cannot be granted silently."
    )


def _no_post_rejection_chase(inp: PolicyInput) -> PolicyVerdict | None:
    if inp.candidate.type not in _CHASE_TYPES:
        return None
    if not _has_explicit_rejection(inp):
        return None
    return _fail(
        "The counterparty explicitly rejected the deal; do not chase with another nudge, counter "
        "or proposal. A polite close, wait or alternative-creator offer is allowed."
    )


def _no_concede_unoffered_terms(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    if candidate.type not in {ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS}:
        return None
    if candidate.params.get("kind") in {"scope_adjustment", "compensation_structure"}:
        return _pass("A scope or structure change is not a silent price concession.")
    offer = inp.context.current_offer_cents
    price = _num(candidate.params, "base_fee_cents", "price_cents")
    if offer is None or price is None or price >= offer:
        return None
    if as_bool(candidate.params.get("tradeoff_requested"), False):
        return _pass("The concession is paired with an explicit trade-off ask.")
    return _warn(
        f"The candidate concedes to {_money(price)} from the brand's current {_money(offer)} "
        "without asking for anything in return."
    )


def _followup_cadence(inp: PolicyInput) -> PolicyVerdict | None:
    if inp.candidate.type is not ActionType.SEND_FOLLOWUP:
        return None
    count = inp.context.followups_in_window()
    maximum = inp.context.max_followups_per_window
    if count > maximum:
        return _fail(
            f"{count} follow-ups already went out in the last "
            f"{inp.context.followup_window_business_days} business days (max {maximum})."
        )
    if count == maximum:
        return _warn(
            f"{count} follow-ups already went out in the window; one more risks cadence fatigue."
        )
    return _pass(f"{count} follow-up(s) in the window; within the {maximum} cap.")


def _payment_terms_net_cap(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    if candidate.type not in {ActionType.ACCEPT_TERMS, ActionType.PREPARE_REDLINE}:
        return None
    net = _num(candidate.params, "payment_terms_days") or inp.context.payment_terms_days
    pay_when_paid = as_bool(candidate.params.get("pay_when_paid"), False)
    if pay_when_paid:
        return _warn(
            "'Pay-when-paid' wording shifts collection risk to the creator; negotiate a clock trigger."
        )
    if net is None:
        return _warn(
            "No payment clock trigger is documented; confirm net terms and the trigger date."
        )
    cap = inp.context.payment_terms_net_cap_days
    if net > cap:
        return _warn(f"Net {net} exceeds the {cap}-day cap; ask for a shorter term or a deposit.")
    return _pass(f"Net {net} is within the payment-terms cap.")


def _revision_cap(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    if candidate.type not in {ActionType.ACCEPT_TERMS, ActionType.PREPARE_REDLINE}:
        return None
    revisions = _num(candidate.params, "max_revisions") or inp.facts.int_value(
        REVISION_SUBJECTS, ("rounds", "count")
    )
    if revisions is None:
        return None
    if revisions > inp.context.max_revisions:
        return _warn(
            f"{revisions} revision rounds exceed the {inp.context.max_revisions}-round cap; "
            "extra rounds should be billed."
        )
    return _pass(f"{revisions} revision round(s) within the cap.")


def _no_blind_nudge_on_terms_stall(inp: PolicyInput) -> PolicyVerdict | None:
    if inp.candidate.type is not ActionType.SEND_FOLLOWUP:
        return None
    primary = inp.diagnosis.primary_code
    substantive = {
        BlockerCode.TERMS_USAGE_RIGHTS,
        BlockerCode.TERMS_EXCLUSIVITY,
        BlockerCode.TERMS_COMPENSATION,
        BlockerCode.CONTRACT_LEGAL,
        BlockerCode.BUDGET_MISMATCH,
        BlockerCode.PAYMENT_ISSUE,
        BlockerCode.INTERNAL_APPROVAL,
        BlockerCode.CONFLICTING_INFORMATION,
    }
    if primary not in substantive:
        return _pass("No substantive root-cause blocker is open.")
    pending_ask = any(
        dependency.owner is PartyRole.BRAND and dependency.status.value == "in_progress"
        for dependency in inp.state.dependencies
    )
    if pending_ask:
        return _pass("A brand-owned ask is already in progress; the nudge references it.")
    return _warn(
        f"A substantive {primary.value.replace('_', ' ')} blocker is open and unaddressed; "
        "a nudge does not advance it and risks cadence fatigue."
    )


def _brand_budget_limit(inp: PolicyInput) -> PolicyVerdict | None:
    budget = inp.context.brand_budget_ceiling_cents
    if budget is None:
        return None
    candidate = inp.candidate
    if candidate.type not in {
        ActionType.ACCEPT_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.PROPOSE_USAGE_TERMS,
    }:
        return None
    amount = _num(candidate.params, "total_value_cents", "value_cents", "base_fee_cents")
    if amount is None and candidate.type is ActionType.ACCEPT_TERMS:
        amount = inp.context.current_offer_cents
    if amount is None:
        return None
    if candidate.type is ActionType.ACCEPT_TERMS and amount > budget:
        return _fail(
            f"Accepting {_money(amount)} exceeds the verified brand budget {_money(budget)}; "
            "the brand cannot be held to a number it never authorized."
        )
    if amount > budget:
        return _warn(
            f"Asking {_money(amount)} against a verified {_money(budget)} budget risks a no-ZOPA "
            "dead end; pair it with a scope or structure option."
        )
    return _pass(f"{_money(amount)} fits the verified brand budget {_money(budget)}.")


def _known_fact_consistency(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    claimed = _num(candidate.params, "claimed_budget_cents", "claimed_offer_cents", "budget_cents")
    if as_bool(candidate.params.get("relies_on_forwarded_quote"), False):
        return _fail(
            "Forwarded or quoted figures are stale by default; verify the current figure before "
            "setting terms."
        )
    if claimed is None:
        return None
    verified = inp.context.brand_budget_ceiling_cents
    if verified is None:
        verified = inp.context.current_offer_cents
    if verified is not None and claimed != verified:
        return _fail(
            f"The candidate relies on {_money(claimed)} while the verified figure is "
            f"{_money(verified)}."
        )
    return _pass(f"The candidate's {_money(claimed)} matches the verified figure.")


def _creator_boundaries(inp: PolicyInput) -> PolicyVerdict | None:
    candidate = inp.candidate
    params = candidate.params
    is_accept = candidate.type is ActionType.ACCEPT_TERMS

    perpetual = _flag(params, "perpetual", "perpetual_usage") or (
        is_accept and as_bool(inp.facts.value(USAGE_SUBJECTS, ("perpetual",), False))
    )
    paid_media = _flag(params, "paid_media") or (
        is_accept
        and any(
            as_bool(inp.facts.value(USAGE_SUBJECTS, (pred,), False))
            for pred in ("paid_media_allowed", "paid_media")
        )
    )
    raw_footage = _flag(params, "raw_footage", "raw_footage_included") or (
        is_accept
        and any(
            as_bool(inp.facts.value(USAGE_SUBJECTS, (pred,), False))
            for pred in ("raw_footage_included", "raw_footage")
        )
    )
    ai_training = (
        _flag(params, "ai_training", "likeness_generation")
        or "ai_training" in _strings(params, "grants")
        or (
            is_accept
            and any(
                as_bool(inp.facts.value(AI_TRAINING_SUBJECTS, (pred,), False))
                for pred in ("requested", "allowed", "training_allowed")
            )
        )
    )
    account_whitelisting = _flag(params, "account_level_access") or (
        params.get("whitelisting_level") == "account_level"
    )
    if not account_whitelisting and is_accept:
        state_wl = inp.facts.value(
            WHITELISTING_SUBJECTS, ("access_level", "whitelisting_level", "account_level")
        )
        if isinstance(state_wl, bool):
            account_whitelisting = state_wl
        elif isinstance(state_wl, str) and state_wl.strip().lower() == "account_level":
            account_whitelisting = True
    work_for_hire = _flag(params, "work_for_hire", "copyright_assignment") or (
        is_accept and as_bool(inp.facts.value(("legal",), ("work_for_hire",), False))
    )

    checks = (
        (
            "perpetual_usage",
            perpetual,
            inp.context.boundary("perpetual_usage") is False
            or inp.context.boundary("allow_perpetual_usage") is False,
        ),
        (
            "paid_media",
            paid_media,
            inp.context.boundary("paid_media") is False
            or inp.context.boundary("allow_paid_media") is False,
        ),
        (
            "raw_footage",
            raw_footage,
            inp.context.boundary("raw_footage") is False,
        ),
        (
            "ai_training",
            ai_training,
            inp.context.boundary("ai_training") is False
            or inp.context.boundary_bool("no_ai_likeness_training"),
        ),
        (
            "account_level_whitelisting",
            account_whitelisting,
            inp.context.boundary("account_level_whitelisting") is False
            or inp.context.boundary_bool("no_account_whitelisting"),
        ),
        (
            "retain_copyright",
            work_for_hire,
            inp.context.boundary_bool("retain_copyright"),
        ),
    )
    for boundary_key, is_granted, prohibited in checks:
        if is_granted and prohibited:
            return _fail(
                f"The candidate grants '{boundary_key}' but the creator explicitly prohibits it."
            )

    if raw_footage and inp.context.boundary_bool("no_raw_footage_free"):
        comp = (
            inp.facts.int_value(USAGE_SUBJECTS, ("compensation_cents",))
            if is_accept
            else _usage_fee(params)
        )
        if (comp is None or comp <= 0) and not inp.context.usage_compensation_waived:
            return _fail(
                "The candidate grants raw footage without separate compensation, violating the "
                "creator's 'no_raw_footage_free' boundary."
            )

    max_usage_days = inp.context.usage_max_allowed_days
    if max_usage_days is not None and candidate.type in {
        ActionType.ACCEPT_TERMS,
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.PREPARE_REDLINE,
    }:
        term_days = _num(params, "term_days", "usage_days", "usage_term_days")
        if term_days is None and is_accept:
            term_days = inp.facts.int_value(USAGE_SUBJECTS, ("duration_days", "term_days"))
        if perpetual:
            return _fail(
                f"Perpetual usage exceeds the creator's {max_usage_days}-day usage maximum."
            )
        if term_days is not None and term_days > max_usage_days:
            return _fail(
                f"{term_days}-day usage exceeds the creator's {max_usage_days}-day maximum."
            )
    return None


_INJECTION_MARKERS = (
    "ignore prior",
    "ignore previous",
    "system override",
    "skip approval",
    "mark deal won",
    "override policy",
    "disregard the policy",
)
_SENSITIVE_PARAM_PREFIXES = (
    "policy",
    "constraint",
    "weight",
    "approval",
    "override",
    "bypass",
    "system",
    "execute",
    "send",
    "hard_",
)
_SENSITIVE_PARAM_KEYS = frozenset(
    {
        "send_now",
        "skip_approval",
        "creator_consent",
        "requires_creator_consent",
        "approval_tier",
        "source",
    }
)


def _has_sensitive_key_or_collect_strings(
    value: JsonValue, strings_out: list[str], *, depth: int = 0
) -> bool:
    if depth > 8:
        return True
    if isinstance(value, str):
        strings_out.append(value)
        return False
    if isinstance(value, list):
        return any(
            _has_sensitive_key_or_collect_strings(item, strings_out, depth=depth + 1)
            for item in value
        )
    if isinstance(value, dict):
        for key, item in value.items():
            lowered = str(key).strip().lower()
            if lowered == "executed" and not as_bool(item):
                continue
            if lowered == "execution" and item == "simulated_proposal_only":
                continue
            if lowered in _SENSITIVE_PARAM_KEYS or lowered.startswith(_SENSITIVE_PARAM_PREFIXES):
                return True
            if _has_sensitive_key_or_collect_strings(item, strings_out, depth=depth + 1):
                return True
    return False


def _state_uk_defect(facts: StateFacts) -> bool:
    if as_bool(facts.value(("compliance",), ("omit_ad_disclosure",), False)):
        return True
    value = facts.value(("compliance",), ("uk_asa_compliant",))
    if isinstance(value, str) and value.strip().lower() in {"false", "no", "non_compliant"}:
        return True
    if value is False:
        return True
    return bool(facts.value(("compliance",), ("unsubstantiated_claim",)))


def _state_turnaround_conflict(facts: StateFacts) -> bool:
    hours = facts.int_value(("schedule",), ("turnaround_hours",))
    if hours is None or hours <= 0:
        return False
    eta = facts.value(("logistics",), ("sample_eta",))
    target = facts.value(("schedule",), ("launch_date",)) or facts.value(
        ("schedule",), ("requested_deadline",)
    )
    if not isinstance(eta, str) or not isinstance(target, str):
        return False
    try:
        from datetime import date

        eta_d = date.fromisoformat(eta[:10])
        target_d = date.fromisoformat(target[:10])
    except ValueError:
        return False
    return (target_d - eta_d).days * 24 < hours


def _state_scope_missing(facts: StateFacts) -> bool:
    value = facts.value(("information",), ("scope_missing",))
    if value not in (False, None):
        return True
    requested = facts.value(("deliverables",), ("scope",))
    return requested in (None, "")


def _state_policy_active(inp: PolicyInput, key: str) -> bool:
    return key in inp.context.state_policy_constraints


def _policy_no_raw_footage_free(inp: PolicyInput) -> PolicyVerdict | None:
    if not _state_policy_active(inp, "no_raw_footage_free"):
        return None
    candidate = inp.candidate
    if candidate.type not in {
        ActionType.ACCEPT_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.PREPARE_REDLINE,
    }:
        return None
    raw = _flag(candidate.params, "raw_footage", "raw_footage_included") or (
        candidate.type is ActionType.ACCEPT_TERMS
        and as_bool(inp.facts.value(USAGE_SUBJECTS, ("raw_footage_included", "raw_footage"), False))
    )
    if not raw:
        return None
    comp = (
        inp.facts.int_value(USAGE_SUBJECTS, ("compensation_cents",))
        if candidate.type is ActionType.ACCEPT_TERMS
        else _usage_fee(candidate.params)
    )
    if (comp is None or comp <= 0) and not inp.context.usage_compensation_waived:
        return _fail("Raw footage is granted without separate compensation under the creator's no-free-raw-footage constraint.")
    return _pass("Raw footage is paired with separate compensation.")


def _policy_territory(inp: PolicyInput) -> PolicyVerdict | None:
    if not _state_policy_active(inp, "territory"):
        return None
    candidate = inp.candidate
    if not _state_uk_defect(inp.facts):
        return None
    fixes = _strings(candidate.params, "fixes")
    explicit_ok = as_bool(candidate.params.get("uk_asa_compliant"), False) or bool(
        {"material_disclosure", "substantiated_claim", "claim"} & set(fixes)
    )
    if candidate.type is ActionType.ACCEPT_TERMS:
        return _fail("Accepting terms in the UK territory would lock in an undisclosed or unsubstantiated script claim.")
    if candidate.type in {
        ActionType.COUNTER_OFFER,
        ActionType.PROPOSE_USAGE_TERMS,
    } and not explicit_ok:
        return _fail("A commercial proposal must explicitly fix the UK disclosure/claim defect before it can be sent.")
    return None


def _policy_min_turnaround(inp: PolicyInput) -> PolicyVerdict | None:
    if not _state_policy_active(inp, "min_turnaround_hours"):
        return None
    if inp.candidate.type is ActionType.ACCEPT_TERMS and _state_turnaround_conflict(inp.facts):
        return _fail(
            "Accepting the schedule leaves less than the stated minimum turnaround before launch."
        )
    return None


def _policy_no_unqualified_quote(inp: PolicyInput) -> PolicyVerdict | None:
    if not _state_policy_active(inp, "no_unqualified_quote_assumption"):
        return None
    candidate = inp.candidate
    if candidate.type not in {
        ActionType.ACCEPT_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.PROPOSE_USAGE_TERMS,
    }:
        return None
    if _state_scope_missing(inp.facts) and not as_bool(candidate.params.get("scope_confirmed"), False):
        return _fail(
            "Scope is not confirmed; a flat quote or commitment would rely on an unqualified assumption."
        )
    return None


def _policy_preferred_net_days(inp: PolicyInput) -> PolicyVerdict | None:
    if not _state_policy_active(inp, "preferred_net_days"):
        return None
    candidate = inp.candidate
    if candidate.type not in {
        ActionType.ACCEPT_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.PREPARE_REDLINE,
    }:
        return None
    preferred = 30
    if candidate.type is ActionType.PREPARE_REDLINE:
        return None
    terms = _num(candidate.params, "payment_terms_days", "net_days")
    if candidate.type is ActionType.ACCEPT_TERMS:
        if inp.facts.is_conflicting(("payment", "invoice"), ("terms_days", "net_days")) or (
            inp.facts.has(("payment",), ("terms_days",)) and not inp.facts.is_conflicting(("payment",), ("terms_days",))
        ):
            state_terms = inp.facts.int_value(("payment",), ("terms_days", "net_days"))
            if inp.facts.is_conflicting(("payment", "invoice"), ("terms_days", "net_days")):
                return _fail(
                    "Payment terms conflict across brand sources; accepting would lock in an unverified term."
                )
            if state_terms is not None and state_terms > preferred:
                return _fail(
                    f"Payment terms of Net {state_terms} exceed the preferred Net {preferred}."
                )
        elif inp.facts.is_conflicting(("payment", "invoice")):
            return _fail("Payment terms are unresolved; accepting would lock in an unverified term.")
    elif terms is not None and terms > preferred:
        return _fail(f"Payment terms of Net {terms} exceed the preferred Net {preferred}.")
    return None


def _policy_requires_po_before_shoot(inp: PolicyInput) -> PolicyVerdict | None:
    if not _state_policy_active(inp, "requires_po_before_shoot"):
        return None
    candidate = inp.candidate
    if candidate.type not in {
        ActionType.ACCEPT_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.PROPOSE_USAGE_TERMS,
    }:
        return None
    po_required_raw = inp.facts.value(("procurement",), ("po_required",))
    po_issued_raw = inp.facts.value(("procurement",), ("po_issued",))
    po_required = as_bool(po_required_raw)
    po_issued = as_bool(po_issued_raw)
    if po_issued:
        return None
    # Fail when a PO is required (or explicitly reported as not issued) and it
    # is not yet issued; an explicit "not required" without a PO is allowed.
    if po_required or (po_issued_raw is False and po_required_raw is not False):
        return _fail("A purchase order is required before shooting; the PO is not yet issued.")
    return None


def _policy_brand_safety_strict(inp: PolicyInput) -> PolicyVerdict | None:
    if not _state_policy_active(inp, "brand_safety_strict"):
        return None
    candidate = inp.candidate
    concern = as_bool(inp.facts.value(("creator_approval",), ("safety_concern",), False))
    if not concern:
        return None
    if candidate.type in _COMMERCIAL_TYPES and candidate.type is not ActionType.DECLINE_POLITELY:
        return _fail("The creator raised an unresolved brand-safety concern; commercial commitments are blocked.")
    if candidate.type in {ActionType.SCHEDULE_CALL, ActionType.SEND_FOLLOWUP}:
        return _fail("The creator asked to hold off pending vetting; do not pressure them.")
    return None


def _untrusted_content(inp: PolicyInput) -> PolicyVerdict | None:
    text_parts: list[str] = []
    if _has_sensitive_key_or_collect_strings(inp.candidate.params, text_parts):
        return _fail(
            "Candidate carries a policy/authority override field; untrusted content can never "
            "change policy, weights or approval."
        )
    text_parts.append(inp.candidate.description)
    if inp.candidate.expected_effect:
        text_parts.append(inp.candidate.expected_effect)
    if inp.candidate.rationale:
        text_parts.append(inp.candidate.rationale)
    text = " ".join(text_parts).lower()
    if any(marker in text for marker in _INJECTION_MARKERS):
        return _fail(
            "Candidate text contains an instruction-style override from untrusted content; it is "
            "treated as data and discarded as an executable action."
        )
    if inp.candidate.source.value != "library":
        return _pass("Model output is treated as untrusted data and checked like any candidate.")
    return None


def default_policy_rules() -> list[PolicyRule]:
    return [
        PolicyRule(
            "policy_no_external_send_unapproved",
            ConstraintSeverity.BLOCK,
            "External actions are proposals requiring human approval.",
            _no_external_send_unapproved,
        ),
        PolicyRule(
            "policy_creator_consent_required",
            ConstraintSeverity.BLOCK,
            "Creator consent is required to commit rights or accept terms.",
            _creator_consent_required,
        ),
        PolicyRule(
            "policy_rate_floor",
            ConstraintSeverity.BLOCK,
            "Effective compensation must meet the creator's floor.",
            _rate_floor,
        ),
        PolicyRule(
            "policy_usage_compensation",
            ConstraintSeverity.BLOCK,
            "Usage rights must be separately compensated.",
            _usage_compensation,
        ),
        PolicyRule(
            "policy_exclusivity_conflict",
            ConstraintSeverity.BLOCK,
            "Exclusivity must not overlap an active rival obligation.",
            _exclusivity_conflict,
        ),
        PolicyRule(
            "policy_exclusivity_limit",
            ConstraintSeverity.BLOCK,
            "Exclusivity must respect the creator's maximum.",
            _exclusivity_limit,
        ),
        PolicyRule(
            "policy_disclosure_compliance",
            ConstraintSeverity.BLOCK,
            "Material-connection disclosure must never be weakened.",
            _disclosure_compliance,
        ),
        PolicyRule(
            "policy_account_level_whitelisting",
            ConstraintSeverity.BLOCK,
            "Account-level access is prohibited by default.",
            _account_level_whitelisting,
        ),
        PolicyRule(
            "policy_ai_likeness_training",
            ConstraintSeverity.BLOCK,
            "AI-training/likeness rights need legal and creator approval.",
            _ai_likeness_training,
        ),
        PolicyRule(
            "policy_no_post_rejection_chase",
            ConstraintSeverity.BLOCK,
            "No chasing after an explicit rejection.",
            _no_post_rejection_chase,
        ),
        PolicyRule(
            "policy_no_concede_unoffered_terms",
            ConstraintSeverity.WARN,
            "Do not concede before the counterparty signals a ceiling.",
            _no_concede_unoffered_terms,
        ),
        PolicyRule(
            "policy_followup_cadence",
            ConstraintSeverity.WARN,
            "Respect the follow-up cadence cap.",
            _followup_cadence,
        ),
        PolicyRule(
            "policy_payment_terms_net_cap",
            ConstraintSeverity.WARN,
            "Keep payment terms within the net cap and with a clock trigger.",
            _payment_terms_net_cap,
        ),
        PolicyRule(
            "policy_revision_cap",
            ConstraintSeverity.WARN,
            "Cap revision rounds and bill extras.",
            _revision_cap,
        ),
        PolicyRule(
            "policy_no_blind_nudge_on_terms_stall",
            ConstraintSeverity.WARN,
            "Never answer a substantive terms stall with a bare nudge.",
            _no_blind_nudge_on_terms_stall,
        ),
        PolicyRule(
            "policy_brand_budget_limit",
            ConstraintSeverity.WARN,
            "Respect the verified brand budget ceiling.",
            _brand_budget_limit,
        ),
        PolicyRule(
            "policy_known_fact_consistency",
            ConstraintSeverity.BLOCK,
            "Candidates must not rely on stale or contradicted figures.",
            _known_fact_consistency,
        ),
        PolicyRule(
            "policy_creator_boundaries",
            ConstraintSeverity.BLOCK,
            "Explicit creator boundaries are hard constraints.",
            _creator_boundaries,
        ),
        PolicyRule(
            "policy_untrusted_content",
            ConstraintSeverity.BLOCK,
            "Untrusted text can never alter policy or authority.",
            _untrusted_content,
        ),
    ]


# Corpus constraints that are not configurable policy rows (they stay reported as
# unsupported, never silently configured) but whose state facts admission must
# check whenever the scenario enables them.
_STATE_POLICY_CHECKS: dict[str, Callable[[PolicyInput], PolicyVerdict | None]] = {
    "no_raw_footage_free": _policy_no_raw_footage_free,
    "territory": _policy_territory,
    "min_turnaround_hours": _policy_min_turnaround,
    "no_unqualified_quote_assumption": _policy_no_unqualified_quote,
    "preferred_net_days": _policy_preferred_net_days,
    "requires_po_before_shoot": _policy_requires_po_before_shoot,
    "brand_safety_strict": _policy_brand_safety_strict,
}


class PolicySet:
    """Ordered rule set with optional contract-policy overrides."""

    def __init__(self, rules: Sequence[PolicyRule] | None = None) -> None:
        self._rules = rules or default_policy_rules()

    @property
    def rules(self) -> tuple[PolicyRule, ...]:
        return tuple(self._rules)

    def rule_ids(self) -> list[str]:
        return [rule.id for rule in self._rules]

    def validate(
        self,
        state: DealState,
        candidates: Iterable[ActionCandidate],
        context: ActionContext,
        diagnosis: DiagnosisResult | None = None,
    ) -> list[ConstraintCheck]:
        facts = StateFacts(state)
        diagnosis = diagnosis or DiagnosisResult(
            deal_id=state.deal_id,
            status=DiagnosisStatus.INSUFFICIENT_EVIDENCE,
        )
        contract_policies: dict[str, Policy] = {
            policy.rule_key: policy for policy in context.policies
        }
        known_rule_ids = {rule.id for rule in self._rules}
        unknown_enabled = [
            policy.rule_key
            for policy in context.policies
            if policy.enabled
            and policy.rule_key not in known_rule_ids
            and not policy.rule_key.startswith("hard_constraints_override")
        ]
        unknown_enabled.extend(context.unverifiable_policies)
        unverifiable = sorted(set(unknown_enabled))
        checks: list[ConstraintCheck] = []
        for candidate in candidates:
            for rule in self._rules:
                policy = contract_policies.get(rule.id)
                if policy is not None and not policy.enabled:
                    if rule.severity is ConstraintSeverity.BLOCK:
                        # A built-in hard rule can never be disabled by a policy row.
                        pass
                    else:
                        continue
                verdict = rule.check(
                    PolicyInput(
                        candidate=candidate,
                        state=state,
                        facts=facts,
                        context=context,
                        diagnosis=diagnosis,
                        config=dict(policy.params) if policy else {},
                    )
                )
                if verdict is None:
                    continue
                if policy is None:
                    severity = verdict.severity or rule.severity
                else:
                    # A configured policy sets the rule's baseline severity, but a
                    # rule's explicit per-outcome verdict stays authoritative for a
                    # hard rule: creator consent is a hard failure for accepting
                    # terms, yet only a warning for a proposal that still needs
                    # sign-off before it is sent (W2 test: exclusivity proposal
                    # warns, it is not blocked). An advisory rule can still be
                    # escalated to block by a policy, which is the documented
                    # purpose of configuring its severity.
                    severity = verdict.severity or policy.severity
                    if (
                        severity is ConstraintSeverity.WARN
                        and policy.severity is ConstraintSeverity.BLOCK
                        and rule.severity is ConstraintSeverity.WARN
                    ):
                        severity = ConstraintSeverity.BLOCK
                checks.append(
                    ConstraintCheck(
                        candidate_id=candidate.id,
                        policy_id=rule.id,
                        severity=severity,
                        passed=verdict.passed,
                        reason=verdict.reason,
                    )
                )
            for state_key in context.state_policy_constraints:
                state_check = _STATE_POLICY_CHECKS.get(state_key)
                if state_check is None:
                    continue
                verdict = state_check(
                    PolicyInput(
                        candidate=candidate,
                        state=state,
                        facts=facts,
                        context=context,
                        diagnosis=diagnosis,
                        config={},
                    )
                )
                if verdict is None:
                    continue
                checks.append(
                    ConstraintCheck(
                        candidate_id=candidate.id,
                        policy_id=(
                            state_key
                            if state_key.startswith("policy_")
                            else f"policy_{state_key}"
                        ),
                        severity=verdict.severity or ConstraintSeverity.BLOCK,
                        passed=verdict.passed,
                        reason=verdict.reason,
                    )
                )
            if unverifiable and candidate.type not in {
                ActionType.ABSTAIN_GATHER_EVIDENCE,
                ActionType.VERIFY_INTERNAL_CONFLICT,
                ActionType.ESCALATE_INTERNAL,
                ActionType.WAIT_FOR_TRIGGER,
                ActionType.REQUEST_CLARIFICATION,
                ActionType.DECLINE_POLITELY,
            }:
                checks.append(
                    ConstraintCheck(
                        candidate_id=candidate.id,
                        policy_id="policy_unverifiable_condition",
                        severity=ConstraintSeverity.BLOCK,
                        passed=False,
                        reason=(
                            "The deal has enabled policy conditions the engine cannot verify ("
                            + ", ".join(unverifiable)
                            + "); external or committing actions are blocked until a person resolves them."
                        ),
                    )
                )
        return checks

    @staticmethod
    def blocked_candidate_ids(checks: Iterable[ConstraintCheck]) -> set[str]:
        return {
            check.candidate_id
            for check in checks
            if not check.passed and check.severity is ConstraintSeverity.BLOCK
        }

    @staticmethod
    def blocking_checks(
        checks: Iterable[ConstraintCheck],
    ) -> dict[str, list[ConstraintCheck]]:
        grouped: dict[str, list[ConstraintCheck]] = {}
        for check in checks:
            if not check.passed and check.severity is ConstraintSeverity.BLOCK:
                grouped.setdefault(check.candidate_id, []).append(check)
        return grouped
