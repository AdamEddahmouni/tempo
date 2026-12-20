"""Commercial positions and policy parity for the W17 counterfactual simulator.

The compensation model mirrors the distinctions W16 keeps apart (see its
``ViabilityAssessment``): the creator's base rate, additional usage
compensation, an explicit package minimum, the manager's target, the brand's
current offer and the brand's available budget are *different* numbers.  They
are never collapsed into one "price", and multiple mutually exclusive rights
options are never summed.

Policy parity answers a separate question: does the sandbox know the policies
that actually apply to this deal, or only the built-in defaults?  A simulation
must not silently pretend the defaults are the deal's policies.
"""

from __future__ import annotations

from pydantic import Field

from app.actions.context import USAGE_SUBJECTS, StateFacts
from app.actions.policies import PolicySet
from app.domain.base import ContractModel
from app.rescue_simulation.changes import SimulationChanges
from app.rescue_simulation.snapshot import SimulationSnapshot

PACKAGE_SUBJECTS = ("creator_package", "creator_minimum", "compensation")
PACKAGE_PREDICATES = (
    "package_minimum_cents",
    "all_in_cents",
    "minimum_cents",
    "total_minimum_cents",
)


class CompensationPosition(ContractModel):
    """Every commercial figure kept separate, for one hypothetical package."""

    currency: str
    creator_base_rate_cents: int | None = None
    additional_usage_compensation_cents: int | None = None
    creator_package_minimum_cents: int | None = None
    creator_package_minimum_basis: str = "unknown"
    manager_target_cents: int | None = None
    brand_offer_cents: int | None = None
    brand_budget_ceiling_cents: int | None = None
    brand_rights_compensation_cents: int | None = None
    current_offer_cents: int | None = None
    missing: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


def derive_compensation(
    snapshot: SimulationSnapshot, changes: SimulationChanges
) -> CompensationPosition:
    """Read the recorded figures and overlay only the explicit assumptions.

    Absent figures stay ``None`` with a ``missing`` note; no number is invented
    and no preferential sum is performed across rights alternatives.
    """

    facts = StateFacts(snapshot.state)
    context = snapshot.context
    recorded_usage = facts.int_value(
        USAGE_SUBJECTS, ("compensation_cents", "paid_media_compensation_cents")
    )
    usage = (
        changes.usage_compensation_cents
        if changes.usage_compensation_cents is not None
        else recorded_usage
    )
    offer = (
        changes.brand_offer_cents
        if changes.brand_offer_cents is not None
        else context.current_offer_cents
    )
    budget = (
        changes.brand_budget_cents
        if changes.brand_budget_cents is not None
        else context.brand_budget_ceiling_cents
    )
    base = context.creator_rate_floor_cents
    stated_minimum = facts.int_value(PACKAGE_SUBJECTS, PACKAGE_PREDICATES)

    missing: list[str] = []
    notes: list[str] = []
    if base is None:
        missing.append("The creator's base rate is not on record.")
    if offer is None:
        missing.append("The brand's current offer is not on record.")
    if budget is None:
        missing.append("The brand's budget ceiling is not on record.")
    if usage is None:
        notes.append("No separate usage compensation is recorded or assumed.")
    if stated_minimum is None and base is not None and usage is not None:
        minimum = base + usage
        basis = "derived_base_plus_usage"
        notes.append(
            "The package minimum is derived as base rate + the one recorded usage figure; "
            "mutually exclusive rights options are never added together."
        )
    elif stated_minimum is not None:
        minimum = stated_minimum
        basis = "stated"
    else:
        minimum = None
        basis = "unknown"
    if changes.brand_offer_cents is not None and context.current_offer_cents is None:
        notes.append("The offer assumption is not anchored to a recorded offer.")
    if (
        changes.brand_budget_cents is not None
        and changes.brand_offer_cents is None
        and context.current_offer_cents is not None
    ):
        notes.append("A budget change alone leaves the actual offer unchanged.")
    if snapshot.manager_target_cents is not None and base is not None:
        position = "at or above" if snapshot.manager_target_cents >= base else "below"
        notes.append(f"The manager target is {position} the creator's base rate.")

    return CompensationPosition(
        currency=context.currency,
        creator_base_rate_cents=base,
        additional_usage_compensation_cents=usage,
        creator_package_minimum_cents=minimum,
        creator_package_minimum_basis=basis,
        manager_target_cents=snapshot.manager_target_cents,
        brand_offer_cents=offer,
        brand_budget_ceiling_cents=budget,
        brand_rights_compensation_cents=recorded_usage,
        current_offer_cents=offer,
        missing=missing,
        notes=notes,
    )


class PolicyParity(ContractModel):
    """Whether the sandbox is running the deal's actual policy set."""

    status: str
    policy_version: str | None = None
    configured_policies: int = 0
    active_obligations: list[str] = Field(default_factory=list)
    unverifiable_rule_keys: list[str] = Field(default_factory=list)
    state_policy_constraints: list[str] = Field(default_factory=list)
    restricted: bool = False
    detail: str = ""


def assess_policy_parity(snapshot: SimulationSnapshot) -> PolicyParity:
    """Compare the policies the sandbox will use with what the deal actually has.

    ``exact`` requires an explicit policy snapshot.  ``context_only`` means the
    context carries policies but no authoritative version.  ``defaults_only``
    means only the built-in rule set is available, so the result is restricted.
    """

    context = snapshot.context
    context_policies = tuple(context.policies)
    context_unverifiable = tuple(getattr(context, "unverifiable_policies", ()) or ())
    context_state_constraints = tuple(getattr(context, "state_policy_constraints", ()) or ())
    supplied = snapshot.policy_snapshot
    # A configured rule the engine cannot evaluate must restrict the claim,
    # never silently pass as if it were enforced.
    known_rule_ids = set(PolicySet().rule_ids())
    unknown_rule_keys = {
        policy.rule_key
        for policy in context_policies
        if policy.rule_key not in known_rule_ids
        and policy.rule_key not in set(context_state_constraints)
    }
    unverifiable_from_context = sorted({*context_unverifiable, *unknown_rule_keys})

    if supplied is not None:
        if {policy.id for policy in supplied.policies} != {
            policy.id for policy in context_policies
        }:
            return PolicyParity(
                status="mismatch",
                policy_version=supplied.version,
                configured_policies=len(context_policies),
                unverifiable_rule_keys=sorted(
                    {*supplied.unverifiable_rule_keys, *unverifiable_from_context}
                ),
                state_policy_constraints=sorted(
                    {*supplied.state_policy_constraints, *context_state_constraints}
                ),
                restricted=True,
                detail=(
                    "The supplied policy snapshot and the context policy set disagree; the "
                    "replay cannot claim policy parity."
                ),
            )
        unverifiable = sorted({*supplied.unverifiable_rule_keys, *context_unverifiable})
        state_constraints = sorted({*supplied.state_policy_constraints, *context_state_constraints})
        return PolicyParity(
            status="exact",
            policy_version=supplied.version,
            configured_policies=len(context_policies),
            active_obligations=list(supplied.active_obligations),
            unverifiable_rule_keys=unverifiable,
            state_policy_constraints=state_constraints,
            restricted=bool(unverifiable),
            detail=(
                "The sandbox runs the supplied effective policy set."
                if not unverifiable
                else "Some enabled conditions cannot be verified by the engine and restrict "
                "admission; the simulation reports them rather than assuming they pass."
            ),
        )

    if context_policies:
        return PolicyParity(
            status="context_only",
            policy_version=snapshot.original_policy_version or "context",
            configured_policies=len(context_policies),
            unverifiable_rule_keys=list(unverifiable_from_context),
            state_policy_constraints=list(context_state_constraints),
            restricted=bool(unverifiable_from_context),
            detail=(
                "Policies come from the context, but no authoritative effective-policy "
                "snapshot/version was supplied; parity with the deal's policy resolution is "
                "not proven."
            ),
        )

    return PolicyParity(
        status="defaults_only",
        policy_version="policies_v1",
        configured_policies=0,
        unverifiable_rule_keys=list(unverifiable_from_context),
        state_policy_constraints=list(context_state_constraints),
        restricted=True,
        detail=(
            "Only the built-in policy rules are available. Persisted agency policies, scoped "
            "configuration and effective thresholds may be missing, so the replay is "
            "restricted and must not be read as the deal's full policy admission."
        ),
    )


__all__ = [
    "CompensationPosition",
    "PolicyParity",
    "assess_policy_parity",
    "derive_compensation",
]
