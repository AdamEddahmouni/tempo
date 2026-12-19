"""Print W1 diagnosis vs W3 dev/showcase ground truth.

Usage (from backend/):  python -m tests.engine.dev_corpus_report [-v] [scenario-substring ...]

Ground truth is read only AFTER the engine has run, for comparison. This is an
internal synthetic agreement check, not an official Arena metric.
"""

from __future__ import annotations

import json
import sys

from app.context.reconstruct import StateReconstructor
from app.diagnosis import DiagnosisEngine
from app.domain.context import DealBundle
from tests.engine.helpers import w3_seeds


def main(argv: list[str]) -> int:
    seeds = w3_seeds()
    if seeds is None:
        print("W3 corpus not found; set ADI_W3_SEEDS")
        return 1
    verbose = "-v" in argv
    only = [a for a in argv if not a.startswith("-")]
    n = exact = in_set = 0
    for split in ("showcase", "dev"):
        for path in sorted((seeds / split / "bundles").glob("*.json")):
            sid = path.stem
            if only and not any(o in sid for o in only):
                continue
            bundle = DealBundle.model_validate_json(path.read_text(encoding="utf-8"))
            report = DiagnosisEngine().diagnose(StateReconstructor().reconstruct(bundle).state)
            gt_path = seeds / split / "ground_truth_meta" / path.name
            truth = json.loads(gt_path.read_text(encoding="utf-8")) if gt_path.exists() else {}
            expected = truth.get("intended_hidden_blockers") or []
            got = report.result.primary_code.value if report.result.primary_code else None
            if report.outcome == "terminal" and got is None:
                got = "explicit_rejection"
            ok = (got == expected[0]) if expected else got is None
            ok_set = (got in expected) if expected else got is None
            n += 1
            exact += ok
            in_set += ok_set
            mark = "OK " if ok else ("~~ " if ok_set else "XX ")
            codes = [h.code.value for h in report.result.hypotheses]
            print(
                f"{mark}{sid:16s} expected={expected or truth.get('expected_diagnosis_status')} "
                f"got={report.outcome}/{got} hypotheses={codes}"
            )
            if verbose:
                for h in report.hypotheses:
                    print(
                        f"      {h.code:24s} {h.confidence:.2f} {h.role:22s} {[s.tag for s in h.signals]}"
                    )
                if report.abstention_reason:
                    print(f"      abstained: {report.abstention_reason}")
    print(
        f"primary == first expected: {exact}/{n}; primary in expected set (or correct abstention): {in_set}/{n}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
