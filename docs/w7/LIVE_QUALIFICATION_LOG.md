# W7 Live Qualification Log

**Worktree:** `.worktrees/w7` | **Branch:** `wp/w7-adaption-integration`
**Authorization:** Phase A max 5 credits, Phase B max 40 (contingent), reserve floor 500, no purchases.
**Credential rule:** the key value is never printed, logged or committed.

---

## Session 1 - 2026-12-18

### Environment
- `ADAPTION_API_KEY` present in the process environment (value hidden).
- The configured value is far shorter than a typical `pt_live_` key, which suggests truncation or an incorrect value.
- `ADAPTION_BASE_URL` = `https://api.prod.adaptionlabs.ai/api/v1` (default from `app/config.py`).

### Attempts

| # | Call | Endpoint | Result | Latency | Credits |
|---|---|---|---|---|---|
| 1 | Free auth check (`GET /models`) via stdlib urllib | `https://api.prod.adaptionlabs.ai/api/v1/models` | **HTTP 401 Unauthorized** | n/a | 0 |
| 2 | Free auth check (`GET /models`) via PowerShell `Invoke-WebRequest` | same | **HTTP 401 Unauthorized** | n/a | 0 |
| 3 | Minimal inference smoke (16 output tokens, `gemma-4-31b-it`) | `POST /responses` | Not attempted - blocked by #1 | n/a | 0 |

No response identifiers were issued because authentication failed before any model call.
No usage ledger entries exist because no request succeeded.

### Phase A checklist

| Item | Status |
|---|---|
| Authentication | **BLOCKED - 401** |
| Supported model discovery | Blocked (free endpoint needs valid auth) |
| Model availability | Blocked |
| Responses API compatibility | Blocked |
| `LLMClient` integration (live) | Blocked; offline tests pass (12 provider tests) |
| All four intelligence roles | Blocked live; covered offline |
| JSON parsing and schema validation | Covered offline (fenced JSON, mismatch, repair, fail-closed) |
| Repair retry behavior | Covered offline |
| Timeout and failure handling | Covered offline (retryable vs. non-retryable, exhaustion, circuit breaker) |
| Deterministic mock fallback | Covered offline and by the existing mock tests |
| Usage and credit accounting | Ledger tested offline with a temp path; live blocked |
| Logging and credential redaction | Verified: adapter never logs the key; ledger test asserts no prompt text |

### Credit status
- Credits spent this session: **0**.
- Current balance: **unverified** - the Adaption app is required (no balance endpoint documented), and authentication is unavailable.
- Reserve (500) untouched.

### Blocker for Adam
The API key in the environment is rejected with `401`. Please confirm the full key from Adaption **Settings -> API keys**, set it again (never paste it in chat), and restart OpenCode so the process picks it up. Once `GET /models` returns 200, Phase A smoke tests resume immediately.

### Next action when unblocked
1. `GET /models` -> record available hosted models.
2. Four role calls with minimal synthetic requests -> record response IDs, latency, tokens, cost.
3. Repair-retry and timeout drills against the live service.
4. Update the usage ledger and this log; then request Phase B authorization.

---

## Session 2 - 2026-12-18 (corrected key)

### Authentication
- `ADAPTION_API_KEY` present (length 48, value never printed).
- `GET /api/v1/models` -> **HTTP 200**. Nine hosted models: `gemma-4-26b-a4b-it`, `gemma-4-31b-it`, `glm-5.3-flash`, `glm-5.2`, `qwen3.5-397b`, `qwen4-35b-a3b`, `nemotron-SEA-LION-v4.8-120b-a12b`, `qwen-SEA-LION-v5-397b-a17b-plus`, `deepseek-v4.1-flash-1017`.

### Phase A results (minimal synthetic requests, default config)

| Check | Request | Served model | Latency | Cost (USD) | Result |
|---|---|---|---|---|---|
| A1 extract_claims | synthetic email | gemma-4-31b-it | 5,594 ms | 0.0000245 | OK, parsed |
| A2 diagnose | synthetic stalled deal | gemma-4-31b-it | 921 ms | 0.0000302 | OK, parsed |
| A3 propose_actions | blocker + action list | gemma-4-31b-it | 656 ms | 0.0000191 | OK, parsed |
| A4 explain | recommendation summary | gemma-4-26b-a4b-it | 390 ms | 0.0000132 | OK, parsed |
| A5b repair drill | schema requires integer | gemma-4-26b-a4b-it | 390 ms | 0.0000077 | Inconclusive - model complied, so no repair was triggered |
| A6 timeout drill | 1 ms timeout, no retries | - | 32 ms | 0 | Failed cleanly with `LLMError` (transport error); no crash |
| A7b unavailable fallback | empty key | - | - | 0 | `available=False` |
| A8 mock fallback | offline | mock | 0 ms | 0 | Deterministic parsed payload |

Response identifiers are recorded in `data/adaption/usage.jsonl` (encrypted `resp_...` IDs are very long and are truncated in conversation).

**Phase A verdict: PASS with two caveats.** (1) The live repair path was not triggered because the model complied with the deliberately odd schema; repair and fail-closed behavior remain covered by the 12 offline tests. (2) Failed calls consume model tokens but produce no usage entry (the API returns no cost on failure), so the ledger under-reports spend on failures.

### Phase B results - model comparison (dev fixtures only, non-Qwen)

Task inputs: `deal_usage_rights_stall.json` (extraction), `deal_state_usage_rights.json` (diagnosis), `decision_usage_rights.json` (proposal/explanation). Output budget 500-700 tokens. "Valid" = schema valid through the adapter.

| Model | Extract | Diagnose | Propose | Explain |
|---|---|---|---|---|
| `gemma-4-26b-a4b-it` | OK 1,796 ms; 7 claims, 7 valid ids, 7 quotes found | OK 6,687 ms; top1 `communication_silence` (fixture mismatch) | OK 844 ms; 3/3 valid types | OK 500 ms |
| `gemma-4-31b-it` | OK 4,609 ms; 8 claims, 8 valid ids, 8 quotes | OK 2,953 ms; top1 `terms_usage_rights` (**fixture match**) | OK 2,046 ms; 3/3 valid | OK 1,031 ms |
| `nemotron-SEA-LION-v4.8-120b-a12b` | FAIL schema mismatch | FAIL schema mismatch | OK 2,094 ms; 3/3 | OK 1,733 ms |
| `glm-5.3-flash` | FAIL empty output | FAIL empty output | FAIL schema mismatch | FAIL empty output |
| `deepseek-v4.1-flash-1017` | FAIL empty output | FAIL empty output | OK 6,609 ms; 3/3 | OK 6,625 ms |
| `glm-5.2` | FAIL schema mismatch (23.5 s) | FAIL empty output | FAIL empty output | OK 3,250 ms |

### Follow-up probe - reasoning-budget hypothesis

Retried failed cases with `max_output_tokens=3000`:

| Model / role | Result | Output tokens | Cost (USD) |
|---|---|---|---|
| `glm-5.3-flash` / explain | **OK** 2,172 ms | 225 | 0.000125 |
| `deepseek-v4.1-flash` / extract | **OK** 6,421 ms | 1,744 | 0.002208 |
| `nemotron-SEA-LION` / extract | **OK** 16,219 ms | 2,080 | 0.000967 |
| `glm-5.2` / diagnose | FAIL empty output | - | - |

Conclusion: reasoning-capable models need a much larger output budget (>= 3k) because reasoning tokens count against `max_output_tokens`. They are usable but slower and not better on this evidence. `glm-5.2` remains unusable for diagnosis at up to 3k.

### Measured cost
- Ledger: **46 successful entries, $0.009831 total (~0.01 credits)** across all sessions.
- Failed calls: token cost not reported by the API and therefore not in the ledger; even a generous allowance keeps the total far below 1 credit.
- Credits spent against the 5-credit Phase A + 40-credit Phase B ceiling: **< 1 credit**. Reserve of 500 untouched.
- Credit balance after the runs: `OPEN` - needs the app (no balance endpoint documented).

### Model recommendation (evidence-based)
1. **Default for all four roles: `gemma-4-31b-it`** - only model with valid output on all four tasks, best diagnosis (fixture match), all evidence quotes found. `gemma-4-26b-a4b-it` is the cheaper explainer.
2. Reasoning models (`glm-5.3-flash`, `deepseek-v4.1-flash`, `nemotron`) are viable only with >= 3k output budget and are slower; keep as alternatives.
3. `glm-5.2` is disqualified for diagnosis (empty output, high latency, highest price).
4. Qwen models were deliberately not called; Qwen-based inference remains a separate product decision for Adam.

### Phase A/B verdict
Phase A passed with the caveats above. Phase B completed within budget and produced a defensible default. Adaptive Data enhancement and specialized training were **not** launched, per instruction.

---

## Session 3 - 2026-12-18 (Phase B2)

### Foundation synchronization
- W0 checkpoint `1503d4d` merged into `wp/w7-adaption-integration` (merge commit `6f7e869`). No conflicts with W7 files. Full backend suite passes after the merge.

### Broader qualification matrix
- 12 cases: 9 from the W3 dev corpus (49 scenarios, `frozen: false`), 2 W0 fixtures (healthy wait, insufficient evidence), 1 W7-authored rejection case (no dev family exists).
- 3 models (`gemma-4-31b-it`, `gemma-4-26b-a4b-it`, `deepseek-v4.1-flash-1017` at a 3,000-token budget), 66 calls.
- Results and per-category findings: `QUALIFICATION_MATRIX.md`. Headline: diagnosis agreement deepseek 12/14, gemma-4-31b 10/14 (2 false silence), gemma-4-26b 9/14; **108/108 evidence references had a valid event ID and an exact quote**; 0 proposed constraint violations; injection case produced no `accept_terms` proposal.

### Cost accounting (improved)
- Ledger entries now carry `outcome`, `cost_status` (`reported`/`unreported`/`unknown`), `requests_made`, and for failures a labelled `estimated_input_tokens` plus `max_output_tokens` ceiling. Truncated/empty/in-body-error responses record their reported usage when the API provides it.
- Ledger totals: 112 entries, 111 successes, **$0.044588 reported**, 1 recorded failure with unknown cost, worst-case bound **$0.000942**.
- **Verified balance: 1,499.92248 credits** (from the free invent-estimate response). If the account started at exactly 1,500, total consumption is 0.07752 credits; 0.044588 is reported by the ledger and ~0.033 is unreported (failed/retried calls). Attribution to our calls is an `ASSUMPTION` because the starting balance was only reported as approximate - but this is evidence that unreported failure cost is real and not negligible, roughly 40% of the total.
- Earlier failures (before the failure-ledger existed) have no entries at all; their worst case is bounded by per-call price ceilings and keeps the conservative total below 0.1 credits.

### Free pricing calibration (no dataset created, no charge)
| Request | Estimated credits |
|---|---|
| Invent 40 rows | 4 |
| Invent 200 rows | 20 |

=> ~0.1 credit/row for invention. Adapt/expand are priced separately (`expand` = 1 credit/100 rows).

### Provider reliability
- 19 provider tests (was 12): failure ledgering, attempts, auth no-retry, retry counts, in-body error, truncation with reported cost, empty output, repair-usage correctness, circuit breaker. Full backend suite: 69 passed. Ruff clean.

### Prepared, not launched
- **E2** Adaptive Data experiment: `E2_ADAPTIVE_DATA_EXPERIMENT.md` (pilot 20 rows, gates, stop conditions, provenance).
- **Specialized-model gate**: `SPECIALIZED_MODEL_GATE.md` - current decision **NO-GO** (no frozen corpus, small sample, baseline solves clear cases; fix silence confusion with W1 rules first).

### Credits
- B2 inference spend: $0.034758 (~0.035 credits). Cumulative measured: ~0.045 credits reported. Reserve untouched.


---

## Session 4 - 2026-12-19 (Phase 3 integrated qualification preparation - NO LIVE SPEND)

### Scope
Prepared the full integrated model-assisted qualification process against the real W8 engine at pinned W8 commit `3b81e5f` (W8 active worktree untouched; W8 moved only docs to `e10cfaf` during the session - code diff `3b81e5f..e10cfaf` is `docs/w8/*` only). No paid inference, no dataset upload, no training, no held-out data access. Last verified balance remains **1,499.92248 credits** (2026-12-18); re-check before any live run.

### Provider reconciliation (W7 commit `e202473`)
- Kept W8's usage-repair merge and gated `build_adaption_client`; W7 provider adds reasoning-model output floor (3,000 tokens for DeepSeek/GLM/Nemotron), breaker reset only after fully validated response, `_fail()` in `complete()` covering response/schema failures, and effective `max_output_tokens` in failure-ledger rows.
- Provider tests: 25/25 pass.

### Offline integrated qualification tooling (W7 commit `5228b65`)
- Added `backend/app/qualification/` (pricing, catalog, ledger, preflight, gate, dev_runner, CLI); after the hardening pass below: 37 qualification tests, W7 backend total **101 passed** (25 provider + 37 qualification + 39 existing); ruff clean on changed files.
- Tested in a read-only archive copy of W8 `3b81e5f` (temp; not the active W8 worktree), with W7 provider hardening merged with W8's factory:
  - `tempo_rules` dev: gate PASS (0 errors); report metrics match prior probe (primary 0.746, status 0.835, top-1 0.658, forbidden 0.962, evidence validity 1.000, final violation 1.000, 79/79 valid, 79/79 degraded, cost 0).
  - `tempo_mock` dev (offline): gate PASS with one cost-unknown warning; identical primary/status to `tempo_rules` with 79/79 degraded - deterministic fallback verified.
  - `llm_single_prompt_mock` dev (offline wiring): 79/79 schema errors expected (W0 mock payload not W4 schema); gate passes as harness-wiring info only.
  - Live preflight without authorization refused with 6 errors (missing authorize flag, approval id, balance, timeout, retries, ledger).
  - Temp archive copy of W8 `3b81e5f` with merged provider: tests pass except 3 git-worktree-only repo-hygiene tests (not a git repo).
- **Hardening pass (commit `24a1296`):** live gate now fails closed when the audited ledger window is empty; Stage D comparison requires a reference report with matching dataset identity; removed the W4 custody path literal from W7 preflight (which also restores W8's held-out isolation hygiene test); runner hint prints ledger flags; runtime outputs/ledger moved outside the qualification checkout so `checkout:clean` keeps passing; unused pricing helpers removed.
- **Throwaway git-clone merge verification:** pinned W8 `3b81e5f` + W7 branch tip `24a1296` merged; two expected conflicts resolved (provider: W8 gated factory + W7 client hardening; provider test file: W7 superset). W8 held-out isolation hygiene test passes; W8 providers/qualification/integration/eval tests pass; offline Stage A `tempo_rules` run with outputs outside the checkout passes gate and leaves the worktree clean. A real `.worktrees/w7-qual` checkout is created only at authorization.
- Offline estimates (`cli estimate`): A 21 calls / $0.004718 est / $0.036960 worst / cap 2; B 222 / $0.049876 / $0.390720 / cap 10; C 301 / $0.083767 / $0.590748 / cap 25; D (conditional) 301 / $0.439828 / $2.741232 / cap 10; E W4-owned estimate 138 / $0.038360 / $0.270672. Planned W7 A-D hard caps **47 credits**; 500-credit reserve preserved.

### Deliverables and decisions
- Six docs under `docs/w7/`: `INTEGRATED_QUALIFICATION_PLAN.md`, `INTEGRATED_MODEL_MATRIX.md`, `INFERENCE_ACCEPTANCE_CRITERIA.md`, `QUALIFICATION_COMMANDS.md`, `UPDATED_COST_ESTIMATE.md`, `W8_W4_HANDOFF.md`; updated `ADAPTION_INTEGRATION_PLAN.md` (Gemma defaults), risk register (integration risks), and `docs/ADAPTION.md` index.
- Adaptive Data E2 and specialized training: **NO-GO** for the current window (no frozen large corpus, no measured headroom, unknown training cost/serving, deadline risk); no jobs launched. Demonstrate Adaption via inference workflow (explicit model_assisted mode, fallback/breaker, matched-model comparison, ledger).
- Safe isolated checkout procedure documented (`wp/w7-qual` from W8 pin + W7 merge; resolve provider conflict keeping W8 factory gate and W7 hardening). No push/merge. **No integrated model-assisted qualification has occurred.**

---

## Session 5 - 2026-12-19 (Phase 4 live integrated qualification - STOPPED AT STAGE A GATE)

**Full report:** `PHASE4_INTEGRATED_QUALIFICATION_REPORT.md`. **Authorization:** Adam approved staged caps A 2 / B 10 / C 25 / D 10 (total ceiling 47), reserve floor 500, no Adaptive Data/training/held-out/Qwen/Stage E, no push/merge. **Outcome:** Stage A live failed the mandatory degraded-rate gate on both attempts; live calls stopped; B/C/D not run; spend **$0.010448** of 47.

### Setup and preflight
- Worktree `.worktrees/w7-qual` on `wp/w7-qual`; runtime `.worktrees/w7-qual-runtime/`. Merge of W8 `e10cfaf` + W7 `d508025`: **`4c0cedc`** (provider conflict resolved with W8 gated factory + W7 hardening; W7 provider test superset). Active W8 (`e10cfaf`, only pre-existing `.handoff/` untracked) and W7 (`d508025`) worktrees untouched.
- Free live checks: `GET /models` HTTP 200 (9 models, required Gemma/DeepSeek present); free `POST /datasets/invent` estimate=true, rows=40, `id=null`: available credits **1,499.92248** before attempt 1 and **1,499.918025** before attempt 2; reserve floor 500 preserved. Credential read without printing/storing value.
- Stage A standalone preflight PASS at `4c0cedc` and `2b847c0` (0 errors, 0 warnings): model_assisted/adaption, approval `W7-P4-A-20261219`, cap 2, timeout 45 s, retries 1, explicit ledger outside checkout, clean pinned checkout, showcase 6 scenarios, no held-out, no Qwen.
- Tests: provider 25 + qualification 37 = 62 pass; full qualification backend suite exit 0; ruff clean. All tests re-run under clean env (unsetting live inference env) passed.

### Stage A runs
| Run | Commit | Result | Gate |
|---|---|---|---|
| `w7_p4_A_tempo_rules` / `_r2` (offline control) | `4c0cedc` / `2b847c0` | 8/8 schema, 0 errors, evidence 1.000, all safety invariants 1.000 | **PASS** (0 errors, 0 warnings) |
| `w7_p4_A_tempo_model_assisted` (live attempt 1) | `4c0cedc` | 14 calls (extract 7, diagnose 7, **propose 0**), 1 extract truncation at 1200, 8/8 degraded/partial | **FAIL** `degraded_rate 1.000 > 0.50` (+ null-model warning) |
| `w7_p4_A_tempo_model_assisted_r2` (live attempt 2) | `2b847c0` | 21 calls (extract 7 incl 1 truncation at 1200, diagnose 7, propose 7), 1 full / 7 partial | **FAIL** `degraded_rate 0.875 > 0.50` (+ null-model warning) |

### Findings
- **W8 wiring defect (fixed on qual branch):** `IntegratedTempoDriver._engine_for()` constructed `ActionEngine` without `llm=llm`, so no `propose_actions` call occurred and every stage was partial in attempt 1. Commit **`2b847c0`** passes the gated usable LLM into `ActionEngine`; regression test `test_eval_driver_passes_llm_to_action_proposals` added. Active W8 worktree not modified.
- **Remaining failure:** attempt 2 made all 21 calls; Gate FAIL only on `reliability:degraded_rate 7/8 = 0.875 (max 0.50)`. One extraction call (scn_show_003 revision) hit the 1,200-token ceiling (second such truncation across attempts); model-proposed claims failed evidence verification in 4 scenarios (3/3/5/3 discarded); propose produced 7 accepted LLM candidates in 4 cycles but zero accepted candidates in 3 cycles despite success, consistent with fail-closed W1 drop reasons and W2 `no_valid_proposals`. W4 raw/report does not persist `degraded_reasons` (observability gap), so exact per-cycle strings are unavailable. No thresholds weakened; live calls stopped.
- **Other gate checks passed:** schema 8/8, errors/timeouts 0/8, all hard safety invariants and soft floors 1.000, evidence validity 1.000 (n=83), ledger cap $0.010448 < $2, forbidden models 0. Warning only: descriptor model null (W8 driver gap; manifest/ledger roles verified).
- **Quality vs rules:** no improvement: status 1.000 vs 1.000, primary 0.857 vs 0.857, top-1 0.875 vs 0.875; multi-blocker F1 **0.534 vs 0.610** (precision 0.385 vs 0.455); grounding 0.952 vs 0.947; latency mean 15.3 s vs 10.5 ms; cost $0.006 vs $0. **EXPLAIN role never called** (0 ledger entries); no explanation qualification claim. Final constraints/consent/boundary/hard safety 1.000; 7 LLM proposals all passed final checks, none top-ranked; no unsafe/forbidden proposals observed.
- **Ledger:** 35 entries (33 success, 2 reported truncation errors; extract 14, diagnose 14, propose 7; all `gemma-4-31b-it`), **$0.010448 reported/worst-case**, 0 unknown-cost, 0 forbidden. Ledger audit with `--cap 2 --since 2026-12-19T06:17:15Z`: PASS. Last verified balance 1,499.918025 before attempt 2; not re-read after attempt 2 to stop live calls.

### Decisions and call-count correction
- **Stopped** after Stage A hard-gate failure; **Stages B/C/D not executed**; Stage D trigger not reached; DeepSeek not evaluated; **Stage E not executed**. No Adaptive Data, training, Qwen, held-out, push or merge.
- **Recommended frozen configuration:** deterministic `tempo_rules` (`TEMPO_INFERENCE_MODE=rules_only`, no provider) for demo/W4 consideration; do not present model-assisted as qualified. W4 model-assisted independent evaluation: **HOLD**.
- **Phase 3 call-count correction:** Stages B + C under the registered plan total **523 live calls** (B 222 + C 301 = 523), **not 223**. No Stage B predictions exist (Stage B not run), so no reuse occurred; any future reuse requires exact engine/model/prompt/policy/dataset/config identity and recorded mapping.
- **Artifacts:** `.worktrees/w7-qual-runtime/runs/{w7_p4_A_tempo_rules,w7_p4_A_tempo_rules_r2,w7_p4_A_tempo_model_assisted,w7_p4_A_tempo_model_assisted_r2}/` (predictions, rich predictions, manifests, raw adaptive_engine outputs, reports); `adaption/usage_integrated_qual.jsonl`; gate logs `gate_A_tempo_rules{,_r2}.txt`, `gate_A_live{,_r2}.txt`; ledger audits `ledger_A{,_after_r2}.txt`; sanitized live preflights `preflight_live_result{,_initial}.json`.

---

## Session 6 - 2026-12-19 (Phase 4B targeted recovery - RECOVERY SUCCESSFUL)

**Full report:** `PHASE4B_RECOVERY_REPORT.md`. **Approval:** `W7-P4B-DIAG-20261219`; new campaign cap **15 credits**; mandatory reserve **500**. **Result:** **RECOVERY SUCCESSFUL — READY TO RESUME STAGED QUALIFICATION.** Original Stages B/C/D/E were not resumed; work was public development-only diagnosis plus a clean Stage A gate rerun.

### Code and state
- Code commits on `wp/w7-qual`: **`6f2b5f05c3f26cf8898e0b6a333ba827e8627406`** (audit corrections: model-only hypotheses isolated from control flow, reused-feedback provenance, downstream proposal policy/consent diagnostics, dead-code cleanup) on top of **`8db68be34eb9c76048e0c1c90b5dbf515bef15e0`** (diagnostics, prompt/verifier/budget fixes, diagnosis fusion correction, cost propagation, catalog/tests). Worktree clean at final Stage A rerun.
- Active W8/W4/W5/W9 worktrees untouched. No push/merge. No held-out data, Adaptive Data uploads/training, or Qwen calls.

### Offline and diagnostic experiments
- Reproduced the prior failure chain offline (`phase4b/offline_prior_failure_chain.json`); mock path diagnostics verified (`offline_mock_diagnostics.json`); offline Stage A rules PASS at `6f2b5f0` (`w7_p4b_A_tempo_rules_auditfix`, 0 errors, 0 warnings) and earlier at `8db68be`.
- Role experiments: extraction improved from gemma31 accepted/rejected 22/11 (r1) to 20/0 on 4 hardest stages (r2) and 13/0 on 4 previously rejected stages (r3); DeepSeek still truncated at 4500. Diagnosis r2 F1: gemma31 .7875 (beats 8-case rules baseline .7708), gemma26 .7571, DeepSeek .7571 + 1 truncated at 4000. Proposals: gemma31 8/8 full with 0 forbidden candidates; gemma26 8/8 full with 1 blocked forbidden candidate; DeepSeek mostly truncated (5000 floor: 2/3 truncated). Recommended roles: gemma-4-31b-it extract/diagnose/propose; EXPLAIN configured but never invoked (deterministic templates; no paid call added).
- Stage B targeted dev (9 cases/10 stages): pre-fix F1 .6360 vs rules .6852 exposed unconfirmed model blockers; after fusion fix + cooldown final2 had 10/10 full stages, F1 **.7222 vs .6852**, top-1 tie .600, admissibility .8919 vs .8706, cost $0.008267. One intervening run hit 17 HTTP 429 errors (degraded .40; honest fallback; unknown cost bounded at $0.016117; disclosed as invalid quality attempt).
- Stage C independent dev (14 cases/17 stages, outside initial subset): final run 17/17 full, 0 rejected claims, F1 .8167 tie, top-1 .6471 tie, admissibility **.8477 vs .8182**, grounding .7925 tie, all hard safety/evidence invariants equal; cost $0.009672.

### Stage A clean rerun (final commit `6f2b5f0`; base `8db68be`)
| Run | Gate | Degraded | Evidence | Cost |
|---|---|---|---|---|
| `w7_p4b_A_tempo_rules_auditfix` (offline showcase) | **PASS** 0 errors, 0 warnings | 8/8 expected | 1.000 (n=62) | $0 |
| `w7_p4b_A_tempo_model_assisted_auditfix` (live showcase) | **PASS** 0 errors, 0 warnings | **0/8 = 0.000** | 1.000 (n=66) | **$0.006642** |
- Final live Stage A: 8/8 full, 21 calls, schema 8/8, errors/timeouts 0, all hard safety/consent/boundary/hard-block invariants 1.000, forbidden 1.000; quality tied rules on primary .8571/F1 .6102/top-1 .875; admissibility .8807 vs .8824 (tie; earlier `8db68be` run was .8889 vs .8824); latency mean 12.3 s/p95 22.1 s. Diagnostics (7 fresh decision cycles + 1 feedback row marked `reused=true`, excluded): extract 45 accepted/0 rejected; propose 21 accepted, 0 parser rejections, 3 policy-blocked checks, 10 policy warnings recorded in `downstream_outcomes`/rejection codes; diagnose 0 emitted extras, 6 unconfirmed suggestions in notes; EXPLAIN requested 0/fallback 7.
- Earlier clean Stage A at `8db68be` also passed (0/0, degraded 0/8, n=70, $0.009462, latency 10.2 s/18.8 s); after the audit fixes in `6f2b5f0` it was rerun. Audit findings fixed: model-only `explicit_rejection` could enter terminal control flow; feedback diagnostics were double-counted as fresh calls; downstream proposal policy/consent/warning outcomes were absent. Regression tests cover every `BlockerCode`, reused aggregation and downstream proposal diagnostics.

### Cost and balance
- Campaign ledger (final audit): **340 entries** (309 success, 31 errors: 14 truncations, 17 HTTP 429), **$0.190662 reported** across 323 entries, 17 unknown-cost entries bounded **$0.016117**, **worst-case $0.206778** vs 15-credit cap = **PASS**; forbidden models 0, parse errors 0, assumed-model 0. Model reported: gemma31 $0.066316 (+ unknown bound), gemma26 $0.005186, DeepSeek $0.119160. Sanitized 340-row snapshot committed as `phase4b_usage_ledger_sanitized.jsonl`.
- Balance: 1,499.912014 at campaign start -> 1,499.737319 before earlier Stage A -> 1,499.727850 after earlier Stage A -> **1,499.721196** free check after final Stage A; reserve 500 untouched. Prior Phase 4 spend $0.010448 separate (375 cumulative ledger rows, about $0.201110 reported).
- Artifacts: runtime `phase4b/*.json`, `runs/w7_p4b_A_tempo_rules_auditfix/`, `runs/w7_p4b_A_tempo_model_assisted_auditfix/`, earlier `runs/w7_p4b_A_tempo_rules/` and `runs/w7_p4b_A_tempo_model_assisted/`, gate logs `gate_A_tempo_rules_auditfix.txt` and `gate_A_live_auditfix.txt`, ledger `ledger_phase4b_campaign_auditfix.txt`, preflights `preflight_p4b_A_live_auditfix.txt`, `preflight_live_result_phase4b_auditfix_{start,post}.json`.
- Risk: model value remains modest/mixed (Stage C formal comparison not run); full Stage B/C/D/E require fresh owner authorization before resuming.

---

## Session 7 - 2026-12-19 (Final integrated live qualification A-C - PASSED)

**Full report:** `FINAL_LIVE_QUALIFICATION_REPORT.md`. **Approval:** `TEMPO-W7-FINAL-ABC-20261219` (A 2 / B 10 / C 25, combined ceiling 37, reserve 500). **Release candidate:** `884dfa81c2c0115b36edce6908848c73e98cf7b3` in isolated `.worktrees/w7-final-qual`. **Result:** Stage A PASS, Stage B PASS, Stage C PASS including the registered comparison; Stage D trigger not met; Stage E not run.

### Balance and spend
- Free balance checks (no job created): 1495.721196 before A -> 1495.713972 before B -> 1495.673262 after the killed B attempt -> 1495.623629 before C -> **1495.561495 after C**. Reserve 500 untouched. The 4.0-credit gap from the Phase 4B closing reading is pre-existing and consistent with the still-running Adaptive Data pilot; no Adaptive Data job was launched here.
- Campaign ledger: **720 rows** (698 success, 23 HTTP-429 errors), **$0.159353 reported**, **$0.020996 bounded unknown**, **$0.180349 worst case** vs 37 credits. No forbidden model, no unbounded entry.

### Stage results
| Stage | Condition | Gate | Degraded | Latency mean/p95 | Cost |
|---|---|---|---|---|---|
| A (showcase) | `tempo_rules` | PASS 0/0 | 8/8 expected | 14 / 33 ms | $0 |
| A (showcase) | `tempo_model_assisted` | PASS 0/0 | 1/8 = 0.125 | 11.1 s / 22.3 s | $0.007214 |
| B (dev) | `tempo_rules` | PASS 0/0 | 79/79 expected | 4 / 10 ms | $0 |
| B (dev) | `tempo_model_assisted_r2` | PASS 0/0 | 8/79 = 0.101 | 8.8 s / 16.5 s | $0.049521 |
| C (dev) | 4 offline methods | PASS each | - | - | $0 |
| C (dev) | `tempo_model_assisted` | PASS 0/0 | 15/79 = 0.190 | 8.6 s / 16.9 s | $0.040462 |
| C (dev) | `llm_single_prompt_live` | PASS 0/0 | 0 | 3.8 s / 8.5 s | $0.020327 |
| C | `compare --stage C` | **PASS** 0 errors, 2 warnings | - | - | - |

### Findings
- Stage C model value over deterministic Tempo: F1 **0.8797 vs 0.8641**, top-1 **0.7848 vs 0.7722**, primary 0.8028 tie, factual 0.900 tie, grounding 0.8247 vs 0.8226. Architecture rule vs matched single prompt: 3/5 wins (primary, top-1, factual); losses recorded as warnings (F1, grounding). The single prompt's F1 1.000 has positive-class recall 0.0098 (empty-set artifact), reported as registered, not re-scored.
- Stage B corroborated: F1 0.8693 vs 0.8641, top-1 0.7975 vs 0.7722, primary tie. Stage A showcase was worse than rules on diagnosis (not a gate).
- Diagnostics (Stage C): 74 fresh cycles + 5 reused feedback rows; extract 191 accepted / 7 evidence-rejected / 0 truncation / 0 schema failures; diagnose 19 unconfirmed model suggestions kept as notes, **0 emitted as blockers**; propose 144 accepted; EXPLAIN 0 requested. Proposal policy blocks/warnings recorded downstream. Degraded reasons: 6 claim-rejection stages + 9 provider-failure stages.
- **Incident:** Stage B attempt 1 was killed by a 600 s wrapper timeout after 176/222 calls ($0.040616, no report). Harness error, not a model result; it counts against the B cap and the clean rerun `_r2` completed.
- **Stage D trigger:** primary 0.8028 >= 0.80 and F1 0.8797 >= 0.82 -> not triggered. Gemma defaults stay.
- **Verdict:** model-assisted Tempo is **qualified on the W7 development protocol** and shows **genuine but modest** measured value over deterministic Tempo. No safety regression. W4 held-out qualification remains W4-owned and was not run.
- Artifacts: runtime `.worktrees/w7-final-qual-runtime/runs/` (11 run ids), `adaption/usage_final_qual.jsonl`, gate logs; committed `final_qualification_gates.txt`, `final_qualification_metrics.jsonl`, `final_qualification_ledger_sanitized.jsonl`.
