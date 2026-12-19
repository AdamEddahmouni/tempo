# W8 - Final Post-Remediation Evaluation Instructions

Status: **ready to execute after W1/W2 remediation lands.** This is the final
development evaluation under protocol v2, not a held-out qualification.

## 1. Preconditions

- W1/W2 remediation is merged and frozen; record the exact commit.
- The W4 remediation (`wp/w4-remediation`) is merged; `data/eval/w4/protocol_v2.json`
  and `docs/w4/PROTOCOL_V2.md` are present.
- Work in a clean checkout of the integrated branch. Do not run from a sibling
  worktree: discovery prefers the checkout's own `data/eval/seeds`, and `--data-root`
  must point at the same corpus.
- `cd backend; python -m pytest -q` and `python -m ruff check app tests scripts` are green.

## 2. Commands (public dev and showcase, rules-only, $0)

```powershell
cd backend
$env:TEMPO_INFERENCE_MODE="rules_only"

python -m app.eval.cli validate-dataset --dataset dev

python -m app.eval.cli run --dataset dev --data-root ..\data\eval\seeds `
  --methods rules_only,tempo_adaptive `
  --engine-driver app.integration.eval_driver:build_driver `
  --out-root ..\data\eval\generated\w4\final --run-id dev_final_v2

python -m app.eval.cli run --dataset showcase --data-root ..\data\eval\seeds `
  --methods rules_only,tempo_adaptive `
  --engine-driver app.integration.eval_driver:build_driver `
  --out-root ..\data\eval\generated\w4\final --run-id showcase_final_v2

python -m app.eval.cli score --run ..\data\eval\generated\w4\final\dev_final_v2
python -m app.eval.cli score --run ..\data\eval\generated\w4\final\showcase_final_v2
```

`llm_single_prompt` stays out unless a live provider run is separately authorized
(W7 owns paid inference). With the mock it only validates the error path.

## 3. What to report

For each system (`rules_only`, `adaptive_engine`) and each split:

1. Every primary outcome with `value`, `n`, `denominator`, `scenario_count`,
   `stage_count` and the clustered 95% interval.
2. The constraint audit counts (engine-reported vs independent, verifiable vs
   unverifiable, truth-forbidden recommendations, hard-block escapes, consent and
   approval failures).
3. Adaptation reconciliation: `required_change_observed`, `change_correctness`,
   `required_flip_observed`, `required_flip_correct`, `correctly_unchanged`.
4. Deltas against the pre-remediation baseline in
   [`AUD010_REMEDIATION_REPORT.md`](AUD010_REMEDIATION_REPORT.md). State the direction and
   the exact denominators; do not add significance language.

Generate the comparison tables with:

```powershell
python scripts\w4_protocol_comparison.py `
  --before ..\data\eval\generated\w4\post-remediation\dev_v2\report\report.json `
  --after ..\data\eval\generated\w4\final\dev_final_v2\report\report.json
```

## 4. Acceptance checks

- `report.json` says `protocol_id: w4_eval_protocol_v2` and
  `supersedes_protocol_id: w4_eval_protocol_v1`.
- Legacy metric point estimates still equal the v1 values for the same predictions
  (v2 never retro-fits).
- No unverifiable constraint is quoted as a pass.
- No truth-forbidden recommendation is missing from the audit.
- No claim of statistical significance is added.
- The held-out corpus is untouched; held-out qualification follows
  [`HELDOUT_QUALIFICATION_PREREQUISITES.md`](HELDOUT_QUALIFICATION_PREREQUISITES.md).

## 5. Documentation discrepancies owned by other workstreams

These were found by the independent audit and are **not** edited from W4:

- `arena/README.md` evaluation example uses nonexistent `--split/--method/--out` flags
  (W5/W9).
- `docs/EVALUATION.md` and the root README setup text are updated by this remediation,
  but any further product wording is W9's.
- `backend/scripts/w8_showcase.py held --db demo.db` rejects `--db` (W8).
- `.gitignore` ignores `backend/*.db` but not a root `./demo.db` (W5/W8).
