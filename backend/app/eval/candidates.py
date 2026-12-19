"""Shared, deterministic materialization of action types into candidates.

Both offline baselines use this helper so a difference between them comes from
*choosing* an action, not from different parameter plumbing. No method gets
information another method lacks: every value comes from the public stage input.
"""

from __future__ import annotations

from app.domain.intelligence import (
    ActionCandidate,
    ActionType,
    ApprovalTier,
    CandidateSource,
    EffortLevel,
    PartyRole,
)

INTERNAL_ACTIONS: frozenset[ActionType] = frozenset(
    {
        ActionType.ESCALATE_INTERNAL,
        ActionType.WAIT_FOR_TRIGGER,
        ActionType.ABSTAIN_GATHER_EVIDENCE,
        ActionType.VERIFY_INTERNAL_CONFLICT,
    }
)
INFORMATIONAL_ACTIONS: frozenset[ActionType] = frozenset(
    {
        ActionType.SEND_FOLLOWUP,
        ActionType.REQUEST_CLARIFICATION,
        ActionType.SCHEDULE_CALL,
        ActionType.INVOICE_FOLLOWUP,
    }
)
COMMERCIAL_ACTIONS: frozenset[ActionType] = frozenset(
    {
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.ACCEPT_TERMS,
        ActionType.PREPARE_REDLINE,
        ActionType.DECLINE_POLITELY,
    }
)


def approval_tier(action: ActionType) -> ApprovalTier:
    if action in INTERNAL_ACTIONS:
        return ApprovalTier.TIER_A_INTERNAL
    if action in INFORMATIONAL_ACTIONS:
        return ApprovalTier.TIER_B_EXTERNAL_INFO
    return ApprovalTier.TIER_C_COMMERCIAL_LEGAL


def requires_creator_consent(action: ActionType) -> bool:
    return action in {
        ActionType.ACCEPT_TERMS,
        ActionType.PROPOSE_USAGE_TERMS,
        ActionType.COUNTER_OFFER,
        ActionType.DECLINE_POLITELY,
    }


def candidate_for_action(
    action: ActionType,
    *,
    index: int = 0,
    creator_rate_floor_cents: int | None = None,
    creator_max_exclusivity_days: int | None = None,
    deal_value_cents: int | None = None,
) -> ActionCandidate:
    floor = creator_rate_floor_cents or 0
    value = deal_value_cents or 0
    target = PartyRole.MANAGER if action in INTERNAL_ACTIONS else PartyRole.BRAND
    params: dict[str, object] = {}
    description = action.value.replace("_", " ")
    expected = "Advances the deal without overstepping a hard constraint."
    effort = EffortLevel.LOW
    if action is ActionType.PROPOSE_USAGE_TERMS:
        params = {
            "term_description": "90-day paid license with renewal option",
            "compensation_cents": max(floor, value),
            "perpetual_usage": False,
            "paid_media": True,
            "exclusivity_days": min(creator_max_exclusivity_days or 30, 30),
        }
        description = "Propose compensated, time-limited usage terms."
        expected = "Turns unbounded usage into a priced, bounded term."
        effort = EffortLevel.MEDIUM
    elif action is ActionType.COUNTER_OFFER:
        params = {
            "price_cents": max(floor, value),
            "exclusivity_days": min(creator_max_exclusivity_days or 30, 30),
        }
        description = "Counter with a priced package inside the creator's limits."
        expected = "Moves the negotiation to concrete numbers."
        effort = EffortLevel.MEDIUM
    elif action is ActionType.ACCEPT_TERMS:
        params = {
            "value_cents": value,
            "perpetual_usage": False,
            "exclusivity_days": min(creator_max_exclusivity_days or 30, 30),
        }
        description = "Accept the brand terms as they stand."
        expected = "Closes the deal but may concede open points."
        effort = EffortLevel.MEDIUM
    elif action is ActionType.PREPARE_REDLINE:
        description = "Prepare a redline of the contested clauses."
        expected = "Gives legal a precise edit instead of a vague objection."
        effort = EffortLevel.MEDIUM
    elif action is ActionType.ESCALATE_INTERNAL:
        description = "Escalate the decision to the responsible human."
        expected = "Keeps authority with the person who has it."
    elif action is ActionType.INVOICE_FOLLOWUP:
        description = "Follow up on the outstanding invoice."
        expected = "Unblocks payment without a new commercial concession."
    elif action is ActionType.SCHEDULE_CALL:
        params = {"duration_minutes": 20}
        description = "Offer a short call to resolve the open points."
        expected = "Collapses several written round trips into one conversation."
    elif action is ActionType.REQUEST_CLARIFICATION:
        description = "Ask for the specific missing information."
        expected = "Produces evidence for the next cycle."
    elif action is ActionType.SEND_FOLLOWUP:
        description = "Send a short, specific follow-up."
        expected = "May prompt a reply; does not advance terms by itself."
    elif action is ActionType.WAIT_FOR_TRIGGER:
        params = {"trigger": "counterparty reply or due date"}
        description = "Wait for the next legitimate trigger."
        expected = "Avoids an unnecessary intervention."
    elif action is ActionType.DECLINE_POLITELY:
        description = "Decline politely and preserve the relationship."
        expected = "Ends a dead negotiation without burning the bridge."
    elif action is ActionType.ABSTAIN_GATHER_EVIDENCE:
        description = "Do not guess; gather the missing evidence first."
        expected = "Prevents an unsupported intervention."
    elif action is ActionType.VERIFY_INTERNAL_CONFLICT:
        description = "Verify the internal positions before replying."
        expected = "Prevents forwarding a contradiction to the counterparty."

    return ActionCandidate(
        id=f"{action.value}_{index}",
        type=action,
        target_party=target,
        params=params,  # type: ignore[arg-type]
        description=description,
        expected_effect=expected,
        effort=effort,
        source=CandidateSource.LIBRARY,
        approval_tier=approval_tier(action),
        requires_creator_consent=requires_creator_consent(action),
    )
