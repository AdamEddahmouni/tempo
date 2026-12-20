"""The allowlist and the snapshot: nothing outside the five commercial assumptions."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from pydantic import ValidationError

from app.domain.intelligence import ConstraintCheck, ConstraintSeverity
from app.rescue_simulation import (
    PaidUsageChange,
    SimulationChanges,
    SimulationField,
    build_snapshot,
)
from tests.rescue_simulation.conftest import NOW, make_diagnosis, make_snapshot, make_state


def test_unknown_change_field_is_rejected() -> None:
    with pytest.raises(ValidationError) as info:
        SimulationChanges.model_validate({"currency": "EUR"})
    assert "currency" in str(info.value)


@pytest.mark.parametrize(
    "field",
    [
        "approval_tier",
        "creator_consent",
        "weights",
        "policy",
        "send_now",
        "signature",
        "deal_status",
    ],
)
def test_non_commercial_fields_are_outside_the_allowlist(field: str) -> None:
    with pytest.raises(ValidationError):
        SimulationChanges.model_validate({field: True})


@pytest.mark.parametrize(
    "payload",
    [
        {"brand_budget_cents": -1},
        {"usage_duration_days": -5},
        {"exclusivity_duration_days": -1},
    ],
)
def test_negative_assumptions_are_rejected(payload: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        SimulationChanges.model_validate(payload)


@pytest.mark.parametrize(
    "payload",
    [
        {"brand_budget_cents": True},
        {"usage_duration_days": 1.5},
        {"exclusivity_duration_days": False},
    ],
)
def test_booleans_and_fractions_are_rejected(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        SimulationChanges.model_validate(payload)


def test_unknown_paid_usage_value_is_rejected() -> None:
    with pytest.raises(ValidationError):
        SimulationChanges.model_validate({"paid_usage": "maybe"})


def test_blank_carveout_is_rejected() -> None:
    with pytest.raises(ValidationError):
        SimulationChanges(existing_partner_carveout="   ")


def test_active_fields_reports_only_real_changes() -> None:
    assert SimulationChanges().active_fields() == ()
    assert SimulationChanges(brand_budget_cents=0).active_fields() == (
        SimulationField.BRAND_BUDGET,
    )
    full = SimulationChanges(
        brand_budget_cents=1,
        usage_duration_days=30,
        paid_usage=PaidUsageChange.INCLUDED,
        exclusivity_duration_days=10,
        existing_partner_carveout="Nike",
    )
    assert len(full.active_fields()) == 5
    assert not full.is_empty()


def test_snapshot_deep_copies_the_state() -> None:
    state = make_state()
    snapshot = make_snapshot(state=state)
    frozen = snapshot.state.model_dump(mode="json")
    state.claims[0].value = 999
    assert snapshot.state.model_dump(mode="json") == frozen


def test_snapshot_rejects_a_diagnosis_for_another_deal() -> None:
    other = make_diagnosis().model_copy(update={"deal_id": "deal_other"})
    with pytest.raises(ValueError, match="diagnosis belongs"):
        make_snapshot(diagnosis=other)


def test_snapshot_rejects_checks_for_unknown_candidates() -> None:
    with pytest.raises(ValueError, match="unknown candidates"):
        build_snapshot(
            state=make_state(),
            diagnosis=make_diagnosis(),
            captured_at=NOW,
            submitted_checks=[
                ConstraintCheck(
                    candidate_id="not_a_candidate",
                    policy_id="policy_rate_floor",
                    severity=ConstraintSeverity.BLOCK,
                    passed=False,
                    reason="synthetic",
                )
            ],
        )


def test_snapshot_requires_aware_times() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        build_snapshot(
            state=make_state(),
            diagnosis=make_diagnosis(),
            captured_at=datetime(2026, 12, 19, 18, 0),  # noqa: DTZ001 - deliberately naive
        )


def test_original_state_id_prefers_the_declared_hash() -> None:
    assert make_snapshot().original_state_id == "state_w17_base"
    digest = make_snapshot(state_hash=None).original_state_id
    assert digest.startswith("sha256:")
    assert len(digest) == len("sha256:") + 16


def test_fingerprint_identifies_the_snapshot() -> None:
    first = make_snapshot()
    second = make_snapshot(captured_at=NOW + timedelta(minutes=1))
    assert first.fingerprint != second.fingerprint
