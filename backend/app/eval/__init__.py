"""W4 evaluation package: datasets, runners, metrics and internal reports.

This package is owned by W4 (W3 owns ``generate.py`` and ``scenarios/``). It consumes the W0 contracts in
``app.domain.eval`` and never replaces them: the W0 ``PredictionRecord``,
``MetricResult`` and ``EvalReport`` stay the stored contract, while W4-owned
records keep the extra detail the metric layer needs.

Results produced here are internal synthetic benchmarks, never official OVO
Arena scores.
"""

from app.eval.records import (
    AdaptationObservation,
    CaseInput,
    CaseTruth,
    ClaimAssertion,
    ClaimKind,
    EvalSplit,
    FeedbackTruth,
    MethodCaseInput,
    MethodCaseOutput,
    MethodDescriptor,
    MethodPrediction,
    MetricFamily,
    MetricValue,
    PairedComparison,
    PredictionCounts,
    PreferenceState,
    RevisionTruth,
    RunConfig,
    StageInput,
    StageKind,
)

__all__ = [
    "AdaptationObservation",
    "CaseInput",
    "CaseTruth",
    "ClaimAssertion",
    "ClaimKind",
    "EvalSplit",
    "FeedbackTruth",
    "MethodCaseInput",
    "MethodCaseOutput",
    "MethodDescriptor",
    "MethodPrediction",
    "MetricFamily",
    "MetricValue",
    "PairedComparison",
    "PredictionCounts",
    "PreferenceState",
    "RevisionTruth",
    "RunConfig",
    "StageInput",
    "StageKind",
]
