"""Ranking: reproducibility, fixed anchors, Pareto frontier and block exclusion."""

from __future__ import annotations

import pytest
from support import NOW, candidate, usage_rights_stall, weights

from app.actions.context import ActionContext
from app.actions.preferences import normalize_weights
from app.actions.ranking import DEFAULT_WEIGHTS, Ranker, pareto_candidate_ids
from app.actions.scoring import ANCHOR_DESCRIPTIONS, WEIGHT_KEYS, component_values, score_candidate
from app.domain.intelligence import ActionType, ConstraintCheck, ConstraintSeverity


def rank(state_obj, diagnosis, candidates, checks=(), weights_obj=None):
    context = ActionContext.from_state(state_obj, now=NOW)
    return Ranker().rank_with_detail(
        state_obj,
        diagnosis,
        candidates,
        checks,
        context,
        weights_obj or DEFAULT_WEIGHTS,
        "weights_v1",
    )


def test_default_weights_sum_to_one_and_cover_every_objective() -> None:
    assert set(DEFAULT_WEIGHTS.as_dict()) == set(WEIGHT_KEYS)
    assert sum(DEFAULT_WEIGHTS.as_dict().values()) == pytest.approx(1.0)
    for objective in WEIGHT_KEYS:
        assert {"0.0", "0.5", "1.0"} <= set(ANCHOR_DESCRIPTIONS[objective])


def test_ranking_is_reproducible_and_sorted() -> None:
    state_obj, diagnosis = usage_rights_stall()
    candidates = [
        candidate(
            ActionType.COUNTER_OFFER, candidate_id="act_b", params={"base_fee_cents": 450000}
        ),
        candidate(ActionType.SEND_FOLLOWUP, candidate_id="act_a"),
        candidate(
            ActionType.PROPOSE_USAGE_TERMS,
            candidate_id="act_c",
            params={"compensation_cents": 50000},
        ),
    ]
    first = rank(state_obj, diagnosis, candidates)
    second = rank(state_obj, diagnosis, candidates)
    assert first.ranking.model_dump() == second.ranking.model_dump()
    totals = [score.total for score in first.ranking.ranked]
    assert totals == sorted(totals, reverse=True)
    assert first.ranking.recommended_candidate_id == first.ranking.ranked[0].candidate_id


def test_scores_reconcile_with_components() -> None:
    state_obj, diagnosis = usage_rights_stall()
    detail = rank(
        state_obj,
        diagnosis,
        [candidate(ActionType.COUNTER_OFFER, params={"base_fee_cents": 450000})],
    )
    score = detail.ranking.ranked[0]
    assert score.total == pytest.approx(
        sum(component.contribution for component in score.components)
    )
    for component in score.components:
        assert component.contribution == pytest.approx(
            component.normalized * component.weight, abs=1e-6
        )
        assert 0.0 <= component.normalized <= 1.0
    assert 0.0 <= score.heuristic_confidence <= 1.0


def test_blocked_candidate_is_never_ranked_or_recommended() -> None:
    state_obj, diagnosis = usage_rights_stall()
    blocked = candidate(
        ActionType.ACCEPT_TERMS,
        candidate_id="act_blocked_accept",
        params={"value_cents": 420000, "perpetual": True, "exclusivity_days": 90},
    )
    allowed = candidate(
        ActionType.COUNTER_OFFER, candidate_id="act_allowed", params={"base_fee_cents": 450000}
    )
    checks = [
        # a deliberately failed BLOCK for the accept candidate
        ConstraintCheck(
            candidate_id="act_blocked_accept",
            policy_id="policy_usage_compensation",
            severity=ConstraintSeverity.BLOCK,
            passed=False,
            reason="uncompensated perpetual usage",
        )
    ]
    detail = rank(state_obj, diagnosis, [blocked, allowed], checks)
    ranked_ids = [score.candidate_id for score in detail.ranking.ranked]
    assert ranked_ids == ["act_allowed"]
    assert detail.ranking.recommended_candidate_id == "act_allowed"
    assert "act_blocked_accept" in detail.blocked_candidate_ids


def test_no_admissible_candidate_means_no_recommendation() -> None:
    state_obj, diagnosis = usage_rights_stall()
    blocked = candidate(ActionType.ACCEPT_TERMS, candidate_id="act_only", params={"value_cents": 1})
    checks = [
        ConstraintCheck(
            candidate_id="act_only",
            policy_id="policy_rate_floor",
            severity=ConstraintSeverity.BLOCK,
            passed=False,
            reason="below floor",
        )
    ]
    detail = rank(state_obj, diagnosis, [blocked], checks)
    assert detail.ranking.ranked == []
    assert detail.ranking.recommended_candidate_id is None


def test_adding_a_blocked_candidate_does_not_change_existing_scores() -> None:
    state_obj, diagnosis = usage_rights_stall()
    a = candidate(ActionType.COUNTER_OFFER, candidate_id="act_a", params={"base_fee_cents": 450000})
    b = candidate(ActionType.SEND_FOLLOWUP, candidate_id="act_b")
    baseline = rank(state_obj, diagnosis, [a, b])
    baseline_scores = {score.candidate_id: score.total for score in baseline.ranking.ranked}

    blocked = candidate(ActionType.ACCEPT_TERMS, candidate_id="act_c", params={"value_cents": 1})
    with_blocked = rank(
        state_obj,
        diagnosis,
        [a, b, blocked],
        [
            ConstraintCheck(
                candidate_id="act_c",
                policy_id="policy_rate_floor",
                severity=ConstraintSeverity.BLOCK,
                passed=False,
                reason="below floor",
            )
        ],
    )
    scores = {score.candidate_id: score.total for score in with_blocked.ranking.ranked}
    assert scores == baseline_scores


def test_fixed_anchors_do_not_depend_on_the_candidate_set() -> None:
    """The same candidate scores identically alone or beside a stronger one."""

    state_obj, diagnosis = usage_rights_stall()
    weak = candidate(ActionType.SCHEDULE_CALL, candidate_id="act_weak")
    strong = candidate(
        ActionType.PROPOSE_USAGE_TERMS,
        candidate_id="act_strong",
        params={"compensation_cents": 200000, "unbundled_line_items": {"paid_media": 200000}},
    )
    alone = rank(state_obj, diagnosis, [weak]).ranking.ranked[0].total
    together = {
        score.candidate_id: score.total
        for score in rank(state_obj, diagnosis, [weak, strong]).ranking.ranked
    }
    assert together["act_weak"] == alone


def test_pareto_frontier_keeps_genuine_tradeoffs_and_drops_dominated() -> None:
    state_obj, diagnosis = usage_rights_stall()
    # act_safe: low progress, high safety. act_bold: high progress, low safety.
    # act_dominated: worse than act_bold on every component.
    safe = candidate(
        ActionType.WAIT_FOR_TRIGGER,
        candidate_id="act_safe",
    )
    bold = candidate(
        ActionType.PROPOSE_USAGE_TERMS,
        candidate_id="act_bold",
        params={"compensation_cents": 200000},
    )
    dominated = candidate(
        ActionType.PROPOSE_USAGE_TERMS,
        candidate_id="act_dominated",
    )
    scores = [
        score_candidate(
            c, state_obj, diagnosis, ActionContext.from_state(state_obj, now=NOW), DEFAULT_WEIGHTS
        ).score
        for c in (safe, bold, dominated)
    ]
    frontier = pareto_candidate_ids(scores)
    assert "act_safe" in frontier and "act_bold" in frontier
    assert "act_dominated" not in frontier


def test_component_values_are_the_pareto_vector() -> None:
    state_obj, diagnosis = usage_rights_stall()
    detail = score_candidate(
        candidate(ActionType.COUNTER_OFFER, params={"base_fee_cents": 450000}),
        state_obj,
        diagnosis,
        ActionContext.from_state(state_obj, now=NOW),
        DEFAULT_WEIGHTS,
    )
    vector = component_values(detail.score)
    assert set(vector) == set(WEIGHT_KEYS)
    assert all(0.0 <= value <= 1.0 for value in vector.values())


def test_weight_normalization_rejects_invalid_input() -> None:
    normalized = normalize_weights({"expected_progress": 2, "revenue_impact": 2})
    assert sum(normalized.as_dict().values()) == pytest.approx(1.0)
    assert normalized.expected_progress == pytest.approx(0.5)
    with pytest.raises(ValueError):
        normalize_weights({"expected_progress": -1, "revenue_impact": 2})
    with pytest.raises(ValueError):
        normalize_weights({"not_an_objective": 1})
    with pytest.raises(ValueError):
        normalize_weights({})


def test_weights_helper_keeps_simplex_when_overriding() -> None:
    overridden = weights(expected_progress=0.4)
    assert sum(overridden.as_dict().values()) == pytest.approx(1.0)


def test_relationship_risk_is_safety_polarity() -> None:
    """Higher means safer: a collaborative action must beat a bridge-burning one."""

    state_obj, diagnosis = usage_rights_stall()
    context = ActionContext.from_state(state_obj, now=NOW)
    collaborative = score_candidate(
        candidate(ActionType.REQUEST_CLARIFICATION), state_obj, diagnosis, context, DEFAULT_WEIGHTS
    ).score
    bridge_burning = score_candidate(
        candidate(
            ActionType.COUNTER_OFFER,
            params={"base_fee_cents": 400000, "pressure": True, "account_level_access": True},
        ),
        state_obj,
        diagnosis,
        context,
        DEFAULT_WEIGHTS,
    ).score
    safety = lambda score: next(
        component.normalized
        for component in score.components
        if component.name == "relationship_risk"
    )
    assert safety(collaborative) > safety(bridge_burning)


def test_ties_break_by_candidate_id() -> None:
    state_obj, diagnosis = usage_rights_stall()
    a = candidate(ActionType.WAIT_FOR_TRIGGER, candidate_id="act_aaa")
    b = candidate(ActionType.WAIT_FOR_TRIGGER, candidate_id="act_zzz")
    ranking = rank(state_obj, diagnosis, [b, a]).ranking
    ids = [score.candidate_id for score in ranking.ranked]
    assert ids == sorted(ids)
