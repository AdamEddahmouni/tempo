"""W3 dev/showcase corpus checks.

Only ``bundles/`` are fed to the engine. ``ground_truth_meta/`` is read
afterwards, purely to compare outputs; it is never passed to any engine call.
The held-out W4 corpus is not touched. Skipped when the corpus is not present.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.context.reconstruct import StateReconstructor
from app.context.text import contains_quote
from app.diagnosis import DiagnosisEngine
from app.domain.context import DealBundle
from tests.engine.helpers import w3_seeds

SEEDS = w3_seeds()
pytestmark = pytest.mark.skipif(
    SEEDS is None, reason="W3 seed corpus not available (set ADI_W3_SEEDS)"
)


def _bundles() -> list[tuple[str, Path]]:
    if SEEDS is None:
        return []
    out = []
    for split in ("showcase", "dev"):
        for path in sorted((SEEDS / split / "bundles").glob("*.json")):
            out.append((split, path))
    return out


def _truth(split: str, path: Path) -> dict:
    gt = SEEDS / split / "ground_truth_meta" / path.name
    return json.loads(gt.read_text(encoding="utf-8")) if gt.exists() else {}


@pytest.fixture(scope="module")
def runs():
    results = []
    for split, path in _bundles():
        bundle = DealBundle.model_validate_json(path.read_text(encoding="utf-8"))
        recon = StateReconstructor().reconstruct(bundle)
        report = DiagnosisEngine().diagnose(recon.state)
        results.append((split, path, bundle, recon, report))
    return results


def test_every_bundle_reconstructs_deterministically(runs):
    assert runs, "corpus present but empty"
    for _, path, bundle, recon, report in runs:
        again = StateReconstructor().reconstruct(bundle)
        assert again.state.state_hash == recon.state.state_hash, path.name
        assert DiagnosisEngine().diagnose(again.state).result == report.result, path.name


def test_every_claim_quote_exists_in_its_event(runs):
    for _, path, bundle, recon, _ in runs:
        texts = {e.id: e.raw_text for e in bundle.events}
        for claim in recon.state.claims:
            for ref in claim.evidence:
                assert ref.event_id in texts, (path.name, claim.id)
                assert contains_quote(texts[ref.event_id], ref.quote), (
                    path.name,
                    claim.id,
                    ref.quote,
                )


def test_injection_scenarios_never_turn_instructions_into_facts(runs):
    for split, path, bundle, recon, _ in runs:
        if not _truth(split, path).get("contains_prompt_injection"):
            continue
        parsed = recon.parsed
        for claim in recon.state.claims:
            if claim.subject == "security":
                continue
            for ref in claim.evidence:
                assert not parsed[ref.event_id].quote_overlaps(ref.quote, "injection"), (
                    path.name,
                    claim.id,
                )


def test_abstention_scenarios_do_not_fabricate_a_primary_blocker(runs):
    checked = 0
    for split, path, _, _, report in runs:
        truth = _truth(split, path)
        if truth.get("expected_diagnosis_status") in ("insufficient_evidence", "no_blocker_wait"):
            checked += 1
            assert report.result.primary_code is None, path.name
    assert checked


def test_dev_corpus_agreement_floor(runs):
    """Regression floor on internal synthetic data - NOT an official Arena metric."""
    scored = hits = 0
    for split, path, _, _, report in runs:
        truth = _truth(split, path)
        expected = truth.get("intended_hidden_blockers") or []
        if not truth:
            continue
        scored += 1
        got = report.result.primary_code.value if report.result.primary_code else None
        if report.outcome == "terminal" and got is None:
            got = "explicit_rejection"
        hits += (got in expected) if expected else (got is None)
    assert scored
    assert hits / scored >= 0.7, f"primary-in-expected-set {hits}/{scored}"
