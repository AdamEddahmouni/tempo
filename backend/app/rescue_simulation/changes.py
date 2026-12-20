"""Typed, allowlisted hypothetical changes for the W17 rescue simulator.

Only commercial assumptions a manager may explore are accepted.  The model
forbids unknown fields, so policy, preference, approval, consent or signature
changes can never enter the simulator through this door.
"""

from __future__ import annotations

from enum import Enum

from pydantic import Field, field_validator

from app.domain.base import ContractModel, JsonValue


class PaidUsageChange(str, Enum):
    """Whether the hypothetical package keeps, adds or drops paid-media usage."""

    UNCHANGED = "unchanged"
    INCLUDED = "included"
    REMOVED = "removed"


class SimulationField(str, Enum):
    """The complete allowlist of assumptions the simulator understands."""

    BRAND_BUDGET = "brand_budget_cents"
    BRAND_OFFER = "brand_offer_cents"
    USAGE_COMPENSATION = "usage_compensation_cents"
    USAGE_DURATION = "usage_duration_days"
    PAID_USAGE = "paid_usage"
    EXCLUSIVITY_DURATION = "exclusivity_duration_days"
    EXISTING_PARTNER_CARVEOUT = "existing_partner_carveout"


class SimulationChanges(ContractModel):
    """One hypothetical package. Every field is optional; absent means unchanged.

    Deliberately excluded (and rejected as unknown fields): policies, preference
    weights, approval tiers, creator consent, signatures, budgets of other
    parties, currency and anything that would commit the creator or the brand.
    A value can be set but never cleared: ``None`` means "keep the recorded
    value", and an empty carve-out is not a named partner.
    """

    brand_budget_cents: int | None = Field(
        default=None,
        ge=0,
        description="Hypothetical brand budget ceiling in cents; it never raises the current offer.",
    )
    brand_offer_cents: int | None = Field(
        default=None,
        ge=0,
        description=(
            "Hypothetical brand offer in cents, independent of the budget ceiling. A budget "
            "increase never implies an offer increase."
        ),
    )
    usage_compensation_cents: int | None = Field(
        default=None,
        ge=0,
        description=(
            "Hypothetical additional paid-usage compensation in cents, kept separate from the "
            "base fee. 0 means no separate usage fee."
        ),
    )
    usage_duration_days: int | None = Field(
        default=None,
        ge=0,
        description="Hypothetical usage/licence duration in days for the package.",
    )
    paid_usage: PaidUsageChange = Field(
        default=PaidUsageChange.UNCHANGED,
        description="Keep, include or remove paid-media usage in the hypothetical package.",
    )
    exclusivity_duration_days: int | None = Field(
        default=None,
        ge=0,
        description="Hypothetical exclusivity duration in days; 0 means no exclusivity.",
    )
    existing_partner_carveout: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        description="Name of an existing partner the brand would carve out of exclusivity.",
    )

    @field_validator(
        "brand_budget_cents",
        "brand_offer_cents",
        "usage_compensation_cents",
        "usage_duration_days",
        "exclusivity_duration_days",
        mode="before",
    )
    @classmethod
    def _whole_number_only(cls, value: object) -> object:
        """A boolean is not a budget and a fraction of a day is not a duration."""

        if isinstance(value, bool):
            # Pydantic turns ValueError into a validation error; TypeError would escape.
            raise ValueError("a boolean is not a numeric commercial assumption")  # noqa: TRY004
        if isinstance(value, float):
            raise ValueError(  # noqa: TRY004 - see above
                "use whole units: cents for money, whole days for durations"
            )
        return value

    @field_validator("existing_partner_carveout")
    @classmethod
    def _named_partner_only(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("existing_partner_carveout must name a partner")
        return stripped

    def active_fields(self) -> tuple[SimulationField, ...]:
        """The fields that actually differ from the recorded state."""

        active: list[SimulationField] = []
        if self.brand_budget_cents is not None:
            active.append(SimulationField.BRAND_BUDGET)
        if self.brand_offer_cents is not None:
            active.append(SimulationField.BRAND_OFFER)
        if self.usage_compensation_cents is not None:
            active.append(SimulationField.USAGE_COMPENSATION)
        if self.usage_duration_days is not None:
            active.append(SimulationField.USAGE_DURATION)
        if self.paid_usage is not PaidUsageChange.UNCHANGED:
            active.append(SimulationField.PAID_USAGE)
        if self.exclusivity_duration_days is not None:
            active.append(SimulationField.EXCLUSIVITY_DURATION)
        if self.existing_partner_carveout is not None:
            active.append(SimulationField.EXISTING_PARTNER_CARVEOUT)
        return tuple(active)

    def is_empty(self) -> bool:
        return not self.active_fields()


class AppliedChange(ContractModel):
    """One assumption the preview actually applied, with its before/after values.

    ``before`` is a recorded fact (or ``None`` when the record holds nothing);
    ``after`` is hypothetical and marked as such.  Nothing here is persisted.
    """

    field: SimulationField
    label: str
    before: JsonValue = None
    after: JsonValue = None
    unit: str | None = None
    hypothetical: bool = True
    affects: list[str] = Field(default_factory=list)


__all__ = [
    "AppliedChange",
    "PaidUsageChange",
    "SimulationChanges",
    "SimulationField",
]
