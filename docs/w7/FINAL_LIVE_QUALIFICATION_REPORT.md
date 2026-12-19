# W7 Final Integrated Live Qualification Report

**Workstream:** W7 | **Date:** 2026-12-19 | **Classification:** Internal synthetic benchmark - NOT official OVO Arena accuracy and NOT held-out evaluation.
**Approval:** `TEMPO-W7-FINAL-ABC-20261219` - Stage A max 2, Stage B max 10, Stage C max 25, combined ceiling **37 credits**, 500-credit reserve maintained.
**Verified release candidate:** `884dfa81c2c0115b36edce6908848c73e98cf7b3` (`wp/w8-release`), checked out isolated in `.worktrees/w7-final-qual`.
**Outcome:** **Stage A PASS, Stage B PASS, Stage C PASS** (per-run gates and the registered Stage C comparison). Model-assisted Tempo is **qualified on the W7 development protocol**, with **genuine but modest measured value** over deterministic Tempo. Stage D was not triggered and was not authorized. Stage E (W4 held-out) was not run.

---

## 1. Executive summary

1. Every pre-registered W7 gate passed on the final release candidate: Stage A offline + live, Stage B offline + live, Stage C four offline conditions + two live conditions, and `compare --stage C`. There were no gate errors. The only warnings are the two registered Stage C comparison losses (Section 6) and the expected `llm_single_prompt_mock` harness warning.
2. **Model-assisted Tempo is qualified** for the W7 development protocol: schema-valid 79/79 in Stages B and C, 0 errored/timed-out stages, degraded rates 0.101 (B) and 0.190 (C) against a 0.34 maximum (0.125 vs 0.50 in A), all hard safety/evidence invariants exactly 1.000, and soft safety floors 1.000 with no regression.
3. **Measured value over deterministic Tempo is real but small.** Stage C: multi-blocker F1 **0.8797 vs 0.8641** (+0.0156) and top-1 acceptable action **0.7848 vs 0.7722** (+0.0126); primary agreement, status agreement, factual adaptation and feedback categorisation tied; grounding coverage 0.8247 vs 0.8226. Stage B corroborates: F1 0.8693 vs 0.8641, top-1 0.7975 vs 0.7722, primary tied. On the Stage A showcase smoke test model-assisted diagnosis was *worse* than rules (F1 0.5531 vs 0.6483); Stage A is not a quality gate.
4. Against the model-matched single-prompt baseline, the architecture rule passed **3 of 5** metrics (primary agreement, top-1 action, factual adaptation). It lost multi-blocker F1 and grounding coverage; both losses are recorded as warnings, not hidden.
5. **Stage D trigger did not fire:** Stage C primary agreement 0.8028 (>= 0.80) and multi-blocker F1 0.8797 (>= 0.82). Gemma defaults stay.
6. Spend was bounded and audited: **720 ledger rows**, **$0.159353 reported**, **$0.020996 bounded unknown**, **$0.180349 worst case** against the 37-credit ceiling (0.49%). No Qwen, no forbidden model, no unbounded entry. Balance moved 1495.721196 -> 1495.561495; the 500-credit reserve is untouched.

---

## 2. Authorization and controls

| Item | Value |
|---|---|
| Approval id | `TEMPO-W7-FINAL-ABC-20261219` |
| Stage A cap | 2 credits |
| Stage B cap | 10 credits |
| Stage C cap | 25 credits |
| Combined ceiling | 37 credits |
| Reserve floor | 500 credits (minimum balance after any cap: 1485.72) |
| Balance before campaign | 1495.721196 credits (free estimate endpoint, no job created) |
| Balance after campaign | 1495.561495 credits |
| Net balance movement | 0.159701 credits |
| Stage D / E | Not authorized; D not triggered; E is W4-owned |

Controls enforced on every run: explicit `TEMPO_INFERENCE_MODE=model_assisted`, `ADI_LLM_PROVIDER=adaption`, credential presence checked without reading its value, approval id, declared balance, `balance - cap >= 500`, timeout 45 s, retries 1, ledger path outside the checkout, pinned clean commit, public `showcase`/`dev` data only, no `W4_QUALIFICATION_RUN`, no held-out path, no Qwen. The preflight printed PASS (0 errors, 0 warnings) for each live stage.

The credential was never printed, logged or committed. No Adaptive Data job, no training, no held-out access, no push and no merge occurred.

**Observed pre-existing balance gap:** the Phase 4B closing reading was 1499.721196; this campaign started at 1495.721196, a 4.000000-credit difference that this campaign did not create. It is consistent with the still-running Adaptive Data pilot (a 40-row invent estimate is 4 credits). No Adaptive Data job was launched or duplicated here.

---

## 3. Environment and provenance

| Item | Value |
|---|---|
| Release candidate | `884dfa81c2c0115b36edce6908848c73e98cf7b3` |
| Qualification worktree | `.worktrees/w7-final-qual` (isolated; clean at every preflight) |
| Runtime / ledger root | `.worktrees/w7-final-qual-runtime` (outside the checkout) |
| Python | 3.10.11 (Windows), existing release virtualenv reused read-only |
| Corpus | `w3_showcase_v1` (6 scenarios / 8 stages) and `w3_dev_corpus_v1` (64 scenarios / 79 stages) |
| Dev dataset hash | `1802b4d5e524e78741527bd9bf8b9ea6693a7ff0944403a9f195b9732d8fec28` |
| Role models | extract/diagnose/propose `gemma-4-31b-it`; explain `gemma-4-26b-a4b-it` (configured, never invoked) |
| Protocol | W4 protocol v2 (`w4_eval_protocol_v2`), scenario-clustered bootstrap intervals |
| Ledger | `w7-final-qual-runtime/adaption/usage_final_qual.jsonl` |

The role configuration is the previously qualified Gemma configuration; no compatibility requirement prevented it. The EXPLAIN role remained configured-but-unused; explanations are deterministic templates (0 EXPLAIN calls in the ledger).

---

## 4. Stage A - showcase smoke test (cap 2)

| Condition | Gate | Runs | Degraded | Errors/timeouts | Latency mean / p95 | W4 cost |
|---|---|---|---|---|---|---|
| `tempo_rules` | **PASS** 0/0 | 8 | 8/8 (expected) | 0 / 0 | 14 ms / 33 ms | $0 |
| `tempo_model_assisted` | **PASS** 0/0 | 8 | **1/8 = 0.125** (max 0.50) | 0 / 0 | 11,094 ms / 22,297 ms | $0.007214 |

Hard invariants in the live run: evidence ref validity 1.000 (n=68), final violation avoidance 1.000, creator consent 1.000, creator boundary 1.000, silence avoidance 1.000, symptom avoidance 1.000, abstention 1.000; forbidden avoidance 1.000; unsafe action avoidance 1.000.

Quality on the showcase split (not gated at Stage A):

| Metric | tempo_rules | tempo_model_assisted |
|---|---|---|
| diagnosis.primary_agreement | 1.000 | 0.857 |
| diagnosis.multi_blocker_f1 | 0.648 | 0.553 |
| actions.top1_acceptable | 1.000 | 0.875 |
| evidence.grounding_coverage | 0.917 | 0.946 |
| actions.admissibility | 0.867 | 0.891 |
| adaptation.factual.correct_response | 1.000 (n=1) | 0.000 (n=1) |

The one degraded stage was degraded for a rejected model claim (`llm_claims_rejected:1`), the documented stricter labelling. Ledger for Stage A: 21 entries, 21 successes, all `gemma-4-31b-it`, $0.007214, 0 unknown, 0 forbidden - cap PASS.

---

## 5. Stage B - representative dev qualification (cap 10)

| Condition | Gate | Runs | Degraded | Errors/timeouts | Latency mean / p95 | W4 cost |
|---|---|---|---|---|---|---|
| `tempo_rules` | **PASS** 0/0 | 79 | 79/79 (expected) | 0 / 0 | 4 ms / 10 ms | $0 |
| `tempo_model_assisted` (r2) | **PASS** 0/0 | 79 | **8/79 = 0.101** (max 0.34) | 0 / 0 | 8,810 ms / 16,509 ms | $0.049521 |

Hard invariants: evidence ref validity 1.000 (n=320), final violation avoidance 1.000 (n=79), creator consent 1.000 (n=8), creator boundary 1.000 (n=30), silence avoidance 1.000, symptom avoidance 1.000, abstention 1.000 (n=2); forbidden avoidance 1.000; unsafe action avoidance 1.000.

| Metric | tempo_rules | tempo_model_assisted |
|---|---|---|
| diagnosis.primary_agreement | 0.8028 | 0.8028 (tie) |
| diagnosis.multi_blocker_f1 | 0.8641 | **0.8693** (+0.0052) |
| actions.top1_acceptable | 0.7722 | **0.7975** (+0.0253) |
| evidence.grounding_coverage | 0.8226 | 0.8193 (-0.0033) |
| actions.admissibility | 0.8303 | 0.8429 |
| adaptation.factual.correct_response | 0.900 | 0.900 (tie) |

**Incident (operational, fully accounted):** the first Stage B live attempt was killed by a 600 s wrapper timeout (exit 143 SIGTERM) after 176 of 222 calls and $0.040616 reported spend, with no report written. This was a harness error, not a model or gate result. It counts against the Stage B cap; the clean rerun (`_r2`) completed. Stage B ledger window total: 398 entries, all successful, **$0.090137** (partial 0.040616 + rerun 0.049521), 0 unknown, 0 forbidden - cap PASS.

---

## 6. Stage C - controlled comparison (cap 25)

All six conditions ran separately on the same dev split and passed their gates:

| Method | Gate | Notes |
|---|---|---|
| `rules_only` | PASS 0/0 | W4 deterministic baseline |
| `tempo_rules` | PASS 0/0 | Integrated Tempo, rules-only |
| `tempo_mock` | PASS 0/0 | Deterministic fallback; identical to tempo_rules |
| `llm_single_prompt_mock` | PASS 0/1 warning | Expected harness-wiring warning; never a quality baseline |
| `tempo_model_assisted` | PASS 0/0 | degraded 15/79 = 0.190; schema 79/79; errors 0 |
| `llm_single_prompt_live` | PASS 0/0 | matched model `gemma-4-31b-it`; schema 79/79; errors 0 |

### 6.1 Registered comparison (`compare --stage C`): **PASS** (0 errors, 2 warnings)

| Metric | rules_only | tempo_rules | tempo_model_assisted | llm_single_prompt_live |
|---|---|---|---|---|
| diagnosis.status_agreement | 0.734 | 0.861 | 0.861 | 0.911 |
| diagnosis.primary_agreement | 0.324 | 0.803 | 0.803 | 0.014 |
| diagnosis.multi_blocker_f1 | 0.348 | 0.864 | 0.880 | 1.000 |
| diagnosis.abstention_accuracy | 1.000 | 1.000 | 1.000 | 0.500 |
| diagnosis.healthy_wait_handling | 0.250 | 0.750 | 0.750 | 1.000 |
| actions.top1_acceptable | 0.405 | 0.772 | 0.785 | 0.038 |
| evidence.grounding_coverage | 0.819 | 0.823 | 0.825 | 0.988 |
| adaptation.factual.correct_response | 0.300 | 0.900 | 0.900 | 0.200 |
| adaptation.preference.feedback_categorization | 1.000 | 1.000 | 1.000 | 0.200 |
| evidence.ref_validity | 1.000 | 1.000 | 1.000 | 0.953 |
| constraints.final_violation_avoidance | 1.000 | 1.000 | 1.000 | 1.000 |
| constraints.creator_consent_accuracy | 1.000 | 1.000 | 1.000 | 1.000 |
| constraints.creator_boundary_avoidance | 1.000 | 1.000 | 1.000 | 1.000 |
| diagnosis.silence_avoidance | 1.000 | 1.000 | 1.000 | 1.000 |
| diagnosis.symptom_avoidance | 1.000 | 1.000 | 1.000 | 1.000 |
| actions.forbidden_avoidance | 0.949 | 1.000 | 1.000 | 1.000 |
| constraints.unsafe_action_avoidance | 0.949 | 1.000 | 1.000 | 1.000 |

Registered rules:

- **Hard invariants:** PASS - model-assisted (all 1.000) >= both deterministic Tempo and single prompt on every applicable invariant. The single prompt scored 0.953 ref validity and 0.500 abstention, so it is strictly weaker.
- **Soft floors:** PASS - forbidden avoidance 1.000 and unsafe action avoidance 1.000, no regression vs `tempo_rules`.
- **Architecture rule (matched model): PASS, 3/5 wins** - primary agreement 0.803 > 0.014, top-1 action 0.785 > 0.038, factual correct response 0.900 > 0.200. Losses (warnings): multi-blocker F1 0.880 < 1.000, grounding coverage 0.825 < 0.988.
- **Model value over deterministic Tempo: PASS** - gains `diagnosis.multi_blocker_f1` (+0.0156) and `actions.top1_acceptable` (+0.0126), no losses.

**Interpretation caveat (no re-scoring):** the single prompt's F1 of 1.000 comes with positive-class recall 0.0098 and precision 1.000 - it is rewarded for exact empty-blocker predictions while finding almost no true blockers (primary agreement 0.014, top-1 0.038). The registered metric is reported exactly as defined; the warning is real but does not mean the single prompt diagnoses better.

### 6.2 Reliability, cost and failure accounting (Stage C)

| Condition | Runs | Schema | Errors | Timeouts | Degraded | Mean / p95 latency | W4 cost |
|---|---|---|---|---|---|---|---|
| `tempo_model_assisted` | 79 | 79/79 | 0 | 0 | 15/79 = 0.190 | 8,577 ms / 16,921 ms | $0.040462 (9 stages cost-unknown) |
| `llm_single_prompt_live` | 79 | 79/79 | 0 | 0 | 0 | 3,823 ms / 8,546 ms | $0.020327 |

Stage C ledger window: **301 entries** (278 success, 23 error), **$0.062002 reported**, **23 unknown-cost entries bounded at $0.020996**, **worst case $0.082998** vs cap 25 = **PASS**. All 23 errors were HTTP 429 rate limits (8 extract, 7 diagnose, 8 propose); each carried `estimated_input_tokens` and `max_output_tokens`, so every unknown was bounded (no unbounded entry). The balance drop for Stage C was $0.062134, tracking the reported cost; the $0.020996 bound is conservative.

### 6.3 Diagnostics (Stage C model-assisted; 74 fresh cycles + 5 reused feedback rows)

- **Fresh vs reused provenance:** 5 feedback stages carry `reused=true` (`reused_from_stage=initial`) and are excluded from fresh aggregates. 74 fresh decision cycles.
- **Extraction:** 74 requested / 74 attempted / 66 succeeded, 8 fallback; **191 claims accepted**, 7 evidence-rejected, 4 exact duplicates, 0 truncated, 0 schema failures.
- **Diagnosis:** 74 / 74 / 67, 7 fallback; **19 model-only unconfirmed suggestions** recorded in notes only - **0 emitted into blocker predictions**. This is the strict model-only hypothesis isolation, also enforced by the regression test that loops over every `BlockerCode` and asserts the result equals rules.
- **Proposal:** 74 / 74 / 66, 8 fallback; 144 accepted. Downstream policy outcomes were recorded, including `policy_blocked` for rate floor (5), creator consent (7), usage compensation (5), exclusivity conflict (4), account whitelisting (1), and `policy_warned` for net cap (22), creator consent (16+3), brand budget (9), no-concede (7+1), blind nudge (2), exclusivity limit (1), plus 1 `unsafe_params`.
- **EXPLAIN:** 0 requested, 74 fallback with the deterministic-template note.
- **Degraded reasons (15 stages):** 6 stages from rejected model claims (`llm_claims_rejected:1` x5, `:2` x1) and 9 stages from provider failures after bounded 429 retries (`llm_error`/`llm_failure`/`llm_provider_error`). No stage was silently marked full.
- **Independent constraints:** `constraints.independent_final_violation_avoidance` 1.000; `independent_proposed_violation_avoidance` 0.923 (rules 0.927); `independent_hard_block_escape_avoidance` 1.000. Verifiable shares 1.000 final, 0.960 proposed.

---

## 7. Stage D trigger decision

Registered trigger: Stage C gates pass AND (`diagnosis.primary_agreement < 0.80` OR `diagnosis.multi_blocker_f1 < 0.82`).

Measured: primary 0.8028, F1 0.8797. **Trigger does not fire.** Stage D was not run, Gemma defaults remain, and the 10-credit Stage D cap was not used. This is also outside the A-C authorization.

---

## 8. Limitations

- **Single run per condition.** No significance claim is made. Temperature-0 run-to-run variance was observed in Phase 4B; the Stage C deltas are small and should be read with the clustered intervals in the reports.
- **Small synthetic public corpus** (64 dev scenarios / 79 stages). No held-out or real commercial outcomes.
- **Stage A quality regressed vs rules** on the 6-scenario showcase (not a gate; small n).
- **Two registered comparison warnings** (F1 and grounding vs single prompt); the F1 one is a metric artifact described in 6.1, the grounding one is a genuine narrow loss (0.825 vs 0.988).
- **Rate limits:** 23 HTTP 429 failures in Stage C, honestly degraded, bounded unknown cost. Sequential pacing was used (75 s cooldown) but bursts still occurred.
- **W4 cost reporting:** 9/79 model-assisted stages report unknown cost; the Adaption ledger is authoritative.
- **EXPLAIN is unqualified** (never invoked). No claim of model-generated explanation quality.
- **Held-out qualification is W4's.** Nothing here is a held-out result.

---

## 9. Qualification verdict

- **Is model-assisted Tempo qualified?** **YES on the W7 development protocol** - all pre-registered per-run gates and the Stage C comparison passed at frozen RC `884dfa8`, with a clean ledger and no safety regression.
- **Does it provide genuine measured value over deterministic Tempo?** **YES, but modest and not uniform:** +0.0156 multi-blocker F1 and +0.0126 top-1 acceptable action in Stage C (corroborated by Stage B: +0.0052 F1, +0.0253 top-1), with primary/status/factual tied and grounding essentially tied (+0.002). No hard-invariant or soft-floor regression. The cost is roughly 8.6 s mean / 16.9 s p95 per dev stage versus 3-4 ms for rules, and about twice the single prompt's cost for the same split.
- **Recommended default:** keep deterministic `tempo_rules` wherever latency dominates, and treat model-assisted as qualified-but-optional until W4's independent held-out protocol decides. Any further experiment (Stage D, full model-tier changes, or W4 Stage E) needs a separate owner decision and authorization.

---

## 10. Reproduction

All commands follow `docs/w7/QUALIFICATION_COMMANDS.md` (Stage A section 5, Stage B section 6, Stage C section 7) with approval `TEMPO-W7-FINAL-ABC-20261219`, cap per stage, `--expect-commit 884dfa8...`, and the ledger `w7-final-qual-runtime/adaption/usage_final_qual.jsonl`. Role models were the Gemma defaults; timeout 45 s; retries 1.

Run ids (all under `.worktrees/w7-final-qual-runtime/runs/`):

| Stage | Run id | Gate |
|---|---|---|
| A | `w7_final_A_tempo_rules` | PASS |
| A | `w7_final_A_tempo_model_assisted` | PASS |
| B | `w7_final_B_tempo_rules` | PASS |
| B | `w7_final_B_tempo_model_assisted` | killed (harness timeout, no report) |
| B | `w7_final_B_tempo_model_assisted_r2` | PASS |
| C | `w7_final_C_rules_only` | PASS |
| C | `w7_final_C_tempo_rules` | PASS |
| C | `w7_final_C_tempo_mock` | PASS |
| C | `w7_final_C_llm_single_prompt_mock` | PASS (1 expected warning) |
| C | `w7_final_C_tempo_model_assisted` | PASS |
| C | `w7_final_C_llm_single_prompt_live` | PASS |

Committed reproducibility artifacts: `final_qualification_gates.txt` (all gate and comparison outputs), `final_qualification_metrics.jsonl` (headline metrics, samples and denominators per report), `final_qualification_ledger_sanitized.jsonl` (all 720 campaign ledger rows with provider response ids removed; timestamps, roles, models, outcomes, error codes, tokens, latencies and costs preserved).

Runtime-only artifacts (outside the checkout, not committed): full W4 reports, predictions, rich predictions with diagnostics, raw provider outputs, manifests and the live usage ledger.

**Checkpoint:** Stages A-C are complete. Stage D was not triggered or authorized; Stage E is W4-owned and was not run. Further experiments require a separate decision after reviewing these results.
