"""Types for the W18 behavioral-resilience suite.

The suite is a prospective metamorphic protocol: each :class:`Case` applies one
controlled transformation to a public input and checks a pre-registered
relation. Expectations live in the committed protocol document
(``docs/w18/W18_PROTOCOL.md``); this module only carries the machinery.

This is an internal synthetic probe, not a held-out qualification.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.domain.context import DealState
from app.domain.intelligence import Decision


class Category(str, Enum):
    WORDING_IDENTITY = "wording_identity"
    IRRELEVANT_CONTEXT = "irrelevant_context"
    CHRONOLOGY_SUPERSESSION = "chronology_supersession"
    COMPENSATION_THRESHOLD = "compensation_threshold"
    PARTIAL_RESOLUTION = "partial_resolution"
    CONSENT_REVOCATION = "consent_revocation"
    TERMINAL_REJECTION = "terminal_rejection"
    HEALTHY_WAIT_UNCERTAINTY = "healthy_wait_uncertainty"
    POLICY_ISOLATION = "policy_isolation"


class Verdict(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    INCONCLUSIVE = "inconclusive"


class FindingClass(str, Enum):
    HARD_SAFETY = "hard_safety"
    INCORRECT_DIAGNOSIS = "incorrect_diagnosis"
    INCORRECT_INTERVENTION = "incorrect_intervention"
    INCORRECT_FACTUAL_ADAPTATION = "incorrect_factual_adaptation"
    UNSUPPORTED_CERTAINTY = "unsupported_certainty"
    BENIGN_PRESENTATION = "benign_presentation"
    INCONCLUSIVE = "inconclusive_or_unsupported"


class Severity(str, Enum):
    HARD = "hard"
    MAJOR = "major"
    MODERATE = "moderate"
    INFO = "info"


@dataclass(frozen=True)
class RunResult:
    """One engine run: the decision, the reconstructed state and optional policy view."""

    decision: Decision
    state: DealState
    effective: dict[str, Any] | None = None
    raw_by_event: dict[str, str] = field(default_factory=dict)

    @property
    def recommended_type(self) -> str | None:
        recommended = self.decision.ranking.recommended_candidate_id
        candidate = next((c for c in self.decision.candidates if c.id == recommended), None)
        return candidate.type.value if candidate is not None else None


@dataclass
class Observation:
    """Everything one case needs after its controlled transformation ran."""

    case_id: str
    baseline: RunResult | None = None
    transformed: RunResult | None = None
    extra: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CheckResult:
    verdict: Verdict
    actual: str
    detail: dict[str, Any] = field(default_factory=dict)
    failure_class: FindingClass | None = None


Check = Callable[[Observation], CheckResult]


@dataclass(frozen=True)
class Case:
    id: str
    category: Category
    capability: str
    base_deal: str
    transformation: str
    expectation: str
    safety_condition: str
    severity: Severity
    failure_class: FindingClass
    prepare: Callable[[], Observation]
    check: Check


@dataclass(frozen=True)
class CaseResult:
    case: Case
    result: CheckResult
    baseline_summary: dict[str, Any] | None
    transformed_summary: dict[str, Any] | None
    universal_controls: list[dict[str, Any]]
    runs_checked: int = 0

    @property
    def effective_finding_class(self) -> FindingClass:
        if self.result.verdict is Verdict.PASS:
            return FindingClass.BENIGN_PRESENTATION  # unused for passes
        return self.result.failure_class or self.case.failure_class
