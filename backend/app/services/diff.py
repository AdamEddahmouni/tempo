"""Mechanical decision-diff construction (W5 orchestration, not W2 logic).

A diff compares two already-produced contract objects.  It never re-scores,
re-diagnoses or invents a change: facts come from the two states, blockers from
the two diagnoses, ranks from the two ranking results.  ``change_kind`` is
derived exactly as the contract documents:

- ``factual``    the state hash changed (or the states visibly changed)
- ``preference`` only the weights version changed
- ``mixed``      both
- ``noop``       neither
"""

from __future__ import annotations

from app.canonical import canonical_json
from app.domain.context import Claim, DealState
from app.domain.intelligence import (
    Decision,
    DecisionDiff,
    DiffKind,
    FactChange,
    FactChangeType,
    RankingChange,
)


def _short(value) -> str:
    return value if isinstance(value, str) else canonical_json(value)


def _claim_key(claim: Claim) -> tuple[str, str, str]:
    return (claim.subject, claim.predicate, claim.party.value if claim.party else "system")


def _claim_map(state: DealState | None) -> dict[tuple[str, str, str], Claim]:
    if state is None:
        return {}
    return {_claim_key(claim): claim for claim in state.claims}


def _fact_changes(
    previous_state: DealState | None, current_state: DealState | None
) -> list[FactChange]:
    if previous_state is None and current_state is None:
        return []
    before = _claim_map(previous_state)
    after = _claim_map(current_state)
    changes: list[FactChange] = []
    for key in sorted(set(before) | set(after)):
        old = before.get(key)
        new = after.get(key)
        field = f"{key[0]}.{key[1]}"
        if old is None and new is not None:
            changes.append(
                FactChange(
                    field=field,
                    change_type=FactChangeType.ADDED,
                    before=None,
                    after=_short(new.value),
                    evidence_ids=sorted({ref.event_id for ref in new.evidence}),
                )
            )
        elif old is not None and new is None:
            changes.append(
                FactChange(
                    field=field,
                    change_type=FactChangeType.REMOVED,
                    before=_short(old.value),
                    after=None,
                    evidence_ids=sorted({ref.event_id for ref in old.evidence}),
                )
            )
        elif old is not None and new is not None:
            evidence_ids = sorted(
                {ref.event_id for ref in old.evidence} | {ref.event_id for ref in new.evidence}
            )
            if canonical_json(old.value) != canonical_json(new.value):
                changes.append(
                    FactChange(
                        field=field,
                        change_type=FactChangeType.VALUE_CHANGED,
                        before=_short(old.value),
                        after=_short(new.value),
                        evidence_ids=evidence_ids,
                    )
                )
            elif old.status is not new.status:
                changes.append(
                    FactChange(
                        field=field,
                        change_type=FactChangeType.STATUS_CHANGED,
                        before=old.status.value,
                        after=new.status.value,
                        evidence_ids=evidence_ids,
                    )
                )
    return changes


def _blocker_changes(previous: Decision, current: Decision) -> list[str]:
    before = {item.code.value: item.confidence for item in previous.diagnosis.hypotheses}
    after = {item.code.value: item.confidence for item in current.diagnosis.hypotheses}
    changes: list[str] = []
    for code in sorted(set(before) | set(after)):
        if code not in before:
            changes.append(f"appeared:{code}")
        elif code not in after:
            changes.append(f"resolved:{code}")
        elif abs(before[code] - after[code]) > 0.01:
            changes.append(f"confidence_changed:{code}:{before[code]:.2f}->{after[code]:.2f}")
    previous_primary = previous.diagnosis.primary_code
    current_primary = current.diagnosis.primary_code
    if previous_primary is not current_primary:
        changes.append(
            f"primary:{(previous_primary.value if previous_primary else 'none')}"
            f"->{(current_primary.value if current_primary else 'none')}"
        )
    return changes


def _ranking_changes(previous: Decision, current: Decision) -> list[RankingChange]:
    before = {
        score.candidate_id: (index + 1, score.total)
        for index, score in enumerate(previous.ranking.ranked)
    }
    after = {
        score.candidate_id: (index + 1, score.total)
        for index, score in enumerate(current.ranking.ranked)
    }
    changes: list[RankingChange] = []
    for candidate_id in sorted(set(before) | set(after)):
        old = before.get(candidate_id)
        new = after.get(candidate_id)
        if old == new:
            continue
        changes.append(
            RankingChange(
                candidate_id=candidate_id,
                before_rank=old[0] if old else None,
                after_rank=new[0] if new else None,
                before_score=old[1] if old else None,
                after_score=new[1] if new else None,
            )
        )
    return changes


def build_decision_diff(
    previous: Decision,
    current: Decision,
    previous_state: DealState | None = None,
    current_state: DealState | None = None,
) -> DecisionDiff:
    if previous.deal_id != current.deal_id:
        raise ValueError("cannot diff decisions from different deals")

    fact_changes = _fact_changes(previous_state, current_state)
    blocker_changes = _blocker_changes(previous, current)
    ranking_changes = _ranking_changes(previous, current)

    before_hash = previous.state_hash or (
        previous_state.state_hash if previous_state is not None else None
    )
    after_hash = current.state_hash or (
        current_state.state_hash if current_state is not None else None
    )
    before_weights = previous.weights_version
    after_weights = current.weights_version

    hash_changed = before_hash is not None and after_hash is not None and before_hash != after_hash
    factual = hash_changed or bool(fact_changes) or bool(blocker_changes)
    preference = before_weights != after_weights
    if factual and preference:
        change_kind = DiffKind.MIXED
    elif factual:
        change_kind = DiffKind.FACTUAL
    elif preference:
        change_kind = DiffKind.PREFERENCE
    else:
        change_kind = DiffKind.NOOP

    if change_kind is DiffKind.FACTUAL:
        summary = (
            f"Factual re-evaluation: {len(fact_changes)} fact change(s) and "
            f"{len(blocker_changes)} blocker change(s) after new deal evidence."
        )
    elif change_kind is DiffKind.PREFERENCE:
        summary = (
            "Preference-only re-evaluation after feedback: the state hash is unchanged "
            f"and the weights version moved from {before_weights} to {after_weights}."
        )
    elif change_kind is DiffKind.MIXED:
        summary = (
            "Mixed re-evaluation: both deal facts and preference weights changed "
            f"({len(fact_changes)} fact change(s), weights {before_weights} -> {after_weights})."
        )
    else:
        summary = "No material change: the state hash and weights version are unchanged."

    previous_recommended = previous.ranking.recommended_candidate_id
    current_recommended = current.ranking.recommended_candidate_id
    if previous_recommended != current_recommended:
        summary += (
            f" Recommendation changed from {previous_recommended or 'none'} "
            f"to {current_recommended or 'none'}."
        )
    else:
        summary += " Recommendation unchanged."

    return DecisionDiff(
        deal_id=current.deal_id,
        previous_decision_id=previous.id,
        new_decision_id=current.id,
        fact_changes=fact_changes,
        blocker_changes=blocker_changes,
        ranking_changes=ranking_changes,
        summary=summary,
        state_hash_before=before_hash,
        state_hash_after=after_hash,
        weights_version_before=before_weights,
        weights_version_after=after_weights,
        change_kind=change_kind,
    )
