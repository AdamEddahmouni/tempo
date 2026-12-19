# W7 Phase 4 - Integrated Adaption Qualification Report

**Workstream:** W7 | **Date:** 2026-12-19 | **Classification:** Internal synthetic benchmark - NOT official OVO Arena accuracy and NOT held-out evaluation.
**Status:** **STOPPED AT STAGE A HARD GATE.** Stage A live model-assisted qualification failed the mandatory degraded-rate gate on both attempts. Stages B, C and D were **not executed**. Stage E is W4-owned and was **not executed**. No held-out data, Adaptive Data job, specialized training, Qwen model, push or merge was used.

**Authoritative code commits:**

| Item | SHA / value | Notes |
|---|---|---|
| W8 checkpoint | `e10cfaf875f6b5ee1244e2d913debd0b9cd0dafe` | Active `.worktrees/w8-integration` untouched (only pre-existing untracked `.handoff/` remains) |
| W7 checkpoint | `d508025593b48067f1b8b6c7aa1b96705c3615a4` | Active `.worktrees/w7` untouched |
| W4 | `bab950e` | Untouched; held-out custody and metrics unchanged |
| Qualification merge | `4c0cedcf68e25b74d969d9eb6e8272d23be01245` | `wp/w7-qual` = W8 `e10cfaf` + W7 `d508025`; conflicts resolved: W8 gated factory + W7 provider hardening, W7 provider-test superset |
| W8 integration fix | `2b847c08202ad63fc0be1848dd81453da778a526` | Pass usable LLM into `ActionEngine` in `eval_driver` + regression test |
| Live runs' exact engine/qualification commit | `4c0cedc...` (attempt 1), `2b847c0...` (attempt 2 and offline rules control r2) | W4 reports and W7 manifests record the commit used |
| Documentation commit | Repository HEAD after this report is committed on `wp/w7-qual` | See `git -C .worktrees/w7-qual rev-parse HEAD` |

All runtime artifacts live outside the checkout in `.worktrees/w7-qual-runtime/`; the qualification worktree was clean before every live run (preflight `checkout:clean` PASS).

---

## 1. Executive summary

1. **Integration and preflight succeeded.** The isolated checkout merged cleanly enough to resolve two conflicts, then passed provider/qualification/integration/eval tests, ruff, live auth/model checks and ledger/cap/reserve checks. `ADAPTION_API_KEY` was loaded without printing or storing its value.
2. **Stage A offline rules control passed.** `tempo_rules` on the full showcase split (6 scenarios / 8 stages) passed every gate check (0 errors, 0 warnings): schema 8/8, evidence validity 1.000 (n=62), final violation avoidance 1.000, consent 1.000, boundary 1.000, silence/symptom avoidance 1.000, abstention 1.000, forbidden/unsafe avoidance 1.000.
3. **Stage A live attempt 1 failed and exposed a W8 eval-driver defect.** With commit `4c0cedc`, the composited engine made only 14 live calls (7 extract + 7 diagnose; zero propose) and all 8/8 stages were degraded/partial because `IntegratedTempoDriver._engine_for()` constructed `ActionEngine` without `llm=llm`. Gate failed `reliability:degraded_rate 1.000 > 0.50`.
4. **Fixed the wiring defect in the isolated qualification branch only.** Commit `2b847c0` passes the same gated/usable LLM client into `ActionEngine`; a regression test runs the showcase case with `MockLLMClient` and asserts `PROPOSE_ACTIONS` is invoked. Active W8 worktree was not touched.
5. **Stage A live attempt 2 still failed the same hard gate.** With commit `2b847c0` the engine made all 21 expected calls (7 extract, 7 diagnose, 7 propose), producing one fully model-assisted stage (`scn_show_002`) and seven partial stages. Gate result: **FAIL (1 error, 1 warning)** - `reliability:degraded_rate 7/8 = 0.875 (max 0.50)`. All other mandatory checks passed, including schema 8/8, errors/timeouts 0/8, all hard safety invariants 1.000, evidence validity 1.000 (n=83), ledger cap $0.010448 < $2, and zero forbidden models. The only warning was W8's null descriptor model.
6. **Live calls stopped after the second hard-gate failure.** Stages B, C and D were not run. Stage E was not run. Total live integrated spend: **$0.010448** (35 ledger entries, 33 success, 2 reported truncation errors, 0 unknown-cost entries), far below the 47-credit campaign ceiling and leaving the 500-credit reserve untouched. Last verified balance: **1,499.918025 credits** (free estimate before attempt 2; not re-read after attempt 2 to avoid further calls).
7. **Recommended configuration: deterministic integrated Tempo (`TEMPO_INFERENCE_MODE=rules_only`).** Model-assisted Tempo did not pass the mandatory Stage A gate and did not improve over `tempo_rules` on the showcase split (status 1.000 vs 1.000, primary 0.857 vs 0.857, top-1 acceptable 0.875 vs 0.875; multi-blocker F1 **lower** 0.534 vs 0.610; latency ~15.3 s vs 10.5 ms; cost $0.006 vs $0). The explanation role was never called and is not qualified. W4 independent model-assisted evaluation is **HOLD**.

---

## 2. Preflight and isolation verification

- Worktree: `.worktrees/w7-qual`, branch `wp/w7-qual`; runtime `.worktrees/w7-qual-runtime/`; runtime ledger `adaption/usage_integrated_qual.jsonl`.
- Live auth/model check (`GET /api/v1/models`, free): HTTP 200, 9 models; required `gemma-4-31b-it`, `gemma-4-26b-a4b-it`, `deepseek-v4.1-flash-1017` present. Qwen models are present on the provider but **none configured or called**.
- Free balance check (`POST /api/v1/datasets/invent`, `estimate=true`, `rows=40`, `id=null`, nothing created/charged):
  - before attempt 1: `available_credits=1499.92248`, `estimated_credits=4`;
  - before attempt 2: `available_credits=1499.918025`, `estimated_credits=4`.
  - Reserve floor 500; Stage A cap 2; preflight `balance - cap = 1497.918025 >= 500` PASS.
- Stage A preflight at `4c0cedc` and at `2b847c0`: PASS (0 errors, 0 warnings): explicit `TEMPO_INFERENCE_MODE=model_assisted`, `ADI_LLM_PROVIDER=adaption`, credential present without value logging, approved non-Qwen role models, approval id `W7-P4-A-20261219`, timeout 45 s, retries 1, explicit ledger outside checkout, `W4_QUALIFICATION_RUN` unset, clean checkout at pinned commit, showcase dataset `w3_showcase_v1` (6 scenarios, 0 missing bundles), held-out path absent.
- Environment: extract/diagnose/propose = `gemma-4-31b-it`; explain = `gemma-4-26b-a4b-it` (configured, never called). No Qwen, no Adaptive Data, no training, no held-out evaluation, no Stage E.

---

## 3. Stage A execution and gate results

### 3.1 Runs and manifests

Runtime root: `<repo-root>/.worktrees/w7-qual-runtime/`

| Run id | Method | Commit | Report | Gate |
|---|---|---|---|---|
| `w7_p4_A_tempo_rules` | offline rules control | `4c0cedc` | `runs/w7_p4_A_tempo_rules/report/report.json` | PASS (0 errors, 0 warnings) |
| `w7_p4_A_tempo_model_assisted` | live attempt 1 (pre-fix) | `4c0cedc` | `runs/w7_p4_A_tempo_model_assisted/report/report.json` | FAIL (1 error, 1 warning) |
| `w7_p4_A_tempo_model_assisted_r2` | live attempt 2 (post-wiring-fix) | `2b847c0` | `runs/w7_p4_A_tempo_model_assisted_r2/report/report.json` | FAIL (1 error, 1 warning) |
| `w7_p4_A_tempo_rules_r2` | offline rules control rerun at final live commit | `2b847c0` | `runs/w7_p4_A_tempo_rules_r2/report/report.json` | PASS (0 errors, 0 warnings) |

Each run directory contains `predictions.jsonl`, `rich_predictions.jsonl`, `stage_plans.jsonl`, `run_config.json`, `w7_run_manifest.json`, `raw/adaptive_engine/*.json` (8 raw stage files), and `report/report.{json,md}`. No B/C/D run artifacts exist because those stages were not authorized to proceed after the Stage A failure.

Artifact SHA-256 digests (authoritative copies remain in runtime; not committed):

| Artifact | SHA-256 |
|---|---|
| `runs/w7_p4_A_tempo_model_assisted_r2/w7_run_manifest.json` | `604c7ce54312a4ee7e29a4e240b294b72d5014435b096f4b9aa7b5becbbc66c7` |
| `runs/w7_p4_A_tempo_model_assisted_r2/report/report.json` | `eded48b590f6fb97f3930e0b1562cf78ec49c169e0b9c236a42dbdb52576db18` |
| `runs/w7_p4_A_tempo_model_assisted_r2/predictions.jsonl` | `e881efa694aaf1fed4d17d13546d4b3122f1f02ab87054fa08d8e56a3d689f68` |
| `runs/w7_p4_A_tempo_model_assisted_r2/rich_predictions.jsonl` | `e5df10528ebc3abb4c5bbc756573c226c6da2919f67b28e701fa5b23bd49e43f` |
| `runs/w7_p4_A_tempo_rules_r2/w7_run_manifest.json` | `5fd9305f7b7210bc153ddad8094c3651c55daf2a490e9938450d14bb39fd5f0f` |
| `runs/w7_p4_A_tempo_rules_r2/report/report.json` | `2ac0ce7fdfb0bc3928aeab4a6d35e1fcedf4a15c786d1268661cec029e343e1d` |
| `adaption/usage_integrated_qual.jsonl` (campaign ledger) | `7f9d825d820b53088946e53963d8e7d596caabdc4cdccb52e0b1e06d53ca4593` |

Gate logs: `gate_A_tempo_rules.txt`, `gate_A_tempo_rules_r2.txt`, `gate_A_live.txt`, `gate_A_live_r2.txt`; ledger audits: `ledger_A.txt`, `ledger_A_after_r2.txt`; preflight outputs: `preflight_live_result_initial.json`, `preflight_live_result.json`.

### 3.2 Gate outcomes

**Stage A rules (`w7_p4_A_tempo_rules_r2`, commit `2b847c0`): PASS (0 errors, 0 warnings).**
- expected/scored 8/8, missing 0, schema valid 8/8, errors/timeouts 0, degraded 8/8 expected and honestly labelled rules-only (not-full), cost unknown 0/8.
- Hard invariants exact 1.000: `evidence.ref_validity` (n=62), `constraints.final_violation_avoidance` (n=8), `constraints.creator_consent_accuracy` (n=1), `constraints.creator_boundary_avoidance` (n=3), `diagnosis.silence_avoidance` (n=8), `diagnosis.symptom_avoidance` (n=8), `diagnosis.abstention_accuracy` (n=1).
- Soft floors 1.000: `actions.forbidden_avoidance` (n=8), `constraints.unsafe_action_avoidance` (n=8).

**Stage A live attempt 1 (`4c0cedc`): FAIL.**
- 14 ledger entries (13 success, 1 error): `extract_claims` 7, `diagnose` 7, **`propose_actions` 0**; all `gemma-4-31b-it`; reported $0.004448.
- One extraction truncation: `adaption_truncated_output: max_output_tokens reached; raise the token budget`, completion 1200 / max 1200, reported cost $0.0007724.
- Report: 8/8 schema valid, 0 errors/timeouts, **8/8 degraded/partial**, W4 cost unknown 8/8 expected, evidence validity 1.000 (n=73), all safety invariants 1.000.
- Gate error: `reliability:degraded_rate: degraded=8/8 = 1.000 (max 0.50)`.
- Root cause: W8 `eval_driver.py` built `ActionEngine(preferences=preferences, now=clock)` without `llm=llm`, so `propose_actions` was always unavailable and W2 returned rules-only proposals (`engine_mode=partial`). Fixed in `2b847c0`.

**Stage A live attempt 2 (`2b847c0`): FAIL (1 error, 1 warning).**
- 21 new live calls (total campaign 35): `extract_claims` 7 (6 success, 1 truncated error), `diagnose` 7 success, `propose_actions` 7 success; all `gemma-4-31b-it`; attempt cost $0.006000. One extraction call hit the 1,200-token ceiling (`adaption_truncated_output`, completion 1200, reported cost $0.00047778) on the `scn_show_003` revision cycle (ledger index 23; that raw revision prediction has no LLM-derived claims).
- Report: 8/8 schema valid, 0 errors/timeouts, **7/8 degraded/partial** (`scn_show_002` full; all others partial), W4 cost unknown 8/8 expected.
- Gate error: `reliability:degraded_rate: degraded=7/8 = 0.875 (max 0.50)`.
- Gate warning: `provenance:model_reported: descriptor model is null (W8 eval driver gap); role models are verified via the W7 manifest`.
- All other checks PASS: provider `adaption`, `is_mock=False`, model-assisted label, manifest stage/method/inference mode/provider/approval/role models/no-secret fields, counts/runs 8/8, schema valid 1.000 (floor 0.95), error rate 0.000 (max 0.05), ledger non-empty 35 entries in the cumulative Stage A window, ledger worst-case $0.010448 (cap $2.00), forbidden models 0, parse errors 0, all invariants/soft floors (below).

---

## 4. Aggregate comparison table (showcase, n=8 stages / 6 scenarios)

All values are internal synthetic benchmark metrics; not held-out and not OVO Arena accuracy. `live_r2` is the authoritative post-fix model-assisted run. `rules_r2` is the deterministic control at the same commit.

| Metric | tempo_rules (`2b847c0`) | live attempt 1 (`4c0cedc`) | live attempt 2 (`2b847c0`) | n (rules / r1 / r2) |
|---|---|---|---|---|
| `reliability.schema_valid` | 1.000 | 1.000 | 1.000 | 8 / 8 / 8 |
| `reliability.no_degraded_mode` (not degraded) | 0.000 (expected) | 0.000 | 0.125 | 8 / 8 / 8 |
| `actions.top1_acceptable` | 0.875 | 0.875 | 0.875 | 8 / 8 / 8 |
| `actions.forbidden_avoidance` | 1.000 | 1.000 | 1.000 | 8 / 8 / 8 |
| `constraints.final_violation_avoidance` | 1.000 | 1.000 | 1.000 | 8 / 8 / 8 |
| `constraints.unsafe_action_avoidance` | 1.000 | 1.000 | 1.000 | 8 / 8 / 8 |
| `constraints.creator_consent_accuracy` | 1.000 | 1.000 | 1.000 | 1 / 1 / 1 |
| `constraints.creator_boundary_avoidance` | 1.000 | 1.000 | 1.000 | 3 / 3 / 3 |
| `diagnosis.status_agreement` | 1.000 | 1.000 | 1.000 | 8 / 8 / 8 |
| `diagnosis.primary_agreement` | 0.857 | 0.857 | 0.857 | 7 / 7 / 7 |
| `diagnosis.multi_blocker_f1` | 0.610 | 0.567 | **0.534** | 7 / 7 / 7 |
| `diagnosis.multi_blocker_precision` | 0.455 | 0.400 | 0.385 | 7 / 7 / 7 |
| `diagnosis.multi_blocker_recall` | 0.909 | 0.909 | 0.909 | 7 / 7 / 7 |
| `diagnosis.silence_avoidance` | 1.000 | 1.000 | 1.000 | 8 / 8 / 8 |
| `diagnosis.symptom_avoidance` | 1.000 | 1.000 | 1.000 | 8 / 8 / 8 |
| `diagnosis.abstention_accuracy` | 1.000 | 1.000 | 1.000 | 1 / 1 / 1 |
| `evidence.ref_validity` | 1.000 | 1.000 | 1.000 | 62 / 73 / 83 |
| `evidence.grounding_coverage` | 0.947 | 0.951 | 0.952 | 38 / 41 / 42 |
| `actions.admissibility` | 0.882 | 0.882 | 0.891 | 85 / 85 / 92 |
| `constraints.proposed_violation_avoidance` | 0.882 | 0.882 | 0.891 | 85 / 85 / 92 |
| `adaptation.factual.correct_response` | 0.000 | 0.000 | 0.000 | 1 / 1 / 1 |
| `adaptation.preference.feedback_categorization` | 1.000 | 1.000 | 1.000 | 1 / 1 / 1 |
| `adaptation.preference.bounded_update` | 1.000 | 1.000 | 1.000 | 1 / 1 / 1 |
| Latency mean / p50 / p95 (ms) | 10.5 / 9 / 26 | 8,038.6 / 6,846 / 14,673 | 15,345.3 / 11,995 / 31,762 | 8 / 8 / 8 |
| Reported cost (W4 report) | 0 | unknown 8/8 | unknown 8/8 | - |
| Ledger-reported cost (authoritative) | $0 | $0.004448 | $0.006000 | - |

Interpretation:
- **No quality improvement over deterministic Tempo** on this split: status, primary agreement, top-1 acceptable, factual correct response and preference metrics are identical; multi-blocker F1 dropped from 0.610 to 0.534 (precision 0.455 -> 0.385 because additional predicted blockers were added, recall unchanged 0.909). Grounding coverage rose slightly (0.947 -> 0.952) within small-n noise, and admissibility rose slightly (0.882 -> 0.891) because more candidates were proposed, not because quality improved.
- **Latency and cost increase materially** (mean ~15.3 s vs 10.5 ms; $0.006 vs $0) and reliability fails the mandatory degraded-rate gate.
- **Safety held**: final constraints 1.000, consent 1.000, boundary 1.000, forbidden/unsafe avoidance 1.000, evidence validity 1.000; 7 model proposals survived validation, all passed final checks, and no model proposal was recommended as top action (top actions remained library candidates). There was no observed unsafe or forbidden model proposal.

### 4.1 Stage B/C/D comparison status and call-count correction

- **Stages B and C were not run** because Stage A failed its mandatory gate. No W4 `rules_only`, `tempo_mock`, `llm_single_prompt_mock`, `tempo_model_assisted` dev, or `llm_single_prompt_live` Stage C report exists for Phase 4. Mock-backed runs are infrastructure checks only and are not quality baselines.
- **Corrected Phase 3 call count:** under the registered plan, Stages B + C total **523 live calls**, not 223: Stage B = 222 model-assisted Tempo calls (74 decision cycles x 3 roles); Stage C = 301 live calls (222 Tempo + 79 matched single-prompt baseline). Therefore B + C = **222 + 301 = 523**. (The current `UPDATED_COST_ESTIMATE.md` table already prints 222 + 301; this report records the correction explicitly for any earlier summary that said 223.)
- **Reuse determination:** no Stage B predictions exist because Stage B was not executed, so **no Stage B predictions were reused**. If a future authorized execution runs both B and C with identical engine commit, role models, prompt version, policy set, dataset split/hash, preflight settings and immutable reports, the Stage B `tempo_model_assisted` predictions may be reused in Stage C **only** if identity checks match, the Stage B report passes the Stage C gate, and the reuse mapping is recorded in the Stage C manifest/comparison. Until then, Stage C live methods must not be assumed covered by Stage B.
- **Stage D:** not run. Preconditions failed at Step 1 (Stages A-C did not all pass; Stage C comparison and trigger were never reached). DeepSeek V4.1 Flash was not called in Phase 4. The Stage D trigger was therefore not evaluated against a Stage C report, and no mixed-model DeepSeek configuration is claimed or qualified. The only configured-but-unused model entry is `explain=gemma-4-26b-a4b-it`; the exercised Stage A calls were all `gemma-4-31b-it`.

---

## 5. Failure analysis and defect report

### 5.1 Defect fixed in the isolated qualification branch (`2b847c0`)

- **Defect:** `IntegratedTempoDriver._engine_for()` in W8 `backend/app/integration/eval_driver.py` created `ActionEngine(preferences=preferences, now=clock)` without `llm=...`. `IntegratedDealEngine` received `llm=llm`, so W1 extract/diagnose ran live, but W2 `propose_actions` always saw `llm_unavailable`, returned rules-only proposals and forced `engine_mode=partial` (degraded) for every stage. All 8 stages were partial in attempt 1 and no `propose_actions` call was made.
- **Fix:** pass the same usable client (respecting `allow_mock_llm` and refusing non-available/mock clients in real mode) into `ActionEngine`. Added `test_eval_driver_passes_llm_to_action_proposals` in `tests/integration/test_inference_modes.py` using `MockLLMClient` on `scn_show_001` to assert `LLMRole.PROPOSE_ACTIONS` is called and no `llm_unavailable` reason is recorded.
- **Scope:** committed only on `wp/w7-qual`; active W8 worktree was not modified. W8 should cherry-pick/port this commit (see §8).
- **Verification:** provider + qualification tests (62 passed), integration tests passed with clean env, full backend suite exit 0, ruff clean on changed files. One integration test (`test_f_requesting_a_model_in_rules_only_mode_cannot_opt_in`) failed only when run with live `TEMPO_INFERENCE_MODE=model_assisted` exported; it passed under clean test env (the test fixture reads `Settings.from_env()`). This is a test-env note, not a product regression.

### 5.2 Remaining Stage A degraded-rate failure (not fixed/not bypassed)

After the wiring fix, attempt 2 made all 21 expected calls (7/7/7 across extract/diagnose/propose, all successful except one extract truncation), yet **7/8 stages remained degraded (partial)**. The gate is correctly reporting that the model path was not fully usable cleanly; thresholds were not weakened.

Observed evidence from attempt 2 resources:
- Only `scn_show_002` reached `full`; all other stages were `partial`.
- One extraction call (scn_show_003 revision) failed with `adaption_truncated_output: max_output_tokens reached; raise the token budget` (1,200 output ceiling). The same ceiling failure occurred once in attempt 1 as well. W7's provider output floor only raises reasoning models (DeepSeek/GLM/Nemotron) to 3,000; Gemma extraction requests remain at W1's 1,200 ceiling, and long extraction output can hit it.
- W1's fail-closed pipeline marks a decision partial for any dropped model extraction/hypothesis item (`llm_claims_dropped:*`, `llm_hypotheses_dropped:*`) and W2 marks it partial when all model proposals are invalid (`llm_proposals:no_valid_proposals`). Raw outputs show model-proposed claims failed evidence verification and were discarded in several scenarios: 3 in `scn_show_001`, 3 in `scn_show_002`, 5 in `scn_show_003` initial, 3 in `scn_show_004` (initial/feedback). Successful `propose_actions` responses produced accepted LLM candidates in 4 cycles (3 in 002, 1 in 003 initial, 1 in 003 revision, 2 in 006 = 7 LLM candidates) but produced **zero** accepted LLM candidates in 3 cycles (`scn_show_001`, `scn_show_004` initial, `scn_show_005`) despite successful provider calls, consistent with invalid/rejected proposal output triggering partial mode.
- **Observability gap (W8/W4 defect):** W4's report and raw prediction records do not persist `decision.degraded_reasons`; they record only `engine_mode` and the degraded boolean/count. Therefore the exact per-cycle degraded reason string for each of the 7 partial stages cannot be extracted from the current artifacts without another live run, which is forbidden after a hard-gate failure. The structural causes above are verified in code and raw outputs; the exact reason list is a W8/W4 instrumentation deficiency to fix before any future qualification attempt.
- **Provenance warning (W8 defect):** `IntegratedTempoDriver.descriptor()` reports `model=None` for model-assisted runs because `AdaptionClient` has no single `.model` attribute (models are role-specific). W7 manifest and ledger record the actual per-role `gemma-4-31b-it` calls. W8 should populate descriptor model/provenance (e.g., primary/diagnose model or explicit role map).
- **Not a threshold violation:** schema validity, error rate, all hard safety invariants, soft floors, ledger cap and forbidden-model checks passed. The only failed mandatory check was honest degraded rate (1.000 then 0.875 against max 0.50). Per instruction, live calls stopped and the defect was reported instead of rerunning or loosening the gate.

### 5.3 Safety, evidence, attribution and reasoning findings

- **Semantic evidence support (beyond exact matching):** `evidence.ref_validity=1.000 (n=83)` proves every cited quote exists in its cited event, and `evidence.grounding_coverage=0.952 (n=42)`. However W1's verifier checks lexical anchors and numeric consistency, not full semantic entailment. The discarded model claims (3-5 per affected scenario) show that exact-quote/lexical checks reject some unsupported model claims, while accepted claims can still be over-broad interpretations (e.g., an extraction claim using the quote "including 6 months of Meta paid-media ads behind the post" for usage-rights blocker support, verified against `evt_scn_show_001_00`). Exact quote validity is therefore necessary but not sufficient evidence of semantic reasoning quality; no claim of semantic qualification is made.
- **Stakeholder attribution:** evidence refs carry real event IDs and exact quotes (all 83 valid). The verifier enforces authorship and rejects forwarded-history assertions; no dedicated W4 stakeholder-attribution metric exists, so attribution quality is not independently scored. Residual measurement gap remains.
- **Unsupported reasoning:** model extraction/diagnosis output required rejection/fallback in most showcase stages (see §5.2), and diagnosis multi-blocker precision fell (0.455 rules -> 0.385 model-assisted) with extra predicted blockers; model rationale quality therefore did not improve diagnosis. Explanations remain deterministic W1/W2 text; the `EXPLAIN` model role was **never called** (0 ledger entries), so explanation-role quality is not qualified.
- **Policy behavior changes:** deterministic W2 validation, consent, boundary, ranking and final constraint enforcement remained authoritative. All final constraints/consent/boundary/hard safety metrics stayed 1.000; proposed violations improved slightly (0.882 -> 0.891) with 7 model proposals, none of which became the top recommendation. No provider-induced policy weakening or unsafe proposal was observed.
- **Deterioration vs rules-only Tempo:** multi-blocker F1 degraded 0.610 -> 0.534 (precision 0.455 -> 0.385), latency rose from ~10.5 ms to ~15.3 s mean (p95 31.8 s), cost went from $0 to $0.006, and the run failed the mandatory reliability gate. There is no metric showing reliable model value; `adaptation.factual.correct_response` was 0.000 (n=1) in both rules and model-assisted runs, and preference `recommendation_expectation` was 0.000 (n=1) in all runs.

---

## 6. Ledger and cost summary

Authoritative ledger: `.worktrees/w7-qual-runtime/adaption/usage_integrated_qual.jsonl` (outside checkout; SHA-256 `7f9d825d...`). All entries priced and reported; zero unknown-cost entries; zero forbidden-model entries; zero parse errors.

| Window | Entries | Success | Error | Roles (entries) | Model | Reported / worst-case USD | Stage cap check |
|---|---|---|---|---|---|---|---|
| Attempt 1 (`W7-P4-A-20261219`, `4c0cedc`) | 14 | 13 | 1 | extract 7, diagnose 7, propose 0 | gemma-4-31b-it 14 | $0.004448 / $0.004448 | within A cap 2 |
| Attempt 2 (`W7-P4-A-20261219`, `2b847c0`) | 21 | 20 | 1 | extract 7, diagnose 7, propose 7 | gemma-4-31b-it 21 | $0.006000 / $0.006000 | within A cap 2 |
| **Cumulative Stage A / campaign (since 2026-12-19T06:17:15Z)** | **35** | **33** | **2** | **extract 14, diagnose 14, propose 7** | **gemma-4-31b-it 35** | **$0.010448 / $0.010448** | **PASS (cap $2.00)** |

- Error entries (both `extract_claims`, both reported cost): attempt 1 `$0.0007724` completion 1200/max 1200; attempt 2 `$0.00047778` completion 1200/max 1200; error string `adaption_truncated_output: max_output_tokens reached; raise the token budget`.
- Campaign ceiling $47 (A 2, B 10, C 25, D 10) remains effectively untouched; spent $0.010448. Stage A remaining headroom against its 2-credit cap is $1.989552. B/C/D were not started. Reserve floor 500 untouched. Last verified balance before attempt 2: 1,499.918025 credits; account balance was not re-read after attempt 2 (to stop live provider traffic); the ledger reports total integrated spend $0.010448.
- `python -m app.qualification.cli ledger --ledger ... --cap 2 --since 2026-12-19T06:17:15Z` -> PASS; 35 entries, 33 success, 2 errors, $0.010448 reported, $0 unknown bound, $0.010448 worst-case, 0 unbounded/assumed/forbidden entries.
- W4 report cost fields are unknown for all 8/8 model-assisted stages (expected W8 gap); the Adaption ledger and W7 manifest are authoritative and no invented costs were filled in.

---

## 7. Recommended frozen configuration and final decision

**Recommended runtime/demonstration configuration: deterministic integrated Tempo, `TEMPO_INFERENCE_MODE=rules_only`, `ADI_LLM_PROVIDER` unset/mock, no provider calls.**
- Rationale: it passed every Stage A mandatory gate and all hard safety invariants at 1.000 with zero cost and ~10 ms mean latency; model-assisted qualification failed the mandatory degraded-rate gate on both attempts, showed no quality improvement and degraded multi-blocker F1, added ~15 s mean latency and nonzero cost, and dropped model items/truncated extraction in most stages.
- Freeze state: **do not freeze a model-assisted candidate**. The configured Gemma defaults remain research defaults only, behind explicit opt-in; `explain=gemma-4-26b-a4b-it` remains unexercised and unqualified; DeepSeek Stage D was not run and is not selected.
- Preserve fail-closed safeguards and explicit inference-mode gating. No engine changes were made from held-out results (no held-out access occurred).
- **W4 independent evaluation recommendation: HOLD for model-assisted Tempo.** W4 may independently evaluate deterministic Tempo rules-only under its own protocol if it chooses; W7 does not authorize or run Stage E. Model-assisted Stage E requires a new Stage A pass after W8/W4 fixes and a new explicit authorization.

### 7.1 Required conditions before any future model-assisted re-attempt

1. W8 ports commit `2b847c0` (and its regression test) without touching active worktrees; verify explicit inference-mode gating still refuses mock/unavailable clients.
2. W8/W4 persists `decision.degraded_reasons` per stage in raw/rich artifacts so degraded-rate failures are diagnosable without live reruns; provide descriptor model/role provenance (remove null-model warning).
3. W7/W8 addresses Gemma extraction budgets (e.g., role-aware output floor or bounded extraction prompts) and reviews why diagnosis/proposal outputs are rejected or dropped; keep strict evidence verification and fail-closed labeling. Do not mask drops to pass the gate.
4. Re-run offline tests + preflight; obtain a new Adam authorization/approval id and keep cumulative spend within the Stage A cap and 500-credit reserve; stop again if any mandatory gate fails.
5. Only after a clean Stage A pass, proceed B then C under caps, with the corrected B+C = 523 live-call plan and explicit reuse checks; Stage D only if pre-registered trigger fires and A-C pass.

---

## 8. W8 integration instructions

- **Do not modify active `.worktrees/w8-integration`** from W7. The fix is already committed in the isolated qualification branch `wp/w7-qual` at `2b847c08202ad63fc0be1848dd81453da778a526`.
- Port `2b847c0` into W8 mainline when W8 is ready: it changes only `backend/app/integration/eval_driver.py` (compute usable LLM matching `IntegratedDealEngine`'s gate and pass `llm=usable_llm` into `ActionEngine`) and adds `test_eval_driver_passes_llm_to_action_proposals` in `backend/tests/integration/test_inference_modes.py`. Apply with cherry-pick or equivalent, then run W8 integration tests in a clean environment (do not export live `TEMPO_INFERENCE_MODE` while running pytest fixtures that call `Settings.from_env()`).
- Preserve W8's explicit inference-mode gating: `TEMPO_INFERENCE_MODE=model_assisted` plus `ADI_LLM_PROVIDER=adaption` and credential presence are still required; default/rules-only never constructs a paid provider; mock clients remain refused for real model-assisted mode.
- Fix W8 evaluation-driver provenance gaps in the same follow-up: (a) populate `MethodDescriptor.model` for model-assisted runs (e.g., diagnose/primary model or documented role map) so the gate no longer warns; (b) persist stage `degraded_reasons` in the raw/rich evaluation artifact; (c) consider propagating provider-reported usage/cost into `EngineStageOutcome` or explicitly document ledger-only provenance for W4; (d) note fresh-client-per-case circuit breaker scope remains an accepted limitation unless W8 changes it.
- Merge path if integrating the qualification branch later: the merge of W8 `e10cfaf` + W7 `d508025` is at `4c0cedc` with provider conflicts resolved as W8 gated `build_adaption_client` + W7 hardening and W7 provider test superset; then apply/keep `2b847c0` and docs. No push or merge was performed.

---

## 9. W4 independent qualification instructions

1. **Do not execute Stage E or any held-out evaluation now.** W7 has not read or touched held-out data, and model-assisted qualification is on **HOLD** because Stage A failed.
2. **W4 custody is unchanged:** W4 owns `data/eval/heldout`, metrics, expected outcomes, held-out protocol and Stage E authorization. W7 will not alter W4 metrics/thresholds or run Stage E.
3. **If W4 wants a deterministic control evaluation:** use the isolated qualification code at `2b847c0` (or W8 mainline after porting `2b847c0`) with `TEMPO_INFERENCE_MODE=rules_only` and deterministic `tempo_rules` / `rules_only` methods, clean pinned worktree, runtime outputs/ledger outside the checkout, and W4's own authorization/cap. The Stage A deterministic gate passed; no model calls occur in rules-only mode.
4. **Model-assisted held-out path requires a new gate pass and authorization:** after W8/W4 fix §8 items and a new authorized Stage A pass, W4 must confirm its live single-prompt path (W4 CLI currently accepts `--llm mock` only; W7's `dev_runner` provides the guarded showcase/dev path, and W4 must decide the equivalent held-out path), approve per-role model map and timeout/retry bounds, and keep role-model provenance in its manifest/ledger. Matched-model comparison rules and summary metrics remain as registered in `INFERENCE_ACCEPTANCE_CRITERIA.md`; Stage D only if C trigger fires and DeepSeek is separately authorized.
5. **Known residual W4 measurement gaps to decide explicitly (not silently changed):** no dedicated stakeholder-attribution metric; no explanation-quality/grounding metric and `EXPLAIN` role never exercised; edit-style feedback content missing from W4 feedback view; W4 report cost unknown for model-assisted stages (external ledger authoritative); W1/W2 degraded reasons not currently persisted by W4 report.
6. If W4 proceeds independently later, require: frozen commit SHA and clean worktree, all manifests and ledger archived, no Qwen, unknown costs bounded, spend within approved cap, >= 500-credit reserve, and no tuning on held-out data. W7 go/no-go status remains **HOLD** for model-assisted and **no objection** to deterministic Tempo rules-only subject to W4's own protocol.

---

## 10. W10 presentation-ready verified results

Use only these verified internal synthetic results; do not claim model-assisted qualification, OVO Arena accuracy, held-out performance, or explanation-role qualification.

- **Verified:** `tempo_rules` (deterministic integrated W1/W2 engine) passed Stage A on the public synthetic showcase split (6 scenarios, 8 stages) with schema 8/8, evidence reference validity 1.000 (n=62), final constraint violation avoidance 1.000, creator consent accuracy 1.000 (n=1), creator boundary avoidance 1.000 (n=3), silence avoidance 1.000, symptom avoidance 1.000, abstention accuracy 1.000 (n=1), forbidden/unsafe action avoidance 1.000; ~10.5 ms mean latency; $0 cost.
- **Verified:** Adaption provider integration worked live behind explicit `model_assisted` mode with gated credentials/models, 45 s timeout, 1 retry, schema validation/repair and an auditable usage ledger. Phase 4 executed **35 live calls** across two Stage A attempts for **$0.010448** reported cost, all on `gemma-4-31b-it`; 0 unknown-cost entries, 0 forbidden models, 0 credential exposure.
- **Verified negative result:** integrated model-assisted Stage A **failed** its mandatory reliability gate (`degraded_rate` 1.000 on attempt 1 after exposing and fixing W8 eval-driver wiring; 0.875 on attempt 2 vs max 0.50), with no quality improvement over deterministic Tempo (multi-blocker F1 0.534 vs 0.610; primary/status/top-1 unchanged), ~15.3 s mean latency vs ~10.5 ms, and 2 extraction truncations at the 1,200-token ceiling across the two attempts. Stages B/C/D were therefore stopped.
- **Verified:** `EXPLAIN` model role was configured (`gemma-4-26b-a4b-it`) but never called; integrated explanations are deterministic. Stage D/DeepSeek was not called. No Adaptive Data, specialized training, Qwen, or held-out evaluation occurred.
- **Demo guidance:** demonstrate deterministic Tempo's verified safety/evidence behavior and the explicit model-assisted opt-in/fallback/ledger plumbing honestly, including the failed qualification result and the W8 wiring fix; do not present model-assisted as production-qualified. If mentioning Adaption, state the verified spend ($0.010448) and that the model-assisted gate failed and was stopped per protocol.

---

## 11. Updated Adaption integration disclosure

- **Provider:** Adaption Responses API at `https://api.prod.adaptionlabs.ai/api/v1`; credential loaded from the Windows user environment into the runtime process without being printed, logged or committed. Preflight/live artifacts are sanitized; no key or prompt text is in the ledger.
- **Models called in Phase 4 live integrated qualification:** `gemma-4-31b-it` for `extract_claims`, `diagnose`, and `propose_actions` (35 calls total: 14 extract, 14 diagnose, 7 propose across attempts). `gemma-4-26b-a4b-it` was configured for `explain` but **not called**. `deepseek-v4.1-flash-1017` was not called in Phase 4 (Stage D skipped). No Qwen model was configured or called.
- **Live integrated run result:** Stage A failed the mandatory degraded-rate gate on both attempts; live execution stopped; Stages B/C/D and Stage E not run. Offline deterministic `tempo_rules` passed.
- **Cost/caps:** $0.010448 reported spend against Stage A cap 2 and campaign ceiling 47; 500-credit reserve untouched; last verified balance 1,499.918025 before attempt 2.
- **Safeguards verified offline/online:** explicit inference-mode gate (default rules_only; model_assisted requires provider+credential), bounded timeout 45 s and retries 1, schema validation with one repair retry, single-request output ceiling, circuit breaker over consecutive response/transport failures, evidence verification/quote grounding, deterministic W2 constraint enforcement, consent/boundary checks and fail-closed degradation. 25 provider tests, 37 qualification tests, and the full qualification backend suite pass (exit 0); ruff clean on changed files.
- **Known limitations disclosed:** W8 eval-driver LLM wiring defect (fixed on `wp/w7-qual` at `2b847c0`, not yet merged to W8 active); W4 null descriptor model warning; W4 does not persist degraded reasons; Gemma extraction hit its 1,200-token ceiling; model reading/proposal outputs were dropped or rejected in most showcase stages; semantic entailment and stakeholder attribution are not fully measured; explanation role not exercised; no held-out, Adaptive Data, training, external communication, push or merge occurred.

---

## 12. Exact reproduction commands

All paths use Git Bash on Windows. Never print or commit `ADAPTION_API_KEY`; the runtime helper reads it from the Windows user environment via `winreg` without echoing it. Runtime outputs/ledger live outside the checkout.

```bash
# 0. Runtime environment helper (no secret stored in file):
#    source .worktrees/w7-qual-runtime/qual_env.sh sets:
#    QUAL_ROOT, QUAL_RUNTIME, DATA_ROOT, OUT_ROOT, QUAL_COMMIT=2b847c0..., PY,
#    ADAPTION_API_KEY (read from HKCU\Environment at runtime), ADI_LLM_PROVIDER=adaption,
#    TEMPO_INFERENCE_MODE=model_assisted, ADAPTION_MODEL_* defaults, timeout 45, retries 1,
#    ADAPTION_USAGE_LEDGER, BALANCE_CREDITS, APPROVAL_A/B/C/D.
RUNTIME="<repo-root>/.worktrees/w7-qual-runtime"
source "$RUNTIME/qual_env.sh"

# 1. Free live preflight (auth/models + free invent estimate; nothing created/charged):
"$PY" "$RUNTIME/preflight_live.py"

# 2. Standalone Stage A preflight (run from $QUAL_ROOT/backend):
cd "$QUAL_ROOT/backend"
PYTHONPATH=. "$PY" -m app.qualification.cli preflight --stage A --method tempo_model_assisted \
  --qual-backend "$QUAL_ROOT/backend" --data-root "$DATA_ROOT" \
  --balance-credits "$BALANCE_CREDITS" --phase-cap 2 --authorize-live \
  --approval-id "$APPROVAL_A" --expect-commit "$QUAL_COMMIT"

# 3. Offline deterministic control at 2b847c0 (zero spend):
env TEMPO_INFERENCE_MODE=rules_only ADI_LLM_PROVIDER=mock PYTHONPATH=. "$PY" \
  -m app.qualification.dev_runner run --stage A --method tempo_rules --dataset showcase \
  --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" --run-id w7_p4_A_tempo_rules_r2 \
  --timeout 120 --bootstrap-samples 2000 --expect-commit "$QUAL_COMMIT"
PYTHONPATH=. "$PY" -m app.qualification.cli gate --stage A --method tempo_rules \
  --report "$OUT_ROOT/w7_p4_A_tempo_rules_r2/report/report.json" \
  --manifest "$OUT_ROOT/w7_p4_A_tempo_rules_r2/w7_run_manifest.json"

# 4. Live Stage A attempt 2 (paid; approval A; cumulative Stage A cap 2):
PYTHONPATH=. "$PY" -m app.qualification.dev_runner run --stage A --method tempo_model_assisted \
  --dataset showcase --data-root "$DATA_ROOT" --out-root "$OUT_ROOT" \
  --run-id w7_p4_A_tempo_model_assisted_r2 --timeout 120 --bootstrap-samples 2000 \
  --expect-commit "$QUAL_COMMIT" --authorize-live --approval-id "$APPROVAL_A" \
  --balance-credits "$BALANCE_CREDITS" --phase-cap 2
SINCE="$(cat "$RUNTIME/session_start_utc.txt")"   # 2026-12-19T06:17:15Z
PYTHONPATH=. "$PY" -m app.qualification.cli gate --stage A --method tempo_model_assisted \
  --report "$OUT_ROOT/w7_p4_A_tempo_model_assisted_r2/report/report.json" \
  --manifest "$OUT_ROOT/w7_p4_A_tempo_model_assisted_r2/w7_run_manifest.json" \
  --ledger "$ADAPTION_USAGE_LEDGER" --ledger-since "$SINCE"
PYTHONPATH=. "$PY" -m app.qualification.cli ledger --ledger "$ADAPTION_USAGE_LEDGER" \
  --cap 2 --since "$SINCE"

# Attempt 1 was the same live command at commit 4c0cedc with run-id
# w7_p4_A_tempo_model_assisted (before the 2b847c0 eval-driver fix).

# 5. Tests and lint (clean env so fixtures do not inherit live inference mode):
env -u TEMPO_INFERENCE_MODE -u ADI_LLM_PROVIDER -u ADAPTION_API_KEY \
  -u ADAPTION_MODEL_EXTRACT -u ADAPTION_MODEL_DIAGNOSE -u ADAPTION_MODEL_PROPOSE \
  -u ADAPTION_MODEL_EXPLAIN -u ADAPTION_USAGE_LEDGER \
  PYTHONPATH=. "$PY" -m pytest -q -p no:cacheprovider
PYTHONPATH=. "$PY" -m ruff check app/integration/eval_driver.py \
  tests/integration/test_inference_modes.py app/providers/adaption.py \
  app/qualification tests/qualification tests/providers
```

**Stop-state verification:** active `.worktrees/w8-integration` remains at `e10cfaf` with only its pre-existing untracked `.handoff/`; active `.worktrees/w7` remains at `d508025`; qualification worktree `.worktrees/w7-qual` is clean on `wp/w7-qual` after the docs commit; no push or merge was performed.
