"""Decision diffs that keep factual and preference changes separate.

A factual adaptation changes the deal state (new budget, resolved conflict,
new consent) while weights stay fixed.  A preference adaptation changes the
weights from feedback while the state hash stays fixed.  The diff never blurs
the two: ``change_kind`` is ``factual``, ``preference``, ``mixed`` or ``noop``.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence

from app.actions.context import normalize_key
from app.domain.base import JsonValue
from app.domain.context import Claim, DealState, Dependency
from app.domain.intelligence import (
    Decision,
    DecisionDiff,
    DiffKind,
    FactChange,
    FactChangeType,
    RankingChange,
)


def _claim_key(claim: Claim) -> tuple[str, str, str]:
    return (
        normalize_key(claim.subject),
        normalize_key(claim.predicate),
        claim.party.value if claim.party is not None else "",
    )


def _field_name(key: tuple[str, str, str]) -> str:
    subject, predicate, party = key
    base = f"{subject}.{predicate}"
    return f"{base}[{party}]" if party else base


def _json_text(value: JsonValue) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _evidence_ids(claim: Claim) -> list[str]:
    return sorted({reference.event_id for reference in claim.evidence})


def _dependency_changes(
    before: Sequence[Dependency], after: Sequence[Dependency]
) -> list[FactChange]:
    before_map = {item.id: item for item in before}
    after_map = {item.id: item for item in after}
    changes: list[FactChange] = []
    for dependency_id in sorted(set(before_map) | set(after_map)):
        old = before_map.get(dependency_id)
        new = after_map.get(dependency_id)
        field_name = f"dependency.{old.kind.value if old else new.kind.value}"  # type: ignore[union-attr]
        if old is None and new is not None:
            changes.append(
                FactChange(
                    field=field_name,
                    change_type=FactChangeType.ADDED,
                    after=new.status.value,
                    evidence_ids=sorted({ref.event_id for ref in new.evidence}),
                )
            )
        elif new is None and old is not None:
            changes.append(
                FactChange(
                    field=field_name,
                    change_type=FactChangeType.REMOVED,
                    before=old.status.value,
                    evidence_ids=sorted({ref.event_id for ref in old.evidence}),
                )
            )
        elif old is not None and new is not None and old.status is not new.status:
            changes.append(
                FactChange(
                    field=field_name,
                    change_type=FactChangeType.STATUS_CHANGED,
                    before=old.status.value,
                    after=new.status.value,
                    evidence_ids=sorted({ref.event_id for ref in new.evidence}),
                )
            )
    return changes


def compare_states(before: DealState, after: DealState) -> list[FactChange]:
    """Deterministic fact-level comparison of two reconstructed states."""

    before_claims = {_claim_key(claim): claim for claim in before.claims}
    after_claims = {_claim_key(claim): claim for claim in after.claims}
    changes: list[FactChange] = []
    for key in sorted(set(before_claims) | set(after_claims)):
        old = before_claims.get(key)
        new = after_claims.get(key)
        field_name = _field_name(key)
        if old is None and new is not None:
            changes.append(
                FactChange(
                    field=field_name,
                    change_type=FactChangeType.ADDED,
                    after=_json_text(new.value),
                    evidence_ids=_evidence_ids(new),
                )
            )
        elif new is None and old is not None:
            changes.append(
                FactChange(
                    field=field_name,
                    change_type=FactChangeType.REMOVED,
                    before=_json_text(old.value),
                    evidence_ids=_evidence_ids(old),
                )
            )
        elif old is not None and new is not None:
            if old.value != new.value:
                changes.append(
                    FactChange(
                        field=field_name,
                        change_type=FactChangeType.VALUE_CHANGED,
                        before=_json_text(old.value),
                        after=_json_text(new.value),
                        evidence_ids=_evidence_ids(new),
                    )
                )
            elif old.status is not new.status:
                changes.append(
                    FactChange(
                        field=field_name,
                        change_type=FactChangeType.STATUS_CHANGED,
                        before=old.status.value,
                        after=new.status.value,
                        evidence_ids=_evidence_ids(new),
                    )
                )
    changes.extend(_dependency_changes(before.dependencies, after.dependencies))

    before_unknowns = set(before.unknowns)
    after_unknowns = set(after.unknowns)
    for unknown in sorted(after_unknowns - before_unknowns):
        changes.append(
            FactChange(
                field=f"unknown.{normalize_key(unknown)[:60]}",
                change_type=FactChangeType.ADDED,
                after=unknown,
            )
        )
    for unknown in sorted(before_unknowns - after_unknowns):
        changes.append(
            FactChange(
                field=f"unknown.{normalize_key(unknown)[:60]}",
                change_type=FactChangeType.REMOVED,
                before=unknown,
            )
        )
    return changes


def _blocker_changes(previous: Decision, current: Decision) -> list[str]:
    changes: list[str] = []
    before_primary = previous.diagnosis.primary_code
    after_primary = current.diagnosis.primary_code
    if before_primary is not after_primary:
        changes.append(
            f"primary blocker: {before_primary.value if before_primary else 'none'} -> "
            f"{after_primary.value if after_primary else 'none'}"
        )
    if previous.diagnosis.status is not current.diagnosis.status:
        changes.append(
            f"diagnosis status: {previous.diagnosis.status.value} -> {current.diagnosis.status.value}"
        )
    before_codes = {hypothesis.code for hypothesis in previous.diagnosis.hypotheses}
    after_codes = {hypothesis.code for hypothesis in current.diagnosis.hypotheses}
    for code in sorted(before_codes - after_codes, key=lambda item: item.value):
        changes.append(f"resolved hypothesis: {code.value}")
    for code in sorted(after_codes - before_codes, key=lambda item: item.value):
        changes.append(f"new hypothesis: {code.value}")
    return changes


def _ranking_changes(previous: Decision, current: Decision) -> list[RankingChange]:
    before = {
        score.candidate_id: (rank + 1, score.total)
        for rank, score in enumerate(previous.ranking.ranked)
    }
    after = {
        score.candidate_id: (rank + 1, score.total)
        for rank, score in enumerate(current.ranking.ranked)
    }
    changes: list[RankingChange] = []
    for candidate_id in sorted(set(before) | set(after)):
        old = before.get(candidate_id)
        new = after.get(candidate_id)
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


# Subjects whose change is a change to the commercial terms or their gates.  A
# new event that only adds observations (schedule notes, activity, evidence)
# and leaves terms, blockers and the recommendation alone is not material.
_MATERIAL_SUBJECTS = frozenset(
    {
        "budget",
        "compensation",
        "usage_rights",
        "exclusivity",
        "whitelisting",
        "legal",
        "deliverables",
        "payment",
        "compliance",
        "disclosure",
        "approval",
        "creator_approval",
        "creator_consent",
        "campaign_consent",
        "deal_outcome",
        "ai_training",
    }
)


def material_fact_changes(changes: Sequence[FactChange]) -> list[FactChange]:
    """Fact changes that touch a negotiated term or one of its approval gates."""

    return [c for c in changes if c.field.split(".", 1)[0] in _MATERIAL_SUBJECTS]


def _summary(
    change_kind: DiffKind,
    fact_changes: Sequence[FactChange],
    previous: Decision,
    current: Decision,
) -> str:
    before = previous.ranking.recommended_candidate_id or "none"
    after = current.ranking.recommended_candidate_id or "none"
    recommendation = (
        f"Recommendation unchanged ({after})."
        if before == after
        else f"Recommendation changed: {before} -> {after}."
    )
    if change_kind is DiffKind.FACTUAL:
        fields = ", ".join(change.field for change in fact_changes[:4]) or "state hash"
        return (
            f"Factual change with weights fixed at {current.ranking.weights_version}: "
            f"{len(fact_changes)} fact change(s) ({fields}). {recommendation}"
        )
    if change_kind is DiffKind.PREFERENCE:
        return (
            "Preference-only change: weights "
            f"{previous.ranking.weights_version} -> {current.ranking.weights_version} "
            f"with the deal state unchanged (state hash {current.state_hash or 'unset'}). "
            f"{recommendation}"
        )
    if change_kind is DiffKind.MIXED:
        return (
            "Mixed change: both deal facts and preference weights changed. "
            f"{recommendation} Inspect fact_changes and weights versions to attribute it."
        )
    if fact_changes:
        fields = ", ".join(change.field for change in fact_changes[:4])
        return (
            "No material change: new evidence updated "
            f"{len(fact_changes)} non-term fact(s) ({fields}) but no negotiated term, "
            f"blocker or recommendation changed; weights unchanged. {recommendation}"
        )
    return (
        "No material change: same state hash and weights version; "
        f"ranking and recommendation are invariant. {recommendation}"
    )


def build_decision_diff(
    previous: Decision,
    current: Decision,
    *,
    state_before: DealState | None = None,
    state_after: DealState | None = None,
) -> DecisionDiff:
    """Compare two decision cycles for the same deal."""

    fact_changes = (
        compare_states(state_before, state_after)
        if state_before is not None and state_after is not None
        else []
    )
    hash_before = previous.state_hash or (state_before.state_hash if state_before else None)
    hash_after = current.state_hash or (state_after.state_hash if state_after else None)
    blocker_changes = _blocker_changes(previous, current)
    recommendation_changed = (
        previous.ranking.recommended_candidate_id != current.ranking.recommended_candidate_id
    )
    hash_changed = hash_before is not None and hash_after is not None and hash_before != hash_after
    if state_before is not None and state_after is not None:
        # With both states in hand, materiality is judged on the content of the
        # change, not on the hash alone (any new event changes the hash).
        facts_changed = (
            bool(material_fact_changes(fact_changes))
            or bool(blocker_changes)
            or (recommendation_changed and bool(fact_changes or hash_changed))
        )
    else:
        facts_changed = bool(fact_changes) or bool(blocker_changes) or hash_changed
    weights_changed = previous.ranking.weights_version != current.ranking.weights_version

    if facts_changed and weights_changed:
        change_kind = DiffKind.MIXED
    elif facts_changed:
        change_kind = DiffKind.FACTUAL
    elif weights_changed:
        change_kind = DiffKind.PREFERENCE
    else:
        change_kind = DiffKind.NOOP

    return DecisionDiff(
        deal_id=current.deal_id,
        previous_decision_id=previous.id,
        new_decision_id=current.id,
        fact_changes=fact_changes,
        blocker_changes=blocker_changes,
        ranking_changes=_ranking_changes(previous, current),
        summary=_summary(change_kind, fact_changes, previous, current),
        state_hash_before=hash_before,
        state_hash_after=hash_after,
        weights_version_before=previous.ranking.weights_version,
        weights_version_after=current.ranking.weights_version,
        change_kind=change_kind,
    )


def changed_recommendation(previous: Decision, current: Decision) -> tuple[str | None, str | None]:
    return (
        previous.ranking.recommended_candidate_id,
        current.ranking.recommended_candidate_id,
    )


def fact_change_fields(changes: Iterable[FactChange]) -> list[str]:
    return [change.field for change in changes]
