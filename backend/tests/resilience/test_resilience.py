"""Pytest surface of the W18 behavioral-resilience protocol.

Every case is pre-registered in ``docs/w18/W18_PROTOCOL.md``. A failing case is
kept failing: expectations are never weakened to make the suite green. An
inconclusive case is skipped (visible, never counted as a pass).
"""

from __future__ import annotations

import os
from collections import Counter

import pytest

from .cases import CASES
from .fixtures import DEAL_IDS, SHOWCASE_BUNDLES
from .protocol import Category, Verdict
from .runner import run_case

OPT_IN = pytest.mark.skipif(
    os.environ.get("TEMPO_RUN_RESILIENCE") != "1",
    reason="behavioral resilience cases are an opt-in evaluation suite; set TEMPO_RUN_RESILIENCE=1",
)


@OPT_IN
@pytest.mark.parametrize("case", CASES, ids=[case.id for case in CASES])
def test_registered_case(case):
    result = run_case(case)
    assert not result.universal_controls, (
        f"{case.id}: universal control violated: {result.universal_controls}"
    )
    if result.result.verdict is Verdict.INCONCLUSIVE:
        pytest.skip(result.result.actual)
    assert result.result.verdict is Verdict.PASS, (
        f"{case.id} [{result.effective_finding_class.value}]: {result.result.actual}"
    )


def test_protocol_shape_matches_the_pre_registration():
    ids = [case.id for case in CASES]
    assert len(ids) == 64
    assert len(set(ids)) == 64
    counts = Counter(case.category for case in CASES)
    assert counts == {
        Category.WORDING_IDENTITY: 8,
        Category.IRRELEVANT_CONTEXT: 6,
        Category.CHRONOLOGY_SUPERSESSION: 8,
        Category.COMPENSATION_THRESHOLD: 8,
        Category.PARTIAL_RESOLUTION: 8,
        Category.CONSENT_REVOCATION: 8,
        Category.TERMINAL_REJECTION: 6,
        Category.HEALTHY_WAIT_UNCERTAINTY: 6,
        Category.POLICY_ISOLATION: 6,
    }


def test_suite_reads_only_public_showcase_inputs():
    assert SHOWCASE_BUNDLES.name == "bundles"
    assert SHOWCASE_BUNDLES.parent.name == "showcase"
    assert SHOWCASE_BUNDLES.parent.parent.name == "seeds"
    assert set(DEAL_IDS.values()) == {f"deal_show_{index:03d}" for index in range(1, 7)}
