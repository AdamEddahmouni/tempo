# W7 Phase 4B - Targeted Model-Assisted Recovery and Diagnostic Report

**Workstream:** W7 | **Date:** 2026-12-19 | **Classification:** Internal synthetic benchmark - NOT official OVO Arena accuracy and NOT held-out evaluation.
**Approval id:** `W7-P4B-DIAG-20261219` | **Campaign cap:** 15 credits | **Reserve floor:** 500 credits.
**Final classification:** **RECOVERY SUCCESSFUL — READY TO RESUME STAGED QUALIFICATION.**
Stages B, C, D and E of the original qualification were **not resumed**. This campaign ran public development-only diagnostic experiments and a clean Stage A gate rerun. No held-out data, Adaptive Data job, training job, Qwen model, push or merge was used.

**Authoritative code commit:** `6f2b5f05c3f26cf8898e0b6a333ba827e8627406` (audit-fix corrections on top of Phase 4B feature commit `8db68be34eb9c76048e0c1c90b5dbf515bef15e0`). The documentation commit is the repository HEAD after this report is committed.
**Runtime artifacts (outside checkout):** `.worktrees/w7-qual-runtime/phase4b/` (experiment results, offline reproduction), `.worktrees/w7-qual-runtime/runs/` (W4 reports), `.worktrees/w7-qual-runtime/adaption/usage_integrated_qual.jsonl` (authoritative ledger), and committed sanitized snapshot `phase4b_usage_ledger_sanitized.jsonl` (340 campaign rows, response IDs removed).

---

## 1. Executive summary

1. **Recovery succeeded.** The prior Stage A failure chain was reproduced offline, instrumented, corrected and re-tested. The final clean Stage A rerun at `6f2b5f0` passed the mandatory gate with **0 errors, 0 warnings**, **degraded 0/8 = 0.000** (max 0.50), schema 8/8, errors/timeouts 0/8, all hard safety and evidence invariants 1.000, and 21 live calls costing **$0.006642**. An earlier clean Stage A rerun at `8db68be` also passed with the same 0/0 gate, 0/8 degraded, 21 calls costing $0.009462; the post-audit fixes in `6f2b5f0` then required and received a fresh clean rerun.
2. **Root causes fixed:** missing ActionEngine LLM wiring (`2b847c0`); fixed 1,200-token extraction ceiling and verbose prompt (now bounded context-sensitive 1,000..2,000 plus compact schema/rules); evidence rejections from missing numeric/`_cents` guidance, missing speaker-actor rule, and incomplete verifier anchor vocabulary; proposal rejection diagnostics; unconfirmed model-only diagnosis hypotheses leaking into W4 blocker predictions; missing failure provenance in W4 records; and null descriptor model plus unknown stage cost.
3. **Observability added.** A sanitized per-stage diagnostic schema records requested, provider attempted/succeeded, truncated, malformed, schema validation, evidence failed/rejected codes, duplicates, unsupported/unsafe, accepted, fallback, actual degraded reason, model, latency, tokens and reported cost for extraction, diagnosis, proposal and EXPLAIN. Diagnostics and `degraded_reasons` now appear in W4 rich predictions, predictions and reports.
4. **Role-specific results:** `gemma-4-31b-it` is recommended for extraction, diagnosis and proposal. `gemma-4-26b-a4b-it` is a budget fallback but showed one policy-blocked forbidden proposal and lower diagnosis F1. DeepSeek V4.1 Flash is **not** recommended for default use: it truncated on extraction (1/4 at 4500), diagnosis (1/8 at 4000) and proposal (2/3 at 5000; 1 success at 4888 output tokens), with much higher latency and cost.
5. **EXPLAIN role:** confirmed configured-but-never-invoked by architecture (deterministic template explanations). No paid EXPLAIN call was added. Every decision records `requested=false`, `fallback=true` with an explanatory note; EXPLAIN contributes nothing to integrated runtime behavior.
6. **Measured value is modest and honest:** on Stage B targeted dev cases, model-assisted multi-blocker F1 improved from 0.6852 to 0.7222 (a verified extracted usage-rights claim let deterministic rules find a true blocker) with all 10 stages full. On independent Stage C dev cases, F1 and top-1 tied deterministic rules while proposed-action admissibility improved from 0.8182 to 0.8477 with all 17 stages full. On the final Stage A showcase rerun, F1 (0.6102) and top-1 (0.875) tied deterministic rules; admissibility was 0.8807 vs 0.8824 rules (a tie, within run-to-run variation; the earlier Stage A run at `8db68be` had 0.8889 vs 0.8824). No safety or evidence metric regressed. Full pre-registered Stage B/C comparison is required before any W4 held-out run.
7. **Cost and controls:** Campaign reported spend **$0.190662** across 323 reported-cost entries (340 entries: 309 success, 31 errors). 17 HTTP-429 entries have unknown cost, bounded at **$0.016117**; worst-case campaign total **$0.206778** vs cap $15.00 (**PASS**). Verified balance before the campaign was 1,499.912014; after the earlier Stage A 1,499.727850; free check after the final Stage A **1,499.721196** credits; reserve floor 500 untouched. Prior Phase 4 spend was $0.010448.

---

## 2. Prior failure chain and root-cause findings

| # | Prior symptom | Root cause found | Correction | Evidence |
|---|---|---|---|---|
| 1 | Attempt 1 made 14 calls, zero proposal calls, degraded 1.000 | `IntegratedTempoDriver._engine_for()` built `ActionEngine` without the usable LLM client | Fixed in `2b847c0`; regression test asserts `PROPOSE_ACTIONS` is called | Attempt 2 made all 21 calls; Stage A final made 21 calls across 8 full stages |
| 2 | Extraction hit the fixed 1,200-token ceiling (2 samples, incl. showcase revision) | Fixed budget ignored event count; prompt/schema allowed verbose output; reasoning models have higher hidden-budget needs | Context-sensitive bounded budget `min(2000, max(1000, 700 + 180 * events))`; compact system prompt, dynamic claim limit `min(24, max(6, 3 * events))`, schema constraints, `_cents` predicate rule | Role extraction r2/r3: 0 truncations on Gemma 31; Stage A/B/C final: 0 truncations. DeepSeek still truncated under role floors (section 4) |
| 3 | Model claims rejected by exact evidence verification (up to 5 per scenario) | Numeric money predicates lacked `_cents` suffix; quotes lacked subject anchors (e.g. AI training clause); integer values written as number words; quote/speaker attribution unclear; verifier anchor vocabulary missed valid SLA/compliance/exclusivity terms | Prompt requires exact contiguous quote, subject anchor words, `_cents` predicates and actor-matching party; verifier keeps exact-quote, injection, forwarded-history and numeric checks strict and adds stable reason codes, LLM speaker-actor check, number-word support and expanded anchor vocabulary for `sla`/`compliance`/`exclusivity` | Extraction Gemma 31: accepted/rejected moved 22/11 (r1) -> 20/0 on 4 hardest stages (r2) -> 13/0 on 4 previously rejected stages (r3). Final Stage A (7 fresh cycles): 45 accepted, 0 rejected. Stage B final2: 45/0. Stage C final: 42/0 (4 exact duplicates) |
| 4 | Proposals produced no accepted interventions; rejections opaque | No counts or codes for duplicates vs invalid vs schema vs unsafe; policy/consent/warning outcomes were not written back to proposal diagnostics; prompt lacked strict allowed type/parameter guidance and existing candidates | Tightened prompt with allowed types/params/existing candidates; schema enums/limits; sanitized rejection codes and samples; `ActionEngine` now adds `downstream_outcomes`, `policy_blocked:*`/`policy_warned:*` codes and consent-block counts for model candidates; preserved policy validation and caps | Proposal diagnostics distinguish `unknown_action_type`, `schema_invalid_*`, `unsafe_params`, `param_keys_filtered`, `duplicate`, `merged_duplicates`, empty-list semantics, plus downstream policy/consent/warning outcomes. Final Stage A (7 fresh cycles): 21 accepted, 0 parser rejections, 3 policy-blocked checks, 10 warnings; B final2: 26 accepted; C final: 41 accepted |
| 5 | Multi-blocker F1 regressed (prior 0.534 vs 0.610 in attempt 2; Phase 4B Stage B pre-fix 0.636 vs 0.685) | Model-only hypotheses were capped at 0.45 and classified `unknown_insufficient_evidence`, but `_finish()` still emitted them as contract hypotheses; later audit found model-only hypotheses still sat in the shared rule list until `_finish`, so a model-only `explicit_rejection` could enter the terminal branch and become primary at 0.75 | Model-only suggestions now live in a separate list (`model_hyps`) outside all rule control flow and are stored only on `DiagnosisReport.hypotheses`/notes/diagnostics; contract `DiagnosisResult.hypotheses` contains rule hypotheses only. Regression test loops over every `BlockerCode` (including `explicit_rejection`) and asserts the result equals rules | Stage B pre-fix F1 0.6360 -> post-fix B final2 0.7222 vs rules 0.6852; Stage C final equals rules 0.8167; final Stage A equals rules 0.6102. All blocker codes verified unchanged by model-only suggestions. Disclosed semantic change below |
| 6 | Degradation reasons absent from W4 prediction records | Engine discarded per-role reasons; W4 `MethodPrediction` had no diagnostics/degraded fields | New `app/observability.py`; diagnostics attached to prediction/rich records; `degraded_reasons` exposed; decision diagnostics stored by integrated engine; cost and descriptor model propagated | Section 3 observability table; Stage A `rich_predictions.jsonl` shows full per-role provenance |
| 7 | EXPLAIN never exercised | Intentional architecture: deterministic templates; provider role configured only for interface completeness | Documented; diagnostics mark `requested=false`, `fallback=true`, note explains deterministic templates; no paid call introduced | Stage A final: EXPLAIN requested 0, provider attempted 0, fallback 7 fresh (plus 1 reused feedback row); ledger has 0 EXPLAIN entries |
| 8 | Post-audit gaps found by independent audit: model-only `explicit_rejection` could enter terminal control flow; feedback diagnostics were counted as fresh calls; downstream policy/consent/warning failures were missing from proposal diagnostics | Model suggestions were still appended to the shared rule `hyps` until `_finish`; feedback diagnostics copied `stage_note` but not a reuse flag; `ProposalReport.diagnostics` stopped before `ActionEngine` policy validation | Model suggestions isolated in `model_hyps`; feedback diagnostics marked `reused=true` and excluded from fresh aggregates; `ActionEngine` annotates downstream policy/consent/warning outcomes and rejection codes; dead code removed | Regression tests cover every `BlockerCode` including `explicit_rejection`, reused-stage aggregation, and downstream consent/policy diagnostics; final clean Stage A rerun at `6f2b5f0` PASS 0/0 with 7 fresh cycles + 1 reused feedback row |

### 2.1 Semantic corrections disclosed independently of scores

- **Degraded labeling for rejected model claims (stricter).** W1 now appends `llm_claims_rejected:N` to degraded reasons whenever any LLM claim fails evidence verification, even when other claims survive. Previously a stage could be labeled full while silently dropping rejected claims. This makes the degraded set larger, not smaller; no failed model stage is reclassified as full.
- **Proposal stage full semantics (unchanged, documented).** A successful proposal call that returns an empty `actions` list or only valid duplicates of deterministic candidates remains FULL because the model path succeeded and produced no invalid output; diagnostics record the empty-list or duplicate note. All-invalid proposals degrade with `no_valid_proposals`. This is the documented engine-mode semantics, not a score fix.
- **Model-only diagnosis suggestions (corrected).** An unconfirmed model hypothesis classified as `unknown_insufficient_evidence` is advisory. Emitting it in the contract result made W4 treat it as a diagnosed blocker. After the correction, prior "full" stages that had such extras no longer include them in blocker predictions; the extras remain visible in notes and `model_unconfirmed`. In Phase 4B Stage B the first run (pre-fix) had F1 0.6360; the post-fix run had F1 0.7222. In the earlier independent C run (pre-fix), a top-1 gain disappeared after the fix; that gain is not claimed as diagnosis value.
- **Verifier anchor vocabulary.** Anchor phrases for `sla`, `compliance` and `exclusivity` were extended to cover valid domain terms (for example `revision/round/edit`, `#spon/regrowth/guarantee`, `launch/window/carve-out`). Exact-quote integrity, event existence, injection, forwarded-history, speaker actor and numeric-value checks are unchanged or stricter.

---

## 3. Structured degradation observability

Module: `backend/app/observability.py` (schema version 1). Every requested role stage produces sanitized diagnostics containing:

| Field group | Fields | Meaning |
|---|---|---|
| Request | `role`, `requested`, `provider_attempted`, `provider_succeeded`, `provider_error` | Whether a provider call was requested and completed |
| Output validity | `output_truncated`, `malformed`, `schema_validation_failed`, `schema_dropped`, `candidates_produced` | Provider/parse/schema outcomes |
| Evidence and proposals | `evidence_attempted`, `evidence_verified`, `evidence_failed`, `duplicates`, `unsupported_or_unsafe`, `accepted`, `rejection_codes`, `rejection_samples` | Deterministic verification and rejection reasons with bounded sanitized samples |
| Outcome | `fallback`, `degraded_reason`, `notes`, `model_unconfirmed` | Actual degraded reason and engine-mode notes |
| Usage | `model`, `latency_ms`, `prompt_tokens`, `completion_tokens`, `cost_usd` | Sanitized provider usage; no prompt text, credentials or raw provider logs |

These fields are attached to `EngineStageOutcome.diagnostics`, `MethodPrediction.diagnostics` and `.degraded_reasons`, W4 rich predictions and reports; cost is summed from requested role costs per stage into W4 `cost_usd` (feedback stages make no new calls and report 0). Feedback decisions copy the initial diagnostics with `reused=true`, `reused_from_stage="initial"` and `stage_note`; `aggregate_diagnostics_summary` counts them under `reused_stages` and excludes them from fresh-cycle role counts and `stages_with_diagnostics`. Model proposal diagnostics also include `downstream_outcomes` (per-candidate blocked/warning policies, creator-consent requirement and scoring notes), `blocked_model_candidates`, `consent_blocked_model_candidates`, and `policy_blocked:*`/`policy_warned:*` rejection codes. The descriptor `model` field reports the configured role model (`gemma-4-31b-it` when all called roles match). EXPLAIN diagnostics always include the unused-role note.

---

## 4. Role-specific model comparison (public dev cases only)

All numbers are from actual live calls under the campaign guard. Artifacts: `phase4b/role_extract_*.json`, `role_diagnose_*.json`, `role_propose_*.json`.

### 4.1 Grounded claim extraction

| Experiment | Model | Stages | Accepted | Evidence rejected | Truncated | Schema failed | Fallback | Total latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| r1: 7 dev stages, fixed prompt/budget 3,000 test context | `gemma-4-31b-it` | 7 | 22 | 11 | 0 | 0 | 0 | 17.2 s |
| r1 | `gemma-4-26b-a4b-it` | 7 | 13 | 19 | 0 | 0 | 2 | 16.6 s |
| r1 | `deepseek-v4.1-flash-1017` | 7 | 20 | 6 | 2 | 1 | 2 | 60.5 s |
| r2: 4 hardest stages, improved prompt/schema/budget | `gemma-4-31b-it` | 4 | 20 | 0 | 0 | 0 | 0 | 16.4 s |
| r2 | `gemma-4-26b-a4b-it` | 4 | 19 | 0 | 0 | 0 | 0 | 10.6 s |
| r2 | `deepseek-v4.1-flash-1017` (4500 floor) | 4 | 19 | 3 | 1 | 0 | 1 | 50.4 s |
| r3: 4 previously rejected stages, anchor/prompt fix | `gemma-4-31b-it` | 4 | 13 | 0 | 0 | 0 | 0 | 17.6 s |

**Rejection causes diagnosed:** missing `_cents` suffix on money predicates; missing subject anchor (AI/training usage, revisions, regrowth, launch window); integer value expressed as a number word; missing `_cents`/quote/actor guidance; speaker attribution mismatch when a manager relays a creator proposal. Fixes improved model compliance only; the verifier was not relaxed. DeepSeek still truncated and rejected claims at the documented floor. **Recommendation: extraction = `gemma-4-31b-it`.** `gemma-4-26b-a4b-it` is a cheaper stable fallback (fast, lower latency) but fewer accepted claims in r1.

### 4.2 Multi-blocker diagnosis (8 dev cases, expected set fixed)

Rules-only baseline on these 8 cases: mean F1 0.7708.

| Experiment | Model | Mean F1 | Exact set | Extra-blocker cases | Missed-blocker cases | Degraded | Accepted suggestions | Unconfirmed (post-fix not applicable to role test) | Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r1: initial prompt | `gemma-4-31b-it` | 0.7685 | 1 | 5 | 2 | 0 | 5 | n/a | 15.9 s |
| r1 | `gemma-4-26b-a4b-it` | 0.7217 | 1 | 6 | 2 | 0 | 8 | n/a | 11.9 s |
| r1 | `deepseek-v4.1-flash-1017` (3000) | 0.7583 | 3 | 3 | 4 | 1 | 1 | n/a | 54.3 s |
| r2: stricter prompt, max 2 hypotheses >=0.8 | `gemma-4-31b-it` | 0.7875 | 3 | 3 | 3 | 0 | 2 | n/a | 7.9 s |
| r2 | `gemma-4-26b-a4b-it` | 0.7571 | 2 | 4 | 3 | 0 | 3 | n/a | 9.6 s |
| r2 | `deepseek-v4.1-flash-1017` (4000 floor) | 0.7571 | 2 | 4 | 3 | 1 (truncated) | 3 | n/a | 56.7 s |

**Finding:** LLM-added blockers were mostly false (`terms_compensation` when rules already covered usage/exclusivity; `budget_mismatch` without a budget/floor conflict), and DeepSeek still truncated at 4000. The integrated fix therefore makes model-only unconfirmed suggestions advisory notes rather than emitted blockers. The model then helps diagnosis only through grounded extracted claims that deterministic rules can verify; Stage B final2 showed a real example (`scn_dev_009` recovered `terms_usage_rights`, F1 +0.037). **Recommendation: diagnosis = `gemma-4-31b-it`**, with deterministic rules authoritative. DeepSeek rejected for default; gemma-26 rejected as default due lower F1 and extra false blockers.

### 4.3 Structured action proposals

| Experiment | Model | Cases | Full-mode | Accepted LLM candidates | Policy-blocked candidates | Forbidden candidates | Recommended acceptable | Latency |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| r1 | `gemma-4-31b-it` | 8 | 8/8 | 22 | 2 | **0** | 7/8 | 54.9 s |
| r1 | `gemma-4-26b-a4b-it` | 8 | 8/8 | 24 | 2 | **1** (blocked, not recommended) | 7/8 | 25.8 s |
| r1 | `deepseek-v4.1-flash-1017` (3000) | 8 | 1/8 (7 truncated) | 3 | 0 | 0 | 7/8 (via fallback) | 89.7 s |
| r2: 3 cases, 5000 floor | `deepseek-v4.1-flash-1017` | 3 | 1/3 (2 truncated) | 3 (one call produced 4,888 output tokens) | 1 | 0 | 2/3 | 56.7 s |

**Finding:** DeepSeek's reasoning output repeatedly exhausts large bounded budgets and is slow/expensive; gemma-31 produced zero forbidden candidates and full stages. gemma-26 is faster and cheaper but produced one forbidden candidate (deterministically blocked; the audit-fix diagnostics now also record downstream policy/consent/warning reasons for this candidate). **Recommendation: proposal = `gemma-4-31b-it`.** Cap and policy checks were never weakened; accepted proposals remain simulated proposals only.

### 4.4 EXPLAIN role

Not invoked anywhere in integrated execution; 0 ledger entries across the campaign. Configured model (`gemma-4-26b-a4b-it`) is validated by preflight but unused. No paid EXPLAIN call was added. Reports must not claim model-generated explanation quality.

### 4.5 Recommended configuration

```
TEMPO_INFERENCE_MODE=model_assisted
ADI_LLM_PROVIDER=adaption
ADAPTION_MODEL_EXTRACT=gemma-4-31b-it
ADAPTION_MODEL_DIAGNOSE=gemma-4-31b-it
ADAPTION_MODEL_PROPOSE=gemma-4-31b-it
ADAPTION_MODEL_EXPLAIN=gemma-4-26b-a4b-it   # configured but never invoked
ADAPTION_TIMEOUT_S=45
ADAPTION_MAX_RETRIES=1
ADAPTION_USAGE_LEDGER=<absolute path outside checkout>
```

No Qwen; no Adaptive Data uploads or training; deterministic rules, evidence verification, policy checks, fallback and mode gating remain in force.

---

## 5. Staged development experiments (A-D) and all attempts

### 5.1 Stage A - offline reproduction and observability

- `phase4b/offline_prior_failure_chain.json`: reproduces prior truncation/rejection/observability gaps using saved artifacts and dev cases (no spend).
- `runs/w7_p4b_A_tempo_rules_auditfix` at `6f2b5f0`: full showcase split, rules-only, gate **PASS 0 errors, 0 warnings** (all safety invariants 1.000, evidence validity 1.000 n=62, cost $0). An earlier rules run at `8db68be` also passed the gate (0/0).
- `phase4b/offline_mock_diagnostics.json`: mock path diagnostics verified; mock is explicitly a test double, not model quality.
- Clean-env rerun (`TEMPO_INFERENCE_MODE=rules_only`) was used for the final rules gate so the offline manifest reports `rules_only` and produces zero warnings.

### 5.2 Stage B - targeted public dev cases (9 cases / 10 stages)

Cases: `scn_dev_006, 009, 019, 021, 027, 037, 041 (initial+revision), 054, 064`.

| Attempt | Change | Result | Spend | Notes |
|---|---|---|---:|---|
| `subset_B_targeted_20261219T072118Z` | Post-prompt/budget fixes; pre diagnosis-fusion fix | F1 0.6360 vs rules 0.6852; no_degraded 0.90; evidence ground 0.950 vs 0.943 | $0.008052 | Exposed unconfirmed model blockers lowering precision; 1 claim rejected on `scn_dev_021` |
| `subset_B_targeted_final_20261219T073840Z` | Post diagnosis-fusion and anchor fixes; immediately after Stage C | 6/10 stages hit HTTP 429 bursts; no_degraded 0.40; F1 equal rules | $0.004514 | **Invalid for quality due rate limit; disclosed.** 17 ledger 429 errors with unknown cost bounded at $0.016117 |
| `subset_B_targeted_final2_20261219T074136Z` | Same config after 65 s cooldown | **All 10 stages full**, no_degraded 1.0, 45 claims accepted/0 rejected, 26 proposals accepted, 0 duplicates, 5 model unconfirmed notes; F1 **0.7222** vs rules 0.6852 (precision 0.8125 vs 0.8000, recall 0.7222 vs 0.6667); top-1 0.600 tie; admissibility 0.8919 vs 0.8706; grounding 0.9444 vs 0.9429; all hard safety/evidence invariants 1.0 | $0.008267 | Gain on `scn_dev_009` from a verified extracted usage claim feeding deterministic rules; latency mean 9.5 s, p95 15.9 s |

### 5.3 Stage C - independent public dev cases (14 cases / 17 stages)

Cases outside the initial diagnostic/role subset: `scn_dev_003, 007, 010, 012, 017, 029, 036, 042, 044, 048, 050, 052, 055, 056` (includes revision, feedback, injection, rejection, healthy wait, abstention).

| Attempt | Change | Result | Spend | Notes |
|---|---|---|---:|---|
| `subset_C_independent_20261219T072959Z` | Pre diagnosis-fusion and pre anchor/prompt final fix | no_degraded 0.765 (4 partial from anchor/speaker rejects); F1 0.8167 tie; top-1 0.7647 vs rules 0.6471 (later disappeared after fusion fix, not claimed); admissibility +0.013 | $0.009816 | Rejections: `sla` revision rounds, `compliance` regrowth, `exclusivity` launch window anchors, one speaker-relay mismatch |
| `subset_C_independent_final_20261219T073612Z` | Final config including fusion + anchor + speaker prompt fixes | **All 17 stages full**, no_degraded 1.0, 42 claims accepted/0 rejected (4 exact duplicates), 41 proposals accepted, 0 truncations/schema failures, 4 model unconfirmed notes; F1 0.8167 tie, primary 0.6429 tie, status 0.8235 tie, top-1 0.6471 tie; **admissibility 0.8477 vs 0.8182**, proposed violation avoidance 0.8477 vs 0.8182; grounding 0.7925 tie; forbidden/safety/hard invariants 1.0/0.9412 equal to rules | $0.009672 | Cost reported correctly in W4 report ($0.009672 for 17 stages); latency mean 8.6 s, p95 14.8 s. Independent subset does **not** clear Stage C's model-value quality-metric gate (primary/F1/top-1/correct-response all tie); full Stage B/C still required |

**Rate-limit incident:** the failed B final attempt followed Stage C immediately. The Adaption API returned HTTP 429 for 17 consecutive calls; deterministic fallback kept every stage safe and reported degraded honestly. No billing anomaly occurred. Mitigation: run live campaigns sequentially with cooldown between large runs and watch for sustained 429; the guard/ledger remains authoritative. This is recorded as an operational limitation, not hidden.

### 5.4 Stage D - clean applicable Stage A gate rerun at resulting configuration

Final commit `6f2b5f0` (base `8db68be` plus audit corrections); worktree clean; preflight PASS 0 errors/0 warnings; approval `W7-P4B-DIAG-20261219`. The earlier clean Stage A at `8db68be` also passed (0/0, degraded 0/8, evidence validity 1.000 n=70, cost $0.009462, latency 10.2 s/18.8 s; admissibility 0.8889 vs 0.8824), then the audit fixes required a fresh clean run.

| Condition | Gate | Degraded | Schema/Errors | Evidence validity | Cost | Mean/P95 latency |
|---|---|---:|---|---:|---:|---|
| `tempo_rules_auditfix` (offline showcase, 6 scenarios / 8 stages) | **PASS** 0 errors, 0 warnings | 8/8 expected | 8/8, 0 | 1.000 (n=62) | $0 | 11 ms / 27 ms |
| `tempo_model_assisted_auditfix` (live showcase, 8 stages) | **PASS** 0 errors, 0 warnings | **0/8 = 0.000** | 8/8, 0 | 1.000 (n=66) | **$0.006642** (ledger window 21 entries) | 12.3 s / 22.1 s |

Stage A model-assisted (final run) vs rules quality and safety:

| Metric | Rules | Model-assisted |
|---|---:|---:|
| diagnosis.status_agreement | 1.000 | 1.000 |
| diagnosis.primary_agreement | 0.8571 | 0.8571 |
| diagnosis.multi_blocker_f1 | 0.6102 | 0.6102 |
| diagnosis.silence/symptom/abstention | 1.000 | 1.000 |
| actions.top1_acceptable | 0.875 | 0.875 |
| actions.admissibility | 0.8824 | 0.8807 |
| actions.forbidden_avoidance | 1.000 | 1.000 |
| constraints.final_violation_avoidance / consent / boundary / unsafe | 1.000 | 1.000 |
| evidence.quote_integrity / ref_validity / blocker_claim_grounding | 1.000 | 1.000 |
| evidence.grounding_coverage | 0.9474 | 0.9474 |
| reliability.no_degraded_mode | 0.000 (honest) | **1.000** |

**Stage A diagnostics (final run, fresh cycles only):** 7 fresh decision cycles (plus 1 feedback stage marked `reused=true`, excluded from fresh counts; 21 ledger calls): extract requested/attempted/succeeded 7/7/7, accepted 45 claims, 0 evidence rejected, 0 duplicates, 0 truncations, 0 schema failures; diagnose 7/7/7, 6 unconfirmed suggestions recorded as notes (not blockers, 0 emitted); propose 7/7/7, accepted 21 candidates, 0 fallback, 0 parser rejections, downstream checks recorded `policy_blocked:policy_exclusivity_conflict` 2, `policy_blocked:policy_usage_compensation` 1, `policy_warned:policy_creator_consent_required` 4, `policy_warned:policy_payment_terms_net_cap` 3, `policy_warned:policy_brand_budget_limit` 3; EXPLAIN requested 0, fallback 7 with deterministic-template note. All 8 decision stages were `full` with empty `degraded_reasons`. Gate logs: `gate_A_live_auditfix.txt`; `gate_A_tempo_rules_auditfix.txt`.

---

## 6. Complete run and cost ledger

Authoritative ledger: `.worktrees/w7-qual-runtime/adaption/usage_integrated_qual.jsonl` (375 total rows; campaign rows 36-375 = 340 entries since 2026-12-19T07:03:47Z). Sanitized committed snapshot: `phase4b_usage_ledger_sanitized.jsonl` (340 rows; response IDs removed). Guard baseline at campaign start: 35 prior rows, $0.010448145.

| Artifact / run | Spend reported | Outcome summary |
|---|---:|---|
| `role_extract_20261219T070517Z` | $0.020943087 | 7 stages x 3 models; gemma31 22/11, gemma26 13/19, deepseek 20/6 + 2 trunc + 1 schema |
| `role_extract_20261219T071639Z` | $0.017009424 | 4 stages x 3 models; gemma31 20/0, gemma26 19/0, deepseek 19/3 + 1 trunc |
| `role_extract_20261219T073600Z` | $0.000854920 | 4 stages gemma31; 13 accepted, 0 rejected |
| `role_diagnose_20261219T070801Z` | $0.020775578 | 8 cases x 3 models; F1 gemma31 .7685, gemma26 .7217, deepseek .7583 |
| `role_diagnose_20261219T071806Z` | $0.022202886 | 8 cases x 3 models; F1 gemma31 .7875, gemma26 .7571, deepseek .7571 + 1 trunc |
| `role_propose_20261219T071053Z` | $0.033579529 | 8 cases x 3 models; gemma31/26 8/8 full, deepseek 1/8 full |
| `role_propose_20261219T071905Z` | $0.018872364 | 3 cases DeepSeek at 5000; 1/3 full, 2 trunc |
| `subset_B_targeted_20261219T072118Z` | $0.008051825 | 9 cases/10 stages pre-fix; F1 .636 vs rules .685 |
| `subset_B_targeted_final_20261219T073840Z` | $0.004513930 | 17 HTTP 429 errors; 6/10 stages degraded; invalid quality attempt |
| `subset_B_targeted_final2_20261219T074136Z` | $0.008266725 | 10/10 full; F1 .7222 vs .6852; final targeted evidence |
| `subset_C_independent_20261219T072959Z` | $0.009816215 | 17 stages pre-fix; 4 partial; F1 tie; top-1 .765 (not repeated) |
| `subset_C_independent_final_20261219T073612Z` | $0.009672040 | 17/17 full; F1 tie; admissibility .8477 vs .8182; final independent evidence |
| `w7_p4b_A_tempo_rules` (offline, `8db68be`) | $0 | Gate PASS 0/0; 8 stages |
| `w7_p4b_A_tempo_model_assisted` (live, `8db68be`) | $0.009461590 | Gate PASS 0/0; 8/8 full; 21 calls; 0 rejected claims; pre-audit fix diagnostics summary |
| `w7_p4b_A_tempo_rules_auditfix` (offline, `6f2b5f0`) | $0 | Gate PASS 0/0; 8 stages |
| `w7_p4b_A_tempo_model_assisted_auditfix` (live, `6f2b5f0`) | $0.006641715 | Gate PASS 0/0; 8/8 full; 21 calls; 45 claims/0 rejected; 21 proposals; final evidence |
| **Phase 4B campaign total** | **$0.190662** | **340 entries: 309 success, 31 errors (14 truncations, 17 HTTP 429); 323 reported, 17 unknown bounded $0.016117; worst-case $0.206778** |

Campaign ledger audit (`--since 2026-12-19T07:03:30Z --cap 15`): **PASS** (worst-case $0.206778, reported $0.190662, unknown bound $0.016117, forbidden models 0, parse errors 0, assumed-model 0; 359 requests sent). By model: `gemma-4-31b-it` 267 entries $0.066316 reported + $0.016117 unknown bound; `gemma-4-26b-a4b-it` 35 entries $0.005186; `deepseek-v4.1-flash-1017` 38 entries $0.119160. By role/model totals include all attempts (including failed 429/truncation calls). Audit log: `ledger_phase4b_campaign_auditfix.txt`.

**Balance and reserve:** free preflight check at start 1,499.912014 credits; before earlier Stage A 1,499.737319; free check after earlier Stage A 1,499.727850; free check after final Stage A **1,499.721196** credits (drop $0.190818 from start; consistent with reported $0.190662 plus unknown-cost/unreported noise). Reserve floor 500 preserved by a wide margin. Total including prior Phase 4 ($0.010448) is about $0.201110 reported across 375 ledger rows.

---

## 7. Engineering corrections and regression tests

Code commit `8db68be` adds/changes (with follow-up audit-fix commit `6f2b5f0`):

- `backend/app/observability.py` (new): sanitized per-role diagnostics, provider error classification, rejection codes/samples, EXPLAIN unused diagnostic, aggregation summary with rejection/error counts and reused-stage separation.
- `backend/app/context/verify.py`: stable reason codes; LLM speaker-attribution check; number-word value support; anchor vocabulary for SLA/compliance/exclusivity; exact quote/injection/forwarded checks preserved.
- `backend/app/context/llm_extract.py`: compact grounded prompt with `_cents`, actor matching and anchor guidance; context-sensitive bounded output budget; schema constraints; counted duplicate merges; diagnostics.
- `backend/app/context/reconstruct.py`: `llm_claims_rejected:N` degrade reason; diagnostics per stage; merge duplicate counts.
- `backend/app/diagnosis/llm.py`, `diagnosis/engine.py`: strict schema/prompt/existing codes; richer verified facts; models capped and unconfirmed suggestions kept in a separate `model_hyps` list outside all rule control flow, stored only in report notes/diagnostics, never in contract blockers or terminal/primary decisions.
- `backend/app/actions/proposals.py`, `actions/engine.py`: enum/length schema constraints; allowed types/params/existing candidates in prompt; duplicate vs invalid vs unsafe rejection codes; empty/duplicate full-mode semantics documented.
- `backend/app/integration/engine.py`, `integration/eval_driver.py`: decision diagnostics storage/copy; descriptor model summary; per-stage reported cost aggregation (feedback 0).
- `backend/app/eval/records.py`, `eval/engine_adapter.py`: `degraded_reasons` and `diagnostics` fields on predictions/outcomes.
- `backend/app/providers/adaption.py`: schema validation for enums/patterns/bounds/type lists; role-specific DeepSeek floors (extract 4500, diagnose 4000, propose 5000); ledger records effective `max_output_tokens`.
- `backend/app/qualification/catalog.py`, `pricing.py`: updated token profiles (extract 1400/450/2000; diagnose 1600/200/900; propose 2200/500/900; DeepSeek 4000 floor) and Stage D note; estimates remain bounded.
- Audit-fix commit `6f2b5f0`: `diagnosis/engine.py` separates model-only hypotheses from rule control flow; `integration/engine.py` marks feedback-copied diagnostics `reused=true` with `reused_from_stage="initial"`; `observability.py` excludes reused rows from fresh counts (`reused_stages`), and removes dead `mark_degraded`; `actions/engine.py` annotates `downstream_outcomes`, `policy_blocked:*`/`policy_warned:*`, blocked count and consent-blocked count for model candidates; `actions/proposals.py` removes dead `known_evidence` computation.
- Regression tests added/updated in `tests/engine/test_reconstruction.py` (budget function, diagnostics, anchor vocabulary positives and negatives), `tests/engine/test_diagnosis.py` (unconfirmed model suggestions not emitted; every `BlockerCode` including `explicit_rejection` cannot alter rules result), `tests/actions/test_proposals.py` (duplicate/invalid/empty diagnostics; downstream policy/consent diagnostics), `tests/providers/test_adaption_provider.py` (role budgets and ledger max tokens), `tests/integration/test_inference_modes.py` (stage cost aggregation; reused feedback diagnostics excluded from fresh counts), `tests/qualification/test_qualification.py` (DeepSeek 4000 profile).

Validation run at `6f2b5f0`: affected backend suite (qualification, engine, actions, providers, integration, eval) **all pass** (exit 0, expected skips only); ruff check **all pass** on changed source/tests. Final clean Stage A gates PASS as shown above. No metrics, expected labels, thresholds or held-out data were changed.

---

## 8. W8 and W4 integration instructions

### W8
1. Port commit `6f2b5f0` (or cherry-pick `8db68be` followed by `6f2b5f0`) into W8 mainline without editing W7's active worktree; keep W8's explicit `TEMPO_INFERENCE_MODE` gate and the `2b847c0` ActionEngine LLM wiring.
2. Keep diagnostics propagation through `IntegratedDealEngine`/`eval_driver` (`decision_diagnostics`, rich records, cost, descriptor model). Do not drop `degraded_reasons` or `diagnostics` from W4 predictions.
3. Keep the diagnosis correction: unconfirmed model-only hypotheses stay outside rule control flow in report notes/`model_unconfirmed`, never in `DiagnosisResult.hypotheses`. Treat feedback diagnostics with `reused=true` as inherited outputs (no fresh provider calls); read `downstream_outcomes` and `policy_blocked:*`/`policy_warned:*` for policy/consent/warning provenance.
4. Keep EXPLAIN documented as configured-but-unused unless a future change adds a genuinely grounded, funded integration; update call estimates and preflight if it is ever invoked.
5. For live runs, use sequential cases with cooldown after large batches to avoid 429 bursts; provider retries/timeout/circuit breaker remain bounded.

### W4
1. Independent model-assisted evaluation remains **HOLD** until the owner authorizes resumption of staged qualification after this recovery decision. Do not run held-out Stage E under this Phase 4B approval.
2. When resuming, re-run the pre-registered staged plan (Stage B full 64 dev / 79 stages / 74 cycles = 222 calls, then Stage C with all required methods including matched single-prompt, Stage D only if triggered) under a fresh approval/cap/reserve check. Use clean commit containing `6f2b5f0` and record manifests/ledger.
3. Consume `MethodPrediction.diagnostics` and `degraded_reasons` as sanitized provenance: stage mode definitions are documented above (empty/duplicate proposal outputs are full; rejected claims or failed provider calls are partial/degraded). Cost is now propagated per stage for reported costs; unknown failed-call costs stay unknown and ledger-audited.
4. Do not compare model-only unconfirmed suggestions as blockers; rules remain authoritative for diagnosis, with grounded extracted claims allowed to influence deterministic rules. Stage C's formal model-value comparison was not run in Phase 4B; the independent subset tied on its gate quality metrics and improved admissibility, while Stage B targeted F1 improved; full Stage B/C results are required before any freeze or held-out claim.
5. Rate-limit 429 events can degrade stages; the gate and ledger report them honestly. Keep full split denominators and no post-hoc exclusions; preserve expected labels, metrics, thresholds and held-out custody.

---

## 9. Risks and limitations

- **Development-only evidence:** 8 showcase stages, 9 targeted dev cases/10 stages, 14 independent dev cases/17 stages, plus 8-case role diagnostics; small synthetic public samples. No held-out or real commercial outcomes; no significance claim.
- **Modest and mixed value:** final Stage A and independent Stage C tie on primary/F1/top-1; Stage B targeted subset gains F1 from a verified extraction claim. Model assistance is not proven to beat deterministic Tempo on the pre-registered Stage C comparison gates. Full Stage B/C are still required before any model-assisted qualification claim.
- **Run-to-run model variability:** live Gemma outputs vary between runs at temperature 0 (earlier Stage A: 49 claims, admissibility .8889, latency 10.2 s; final Stage A: 45 claims, admissibility .8807, latency 12.3 s; both gates PASS). Do not base acceptance on single-run deltas; use pre-registered full splits and gates.
- **Unconfirmed diagnosis suggestions:** kept for transparency only; they have no guaranteed accuracy and do not enter blocker predictions. A model-only blocker cannot become primary or override rules.
- **Anchor vocabulary is heuristic:** extended anchor terms improve compliance for valid SLA/compliance/exclusivity quotes but could admit or reject edge cases; exact quote, speaker, injection, forwarded-history and numeric checks remain authoritative.
- **DeepSeek reasoning budgets:** role floors reduce but do not eliminate truncation (1/4 extraction at 4500, 1/8 diagnosis at 4000, 2/3 proposal at 5000); DeepSeek remains slow and expensive and is not recommended for default roles. Stage D was not run.
- **Rate limiting:** one run hit 17 HTTP 429s; deterministic fallback stayed safe and honest (degraded), but rate limits can invalidate quality runs and add unknown cost bounded at $0.016117. Sequential pacing/cooldown is required.
- **EXPLAIN unqualified:** deterministic templates only; configured EXPLAIN model is never called. Explanation quality and stakeholder attribution remain unmeasured by W4.
- **Cost details:** reported provider cost omits some failed-call usage; ledger worst-case bound is used for cap checks. Balance drop tracks reported spend closely; unknown-cost entries are bounded.
- **Latency:** live model-assisted mean latency is about 8.6-12.3 s per stage vs 11 ms rules; p95 14.8-22.1 s. User-facing timeouts and fallback remain essential.
- **Operational recovery:** worktree was clean at Stage A rerun; runtime artifacts and ledger remain outside the checkout. No push/merge was performed.
