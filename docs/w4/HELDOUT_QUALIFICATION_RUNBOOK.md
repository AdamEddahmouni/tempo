# W4 Held-Out Qualification Runbook (Protocol v2, single campaign)

Authorization: `TEMPO-W4-HELDOUT-20261219`  
Frozen engine checkpoint: `884dfa81c2c0115b36edce6908848c73e98cf7b3`  
Frozen protocol: `w4_eval_protocol_v2` (`data/eval/w4/protocol_v2.json`)

> Internal synthetic benchmark - NOT official OVO Arena accuracy.

This runbook documents the only authorized W4 protocol v2 held-out campaign. One
campaign, no repeats, no tuning against held-out results, no push or merge.

## Isolation

- Worktree: `.worktrees/w4-heldout-qual` on branch `wp/w4-heldout-qual`, created at
  the frozen engine checkpoint.
- Runtime outputs live OUTSIDE the checkout: `.worktrees/w4-heldout-qual-runtime/`.
  Private inputs, labels, per-case predictions, raw outputs and full per-family
  reports never enter the checkout.
- The harness adds only `backend/app/eval/heldout_qualification.py` and its test.
  Engine code, protocol v2 metric code, the policy evaluator and the corpus
  loaders are unchanged (verified by `verify-freeze`).

## Frozen files and ordering

1. `data/eval/w4/heldout_qualification_freeze.json` freezes authorization,
   protocol SHA, manifest SHA, custody hash, dataset input/truth hashes, frozen
   prompt/engine/evaluator files, all four candidate methods, model
   configuration, prompt versions, thresholds, statistics, cap (10 credits) and
   reserve floor (500 credits).
2. Commit A commits the harness, its test, the freeze manifest and this runbook.
3. Commit B adds `data/eval/w4/heldout_evaluation_freeze.json` with the
   evaluation code SHA (commit A), freeze manifest SHA and engine checkpoint.
   This is the evaluation SHA freeze, recorded before any held-out access.
4. W7 publishes its final public qualification verdict. Commit C adds
   `data/eval/w4/w7_final_verdict_record.json` with the verdict text, evidence
   path/hash, boolean `qualifies_model_assisted_tempo`, the selected method set
   derived from the frozen gate rule, and the evaluation SHA. No code or freeze
   file changes are allowed after commit B.
5. Before held-out input access, verify:
   ```bash
   cd .worktrees/w4-heldout-qual/backend
   .venv/Scripts/python.exe -m app.eval.cli verify-heldout
   W4_QUALIFICATION_RUN=1 .venv/Scripts/python.exe -m app.eval.heldout_qualification verify-custody --authorize-heldout --out-root ../w4-heldout-qual-runtime
   .venv/Scripts/python.exe -m app.eval.heldout_qualification verify-freeze
   ```
   (The runtime path relative to the backend directory is
   `../../w4-heldout-qual-runtime`; use an absolute path to avoid confusion.)

## Method selection (frozen rule)

- W7 qualifies model-assisted Tempo: run `rules_only`, `tempo_rules`,
  `tempo_model_assisted`, `llm_single_prompt_live`, subject to the 10-credit hard
  cap and 500-credit reserve.
- W7 fails qualification: run `rules_only` and `tempo_rules` only (zero live
  spend).

Live configuration (only if W7 qualifies):

```
TEMPO_INFERENCE_MODE=model_assisted
ADI_LLM_PROVIDER=adaption
ADAPTION_API_KEY=<secret, never printed>
ADAPTION_MODEL_EXTRACT=gemma-4-31b-it
ADAPTION_MODEL_DIAGNOSE=gemma-4-31b-it
ADAPTION_MODEL_PROPOSE=gemma-4-31b-it
ADAPTION_MODEL_EXPLAIN=gemma-4-26b-a4b-it
ADAPTION_TIMEOUT_S=45
ADAPTION_MAX_RETRIES=1
ADAPTION_USAGE_LEDGER=<PRIVATE_RUNTIME>/adaption/usage_heldout_qual.jsonl
W4_QUALIFICATION_RUN=1
```

Before running live methods, re-read the free Adaption balance through the free
balance endpoint (no job created). The harness refuses `balance - cap < 500`.
The single-prompt baseline uses the matched model `gemma-4-31b-it`
(`w4_single_prompt_v1`, temperature 0, max_tokens 1200, one call per stage).

## Campaign execution (once)

1. Predictions (no truth loader is available in this path; controller schedule
   reads only `case_id`, `revision_event_index` and the public
   `feedback_event`):
   ```bash
   W4_QUALIFICATION_RUN=1 python -m app.eval.heldout_qualification run-predictions \
     --out-root <runtime> --authorize-heldout \
     [--authorize-live --balance-credits <free-balance> --cap-credits 10.0]
   ```
   The harness verifies the custody hash, loads sanitized inputs, runs the
   selected methods once, writes each run, freezes and hashes all run artifacts
   (`predictions_freeze.json`), checks the ledger for live methods against the
   cap, and writes `campaign_prediction_freeze.json` with
   `truth_loaded_before_freeze: false`. A second invocation is refused.
2. Scoring (truth is loaded only after every prediction freeze verifies):
   ```bash
   W4_QUALIFICATION_RUN=1 python -m app.eval.heldout_qualification score \
     --out-root <runtime> --authorize-heldout \
     --evaluation-sha <frozen evaluation SHA> --engine-sha 884dfa81c2c0115b36edce6908848c73e98cf7b3
   ```
   Scoring rescues each frozen run with protocol v2, verifies every frozen stage
   plan against the sealed truth schedule, writes full per-method reports only in
   private runtime custody, and writes the aggregate-only JSON and Markdown
   report to `<runtime>/aggregate/`.
3. Commit only the aggregate-only Markdown report (no private data) to the
   isolated branch as `docs/w4/HELDOUT_QUALIFICATION_REPORT.md`. Do not push or
   merge.

## Aggregate report contents

- All metrics for every executed method: value, numerator, exact denominator,
  sample size, scenario count, stage count, unit, 95% scenario-clustered
  percentile bootstrap interval (2,000 samples, seed 7), applicable flag and
  primary flag.
- Constraint grading audit: engine-reported counts versus independent counts,
  unverifiable counts, truth-forbidden recommendations, hard-block escapes,
  consent and approval failures, engine/independent disagreements.
- Unverifiable policies: observed count by policy rule key and totals; never
  counted as passes.
- Failures and reliability: errors, timeouts, missing/invalid/abstained outputs,
  retries, degraded rates, latency, aggregate category counts (never case ids).
- Adaptation reconciliation: the protocol v2 adaptation metrics for every method.
- Paired descriptive comparisons on identical case/stage, scenario-clustered.
- Cost and credit accounting from the Adaption usage ledger and the 10-credit
  cap / 500-credit reserve.
- Limitations and integrity checks.

Deliberately excluded from the public aggregate: private inputs, labels,
per-case predictions, raw outputs, case ids, family ids and per-family
breakdowns (the W4 per-family view equals one case per family on this corpus).

## Stop rules

Stop and report if: freeze/custody/engine verification fails; W7 has not
published its final verdict; the verdict record or its evidence hash fails; a
live method is selected without explicit authorization, a free balance reading
or a valid frozen environment; ledger entries are unbounded, use a forbidden
model, or exceed the cap; truth loads before prediction freeze; a repeat
campaign is attempted; or any per-case identifier would enter the aggregate
report. No retries, additional experiments, training or tuning.
