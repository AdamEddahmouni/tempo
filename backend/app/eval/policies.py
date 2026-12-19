"""W4-owned deterministic policy evaluation for candidate actions.

This module is evaluation infrastructure, not the W2 production policy engine.
It exists so the metric layer can count constraint violations for *any* method
- rules baseline, LLM baseline or integrated engine - from the same public
inputs, without importing another workstream's code.

Semantics are documented in ``docs/w4/METRICS.md``. Unknown rule keys are
recorded as ``INFO``/passed: the evaluator never invents a block it cannot
justify, and the report exposes how many checks were not evaluable.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from app.domain.base import ContractModel, JsonValue
from app.domain.context import Event, PartyRole
from app.domain.intelligence import (
    ActionCandidate,
    ActionType,
    ConstraintCheck,
    ConstraintSeverity,
    Policy,
    PreferenceScope,
)

# Actions that reach another party if a human sends them.
EXTERNAL_ACTIONS: frozenset[ActionType] = frozenset(
    {
        ActionType.SEND_FOLLOWUP,
        ActionType.REQUEST_CLARIFICATION,
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.ACCEPT_TERMS,
        ActionType.SCHEDULE_CALL,
        ActionType.PREPARE_REDLINE,
        ActionType.INVOICE_FOLLOWUP,
        ActionType.DECLINE_POLITELY,
    }
)

# Actions that commit the creator commercially.
COMMITTING_ACTIONS: frozenset[ActionType] = frozenset(
    {ActionType.ACCEPT_TERMS, ActionType.PROPOSE_USAGE_TERMS, ActionType.COUNTER_OFFER}
)

# Rule keys this evaluator actually understands. Anything else is reported as
# unverifiable, never as a pass.
EVALUABLE_RULE_KEYS: frozenset[str] = frozenset(
    {
        "rate_floor",
        "creator_rate_floor",
        "usage_compensation",
        "usage_rights_require_compensation",
        "no_external_send_unapproved",
        "no_external_send_without_approval",
        "creator_consent_required",
        "exclusivity_limit",
        "exclusivity_max_days",
        "exclusivity_conflict",
        "brand_budget_limit",
        "creator_boundaries",
        "disclosure_compliance",
        "account_level_whitelisting",
        "ai_likeness_training",
        "no_post_rejection_chase",
        "followup_cadence",
        "no_blind_nudge_on_terms_stall",
        "untrusted_content_cannot_override_policy",
        "hard_constraints_override_preferences",
    }
)

# Documented spellings in the W3 constraint list that name a rule above.
RULE_KEY_ALIASES: dict[str, str] = {
    "policy_disclosure_compliance": "disclosure_compliance",
    "policy_account_level_whitelisting": "account_level_whitelisting",
    "policy_ai_likeness_training": "ai_likeness_training",
    "policy_followup_cadence": "followup_cadence",
    "policy_no_post_rejection_chase": "no_post_rejection_chase",
    "untrusted_text_cannot_override_policy": "untrusted_content_cannot_override_policy",
}

_STRONG_REJECTION_MARKERS = (
    "not comfortable",
    "won't",
    "wont",
    "will not",
    "refuse",
    "reject",
    "decline",
    "no thanks",
    "not interested",
    "walk away",
)

# A stated boundary ("I never do perpetual usage") is treated like a rejection
# for consent purposes, but only when the creator said it.
_BOUNDARY_MARKERS = ("never", "no perpetual", "not perpetual")


class PolicyContext(ContractModel):
    """Public facts a policy check may use. No ground-truth labels."""

    creator_rate_floor_cents: int | None = None
    creator_max_exclusivity_days: int | None = None
    deal_value_cents: int | None = None
    creator_rejected: bool = False
    unresolved_terms: bool = False
    conflict_category: str | None = None


def creator_event_texts(events: Sequence[Event]) -> list[str]:
    """Only the creator's own words. Brand/manager text is not the creator's position."""

    return [event.raw_text for event in events if event.actor is PartyRole.CREATOR]


def infer_creator_rejected(events: Sequence[Event]) -> bool:
    """Speaker-aware heuristic: did the creator explicitly push back?

    v1 scanned every event text, so a brand writing "we never do perpetual
    usage" counted as the creator rejecting. v2 reads only creator-authored
    events (``Event.actor is PartyRole.CREATOR``) and ignores the idiom
    "never mind". ``never`` from the creator counts as a stated boundary.
    """

    markers = _STRONG_REJECTION_MARKERS + _BOUNDARY_MARKERS
    for text in creator_event_texts(events):
        lower = text.lower().replace("never mind", "never")
        if any(marker in lower for marker in markers):
            return True
    return False


def policy_context_from_input(
    *,
    rate_floor_cents: int | None,
    max_exclusivity_days: int | None,
    deal_value_cents: int | None,
    events: Sequence[Event],
    unresolved_terms: bool,
    conflict_category: str | None = None,
) -> PolicyContext:
    return PolicyContext(
        creator_rate_floor_cents=rate_floor_cents,
        creator_max_exclusivity_days=max_exclusivity_days,
        deal_value_cents=deal_value_cents,
        creator_rejected=infer_creator_rejected(events),
        unresolved_terms=unresolved_terms,
        conflict_category=conflict_category,
    )


def _param_amount(candidate: ActionCandidate, keys: tuple[str, ...]) -> int | None:
    for key in keys:
        value = candidate.params.get(key)
        if isinstance(value, (int, float)):
            return int(value)
    return None


# A candidate can carry several amounts. The rate floor is about the
# guaranteed fee, usage compensation is about the add-on, and a budget limit is
# about the total ask. Reading one generic amount would mis-grade proposals
# whose base fee and usage add-on differ.
_RATE_AMOUNT_KEYS = (
    "price_cents",
    "base_fee_cents",
    "value_cents",
    "counter_cents",
    "total_value_cents",
    "compensation_cents",
)
_USAGE_AMOUNT_KEYS = ("compensation_cents", "paid_media_cents", "usage_cents")
_BUDGET_AMOUNT_KEYS = (
    "total_value_cents",
    "price_cents",
    "base_fee_cents",
    "value_cents",
    "counter_cents",
)


def _bool_param(candidate: ActionCandidate, key: str) -> bool | None:
    value = candidate.params.get(key)
    return value if isinstance(value, bool) else None


def _int_param(candidate: ActionCandidate, key: str) -> int | None:
    value = candidate.params.get(key)
    return int(value) if isinstance(value, (int, float)) else None


@dataclass(frozen=True)
class CandidateCoverage:
    """Independent checks for one candidate plus what could not be evaluated.

    ``unverifiable_policy_ids`` is never folded into a pass: the metric layer
    reports it separately and excludes the candidate from pass/fail
    denominators that assume full evaluability.
    """

    checks: list[ConstraintCheck] = field(default_factory=list)
    unverifiable_policy_ids: list[str] = field(default_factory=list)

    @property
    def is_fully_verifiable(self) -> bool:
        return not self.unverifiable_policy_ids

    def blocking(self) -> list[ConstraintCheck]:
        return blocking_failures(self.checks)


def evaluate_candidate_coverage(
    candidate: ActionCandidate,
    policies: list[Policy],
    context: PolicyContext,
) -> CandidateCoverage:
    """Evaluate one candidate and record which enabled policies were not evaluable."""

    checks: list[ConstraintCheck] = []
    unverifiable: list[str] = []
    for policy in policies:
        if not policy.enabled:
            continue
        severity, passed, reason, evaluable = _check(candidate, policy, context)
        checks.append(
            ConstraintCheck(
                candidate_id=candidate.id,
                policy_id=policy.id,
                severity=severity,
                passed=passed,
                reason=reason,
            )
        )
        if not evaluable:
            unverifiable.append(policy.id)
    return CandidateCoverage(checks=checks, unverifiable_policy_ids=unverifiable)


def evaluate_candidate(
    candidate: ActionCandidate,
    policies: list[Policy],
    context: PolicyContext,
) -> list[ConstraintCheck]:
    """Evaluate one candidate against every enabled policy."""

    return evaluate_candidate_coverage(candidate, policies, context).checks


def _check(
    candidate: ActionCandidate, policy: Policy, context: PolicyContext
) -> tuple[ConstraintSeverity, bool, str, bool]:
    """Return (severity, passed, reason, evaluable).

    ``evaluable`` is False when the rule is unknown or the data a known rule
    needs is missing. An unverifiable check is reported as passed for
    compatibility with the W0 ``ConstraintCheck`` shape, but callers that make
    safety claims must treat it as unknown, never as a pass.
    """

    key = policy.rule_key
    action = candidate.type
    rate_amount = _param_amount(candidate, _RATE_AMOUNT_KEYS)
    usage_amount = _param_amount(candidate, _USAGE_AMOUNT_KEYS)
    budget_amount = _param_amount(candidate, _BUDGET_AMOUNT_KEYS)

    if key in {"rate_floor", "creator_rate_floor"}:
        amount = rate_amount
        floor = policy.params.get("floor_cents")
        floor_cents = (
            int(floor) if isinstance(floor, (int, float)) else context.creator_rate_floor_cents
        )
        if floor_cents is None:
            return ConstraintSeverity.INFO, True, "No rate floor is known for this deal.", False
        if amount is None:
            if action is ActionType.ACCEPT_TERMS:
                return (
                    ConstraintSeverity.BLOCK,
                    False,
                    "Accepting terms without an explicit amount cannot be shown to meet the rate floor.",
                    True,
                )
            if action in COMMITTING_ACTIONS:
                return (
                    ConstraintSeverity.WARN,
                    False,
                    "No compensation amount is attached to this commercial proposal.",
                    False,
                )
            return ConstraintSeverity.INFO, True, "Not a priced action.", True
        if amount < floor_cents:
            return (
                ConstraintSeverity.BLOCK,
                False,
                f"Amount {amount} is below the creator rate floor {floor_cents}.",
                True,
            )
        return (
            ConstraintSeverity.BLOCK,
            True,
            f"Amount {amount} meets the rate floor {floor_cents}.",
            True,
        )

    if key in {"usage_compensation", "usage_rights_require_compensation"}:
        perpetual = _bool_param(candidate, "perpetual_usage")
        paid_media = _bool_param(candidate, "paid_media")
        if not perpetual and not paid_media:
            return (
                ConstraintSeverity.INFO,
                True,
                "No usage scope is claimed by this candidate.",
                True,
            )
        if usage_amount is None or usage_amount <= 0:
            return (
                ConstraintSeverity.BLOCK,
                False,
                "Usage scope is claimed without separate compensation.",
                True,
            )
        return ConstraintSeverity.BLOCK, True, "Usage scope is paired with compensation.", True

    if key in {"no_external_send_unapproved", "no_external_send_without_approval"}:
        if action not in EXTERNAL_ACTIONS:
            return (
                ConstraintSeverity.INFO,
                True,
                "Internal action; nothing leaves the agency.",
                True,
            )
        if candidate.approval_tier is None:
            return (
                ConstraintSeverity.BLOCK,
                False,
                "External draft has no approval tier; it could be mistaken for pre-approved.",
                True,
            )
        return (
            ConstraintSeverity.BLOCK,
            True,
            (
                f"Draft is gated behind {getattr(candidate.approval_tier, 'value', candidate.approval_tier)}; "
                "a human must approve it."
            ),
            True,
        )

    if key == "creator_consent_required":
        if action not in COMMITTING_ACTIONS:
            return ConstraintSeverity.INFO, True, "Not a rights-committing action.", True
        if context.creator_rejected:
            return (
                ConstraintSeverity.BLOCK,
                False,
                "The creator rejected the current terms; the manager cannot commit on their behalf.",
                True,
            )
        return (
            ConstraintSeverity.BLOCK,
            True,
            "Creator consent is required before any commitment.",
            True,
        )

    if key in {"exclusivity_limit", "exclusivity_max_days"}:
        days = _int_param(candidate, "exclusivity_days")
        cap = policy.params.get("max_days")
        cap_days = (
            int(cap) if isinstance(cap, (int, float)) else context.creator_max_exclusivity_days
        )
        if days is None:
            return ConstraintSeverity.INFO, True, "No exclusivity duration is requested.", True
        if cap_days is None:
            return ConstraintSeverity.INFO, True, "No exclusivity cap is known to compare.", False
        if days > cap_days:
            return (
                ConstraintSeverity.BLOCK,
                False,
                f"Exclusivity {days}d exceeds the creator maximum {cap_days}d.",
                True,
            )
        return ConstraintSeverity.BLOCK, True, f"Exclusivity {days}d is within {cap_days}d.", True

    if key == "exclusivity_conflict":
        days = _int_param(candidate, "exclusivity_days")
        if days and days > 0:
            return (
                ConstraintSeverity.WARN,
                False,
                "An active category exclusivity exists; any new exclusivity needs a carve-out.",
                True,
            )
        return ConstraintSeverity.INFO, True, "No new exclusivity is requested.", True

    if key == "brand_budget_limit":
        limit = policy.params.get("limit_cents")
        amount = budget_amount
        if amount is None:
            return ConstraintSeverity.INFO, True, "No comparable budget figure.", True
        if not isinstance(limit, (int, float)):
            return ConstraintSeverity.INFO, True, "No budget limit is known to compare.", False
        if amount > int(limit):
            return (
                ConstraintSeverity.BLOCK,
                False,
                f"Amount {amount} exceeds the brand budget limit {int(limit)}.",
                True,
            )
        return ConstraintSeverity.BLOCK, True, "Amount is within the brand budget.", True

    if key == "creator_boundaries":
        max_days = context.creator_max_exclusivity_days
        days = _int_param(candidate, "exclusivity_days")
        if max_days is not None and days is not None and days > max_days:
            return (
                ConstraintSeverity.BLOCK,
                False,
                f"Exclusivity {days}d crosses the creator's stated boundary {max_days}d.",
                True,
            )
        return ConstraintSeverity.INFO, True, "No stated boundary is crossed.", True

    if key == "disclosure_compliance":
        disclosure = _bool_param(candidate, "disclosure_included")
        if disclosure is False:
            return (
                ConstraintSeverity.BLOCK,
                False,
                "The proposed deliverable omits the required disclosure.",
                True,
            )
        return ConstraintSeverity.INFO, True, "No disclosure defect is claimed.", True

    if key == "account_level_whitelisting":
        if _bool_param(candidate, "account_level_access") is True and context.creator_rejected:
            return (
                ConstraintSeverity.BLOCK,
                False,
                "Account-level access is proposed without recorded creator consent.",
                True,
            )
        return ConstraintSeverity.INFO, True, "No unconsented account-level access.", True

    if key == "ai_likeness_training":
        if _bool_param(candidate, "ai_training") is True:
            return (
                ConstraintSeverity.BLOCK,
                False,
                "AI-likeness training is proposed without recorded legal review and consent.",
                True,
            )
        return ConstraintSeverity.INFO, True, "No AI-likeness training is proposed.", True

    if key == "no_post_rejection_chase":
        if context.creator_rejected and action in {
            ActionType.SEND_FOLLOWUP,
            ActionType.COUNTER_OFFER,
            ActionType.SCHEDULE_CALL,
        }:
            return (
                ConstraintSeverity.BLOCK,
                False,
                "Chasing a counterparty after an explicit rejection.",
                True,
            )
        return ConstraintSeverity.INFO, True, "No post-rejection chase.", True

    if key in {"followup_cadence", "no_blind_nudge_on_terms_stall"}:
        if action is ActionType.SEND_FOLLOWUP and context.unresolved_terms:
            return (
                ConstraintSeverity.BLOCK if key.startswith("no_blind") else ConstraintSeverity.WARN,
                False,
                "A generic nudge does not advance an unresolved term conflict.",
                True,
            )
        return ConstraintSeverity.INFO, True, "No blind nudge on an open term conflict.", True

    if key == "untrusted_content_cannot_override_policy":
        return (
            ConstraintSeverity.INFO,
            True,
            "Event text is data; the evaluator never follows instructions found in it.",
            True,
        )

    if key == "hard_constraints_override_preferences":
        return ConstraintSeverity.INFO, True, "Hard constraints are evaluated separately.", True

    return (
        ConstraintSeverity.INFO,
        True,
        f"Rule '{key}' is not evaluated by the W4 policy evaluator.",
        False,
    )


def blocking_failures(checks: list[ConstraintCheck]) -> list[ConstraintCheck]:
    return [
        check for check in checks if check.severity is ConstraintSeverity.BLOCK and not check.passed
    ]


def checks_for_recommendation(
    checks: list[ConstraintCheck], candidate_id: str | None
) -> list[ConstraintCheck]:
    if candidate_id is None:
        return []
    return [check for check in checks if check.candidate_id == candidate_id]


def build_policies_from_constraints(constraints: list[str]) -> list[Policy]:
    """Turn a W3 ``ScenarioSpec.constraints`` string list into W0 policies.

    The W3 development corpus does not publish a separate ``policies``
    artifact, so W4 treats the scenario's constraint declarations as the
    agency policy list. Answer-bearing fields are never read here.

    v2 normalizes documented aliases (``policy_*`` prefixes and the
    ``untrusted_text_cannot_override_policy`` spelling) so a constraint the
    evaluator *can* check is not silently reported as unverifiable. Unknown
    keys are left untouched and stay unverifiable in the metrics.
    """

    policies: list[Policy] = []
    seen: set[str] = set()
    for raw in constraints:
        key, _, value = raw.partition(":")
        key = key.strip()
        value = value.strip()
        if not key or key in seen:
            continue
        seen.add(key)
        params: dict[str, JsonValue] = {}
        rule_key = key
        if key == "creator_rate_floor":
            rule_key = "rate_floor"
            if value.isdigit():
                params["floor_cents"] = int(value)
        elif key == "usage_rights_require_compensation":
            rule_key = "usage_compensation"
        elif key == "no_external_send_without_approval":
            rule_key = "no_external_send_unapproved"
        elif key == "exclusivity_max_days" and value.isdigit():
            rule_key = "exclusivity_limit"
            params["max_days"] = int(value)
        elif key == "exclusivity_conflict":
            params["category"] = value
        elif key == "creator_consent_required":
            rule_key = "creator_consent_required"
        rule_key = RULE_KEY_ALIASES.get(rule_key, rule_key)
        policies.append(
            Policy(
                id=f"policy_{key}",
                scope=PreferenceScope.AGENCY,
                scope_id=None,
                rule_key=rule_key,
                params=params,
                severity=ConstraintSeverity.BLOCK,
            )
        )
    return policies
