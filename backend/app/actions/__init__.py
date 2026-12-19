"""W2 - adaptive decision intelligence: actions, constraints, ranking, adaptation.

Public surface for W1/W5 integration::

    from app.actions import ActionEngine, ActionContext, PreferenceManager

    engine = ActionEngine(llm=provider or None)
    cycle = engine.build_cycle(deal_id, state, diagnosis)
    feedback = engine.record_feedback(cycle.decision, fb, state=state, diagnosis=diagnosis)
    reevaluation = engine.reevaluate(cycle.decision, state, new_state, new_diagnosis)
"""

from app.actions.context import ActionContext, StateFacts
from app.actions.diff import build_decision_diff, compare_states
from app.actions.engine import (
    ActionEngine,
    DecisionCycle,
    FeedbackResult,
    ReEvaluation,
)
from app.actions.library import CandidateLibrary
from app.actions.policies import PolicySet, default_policy_rules
from app.actions.preferences import (
    MAX_STEP,
    MAX_WEIGHT,
    MIN_WEIGHT,
    PreferenceManager,
    PreferenceOutcome,
    normalize_weights,
)
from app.actions.proposals import ProposalReport, propose_with_llm
from app.actions.ranking import DEFAULT_WEIGHTS, Ranker, RankingDetail, pareto_candidate_ids
from app.actions.scoring import ANCHOR_DESCRIPTIONS, WEIGHT_KEYS, ScoringDetail

__all__ = [
    "ANCHOR_DESCRIPTIONS",
    "DEFAULT_WEIGHTS",
    "MAX_STEP",
    "MAX_WEIGHT",
    "MIN_WEIGHT",
    "WEIGHT_KEYS",
    "ActionContext",
    "ActionEngine",
    "CandidateLibrary",
    "DecisionCycle",
    "FeedbackResult",
    "PolicySet",
    "PreferenceManager",
    "PreferenceOutcome",
    "ProposalReport",
    "Ranker",
    "RankingDetail",
    "ReEvaluation",
    "ScoringDetail",
    "StateFacts",
    "build_decision_diff",
    "compare_states",
    "default_policy_rules",
    "normalize_weights",
    "pareto_candidate_ids",
    "propose_with_llm",
]
