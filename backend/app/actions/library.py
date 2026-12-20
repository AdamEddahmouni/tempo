"""Structured intervention library and deterministic candidate generation.

Design rules (from the W3 intervention taxonomy and the W2 assignment):

* Every candidate is a *proposal*: nothing is sent, signed, paid or committed.
  ``params["execution"]`` is always ``simulated_proposal_only``.
* Candidates are generated from structured deal facts, never by interpreting
  raw event text as instructions.
* Alternatives must be materially different (different action type or
  different commercial structure), not rewordings of one action.
* A substantive terms/budget/legal blocker is never answered by a bare
  follow-up alone: the library always offers at least one intervention that
  changes the terms.
* Optional LLM proposals are validated against this library's contract and can
  never change policies, approval tiers or consent flags; see
  :mod:`app.actions.proposals`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.actions.context import (
    AI_TRAINING_SUBJECTS,
    BUDGET_SUBJECTS,
    CONSENT_SUBJECTS,
    DISCLOSURE_SUBJECTS,
    EXCLUSIVITY_SUBJECTS,
    OFFER_SUBJECTS,
    PAYMENT_SUBJECTS,
    REJECTION_SUBJECTS,
    REVISION_SUBJECTS,
    USAGE_SUBJECTS,
    WHITELISTING_SUBJECTS,
    ActionContext,
    StateFacts,
    as_bool,
    as_int,
)
from app.domain.base import JsonValue
from app.domain.context import Claim, DealState, EvidenceRef, PartyRole
from app.domain.intelligence import (
    ActionCandidate,
    ActionType,
    ApprovalTier,
    BlockerCode,
    CandidateSource,
    DiagnosisResult,
    DiagnosisStatus,
    EffortLevel,
)

CONFIDENCE_FLOOR = 0.45

# Codes whose root presence means a commercial term is genuinely open, so a
# counter or usage proposal can still be the right move alongside an approval.
_TERMS_CODES = frozenset(
    {
        BlockerCode.TERMS_COMPENSATION,
        BlockerCode.TERMS_USAGE_RIGHTS,
        BlockerCode.TERMS_EXCLUSIVITY,
        BlockerCode.BUDGET_MISMATCH,
        BlockerCode.CONTRACT_LEGAL,
    }
)
_ROOT_ROLES = frozenset({"root_cause", "interacting_root"})
MAX_CANDIDATES = 16
MAX_LLM_EXCERPT = 400

SUBSTANTIVE_BLOCKERS = frozenset(
    {
        BlockerCode.TERMS_USAGE_RIGHTS,
        BlockerCode.TERMS_EXCLUSIVITY,
        BlockerCode.TERMS_COMPENSATION,
        BlockerCode.CONTRACT_LEGAL,
        BlockerCode.BUDGET_MISMATCH,
        BlockerCode.PAYMENT_ISSUE,
        BlockerCode.INTERNAL_APPROVAL,
        BlockerCode.MISSING_INFORMATION,
        BlockerCode.EXPLICIT_REJECTION,
        BlockerCode.CONFLICTING_INFORMATION,
    }
)

DEFAULT_TIER: dict[ActionType, ApprovalTier] = {
    ActionType.ABSTAIN_GATHER_EVIDENCE: ApprovalTier.TIER_A_INTERNAL,
    ActionType.VERIFY_INTERNAL_CONFLICT: ApprovalTier.TIER_A_INTERNAL,
    ActionType.ESCALATE_INTERNAL: ApprovalTier.TIER_A_INTERNAL,
    ActionType.WAIT_FOR_TRIGGER: ApprovalTier.TIER_A_INTERNAL,
    ActionType.REQUEST_CLARIFICATION: ApprovalTier.TIER_B_EXTERNAL_INFO,
    ActionType.SEND_FOLLOWUP: ApprovalTier.TIER_B_EXTERNAL_INFO,
    ActionType.SCHEDULE_CALL: ApprovalTier.TIER_B_EXTERNAL_INFO,
    ActionType.INVOICE_FOLLOWUP: ApprovalTier.TIER_B_EXTERNAL_INFO,
    ActionType.PROPOSE_USAGE_TERMS: ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
    ActionType.COUNTER_OFFER: ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
    ActionType.ACCEPT_TERMS: ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
    ActionType.PREPARE_REDLINE: ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
    ActionType.DECLINE_POLITELY: ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
}


def format_money(cents: int | None) -> str:
    if cents is None:
        return "an unpriced amount"
    return f"${cents / 100:,.0f}"


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


@dataclass
class _Signals:
    """Facts the generators need, computed once from the state/diagnosis."""

    facts: StateFacts
    ctx: ActionContext
    diagnosis: DiagnosisResult
    primary: BlockerCode | None
    top_confidence: float
    status: DiagnosisStatus

    perpetual: bool
    paid_media: bool
    raw_footage: bool
    usage_compensation: int
    usage_days: int | None
    whitelisting_level: str | None
    ai_training: bool
    exclusivity_days: int | None
    exclusivity_conflict: str | None
    rivals: tuple[str, ...]
    uncovered_rivals: tuple[str, ...]
    exclusivity_max: int
    brand_budget: int | None
    offer: int | None
    floor: int | None
    creator_consent: bool
    disclosure_issue: bool
    revisions: int | None
    payment_issue: bool
    rejection: bool
    waiting_on_brand: bool
    waiting_on_creator: bool
    silence_days: int | None
    last_brand_contact: str | None
    approval_gated: bool = False
    signoff_gate: bool = False
    # Primary internal approval still open, but inside a committed window.
    approval_window: bool = False
    root_codes: frozenset[BlockerCode] = frozenset()
    primary_sub: str | None = None
    legal_risks: tuple[tuple[str, str, Claim], ...] = ()
    noncash: bool = False
    execution_pending: bool = False
    creator_approval_status: str | None = None
    rights_rejected: bool = False

    @classmethod
    def build(
        cls,
        state: DealState,
        diagnosis: DiagnosisResult,
        context: ActionContext,
    ) -> _Signals:
        facts = StateFacts(state)
        primary = diagnosis.primary_code if diagnosis.status is DiagnosisStatus.DIAGNOSED else None
        top_confidence = diagnosis.hypotheses[0].confidence if diagnosis.hypotheses else 0.0

        waiting_parties = {item.party for item in state.waiting_on}
        waiting_parties.update(
            dependency.owner
            for dependency in state.dependencies
            if dependency.status.value in {"open", "in_progress", "blocked"}
        )
        waiting_on_brand = PartyRole.BRAND in waiting_parties
        waiting_on_creator = PartyRole.CREATOR in waiting_parties

        disclosure_status = facts.value(DISCLOSURE_SUBJECTS, ("status",))
        disclosure_issue = disclosure_status in {
            "missing",
            "buried",
            "weakened",
            "omitted",
        } or as_bool(facts.value(DISCLOSURE_SUBJECTS, ("weakened", "omitted"), False))
        # A brand ask to drop or soften the ad disclosure (W1 records it under
        # ``compliance``) is the same problem as a weakened disclosure.
        disclosure_issue = disclosure_issue or as_bool(
            facts.value(("compliance",), ("omit_ad_disclosure", "weaken_ad_disclosure"), False)
        )

        whitelisting_raw = facts.value(
            WHITELISTING_SUBJECTS, ("access_level", "whitelisting_level", "account_level")
        )
        if isinstance(whitelisting_raw, bool):
            whitelisting_level = "account_level" if whitelisting_raw else None
        elif whitelisting_raw is not None:
            whitelisting_level = str(whitelisting_raw)
        else:
            whitelisting_level = None

        rejection = (
            primary is BlockerCode.EXPLICIT_REJECTION
            or any(h.code is BlockerCode.EXPLICIT_REJECTION for h in diagnosis.hypotheses)
            or as_bool(facts.value(REJECTION_SUBJECTS, ("rejected", "status"), False))
            or bool(facts.rejected(REJECTION_SUBJECTS, ("status", "rejected")))
        )
        if isinstance(facts.value(REJECTION_SUBJECTS, ("status",)), str) and str(
            facts.value(REJECTION_SUBJECTS, ("status",))
        ).lower() in {"rejected", "declined", "lost"}:
            rejection = True

        payment_issue = primary is BlockerCode.PAYMENT_ISSUE or facts.has(PAYMENT_SUBJECTS)

        silence_days: int | None = None
        if context.recent_outbound_at is not None:
            silence_days = context.business_days_since(context.recent_outbound_at)
        else:
            waiting_since = [item.since for item in state.waiting_on if item.since is not None]
            if waiting_since:
                silence_days = context.business_days_since(min(waiting_since))

        # A pending internal approval with no open commercial term at root: the
        # next move is a status check, escalation or wait, never a counteroffer.
        terms_open = any(
            h.code in _TERMS_CODES
            and h.causal_role is not None
            and h.causal_role.value in _ROOT_ROLES
            for h in diagnosis.hypotheses
        )
        approval_gated = primary is BlockerCode.INTERNAL_APPROVAL and not terms_open
        signoff_gate = primary is BlockerCode.INTERNAL_APPROVAL and any(
            h.code is BlockerCode.INTERNAL_APPROVAL and h.sub_code == "creator_signoff"
            for h in diagnosis.hypotheses
        )

        approval_window = primary is BlockerCode.INTERNAL_APPROVAL and any(
            h.code is BlockerCode.INTERNAL_APPROVAL and h.sub_code == "approval_in_window"
            for h in diagnosis.hypotheses
        )

        contact_claim = facts.best(("contact", "brand_contact"), ("name", "turnover"))
        last_brand_contact = str(contact_claim.value) if contact_claim is not None else None

        primary_hyp = next(
            (
                h
                for h in diagnosis.hypotheses
                if h.code is primary and h.causal_role is not None
            ),
            None,
        )
        primary_sub = primary_hyp.sub_code if primary_hyp is not None else None
        root_codes = frozenset(
            h.code
            for h in diagnosis.hypotheses
            if h.causal_role is not None and h.causal_role.value in _ROOT_ROLES
        )
        legal_risks: list[tuple[str, str, Claim]] = []
        legal_labels = {
            "work_for_hire": "work-for-hire copyright assignment",
            "ai_training_clause": "AI training / likeness clause",
            "uncapped_indemnity": "uncapped indemnity",
            "unilateral_termination": "unilateral termination right",
            "perpetual_worldwide_license": "perpetual worldwide license",
            "kill_fee_pct_post_shoot": "kill-fee term after shoot",
            "review_required": "contract wording held for legal review",
        }
        for pred, label in legal_labels.items():
            claim = facts.best(("legal",), (pred,))
            if claim is None:
                continue
            value = claim.value
            if value is None or value is False:
                continue
            if (
                pred == "kill_fee_pct_post_shoot"
                and isinstance(value, (int, float))
                and value >= 25
                and claim.party is PartyRole.CREATOR
            ):
                continue
            legal_risks.append((pred, label, claim))
        revision_values: list[int] = []
        for claim in facts.matching(("deliverables",), ("revision_rounds_included",)):
            if claim.value == "unlimited":
                revision_values.append(99)
            elif isinstance(claim.value, int) and not isinstance(claim.value, bool):
                revision_values.append(claim.value)
        if revision_values:
            revisions_value: int | None = max(revision_values)
        else:
            revisions_value = as_int(
                facts.value(REVISION_SUBJECTS, ("rounds", "count")), None
            )
        noncash = any(
            as_bool(facts.value(subjects, ("noncash_offered",), False))
            for subjects in (("budget", "compensation"),)
        )
        approval_claim = facts.best(("creator_approval",), ("status",))
        creator_approval_status = (
            str(approval_claim.value) if approval_claim is not None else None
        )
        execution_pending = any(
            as_bool(facts.value(("contract",), (pred,), False))
            for pred in ("execution_pending", "signature_pending")
        )
        rights_rejected = any(
            claim.subject == "usage_rights"
            and claim.predicate in {"paid_media", "ai_training", "raw_footage"}
            and claim.value is True
            for claim in facts.rejected()
        ) or as_bool(
            facts.value(("creator_consent",), ("revoked", "withdrawn", "rescinded"), False)
        )

        return cls(
            facts=facts,
            ctx=context,
            diagnosis=diagnosis,
            primary=primary,
            top_confidence=top_confidence,
            status=diagnosis.status,
            perpetual=as_bool(facts.value(USAGE_SUBJECTS, ("perpetual",), False)),
            paid_media=any(
                as_bool(facts.value(USAGE_SUBJECTS, (pred,), False))
                for pred in ("paid_media_allowed", "paid_media")
            ),
            raw_footage=any(
                as_bool(facts.value(USAGE_SUBJECTS, (pred,), False))
                for pred in ("raw_footage_included", "raw_footage")
            ),
            usage_compensation=as_int(
                facts.value(
                    USAGE_SUBJECTS, ("compensation_cents", "paid_media_compensation_cents")
                ),
                0,
            )
            or 0,
            usage_days=as_int(facts.value(USAGE_SUBJECTS, ("duration_days", "term_days"))),
            whitelisting_level=whitelisting_level,
            ai_training=as_bool(
                facts.value(
                    AI_TRAINING_SUBJECTS, ("requested", "allowed", "training_allowed"), False
                )
            ),
            exclusivity_days=as_int(facts.value(EXCLUSIVITY_SUBJECTS, ("duration_days", "days"))),
            exclusivity_conflict=context.exclusivity_conflict,
            rivals=context.rival_obligations,
            uncovered_rivals=context.uncovered_rivals,
            exclusivity_max=context.exclusivity_max_allowed_days,
            brand_budget=context.brand_budget_ceiling_cents,
            offer=context.current_offer_cents,
            floor=context.rate_floor,
            creator_consent=context.creator_consent_verified,
            disclosure_issue=disclosure_issue,
            revisions=revisions_value,
            payment_issue=payment_issue,
            rejection=rejection,
            waiting_on_brand=waiting_on_brand,
            waiting_on_creator=waiting_on_creator,
            silence_days=silence_days,
            last_brand_contact=last_brand_contact,
            approval_gated=approval_gated,
            signoff_gate=signoff_gate,
            approval_window=approval_window,
            root_codes=root_codes,
            primary_sub=primary_sub,
            legal_risks=tuple(legal_risks),
            noncash=noncash,
            execution_pending=execution_pending,
            creator_approval_status=creator_approval_status,
            rights_rejected=rights_rejected,
        )

    # -- convenience --------------------------------------------------------
    def is_primary(self, *codes: BlockerCode) -> bool:
        return self.primary in codes

    def touches_usage(self) -> bool:
        return (
            self.perpetual
            or self.paid_media
            or self.raw_footage
            or self.usage_days is not None
            or self.whitelisting_level is not None
            or self.is_primary(BlockerCode.TERMS_USAGE_RIGHTS)
        )

    def touches_compensation(self) -> bool:
        return self.offer is not None or self.is_primary(
            BlockerCode.TERMS_COMPENSATION,
            BlockerCode.BUDGET_MISMATCH,
            BlockerCode.TERMS_USAGE_RIGHTS,
        )

    def talent_usage_quote(self) -> tuple[int, int] | None:
        """The creator side's own usage quote as (fee_cents, days), when stated."""

        quotes = [
            c
            for c in self.facts.matching(USAGE_SUBJECTS, ("fee_ask_cents",))
            if c.party is not None and c.party.value in ("creator", "manager")
        ]
        for quote in sorted(
            quotes, key=lambda c: c.valid_from or datetime.min.replace(tzinfo=timezone.utc), reverse=True
        ):
            fee = as_int(quote.value)
            event = quote.evidence[0].event_id if quote.evidence else None
            days = next(
                (
                    as_int(c.value)
                    for c in self.facts.matching(USAGE_SUBJECTS, ("duration_days",))
                    if c.party == quote.party and c.evidence and c.evidence[0].event_id == event
                ),
                None,
            )
            if fee and days:
                return fee, days
        return None

    def usage_term(self) -> int:
        # The menu term stays a bounded 60-day starting point (its candidate id is
        # part of the W8 contract); a talent quote for another term is pro-rated.
        base = min(self.usage_days or 60, 60)
        limit = self.ctx.usage_max_allowed_days
        return min(base, limit) if limit is not None and limit > 0 else base

    def usage_price(self) -> int:
        """A starting rights line, always grounded in a stated or floor value.

        The creator side's own quote wins (pro rata to the menu term), so the
        offer never contradicts a price the agency already put in writing.
        """

        if self.usage_compensation > 0:
            return self.usage_compensation
        quote = self.talent_usage_quote()
        if quote is not None:
            fee, days = quote
            return max(10000, round(fee * self.usage_term() / days / 5000) * 5000)
        anchor = self.floor or self.offer or 0
        return max(10000, round(anchor * 0.25 / 100.0) * 100) if anchor else 10000

    def base_offer(self) -> int:
        """The brand's figure as a base fee, never stacking a usage line past its total.

        The brand states an authorized total, not a base fee. When a separate
        usage line is drafted on top, keep base + usage within that total if the
        creator's floor still fits; otherwise leave the figure alone (the brand
        budget rule then reports the gap honestly).
        """

        offer = self.offer or self.floor or 0
        if self.brand_budget is not None and self.floor:
            affordable = self.brand_budget - self.usage_price()
            if offer + self.usage_price() > self.brand_budget and affordable >= self.floor:
                return affordable
        return offer

    def carveouts(self) -> list[str]:
        """Every rival obligation the final exclusivity clause must carve out."""

        return list(self.rivals)

    def desired_exclusivity_days(self) -> int:
        proposed = (
            self.exclusivity_days if self.exclusivity_days is not None else self.exclusivity_max
        )
        return max(0, min(proposed, self.exclusivity_max))

    def open_item(self) -> str:
        if self.primary is not None:
            return self.primary.value.replace("_", " ")
        return "the open commercial items"


@dataclass
class _Draft:
    key: str
    type: ActionType
    description: str
    expected_effect: str
    params: dict[str, JsonValue] = field(default_factory=dict)
    target_party: PartyRole | None = None
    effort: EffortLevel = EffortLevel.LOW
    approval_tier: ApprovalTier | None = None
    requires_creator_consent: bool = False
    rationale: str | None = None
    evidence: list[EvidenceRef] = field(default_factory=list)


_COMMERCIAL_TYPES = frozenset(
    {ActionType.COUNTER_OFFER, ActionType.PROPOSE_USAGE_TERMS, ActionType.ACCEPT_TERMS}
)
_DISCLOSURE_TERM = (
    "Clear #ad / paid-partnership disclosure stays at the start of every post and is not "
    "weakened or buried."
)


class _Builder:
    """Collects drafts, removes semantic duplicates and assigns stable ids."""

    def __init__(self, *, disclosure_issue: bool = False) -> None:
        self._candidates: list[ActionCandidate] = []
        self._seen: dict[str, str] = {}
        self._disclosure_issue = disclosure_issue

    def add(self, draft: _Draft) -> None:
        if len(self._candidates) >= MAX_CANDIDATES:
            return
        params = dict(draft.params)
        params.setdefault("execution", "simulated_proposal_only")
        description = draft.description
        if self._disclosure_issue and draft.type in _COMMERCIAL_TYPES:
            # A commercial message sent while a disclosure problem is on record
            # must carry the remediation, never silently accept the weakened form.
            params["disclosure_required"] = True
            params["disclosure_remediation"] = _DISCLOSURE_TERM
            description = f"{description} {_DISCLOSURE_TERM}"
        signature = json.dumps(
            {"type": draft.type.value, "params": params},
            sort_keys=True,
            ensure_ascii=True,
        )
        if signature in self._seen:
            return
        base_id = f"act_{_slug(draft.key)}"
        candidate_id = base_id
        suffix = 2
        existing_ids = {candidate.id for candidate in self._candidates}
        while candidate_id in existing_ids:
            candidate_id = f"{base_id}_v{suffix}"
            suffix += 1
        self._seen[signature] = candidate_id
        self._candidates.append(
            ActionCandidate(
                id=candidate_id,
                type=draft.type,
                target_party=draft.target_party,
                params=params,
                description=description,
                expected_effect=draft.expected_effect,
                effort=draft.effort,
                source=CandidateSource.LIBRARY,
                approval_tier=draft.approval_tier or DEFAULT_TIER.get(draft.type),
                requires_creator_consent=draft.requires_creator_consent,
                rationale=draft.rationale,
                evidence=draft.evidence,
            )
        )

    def finish(self) -> list[ActionCandidate]:
        return list(self._candidates)


class CandidateLibrary:
    """Deterministic intervention library.

    Each generator is independent and only adds candidates when the structured
    facts justify them, so the same state always yields the same list.
    """

    def generate(
        self,
        state: DealState,
        diagnosis: DiagnosisResult,
        context: ActionContext,
    ) -> list[ActionCandidate]:
        signals = _Signals.build(state, diagnosis, context)
        builder = _Builder(disclosure_issue=signals.disclosure_issue)
        insufficient = signals.status is DiagnosisStatus.INSUFFICIENT_EVIDENCE
        has_conflict_root = BlockerCode.CONFLICTING_INFORMATION in signals.root_codes
        commercial_allowed = (
            not insufficient
            and not signals.rejection
            and not signals.rights_rejected
            and not has_conflict_root
        )
        commercial_root = bool(
            signals.root_codes
            & {
                BlockerCode.TERMS_COMPENSATION,
                BlockerCode.BUDGET_MISMATCH,
                BlockerCode.TERMS_USAGE_RIGHTS,
            }
        )
        generators: list[tuple[bool, object]] = [
            (True, self._abstention_or_wait),
            (True, self._verify_conflicts),
            (True, self._clarifications),
            (True, self._scheduling_options),
            (
                commercial_allowed
                and BlockerCode.TERMS_USAGE_RIGHTS in signals.root_codes,
                self._usage_options,
            ),
            (commercial_allowed and commercial_root, self._compensation_options),
            (not insufficient and not signals.rejection, self._redlines),
            (True, self._escalations),
            (
                not insufficient
                and not signals.rejection
                and (
                    len(signals.root_codes) >= 2
                    or BlockerCode.CONFLICTING_INFORMATION in signals.root_codes
                ),
                self._alignment_call,
            ),
            (not signals.rejection, self._payment_followup),
            (not signals.rejection, self._targeted_followup),
            (True, self._decline_or_park),
            (commercial_allowed, self._accept_option),
        ]
        for enabled, generator in generators:
            if enabled:
                generator(builder, signals)  # type: ignore[operator]
        return builder.finish()

    # -- generators ---------------------------------------------------------
    def _abstention_or_wait(self, builder: _Builder, s: _Signals) -> None:
        self._wait_option(builder, s)
        conflicted = s.facts.is_conflicting()
        below_floor = s.status is DiagnosisStatus.DIAGNOSED and s.top_confidence < CONFIDENCE_FLOOR
        if s.status is DiagnosisStatus.INSUFFICIENT_EVIDENCE or below_floor or conflicted:
            questions = list(s.diagnosis.unknowns) or list(s.facts.state.unknowns)
            builder.add(
                _Draft(
                    key="gather_evidence",
                    type=ActionType.ABSTAIN_GATHER_EVIDENCE,
                    description=(
                        "Hold commercial moves and gather the missing evidence before taking a position."
                    ),
                    expected_effect=(
                        "Prevents a guess from becoming a client-facing commitment; "
                        "nothing is sent."
                    ),
                    params={
                        "do_not_send": True,
                        "open_questions": questions[:3],
                        "reason": (
                            "insufficient_evidence"
                            if s.status is DiagnosisStatus.INSUFFICIENT_EVIDENCE
                            else "conflicting_or_low_confidence"
                        ),
                    },
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_A_INTERNAL,
                    rationale="Abstention is preferred over a fabricated blocker.",
                )
            )

        if s.status is DiagnosisStatus.NO_ACTIVE_BLOCKER:
            trigger = s.ctx.next_trigger_at.isoformat() if s.ctx.next_trigger_at else None
            builder.add(
                _Draft(
                    key="healthy_wait",
                    type=ActionType.WAIT_FOR_TRIGGER,
                    description="No active blocker: wait for the next trigger instead of creating pressure.",
                    expected_effect="Preserves goodwill and re-surfaces the deal when something changes.",
                    params={
                        "trigger_at": trigger,
                        "watch": "Re-evaluate on the next event or the trigger date.",
                        "reason": "healthy_wait",
                    },
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_A_INTERNAL,
                    rationale="A healthy wait is a valid decision, not a failure to act.",
                )
            )

    def _wait_option(self, builder: _Builder, s: _Signals) -> None:
        """A deliberate wait is only offered when there is something to wait for."""

        if s.status is DiagnosisStatus.NO_ACTIVE_BLOCKER:
            return  # the healthy-wait draft already covers it
        trigger = s.ctx.next_trigger_at
        recently_touched = (
            s.ctx.recent_outbound_at is not None
            and s.ctx.business_days_since(s.ctx.recent_outbound_at) < 2
        )
        if trigger is None and not recently_touched and not s.approval_window:
            return
        builder.add(
            _Draft(
                key="wait_for_trigger",
                type=ActionType.WAIT_FOR_TRIGGER,
                description="Wait for the known trigger instead of adding pressure before it is due.",
                expected_effect="Avoids counterproductive nagging while keeping the deal watched.",
                params={
                    "trigger_at": iso(trigger),
                    "watch": "Re-evaluate on the trigger date or any incoming event.",
                    "recent_touch": recently_touched,
                },
                effort=EffortLevel.LOW,
                approval_tier=ApprovalTier.TIER_A_INTERNAL,
                rationale="Cadence and goodwill are resources too.",
            )
        )

    def _verify_conflicts(self, builder: _Builder, s: _Signals) -> None:
        consent_gap = not s.creator_consent and (
            s.perpetual or s.exclusivity_days is not None or s.ai_training
        )
        if (
            s.facts.is_conflicting()
            or s.exclusivity_conflict
            or consent_gap
            or s.whitelisting_level is not None
        ):
            checks = ["active_roster_exclusivity"]
            if consent_gap or s.whitelisting_level:
                checks.append("creator_consent")
            checks.append("rate_floor_and_usage_compensation")
            builder.add(
                _Draft(
                    key="verify_internal_conflict",
                    type=ActionType.VERIFY_INTERNAL_CONFLICT,
                    description="Verify roster exclusivity, creator consent and compensation floor internally.",
                    expected_effect=(
                        "Confirms a hard constraint before any external commitment; "
                        "internal only, nothing is sent."
                    ),
                    params={"checks": checks, "read_only": True},
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_A_INTERNAL,
                    rationale="Hard constraints are checked against real records, not the thread alone.",
                    evidence=s.facts.quoted_evidence(EXCLUSIVITY_SUBJECTS)
                    + s.facts.quoted_evidence(CONSENT_SUBJECTS, limit=1),
                )
            )

    def _clarifications(self, builder: _Builder, s: _Signals) -> None:
        asks: list[tuple[str, str, PartyRole, list[EvidenceRef]]] = []
        if (s.brand_budget is None or s.facts.is_conflicting(BUDGET_SUBJECTS)) and not (
            s.approval_gated and s.brand_budget is not None
        ):
            asks.append(
                (
                    "confirm_budget",
                    "Confirm the authorized total budget, whether it is incremental, and who can approve it.",
                    PartyRole.BRAND,
                    s.facts.quoted_evidence(BUDGET_SUBJECTS),
                )
            )
        if s.usage_days is None and (
            s.perpetual or s.paid_media or s.is_primary(BlockerCode.TERMS_USAGE_RIGHTS)
        ):
            asks.append(
                (
                    "confirm_usage_scope",
                    "Confirm term length, channels, paid-media scope, whitelisting level and renewal option.",
                    PartyRole.BRAND,
                    s.facts.quoted_evidence(USAGE_SUBJECTS),
                )
            )
        if s.whitelisting_level is not None and not s.creator_consent:
            asks.append(
                (
                    "confirm_whitelisting_consent",
                    "Confirm whether content-level or account-level whitelisting is acceptable and at what fee.",
                    PartyRole.CREATOR,
                    s.facts.quoted_evidence(WHITELISTING_SUBJECTS),
                )
            )
        promised = s.facts.best(("information",), ("promised",))
        if promised is not None:
            asks.insert(
                0,
                (
                    "request_promised_details",
                    "Request the promised brief/details and confirm any missing timeline, shipping ETA or scope.",
                    PartyRole.BRAND,
                    promised.evidence,
                ),
            )
        scope_missing = s.facts.best(("information",), ("scope_missing",))
        if scope_missing is not None and not s.is_primary(BlockerCode.COMMUNICATION_SILENCE):
            asks.insert(
                0,
                (
                    "confirm_scope",
                    "Ask for deliverables, platforms, timeline, budget and usage before giving any quote.",
                    PartyRole.BRAND,
                    scope_missing.evidence,
                ),
            )
        if BlockerCode.CONFLICTING_INFORMATION in s.root_codes and not asks:
            evidence = (
                s.facts.quoted_evidence(BUDGET_SUBJECTS, limit=1)
                or s.facts.quoted_evidence(USAGE_SUBJECTS, limit=1)
                or s.facts.quoted_evidence(EXCLUSIVITY_SUBJECTS, limit=1)
            )
            asks.append(
                (
                    "confirm_conflicting_terms",
                    "Ask which written term governs where the thread and paper conflict, and request corrected paper.",
                    PartyRole.BRAND,
                    evidence,
                )
            )
        if s.noncash:
            asks.append(
                (
                    "clarify_noncash_value",
                    "Ask whether the noncash item is extra or replaces cash, and its fair market value.",
                    PartyRole.BRAND,
                    s.facts.quoted_evidence(BUDGET_SUBJECTS, limit=2),
                )
            )
        if (
            s.is_primary(BlockerCode.CONTRACT_LEGAL)
            and s.primary_sub == "legal_review"
        ):
            asks.append(
                (
                    "confirm_legal_redline",
                    "Confirm the exact clause legal wants changed, and who can approve it.",
                    PartyRole.BRAND,
                    s.facts.quoted_evidence(("legal",), limit=2),
                )
            )
        if s.approval_gated and not s.signoff_gate and not s.approval_window:
            asks.insert(
                0,
                (
                    "confirm_approval_status",
                    "Ask where the internal approval sits, who signs off and the expected decision date.",
                    PartyRole.BRAND,
                    s.facts.quoted_evidence(("approval",), limit=1),
                ),
            )
        if s.payment_issue:
            asks.append(
                (
                    "confirm_payment_status",
                    "Share the PO number, vendor/W-9 status and the payment trigger date.",
                    PartyRole.BRAND,
                    s.facts.quoted_evidence(PAYMENT_SUBJECTS),
                )
            )
        if not s.creator_consent and (
            s.perpetual or s.ai_training or s.exclusivity_days is not None
        ):
            asks.append(
                (
                    "confirm_creator_consent",
                    "Confirm creator comfort with the proposed rights, exclusivity and compensation.",
                    PartyRole.CREATOR,
                    s.facts.quoted_evidence(CONSENT_SUBJECTS, limit=1)
                    + s.facts.quoted_evidence(USAGE_SUBJECTS, limit=1),
                )
            )

        for key, ask, target, evidence in asks[:4]:
            builder.add(
                _Draft(
                    key=key,
                    type=ActionType.REQUEST_CLARIFICATION,
                    description=ask,
                    expected_effect="Turns an unknown into a verified fact before money moves.",
                    params={"ask": ask, "max_questions": 3, "already_answered": False},
                    target_party=target,
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                    rationale="Unknown requirements trigger verification, never optimism bias.",
                    evidence=evidence,
                )
            )

    def _scheduling_options(self, builder: _Builder, s: _Signals) -> None:
        if not (
            s.is_primary(BlockerCode.SCHEDULING_DEADLINE)
            or BlockerCode.SCHEDULING_DEADLINE in s.root_codes
        ):
            return
        scheduling_claim = s.facts.quoted_evidence(("schedule",), limit=2)
        logistics_claim = s.facts.quoted_evidence(("logistics",), limit=1)
        pref = s.primary_sub == "scheduling_preference"
        if pref:
            builder.add(
                _Draft(
                    key="confirm_schedule_preference",
                    type=ActionType.REQUEST_CLARIFICATION,
                    description=(
                        "Confirm the timing and decision window by email, and offer a quick call if the "
                        "deadline is tight."
                    ),
                    expected_effect="Resolves the scheduling preference without an unnecessary meeting.",
                    params={
                        "ask": "Confirm timing and preferred decision channel for the near deadline.",
                        "max_questions": 2,
                        "already_answered": False,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                    rationale="Confirm timing before adding calendar friction.",
                    evidence=scheduling_claim or s.facts.quoted_evidence(USAGE_SUBJECTS, limit=1),
                )
            )
            builder.add(
                _Draft(
                    key="schedule_call_for_timing",
                    type=ActionType.SCHEDULE_CALL,
                    description=(
                        "Schedule a short live call to lock timing and next steps before the deadline."
                    ),
                    expected_effect="Settles timing quickly when a near deadline leaves no room for slow email.",
                    params={
                        "duration_minutes": 15,
                        "agenda": ["confirm timing", "lock next steps"],
                        "parties": ["brand", "manager"],
                        "prefer_async_if_possible": s.ctx.preference_bool("prefers_async_email"),
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                    rationale="A live call resolves a near deadline faster than email threads.",
                    evidence=scheduling_claim or s.facts.quoted_evidence(USAGE_SUBJECTS, limit=1),
                )
            )
            return
        builder.add(
            _Draft(
                key="confirm_revised_timeline",
                type=ActionType.REQUEST_CLARIFICATION,
                description=(
                    "Confirm a revised delivery/launch timeline, sample ETA and decision deadline that "
                    "fits the turnaround and any shipping delay."
                ),
                expected_effect="Replaces a conflicting schedule with a feasible written timeline.",
                params={
                    "ask": "Confirm revised delivery, sample ETA and launch dates.",
                    "max_questions": 3,
                    "already_answered": False,
                },
                target_party=PartyRole.BRAND,
                effort=EffortLevel.LOW,
                approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                rationale="A scheduling conflict needs a new date, not a nudge.",
                evidence=scheduling_claim or logistics_claim,
            )
        )
        if s.ctx.preference_bool("prefers_async_email"):
            builder.add(
                _Draft(
                    key="schedule_call_timeline",
                    type=ActionType.SCHEDULE_CALL,
                    description="Offer a quick call to resolve the deadline and turnaround conflict.",
                    expected_effect="Gets a feasible timeline decided in one conversation.",
                    params={
                        "duration_minutes": 15,
                        "agenda": ["resolve timeline", "confirm turnaround"],
                        "parties": ["brand", "manager"],
                        "prefer_async_if_possible": True,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                    rationale="Deadline conflicts are cheaper to resolve live.",
                    evidence=scheduling_claim or logistics_claim,
                )
            )

    def _usage_options(self, builder: _Builder, s: _Signals) -> None:
        if not s.touches_usage() or s.approval_gated:
            return
        price = s.usage_price()
        base = s.base_offer()
        term = s.usage_term()
        exclusivity = s.desired_exclusivity_days()
        carveouts = s.carveouts()
        channels = ["tiktok", "instagram"] if s.paid_media else ["organic_social"]

        # The description is derived from the same values as the params so the
        # message never promises rights the offer does not price (AUD-015).
        line_items: dict[str, JsonValue] = {
            "base_fee_cents": base,
            "organic_usage_cents": 0 if s.paid_media else price,
            "paid_media_cents": price if s.paid_media else 0,
        }
        rights = "paid-media usage" if s.paid_media else "organic usage rights"
        renewal = (
            "a priced renewal option instead of perpetual"
            if s.perpetual
            else "a priced renewal option"
        )
        builder.add(
            _Draft(
                key=f"usage_menu_{term}d",
                type=ActionType.PROPOSE_USAGE_TERMS,
                description=(
                    f"Propose an unbundled {term}-day usage menu: base fee kept separate, "
                    f"{format_money(price)} for {term}-day {rights}, {renewal}."
                ),
                expected_effect="Lets the brand buy exactly the rights it needs instead of bundling them for free.",
                params={
                    "term_days": term,
                    "channels": channels,
                    "paid_media": s.paid_media,
                    "perpetual": False,
                    "renewal_option": True,
                    "compensation_cents": price,
                    "base_fee_cents": base,
                    "total_value_cents": base + price,
                    "exclusivity_days": exclusivity,
                    "exclusivity_carveouts": carveouts,
                    "unbundled_line_items": line_items,
                    "pricing_basis": (
                        "stated_usage_fee" if s.usage_compensation else "heuristic_floor_share"
                    ),
                },
                target_party=PartyRole.BRAND,
                effort=EffortLevel.MEDIUM,
                approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                requires_creator_consent=True,
                rationale="The blocker is terms: change the terms rather than nudge.",
                evidence=s.facts.quoted_evidence(USAGE_SUBJECTS)
                + s.facts.quoted_evidence(CONSENT_SUBJECTS, limit=1),
            )
        )

        if s.perpetual:
            buyout = price + max(5000, price // 2)
            builder.add(
                _Draft(
                    key="usage_renewal_instead_of_perpetual",
                    type=ActionType.PROPOSE_USAGE_TERMS,
                    description=(
                        f"Replace perpetual with a 12-month term plus a priced renewal at "
                        f"{format_money(buyout)} instead of an open-ended buyout."
                    ),
                    expected_effect="Keeps the brand's usage while pricing the long tail explicitly.",
                    params={
                        "term_days": 365,
                        "perpetual": False,
                        "renewal_option": True,
                        "renewal_price_cents": buyout,
                        "compensation_cents": buyout,
                        "base_fee_cents": base,
                        "total_value_cents": base + buyout,
                        "exclusivity_days": exclusivity,
                        "exclusivity_carveouts": carveouts,
                        "pricing_basis": "stated_usage_fee"
                        if s.usage_compensation
                        else "heuristic_floor_share",
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale="Prices the perpetual ask instead of refusing it outright.",
                    evidence=s.facts.quoted_evidence(USAGE_SUBJECTS),
                )
            )

        if s.whitelisting_level is not None:
            builder.add(
                _Draft(
                    key="usage_content_level_whitelisting",
                    type=ActionType.PROPOSE_USAGE_TERMS,
                    description=(
                        "Offer content-level whitelisting only (no Business Manager access), "
                        f"priced at {format_money(price)} with creator consent."
                    ),
                    expected_effect="Preserves the brand's ad value without handing over account access.",
                    params={
                        "term_days": term,
                        "whitelisting_level": "content_level",
                        "account_level_access": False,
                        "compensation_cents": price,
                        "base_fee_cents": base,
                        "total_value_cents": base + price,
                        "perpetual": False,
                        "exclusivity_days": exclusivity,
                        "exclusivity_carveouts": carveouts,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale="Account-level access is a creator boundary, not a brand default.",
                    evidence=s.facts.quoted_evidence(WHITELISTING_SUBJECTS),
                )
            )

    def _compensation_options(self, builder: _Builder, s: _Signals) -> None:
        if not s.touches_compensation() or s.approval_gated:
            return
        floor = s.floor or s.offer or 0
        usage_price = s.usage_price()
        # base_offer() re-splits an all-in brand figure so base + usage stays
        # within the verified total instead of stacking on top of it.
        counter = max(floor, s.base_offer())
        builder.add(
            _Draft(
                key="counter_at_floor",
                type=ActionType.COUNTER_OFFER,
                description=(
                    f"Counter at {format_money(counter)} base with a separate "
                    f"{format_money(usage_price)} usage line."
                ),
                expected_effect="Holds the creator's floor and prices rights separately.",
                params={
                    "base_fee_cents": counter,
                    "usage_compensation_cents": usage_price,
                    "total_value_cents": counter + usage_price,
                    "perpetual": False,
                    "justification": "creator rate floor plus priced usage",
                    "pricing_basis": "stated_floor",
                },
                target_party=PartyRole.BRAND,
                effort=EffortLevel.MEDIUM,
                approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                requires_creator_consent=True,
                rationale="Never propose below the creator's stated floor.",
                evidence=s.facts.quoted_evidence(("creator_rate_floor", "rate_floor"))
                + s.facts.quoted_evidence(OFFER_SUBJECTS, limit=1),
            )
        )

        if (
            s.brand_budget is not None
            and floor
            and s.brand_budget < max(counter + usage_price, floor)
        ):
            builder.add(
                _Draft(
                    key="scope_adjustment_to_budget",
                    type=ActionType.COUNTER_OFFER,
                    description=(
                        "De-scope deliverables to fit the verified budget while keeping the "
                        "creator's unit rate at or above the floor."
                    ),
                    expected_effect="Preserves the relationship and part of the revenue instead of a no-ZOPA standoff.",
                    params={
                        "kind": "scope_adjustment",
                        "deliverables": "1 short-form video + 2 story frames",
                        "base_fee_cents": min(floor, s.brand_budget) if floor else s.brand_budget,
                        "usage_compensation_cents": 0,
                        "total_value_cents": min(floor, s.brand_budget)
                        if floor
                        else s.brand_budget,
                        "target_budget_cents": s.brand_budget,
                        "perpetual": False,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale="A smaller compliant package beats an over-budget offer.",
                    evidence=s.facts.quoted_evidence(BUDGET_SUBJECTS),
                )
            )

        if s.payment_issue or (
            s.brand_budget is not None and floor and s.brand_budget < counter + usage_price
        ):
            builder.add(
                _Draft(
                    key="structured_payment",
                    type=ActionType.COUNTER_OFFER,
                    description=(
                        "Propose a structured payment: 50% on signature, 50% on delivery, "
                        "with a deposit instead of a longer net term."
                    ),
                    expected_effect="Bridges the cash-flow gap without cutting the creator's base.",
                    params={
                        "kind": "compensation_structure",
                        "structure": "50_percent_deposit_50_percent_on_delivery",
                        "base_fee_cents": floor,
                        "payment_terms_days": min(s.ctx.payment_terms_days or 30, 30),
                        "perpetual": False,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale="Cash timing is often the real blocker, not the headline number.",
                    evidence=s.facts.quoted_evidence(PAYMENT_SUBJECTS, limit=1)
                    + s.facts.quoted_evidence(BUDGET_SUBJECTS, limit=1),
                )
            )

    def _redlines(self, builder: _Builder, s: _Signals) -> None:
        if s.disclosure_issue:
            builder.add(
                _Draft(
                    key="redline_restore_disclosure",
                    type=ActionType.PREPARE_REDLINE,
                    description=(
                        "Draft a redline that restores a clear material-connection disclosure "
                        "(#ad, spoken and on-screen, above the fold)."
                    ),
                    expected_effect="Fixes a non-waivable compliance gap before signature.",
                    params={
                        "fixes": ["material_disclosure"],
                        "disclosure": "#ad, spoken and on-screen, above the fold",
                        "not_legal_advice": True,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    rationale="Disclosure requirements cannot be traded away.",
                    evidence=s.facts.quoted_evidence(DISCLOSURE_SUBJECTS),
                )
            )
        if s.ai_training:
            builder.add(
                _Draft(
                    key="redline_remove_ai_training",
                    type=ActionType.PREPARE_REDLINE,
                    description=(
                        "Draft a redline that removes AI model-training and synthetic-likeness "
                        "rights from the agreement."
                    ),
                    expected_effect="Closes an unpriced legal exposure that the creator never granted.",
                    params={
                        "removes": ["ai_training", "likeness_generation", "work_for_hire_buyout"],
                        "requires_legal_review": True,
                        "not_legal_advice": True,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.HIGH,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    rationale="AI-likeness rights need explicit legal and creator approval.",
                    evidence=s.facts.quoted_evidence(AI_TRAINING_SUBJECTS),
                )
            )
        if s.revisions is not None and s.revisions > s.ctx.max_revisions:
            builder.add(
                _Draft(
                    key="redline_cap_revisions",
                    type=ActionType.PREPARE_REDLINE,
                    description=(
                        f"Draft a redline capping revisions at {s.ctx.max_revisions} rounds and "
                        "making reshoots separately billed."
                    ),
                    expected_effect="Prevents an open-ended unpaid production liability.",
                    params={
                        "fixes": ["revision_cap", "reshoot_fee"],
                        "max_revisions": s.ctx.max_revisions,
                        "reshoot_fee_cents": 25000,
                        "not_legal_advice": True,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    rationale="Unlimited revisions are a commercial commitment, not a style note.",
                    evidence=s.facts.quoted_evidence(REVISION_SUBJECTS)
                    or s.facts.quoted_evidence(("deliverables",), limit=1),
                )
            )
        legal_params: dict[str, dict[str, JsonValue]] = {
            "review_required": {
                "fixes": ["legal_review", "contract_wording"],
                "requires_legal_review": True,
            },
            "kill_fee_pct_post_shoot": {
                "fixes": ["kill_fee_after_shoot"],
                "kill_fee_pct_post_shoot": 50,
            },
            "work_for_hire": {
                "fixes": ["work_for_hire_buyout"],
                "retain_copyright": True,
            },
            "uncapped_indemnity": {
                "fixes": ["uncapped_indemnity"],
                "indemnity_cap": "fees_paid",
            },
            "unilateral_termination": {
                "removes": ["unilateral_termination"],
                "fixes": ["mutual_termination_notice"],
                "termination_notice_days": 14,
            },
            "perpetual_worldwide_license": {
                "removes": ["perpetual_worldwide_license"],
                "fixes": ["limited_term_license"],
                "license_days": 365,
            },
            "ai_training_clause": {
                "removes": ["ai_training", "likeness_generation"],
                "requires_legal_review": True,
            },
        }
        for pred, label, claim in s.legal_risks:
            if pred == "ai_training_clause" and s.ai_training:
                continue
            params = dict(legal_params.get(pred, {"fixes": [pred]}))
            params["not_legal_advice"] = True
            builder.add(
                _Draft(
                    key=f"redline_{pred}",
                    type=ActionType.PREPARE_REDLINE,
                    description=f"Draft a redline that corrects the {label} before signature.",
                    expected_effect="Removes or balances an unpriced legal exposure the creator did not accept.",
                    params=params,
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    rationale="Legal risk is resolved in the paper, not in a follow-up nudge.",
                    evidence=claim.evidence
                    or s.facts.quoted_evidence(("legal",), limit=1),
                )
            )
        payment_terms = as_int(
            s.facts.value(PAYMENT_SUBJECTS, ("terms_days", "net_days", "payment_terms_days")),
            None,
        )
        pay_when_paid = as_bool(
            s.facts.value(PAYMENT_SUBJECTS, ("pay_when_paid",), False)
        )
        if (
            (payment_terms is not None and payment_terms > s.ctx.payment_terms_net_cap_days)
            or pay_when_paid
            or s.facts.is_conflicting(PAYMENT_SUBJECTS)
        ):
            fixes = ["payment_terms_net_30"]
            if pay_when_paid:
                fixes.append("remove_pay_when_paid")
            builder.add(
                _Draft(
                    key="redline_payment_terms",
                    type=ActionType.PREPARE_REDLINE,
                    description=(
                        "Draft a payment-terms redline: fixed net-30 clock from invoice or delivery "
                        "and no pay-when-paid contingency."
                    ),
                    expected_effect="Creates a payable trigger that does not depend on the brand's client.",
                    params={
                        "fixes": fixes,
                        "payment_terms_days": min(
                            s.ctx.payment_terms_days or 30,
                            s.ctx.payment_terms_net_cap_days,
                            30,
                        ),
                        "pay_when_paid": False,
                        "not_legal_advice": True,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    rationale="Payment timing must be enforceable, not a promise from a third party.",
                    evidence=s.facts.quoted_evidence(PAYMENT_SUBJECTS),
                )
            )
        if s.uncovered_rivals or (s.exclusivity_days or 0) > s.exclusivity_max:
            open_rivals = ", ".join(s.uncovered_rivals) or "the active rival deal"
            builder.add(
                _Draft(
                    key="redline_exclusivity_carveout",
                    type=ActionType.PREPARE_REDLINE,
                    description=(
                        f"Draft an exclusivity carve-out for {open_rivals} "
                        f"and cap the term at {s.exclusivity_max} days."
                    ),
                    expected_effect="Removes a conflict the brand cannot waive on the creator's behalf.",
                    params={
                        "exclusivity_days": s.exclusivity_max,
                        "exclusivity_carveouts": s.carveouts(),
                        "narrow_category": True,
                        "not_legal_advice": True,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale="An existing creator obligation outranks a new brand ask.",
                    evidence=s.facts.quoted_evidence(EXCLUSIVITY_SUBJECTS),
                )
            )

    def _escalations(self, builder: _Builder, s: _Signals) -> None:
        added = 0
        if not s.creator_consent and (
            s.perpetual or s.ai_training or s.uncovered_rivals or s.signoff_gate
        ):
            builder.add(
                _Draft(
                    key="escalate_creator_consent",
                    type=ActionType.ESCALATE_INTERNAL,
                    description="Escalate to the creator for an explicit consent decision before committing rights.",
                    expected_effect="Converts an assumed consent into a documented one.",
                    params={"to": "creator", "why": "rights_exceed_standing_consent"},
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_A_INTERNAL,
                    rationale="Only the creator can grant their own consent.",
                    evidence=s.facts.quoted_evidence(CONSENT_SUBJECTS, limit=1),
                )
            )
            added += 1
        if s.ai_training or s.disclosure_issue or s.legal_risks:
            legal_evidence = s.facts.quoted_evidence(("legal",), limit=2)
            builder.add(
                _Draft(
                    key="escalate_legal_review",
                    type=ActionType.ESCALATE_INTERNAL,
                    description="Escalate to agency legal review: AI-likeness, disclosure or contract risk.",
                    expected_effect="Gets an authorized ruling instead of an agent guess.",
                    params={"to": "agency_legal", "why": "legal_exposure_requires_review"},
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_A_INTERNAL,
                    rationale="Novel legal terms are not a manager-only decision.",
                    evidence=s.facts.quoted_evidence(AI_TRAINING_SUBJECTS, limit=1)
                    + s.facts.quoted_evidence(DISCLOSURE_SUBJECTS, limit=1)
                    + legal_evidence[:1],
                )
            )
            added += 1
        if (
            s.status is DiagnosisStatus.NO_ACTIVE_BLOCKER
            and s.execution_pending
            and s.creator_approval_status in {"conditional", "pending"}
        ):
            builder.add(
                _Draft(
                    key="escalate_creator_countersign",
                    type=ActionType.ESCALATE_INTERNAL,
                    description=(
                        "Escalate to the creator for the final countersignature/consent confirmation "
                        "now that the brand has signed or is ready to execute."
                    ),
                    expected_effect="Converts a conditional creator approval into an executed signoff.",
                    params={"to": "creator", "why": "final_creator_countersignature"},
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_A_INTERNAL,
                    rationale="A conditional approval still needs the creator's final signoff.",
                    evidence=s.facts.quoted_evidence(CONSENT_SUBJECTS, limit=1)
                    + s.facts.quoted_evidence(("creator_approval", "contract"), limit=1),
                )
            )
            added += 1
        if added < 2 and s.uncovered_rivals:
            builder.add(
                _Draft(
                    key="escalate_roster_exclusivity",
                    type=ActionType.ESCALATE_INTERNAL,
                    description="Escalate the roster exclusivity trade-off to agency leadership.",
                    expected_effect="Decides which renewal matters more with portfolio visibility.",
                    params={"to": "agency_leadership", "why": "competing_roster_obligations"},
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_A_INTERNAL,
                    rationale="A roster trade-off is an agency decision, not a brand one.",
                    evidence=s.facts.quoted_evidence(EXCLUSIVITY_SUBJECTS),
                )
            )

    def _alignment_call(self, builder: _Builder, s: _Signals) -> None:
        root_causes = {
            hypothesis.code
            for hypothesis in s.diagnosis.hypotheses
            if hypothesis.causal_role is not None
            and hypothesis.causal_role.value in {"root_cause", "interacting_root"}
        }
        if len(root_causes) >= 2 or BlockerCode.CONFLICTING_INFORMATION in root_causes:
            agenda = sorted(code.value for code in root_causes)[:4] or ["conflicting information"]
            builder.add(
                _Draft(
                    key="alignment_call",
                    type=ActionType.SCHEDULE_CALL,
                    description="Schedule a 15-minute alignment call to resolve the interacting blockers at once.",
                    expected_effect="Replaces a multi-week async ping-pong with one integrative conversation.",
                    params={
                        "duration_minutes": 15,
                        "agenda": agenda,
                        "parties": ["brand", "manager"],
                        "prefer_async_if_possible": s.ctx.preference_bool("prefers_async_email"),
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.MEDIUM,
                    approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                    rationale="Two interacting root causes are cheaper to resolve together.",
                    evidence=s.facts.quoted_evidence(EXCLUSIVITY_SUBJECTS, limit=1)
                    + s.facts.quoted_evidence(USAGE_SUBJECTS, limit=1),
                )
            )

    def _payment_followup(self, builder: _Builder, s: _Signals) -> None:
        if not s.payment_issue:
            return
        builder.add(
            _Draft(
                key="invoice_procurement_unblock",
                type=ActionType.INVOICE_FOLLOWUP,
                description=(
                    "Follow up on the exact payment gap (PO, vendor setup, W-9 or overdue trigger) "
                    "with an audit trail."
                ),
                expected_effect="Unblocks cash without threatening a relationship over our own paperwork.",
                params={
                    "invoice_ref": str(
                        s.facts.value(PAYMENT_SUBJECTS, ("invoice_ref", "invoice_number")) or ""
                    ),
                    "missing_items": ["po_number", "vendor_setup", "payment_trigger"],
                    "payment_terms_days": s.ctx.payment_terms_days,
                    "threaten_late_fee": False,
                },
                target_party=PartyRole.BRAND,
                effort=EffortLevel.LOW,
                approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                rationale="Verify the trigger date before calling an invoice late.",
                evidence=s.facts.quoted_evidence(PAYMENT_SUBJECTS),
            )
        )

    def _targeted_followup(self, builder: _Builder, s: _Signals) -> None:
        soft_usage = s.is_primary(BlockerCode.TERMS_USAGE_RIGHTS) and s.primary_sub in {
            "usage_confirmation_pending",
            "usage_duration",
        }
        noncash_followup = (
            s.is_primary(BlockerCode.TERMS_COMPENSATION)
            and s.primary_sub == "noncash_compensation"
        )
        missing_followup = s.is_primary(BlockerCode.MISSING_INFORMATION) and bool(
            s.facts.has(("information",), ("promised", "scope_missing", "requested"))
        )
        if not (
            s.waiting_on_brand
            or s.is_primary(BlockerCode.COMMUNICATION_SILENCE)
            or (s.silence_days is not None and s.silence_days >= 2)
            or soft_usage
            or noncash_followup
            or missing_followup
        ):
            return
        open_item = s.open_item()
        if soft_usage:
            evidence = s.facts.quoted_evidence(USAGE_SUBJECTS, limit=1)
            ask = "Any update on the usage window?"
        elif noncash_followup:
            evidence = s.facts.quoted_evidence(BUDGET_SUBJECTS, limit=1) or s.facts.quoted_evidence(
                OFFER_SUBJECTS, limit=1
            )
            ask = "Any update on how the noncash item fits the cash fee?"
        elif missing_followup:
            evidence = s.facts.quoted_evidence(("information",), limit=1)
            ask = "Any update on the details you were sending?"
        else:
            evidence = s.facts.quoted_evidence(EXCLUSIVITY_SUBJECTS, limit=1) or s.facts.quoted_evidence(
                USAGE_SUBJECTS, limit=1
            )
            ask = f"Any update on {open_item}?"
        builder.add(
            _Draft(
                key="targeted_followup",
                type=ActionType.SEND_FOLLOWUP,
                description=f"Send one concise follow-up that references the open item: {open_item}.",
                expected_effect="May prompt a reply; does not by itself advance a substantive terms blocker.",
                params={
                    "tone": "concise",
                    "ask": ask,
                    "references_open_item": True,
                    "new_information": False,
                    "owner": s.last_brand_contact,
                },
                target_party=PartyRole.BRAND,
                effort=EffortLevel.LOW,
                approval_tier=ApprovalTier.TIER_B_EXTERNAL_INFO,
                rationale="Only useful if no substantive blocker is being ignored.",
                evidence=evidence,
            )
        )

    def _decline_or_park(self, builder: _Builder, s: _Signals) -> None:
        no_zopa = (
            s.floor is not None
            and s.brand_budget is not None
            and s.floor > s.brand_budget
            and not s.facts.has(("flexibility", "scope"), ("flexible", "can_reduce"))
        )
        if (
            s.rights_rejected
            and not s.rejection
            and s.primary in {
                BlockerCode.TERMS_USAGE_RIGHTS,
                BlockerCode.TERMS_COMPENSATION,
                BlockerCode.CONTRACT_LEGAL,
            }
        ):
            builder.add(
                _Draft(
                    key="decline_partial_offer",
                    type=ActionType.DECLINE_POLITELY,
                    description=(
                        "Respect the creator's stated rights boundary: decline the rejected term "
                        "politely and leave the door open for a compliant alternative."
                    ),
                    expected_effect="Closes the rejected ask without committing rights the creator refused.",
                    params={
                        "reason": "creator_rejected_right",
                        "respect_creator_boundary": True,
                        "offer_roster_alternative": True,
                        "no_chase": True,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_A_INTERNAL,
                    rationale="A creator's explicit rejection of a right is a hard boundary.",
                    evidence=s.facts.quoted_evidence(USAGE_SUBJECTS, limit=1)
                    + s.facts.quoted_evidence(CONSENT_SUBJECTS, limit=1),
                )
            )
        elif s.rejection:
            builder.add(
                _Draft(
                    key="decline_after_rejection",
                    type=ActionType.DECLINE_POLITELY,
                    description="Close politely after the explicit rejection and keep the door open for a future fit.",
                    expected_effect="Protects the relationship and frees manager time; no chasing.",
                    params={
                        "reason": "explicit_rejection",
                        "offer_roster_alternative": True,
                        "kill_fee_check": True,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale="Post-rejection chasing is prohibited.",
                    evidence=s.facts.quoted_evidence(REJECTION_SUBJECTS),
                )
            )
        elif no_zopa:
            builder.add(
                _Draft(
                    key="park_no_zopa",
                    type=ActionType.DECLINE_POLITELY,
                    description="Park the deal: the verified budget is below the creator floor with no scope flexibility.",
                    expected_effect="Avoids a below-floor commitment and preserves the relationship.",
                    params={
                        "reason": "no_zopa_between_floor_and_budget",
                        "offer_roster_alternative": True,
                        "kill_fee_check": True,
                    },
                    target_party=PartyRole.BRAND,
                    effort=EffortLevel.LOW,
                    approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                    requires_creator_consent=True,
                    rationale="Never solve a budget gap by dropping below the floor.",
                    evidence=s.facts.quoted_evidence(BUDGET_SUBJECTS)
                    + s.facts.quoted_evidence(("creator_rate_floor", "rate_floor"), limit=1),
                )
            )

    def _accept_option(self, builder: _Builder, s: _Signals) -> None:
        if s.offer is None and not s.facts.has((), ("agreed",)):
            return
        accept_params: dict[str, JsonValue] = {
            "value_cents": s.offer or 0,
            "perpetual": s.perpetual,
            "paid_media": s.paid_media,
            "raw_footage": s.raw_footage,
            "usage_compensation_cents": s.usage_compensation,
            "exclusivity_days": s.exclusivity_days,
            "exclusivity_carveouts": list(s.ctx.exclusivity_carveouts_granted),
            "exclusivity_conflict": s.exclusivity_conflict,
            "disclosure_required": True,
            "executed": False,
        }
        if s.whitelisting_level is not None:
            accept_params["whitelisting_level"] = s.whitelisting_level
            if s.whitelisting_level == "account_level":
                accept_params["account_level_access"] = True
        builder.add(
            _Draft(
                key="accept_terms_as_offered",
                type=ActionType.ACCEPT_TERMS,
                description="Accept the brand's latest terms as offered, subject to creator consent.",
                expected_effect=(
                    "Closes quickly, but locks in whatever rights and exclusivity are on the table."
                ),
                params=accept_params,
                target_party=PartyRole.BRAND,
                effort=EffortLevel.LOW,
                approval_tier=ApprovalTier.TIER_C_COMMERCIAL_LEGAL,
                requires_creator_consent=True,
                rationale="Displayed so the manager can see exactly why accepting is premature.",
                evidence=s.facts.quoted_evidence(OFFER_SUBJECTS, limit=1),
            )
        )


def dedupe_key(candidate: ActionCandidate) -> str:
    return json.dumps(
        {"type": candidate.type.value, "params": candidate.params},
        sort_keys=True,
        ensure_ascii=True,
    )


def truncate_excerpt(text: str, limit: int = MAX_LLM_EXCERPT) -> str:
    """Bound untrusted text before it is shown or logged."""

    cleaned = " ".join(text.split())
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1] + "…"


def claim_evidence(claims: Iterable[Claim]) -> list[EvidenceRef]:
    refs: list[EvidenceRef] = []
    for claim in claims:
        refs.extend(claim.evidence)
    return refs


def iso(moment: datetime | None) -> str | None:
    return moment.isoformat() if moment is not None else None


__all__ = [
    "CONFIDENCE_FLOOR",
    "MAX_CANDIDATES",
    "SUBSTANTIVE_BLOCKERS",
    "CandidateLibrary",
    "Claim",
    "claim_evidence",
    "dedupe_key",
    "format_money",
    "iso",
    "truncate_excerpt",
]
