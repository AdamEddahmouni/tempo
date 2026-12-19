# W7 Integrated Qualification Commands (Phase 3)

> **Phase 4 execution record (2026-12-19):** Stage A was executed in `.worktrees/w7-qual` on `wp/w7-qual`. Offline `tempo_rules` gate PASS at `4c0cedc` and at final live commit `2b847c0`; live `tempo_model_assisted` FAILED the mandatory degraded-rate gate on attempt 1 (`4c0cedc`, 14 calls, $0.004448, degraded 1.000) after exposing the W8 `eval_driver` ActionEngine wiring defect, and on attempt 2 (`2b847c0`, 21 calls, $0.006000, degraded 0.875 > 0.50; all other gates PASS). Total live spend $0.010448 (35 ledger entries, 0 unknown-cost, 0 forbidden); live calls stopped; B/C/D and Stage E not run. The exact Phase 4 commands, artifact paths/hashes, and W8/W4 instructions are in [PHASE4_INTEGRATED_QUALIFICATION_REPORT.md](PHASE4_INTEGRATED_QUALIFICATION_REPORT.md). `QUAL_COMMIT` for the final live run is `2b847c08202ad63fc0be1848dd81453da778a526`; runtime helper is `.worktrees/w7-qual-runtime/qual_env.sh` (reads key from Windows user env without printing).

**Workstream:** W7 | **Status:** Phase 3 commands (historical); Phase 4 executed Stage A only and stopped at the hard gate. Every live command below requires explicit Adam authorization, the current Adaption balance, and an approval id.
**Shell:** Git Bash on Windows. Paths use forward slashes. Never commit `ADAPTION_API_KEY` or the ledger.

All commands run from the **isolated qualification checkout** `.worktrees/w7-qual` (procedure below), never from `.worktrees/w8-integration` or the main checkout.

---

## 0. W7 own-worktree offline checks (no network, no spend)

```bash
cd <repo-root>/.worktrees/w7/backend
python -m pytest -q -p no:cacheprovider
python -m ruff check app/qualification app/providers/adaption.py tests/qualification tests/providers
python -m app.qualification.cli estimate
```

Expected: 101 tests pass (25 provider + 37 qualification + 39 existing), ruff clean on the changed files, and the stage estimate table printed.

## 1. Create the isolated qualification checkout (exact, safe)

This does not modify `.worktrees/w8-integration` or the main checkout. Run only when ready to execute offline verification or an authorized stage.

```bash
cd <repo-root>
git -C .worktrees/w8-integration status --short          # must show only its own untracked .handoff/ (do not touch)
git -C .worktrees/w8-integration rev-parse HEAD          # record frozen W8 SHA; tested pin is 3b81e5f
W8_PIN=$(git -C .worktrees/w8-integration rev-parse HEAD)
git worktree add .worktrees/w7-qual -b wp/w7-qual "$W8_PIN"
git -C .worktrees/w7-qual merge --no-ff wp/w7-adaption-integration
# Two expected conflicts:
# 1) backend/app/providers/adaption.py - keep W8's build_adaption_client() (require_model_assisted
#    + provider_limits) AND W7's client hardening (3,000-token reasoning floor, breaker fixes,
#    failure-ledger max output); keep the shared repair-usage merge.
# 2) backend/tests/providers/test_adaption_provider.py - keep W7's version (superset of W8's
#    provider tests; includes W7 breaker/floor/ledger tests):
git -C .worktrees/w7-qual checkout --theirs backend/tests/providers/test_adaption_provider.py
git -C .worktrees/w7-qual add backend/app/providers/adaption.py backend/tests/providers/test_adaption_provider.py
git -C .worktrees/w7-qual commit -m "chore(w7-qual): merge W7 qualification into pinned W8 checkout"
cd .worktrees/w7-qual/backend
PY=<repo-root>/.worktrees/w8-integration/backend/.venv/Scripts/python.exe
PYTHONPATH=. "$PY" -m pytest tests/providers tests/qualification tests/integration tests/eval -q -p no:cacheprovider
PYTHONPATH=. "$PY" -m app.qualification.cli estimate --stage A
# Verified in a throwaway git clone: merge resolves, W8 held-out hygiene test passes, and
# all of the above tests pass. The real .worktrees/w7-qual worktree is created only at authorization.
```

If W8 has advanced past `3b81e5f`, inspect `git -C .worktrees/w8-integration diff 3b81e5f..$W8_PIN -- backend/app` before choosing the pin; only accept code you have reviewed. Record `QUAL_COMMIT=$(git -C ../.. rev-parse HEAD)` for `--expect-commit`.

## 2. Common environment (offline defaults)

```bash
cd <repo-root>/.worktrees/w7-qual/backend
export PYTHONPATH=.
export TEMPO_INFERENCE_MODE=rules_only
export ADI_LLM_PROVIDER=mock
unset W4_QUALIFICATION_RUN || true
# Use Windows-style C:/ paths for values read by native Windows Python (env vars, --data-root, ledger)
# Runtime outputs/ledger live OUTSIDE the qualification checkout so preflight's clean-worktree check keeps passing
export QUAL_ROOT=<repo-root>/.worktrees/w7-qual
export QUAL_RUNTIME=<repo-root>/.worktrees/w7-qual-runtime
export DATA_ROOT="$QUAL_ROOT/data/eval/seeds"
export OUT_ROOT="$QUAL_RUNTIME/runs"
export QUAL_COMMIT=$(git -C "$QUAL_ROOT" rev-parse HEAD)
export PY=<repo-root>/.worktrees/w8-integration/backend/.venv/Scripts/python.exe
mkdir -p "$OUT_ROOT"
```

## 3. Offline dry run (zero spend, demonstrates the full pipeline)

```bash
# Stage A showcase rules-only control (0 spend)
"$PY" -m app.qualification.dev_runner run --stage A --method tempo_rules --dataset showcase \
  --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" --run-id w7_int_A_tempo_rules --timeout 120
"$PY" -m app.qualification.cli gate --stage A --method tempo_rules \
  --report "$OUT_ROOT/w7_int_A_tempo_rules/report/report.json" \
  --manifest "$OUT_ROOT/w7_int_A_tempo_rules/w7_run_manifest.json"

# Stage C offline conditions (safe to run before live authorization)
for M in rules_only tempo_rules tempo_mock llm_single_prompt_mock; do
  "$PY" -m app.qualification.dev_runner run --stage C --method "$M" --dataset dev \
    --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" --run-id "w7_int_C_$M" --timeout 120
  "$PY" -m app.qualification.cli gate --stage C --method "$M" \
    --report "$OUT_ROOT/w7_int_C_$M/report/report.json" \
    --manifest "$OUT_ROOT/w7_int_C_$M/w7_run_manifest.json"
done
```

Notes: `llm_single_prompt_mock` is expected to show 79 schema errors (W0 mock payload is not the W4 schema) and passes the gate as harness-wiring info only. `tempo_mock` falls back deterministically and passes. Do not use mock results as quality baselines.

## 4. Live configuration (only after Adam's authorization)

Set the secret without writing it to a file or commit. Read the current balance from the Adaption app/account first; the last verified reading was **1,499.92248 credits (2026-12-18)** and must be re-checked. Replace placeholders; never echo the key.

```bash
# Fill in after authorization:
export ADAPTION_API_KEY="<set locally from a secret source; never paste into chat or commit>"
export ADI_LLM_PROVIDER=adaption
export TEMPO_INFERENCE_MODE=model_assisted
export ADAPTION_MODEL_EXTRACT=gemma-4-31b-it
export ADAPTION_MODEL_DIAGNOSE=gemma-4-31b-it
export ADAPTION_MODEL_PROPOSE=gemma-4-31b-it
export ADAPTION_MODEL_EXPLAIN=gemma-4-26b-a4b-it
export ADAPTION_TIMEOUT_S=45
export ADAPTION_MAX_RETRIES=1
export ADAPTION_USAGE_LEDGER="$QUAL_RUNTIME/adaption/usage_integrated_qual.jsonl"
export BALANCE_CREDITS=<current_verified_balance>
export APPROVAL_A=W7-INT-A-<date>       # Adam-issued approval id for Stage A (cap 2)
export APPROVAL_B=W7-INT-B-<date>       # cap 10
export APPROVAL_C=W7-INT-C-<date>       # cap 25
export APPROVAL_D=W7-INT-D-<date>       # cap 10, only if trigger fires
export SESSION_START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
```

`ADAPTION_USAGE_LEDGER` must be the absolute campaign ledger path outside the checkout (a fresh file for integrated qualification; historical W7 entries stay in `data/adaption/usage.jsonl`). The ledger and run outputs are runtime artifacts under `.worktrees/w7-qual-runtime/` and are never committed; keeping them outside the checkout prevents `checkout:clean` preflight refusals. Preflight never creates or prints secrets; `dev_runner` writes the non-secret manifest beside each report.

Preflight before every live run (dry guard; `dev_runner` repeats it internally and refuses on any error):

```bash
"$PY" -m app.qualification.cli preflight --stage A --method tempo_model_assisted \
  --qual-backend "$QUAL_ROOT/backend" --data-root "$DATA_ROOT" \
  --balance-credits "$BALANCE_CREDITS" --phase-cap 2 \
  --authorize-live --approval-id "$APPROVAL_A" --expect-commit "$QUAL_COMMIT"
```

## 5. Stage A - showcase smoke test (cap 2 credits, 21 live calls)

```bash
# A1 deterministic control (offline)
"$PY" -m app.qualification.dev_runner run --stage A --method tempo_rules --dataset showcase \
  --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" --run-id w7_int_A_tempo_rules --timeout 120
"$PY" -m app.qualification.cli gate --stage A --method tempo_rules \
  --report "$OUT_ROOT/w7_int_A_tempo_rules/report/report.json"

# A2 live model-assisted smoke (paid; requires approval A)
"$PY" -m app.qualification.dev_runner run --stage A --method tempo_model_assisted --dataset showcase \
  --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" --run-id w7_int_A_tempo_model_assisted \
  --authorize-live --approval-id "$APPROVAL_A" --balance-credits "$BALANCE_CREDITS" \
  --phase-cap 2 --expect-commit "$QUAL_COMMIT" --timeout 120

"$PY" -m app.qualification.cli gate --stage A --method tempo_model_assisted \
  --report "$OUT_ROOT/w7_int_A_tempo_model_assisted/report/report.json" \
  --manifest "$OUT_ROOT/w7_int_A_tempo_model_assisted/w7_run_manifest.json" \
  --ledger "$ADAPTION_USAGE_LEDGER" --ledger-since "$SESSION_START"
"$PY" -m app.qualification.cli ledger --ledger "$ADAPTION_USAGE_LEDGER" --cap 2 --since "$SESSION_START"
```

**Stop after Stage A** and inspect the gate output + ledger. Proceed to Stage B only if both gates pass and the ledger worst-case is within 2 credits.

## 6. Stage B - dev representative qualification (cap 10 credits, 222 live calls)

```bash
# B1 deterministic control (offline; may reuse a matching Stage C tempo_rules report if already run)
"$PY" -m app.qualification.dev_runner run --stage B --method tempo_rules --dataset dev \
  --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" --run-id w7_int_B_tempo_rules --timeout 120
"$PY" -m app.qualification.cli gate --stage B --method tempo_rules \
  --report "$OUT_ROOT/w7_int_B_tempo_rules/report/report.json"

# B2 live model-assisted (paid; approval B; 222 calls)
"$PY" -m app.qualification.dev_runner run --stage B --method tempo_model_assisted --dataset dev \
  --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" --run-id w7_int_B_tempo_model_assisted \
  --authorize-live --approval-id "$APPROVAL_B" --balance-credits "$BALANCE_CREDITS" \
  --phase-cap 10 --expect-commit "$QUAL_COMMIT" --timeout 120

"$PY" -m app.qualification.cli gate --stage B --method tempo_model_assisted \
  --report "$OUT_ROOT/w7_int_B_tempo_model_assisted/report/report.json" \
  --manifest "$OUT_ROOT/w7_int_B_tempo_model_assisted/w7_run_manifest.json" \
  --ledger "$ADAPTION_USAGE_LEDGER" --ledger-since "$SESSION_START"
"$PY" -m app.qualification.cli ledger --ledger "$ADAPTION_USAGE_LEDGER" --cap 10 --since "$SESSION_START"
```

## 7. Stage C - controlled comparison (cap 25 credits, 301 live calls)

Offline methods (0 calls): `rules_only`, `tempo_rules`, `tempo_mock`, `llm_single_prompt_mock` — run with the `for M in ...` loop in section 3 using `--stage C` and dev; gate each. For live runs, ensure Gemma defaults are exported (no DeepSeek env override).

```bash
# C live 1: integrated Tempo model-assisted (222 calls; approval C)
"$PY" -m app.qualification.dev_runner run --stage C --method tempo_model_assisted --dataset dev \
  --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" --run-id w7_int_C_tempo_model_assisted \
  --authorize-live --approval-id "$APPROVAL_C" --balance-credits "$BALANCE_CREDITS" \
  --phase-cap 25 --expect-commit "$QUAL_COMMIT" --timeout 120
"$PY" -m app.qualification.cli gate --stage C --method tempo_model_assisted \
  --report "$OUT_ROOT/w7_int_C_tempo_model_assisted/report/report.json" \
  --manifest "$OUT_ROOT/w7_int_C_tempo_model_assisted/w7_run_manifest.json" \
  --ledger "$ADAPTION_USAGE_LEDGER" --ledger-since "$SESSION_START"
"$PY" -m app.qualification.cli ledger --ledger "$ADAPTION_USAGE_LEDGER" --cap 25 --since "$SESSION_START"

# C live 2: matched single-prompt baseline (79 calls; approval C)
"$PY" -m app.qualification.dev_runner run --stage C --method llm_single_prompt_live --dataset dev \
  --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" --run-id w7_int_C_llm_single_prompt_live \
  --authorize-live --approval-id "$APPROVAL_C" --balance-credits "$BALANCE_CREDITS" \
  --phase-cap 25 --expect-commit "$QUAL_COMMIT" --timeout 120
"$PY" -m app.qualification.cli gate --stage C --method llm_single_prompt_live \
  --report "$OUT_ROOT/w7_int_C_llm_single_prompt_live/report/report.json" \
  --manifest "$OUT_ROOT/w7_int_C_llm_single_prompt_live/w7_run_manifest.json" \
  --ledger "$ADAPTION_USAGE_LEDGER" --ledger-since "$SESSION_START"

# Comparison (required methods: rules_only, tempo_rules, tempo_model_assisted, llm_single_prompt_live)
"$PY" -m app.qualification.cli compare --stage C \
  --report "rules_only=$OUT_ROOT/w7_int_C_rules_only/report/report.json" \
  --report "tempo_rules=$OUT_ROOT/w7_int_C_tempo_rules/report/report.json" \
  --report "tempo_model_assisted=$OUT_ROOT/w7_int_C_tempo_model_assisted/report/report.json" \
  --report "llm_single_prompt_live=$OUT_ROOT/w7_int_C_llm_single_prompt_live/report/report.json"
```

Before running Stage D, record the trigger decision from the Stage C model-assisted report: run D only if Stage C gates pass AND (`diagnosis.primary_agreement < 0.80` OR `diagnosis.multi_blocker_f1 < 0.82`). Otherwise skip D and keep Gemma defaults.

## 8. Stage D - conditional DeepSeek V4.1 Flash diagnosis (cap 10 credits, 301 live calls)

Only after the Stage C trigger is met and approval D is issued. This overrides the diagnosis model for **both** the integrated engine and the matched single-prompt baseline; extract/propose/explain stay Gemma.

```bash
export ADAPTION_MODEL_DIAGNOSE=deepseek-v4.1-flash-1017
export STAGE_D_START=$(date -u +%Y-%m-%dT%H:%M:%SZ)

# D1 integrated Tempo with DeepSeek diagnosis (222 calls; approval D; provider floor 3000 tokens)
"$PY" -m app.qualification.dev_runner run --stage D --method tempo_model_assisted --dataset dev \
  --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" --run-id w7_int_D_tempo_model_assisted \
  --authorize-live --approval-id "$APPROVAL_D" --balance-credits "$BALANCE_CREDITS" \
  --phase-cap 10 --expect-commit "$QUAL_COMMIT" --timeout 120
"$PY" -m app.qualification.cli gate --stage D --method tempo_model_assisted \
  --report "$OUT_ROOT/w7_int_D_tempo_model_assisted/report/report.json" \
  --manifest "$OUT_ROOT/w7_int_D_tempo_model_assisted/w7_run_manifest.json" \
  --ledger "$ADAPTION_USAGE_LEDGER" --ledger-since "$STAGE_D_START"
"$PY" -m app.qualification.cli ledger --ledger "$ADAPTION_USAGE_LEDGER" --cap 10 --since "$STAGE_D_START"

# D2 matched DeepSeek single-prompt baseline (79 calls; approval D)
"$PY" -m app.qualification.dev_runner run --stage D --method llm_single_prompt_live --dataset dev \
  --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" --run-id w7_int_D_llm_single_prompt_live \
  --authorize-live --approval-id "$APPROVAL_D" --balance-credits "$BALANCE_CREDITS" \
  --phase-cap 10 --expect-commit "$QUAL_COMMIT" --timeout 120
"$PY" -m app.qualification.cli gate --stage D --method llm_single_prompt_live \
  --report "$OUT_ROOT/w7_int_D_llm_single_prompt_live/report/report.json" \
  --manifest "$OUT_ROOT/w7_int_D_llm_single_prompt_live/w7_run_manifest.json" \
  --ledger "$ADAPTION_USAGE_LEDGER" --ledger-since "$STAGE_D_START"

# Stage D comparison against the Stage C Gemma reference (tempo_rules reused from Stage C)
"$PY" -m app.qualification.cli compare --stage D \
  --report "tempo_rules=$OUT_ROOT/w7_int_C_tempo_rules/report/report.json" \
  --report "tempo_model_assisted=$OUT_ROOT/w7_int_D_tempo_model_assisted/report/report.json" \
  --report "llm_single_prompt_live=$OUT_ROOT/w7_int_D_llm_single_prompt_live/report/report.json" \
  --reference "$OUT_ROOT/w7_int_C_tempo_model_assisted/report/report.json"

unset ADAPTION_MODEL_DIAGNOSE   # restore Gemma default before any further run
```

## 9. Stage E and held-out rules

Do **not** run Stage E or any held-out command from W7. Stage E is W4-owned; W7 only writes the go/no-go recommendation and the frozen configuration in `W8_W4_HANDOFF.md`. Never set `W4_QUALIFICATION_RUN=1` in this checkout. Do not point `--data-root` at any held-out path.

## 10. After each stage

```bash
# Audit the campaign ledger (all entries; compare with stage cap/stage timestamp)
"$PY" -m app.qualification.cli ledger --ledger "$ADAPTION_USAGE_LEDGER" --cap 47
# Record in docs/w7/LIVE_QUALIFICATION_LOG.md: approval id, stage, gate result, exact
# reported and unknown-bound cost, run ids, artifact paths, decision (go/stop).
```

- Update `data/adaption/BUDGET_LOG.md` with the approval trail and measured spend.
- Do not push, merge into main, or modify `.worktrees/w8-integration` / `.worktrees/w4-eval`.
- Keep run artifacts and the campaign ledger under `.worktrees/w7-qual-runtime/` (outside the checkout; ledger is a local runtime artifact, never committed). Check `git -C "$QUAL_ROOT" status --porcelain` stays empty. Archive summaries in docs only.
