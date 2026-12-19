"""Optional integration with W3's development corpus.

The test runs the W2 engine over states rebuilt from W3's committed
``DealBundle`` files (deal terms, parties, waiting-on) with *neutral*
diagnoses - it never reads W3's hidden blockers, expected actions or W4's
held-out corpus.  It is skipped when the W3 worktree is not present, so the
suite stays portable.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from support import NOW, abstained, claim, healthy, state

from app.actions.engine import ActionEngine
from app.domain.context import DealBundle, DealStage, DealStatus, WaitingOn
from app.domain.intelligence import Decision, DecisionOptions

REPO_ROOT = Path(__file__).resolve().parents[5]
CORPUS_ROOT = Path(
    os.environ.get("W3_CORPUS_DIR", REPO_ROOT / ".worktrees" / "w3" / "data" / "eval" / "seeds")
)
SHOWCASE = CORPUS_ROOT / "showcase" / "bundles"

pytestmark = pytest.mark.skipif(
    not SHOWCASE.exists(), reason="W3 development corpus is not available in this checkout"
)


def bundle_paths() -> list[Path]:
    return sorted(SHOWCASE.glob("*.json"))


def state_from_bundle(bundle: DealBundle):
    deal = bundle.deal
    claims = []
    terms = deal.terms
    if terms.usage_rights is not None:
        usage = terms.usage_rights
        if usage.perpetual is not None:
            claims.append(claim("usage_rights", "perpetual", usage.perpetual, deal_id=deal.id))
        if usage.paid_media_allowed is not None:
            claims.append(
                claim(
                    "usage_rights", "paid_media_allowed", usage.paid_media_allowed, deal_id=deal.id
                )
            )
        if usage.compensation_cents is not None:
            claims.append(
                claim(
                    "usage_rights",
                    "compensation_cents",
                    usage.compensation_cents,
                    deal_id=deal.id,
                )
            )
    if terms.exclusivity is not None and terms.exclusivity.duration_days is not None:
        claims.append(
            claim(
                "exclusivity",
                "duration_days",
                terms.exclusivity.duration_days,
                deal_id=deal.id,
            )
        )
    if deal.value_cents is not None:
        claims.append(claim("compensation", "cents", deal.value_cents, deal_id=deal.id))
    if bundle.creator.rate_floor_cents is not None:
        claims.append(
            claim("creator_rate_floor", "cents", bundle.creator.rate_floor_cents, deal_id=deal.id)
        )
    waiting = []
    if bundle.events:
        last = bundle.events[-1]
        if last.actor is not None:
            waiting = [WaitingOn(party=last.actor, reason="awaiting reply", since=last.occurred_at)]
    return state(
        claims,
        deal_id=deal.id,
        stage=deal.stage if isinstance(deal.stage, DealStage) else DealStage.NEGOTIATION,
        status=deal.status if isinstance(deal.status, DealStatus) else DealStatus.STALLED,
        value_cents=deal.value_cents,
        waiting_on=waiting,
        state_hash=f"bundle_{deal.id}",
        reconstructed_at=NOW,
    )


@pytest.mark.parametrize("path", bundle_paths(), ids=lambda path: path.stem)
@pytest.mark.parametrize(
    "diagnosis_factory",
    [abstained, healthy],
    ids=["abstain", "healthy-wait"],
)
def test_engine_runs_on_w3_showcase_bundles(path: Path, diagnosis_factory) -> None:
    bundle = DealBundle.model_validate(json.loads(path.read_text(encoding="utf-8")))
    state_obj = state_from_bundle(bundle)
    diagnosis = diagnosis_factory(deal_id=state_obj.deal_id)
    engine = ActionEngine(now=lambda: NOW)
    cycle = engine.build_cycle(
        state_obj.deal_id, state_obj, diagnosis, options=DecisionOptions(use_llm=False)
    )
    decision = cycle.decision
    assert Decision.model_validate(decision.model_dump(mode="json")) == decision
    assert decision.candidates
    assert decision.ranking.recommended_candidate_id is not None
    assert all(
        candidate.params.get("execution") == "simulated_proposal_only"
        for candidate in decision.candidates
    )
