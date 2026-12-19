"""W8: ordinary explanations read as commercial language, not engine internals.

Runs the real integrated engine over every public showcase and dev deal and
scans only the text a person reads (decision summary, hypothesis rationales,
conflict summaries and resolutions, claim notes). Identifiers, hashes and enums
stay in their structured fields, which are the audit view.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.context.bundles import DirectoryBundleSource
from app.domain.intelligence import ActionType, DecisionOptions
from app.integration.engine import IntegratedDealEngine

ROOT = Path(__file__).resolve().parents[3] / "data" / "eval" / "seeds"
_ACTIONS = "|".join(sorted((action.value for action in ActionType), key=len, reverse=True))
_INTERNAL = re.compile(
    r"\b(True|False|None)\b"  # Python reprs of booleans/None
    r"|\[[a-z_]+\]"  # [root_cause], [symptom]
    r"|\btier_[a-z_]+"  # approval tier enums
    r"|\bweights_v\d"  # internal weight version
    r"|\bsha256:"  # state hashes
    rf"|\b(?:{_ACTIONS})\b"  # action type enums
    r"|\b(?:act|dec|evt|clm|pol|fb)_[a-z0-9_]+"  # record ids
)


def _readable_texts(decision, state) -> list[tuple[str, str]]:
    texts = [("summary", decision.explanation.summary)]
    texts += [("rejected", r.reason) for r in decision.explanation.rejected_actions or []]
    texts += [("hypothesis", h.rationale) for h in decision.diagnosis.hypotheses]
    texts += [("claim note", c.note or "") for c in state.claims]
    for conflict in state.conflicts:
        texts.append(("conflict", conflict.summary))
        texts.append(("resolution", conflict.resolution or ""))
    return texts


@pytest.mark.parametrize("split", ["showcase", "dev"])
def test_no_internal_tokens_in_user_facing_text(split: str) -> None:
    source = DirectoryBundleSource(ROOT / split / "bundles")
    bundles = sorted((ROOT / split / "bundles").glob("*.json"))
    assert bundles
    offenders: list[str] = []
    for path in bundles:
        deal_id = json.loads(path.read_text(encoding="utf-8"))["deal"]["id"]
        engine = IntegratedDealEngine(source)
        decision = engine.decide(deal_id, DecisionOptions(use_llm=False))
        state = engine.reconstruct_state(deal_id)
        for where, text in _readable_texts(decision, state):
            match = _INTERNAL.search(text or "")
            if match:
                offenders.append(f"{deal_id} {where}: {match.group(0)!r} in {text!r}")
    assert not offenders, "\n".join(offenders[:20])
