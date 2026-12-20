"""Small assertion helpers shared by the W17 tests."""

from __future__ import annotations

from collections.abc import Sequence

from app.domain.context import EvidenceRef
from app.domain.intelligence import ConstraintCheck
from app.rescue_simulation import ConditionId, ConditionOutcome, EngineCheck


def by_condition(outcomes: Sequence[ConditionOutcome], condition: ConditionId) -> ConditionOutcome:
    matches = [outcome for outcome in outcomes if outcome.id is condition]
    assert len(matches) == 1, f"expected exactly one {condition}, got {len(matches)}"
    return matches[0]


def check_for(
    checks: Sequence[ConstraintCheck] | Sequence[EngineCheck], candidate_id: str, policy_id: str
) -> ConstraintCheck | EngineCheck:
    matches = [
        check
        for check in checks
        if check.candidate_id == candidate_id and check.policy_id == policy_id
    ]
    assert len(matches) == 1, (
        f"expected exactly one {policy_id} for {candidate_id}, got {len(matches)}"
    )
    return matches[0]


def evidence_keys(refs: Sequence[EvidenceRef]) -> set[tuple[str, str]]:
    return {(ref.event_id, ref.quote) for ref in refs}
