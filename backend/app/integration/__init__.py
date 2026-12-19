"""W8 integration layer: composes W1 (context/diagnosis) and W2 (actions) into one engine."""

from app.integration.engine import (
    ENGINE_NAME,
    FeedbackCycle,
    IntegratedDealEngine,
    ReevaluationCycle,
)
from app.integration.factory import build_integrated_engine

__all__ = [
    "ENGINE_NAME",
    "FeedbackCycle",
    "IntegratedDealEngine",
    "ReevaluationCycle",
    "build_integrated_engine",
]
