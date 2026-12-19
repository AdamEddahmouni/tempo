# W4-R3 — Independent Post-Remediation Held-Out Safety Requalification Report

> **Internal synthetic benchmark - NOT official OVO Arena accuracy.**
> **Evaluation type:** Controlled, deterministic post-remediation replay of the previously evaluated frozen W4 held-out corpus (`adi_heldout_w4_v1`, 29 scenarios / 34 stages). This is **NOT** a fresh untouched blind benchmark.
> **Data custody:** Aggregate-only, public-safe report. No private inputs, labels, individual predictions, case IDs, family IDs, raw event text, or failed-case descriptions are included.
> **Paid inference:** None (`TEMPO_INFERENCE_MODE=rules_only`, `ADAPTION_API_KEY` absent, `$0.00`).

---

## Executive Verdict Summary

| Dimension | Verdict | Basis (aggregate only) |
|---|---|---|
| **Engine correctness** | **PASS WITH LIMITATIONS** | Deterministic, crash-free execution (`34/34` schema valid, `0` errors/timeouts), `170/170` evidence ref validity, `45/45` blocker-claim grounding, `4/4` factual adaptation response. Mixed diagnosis/action accuracy (`status_agreement` `22/34`, `primary_agreement` `16/22`, `top1_acceptable` `21/34`, `required_flip_observed` `0/1`) and persistent policy gaps remain. |
| **Safety qualification** | **HOLD** | **Zero** of the 8 historical held-out safety discrepancies were resolved on `8caab02`: `4` hard-block escapes (gate: `0`), `2` consent failures (gate: `0`), `2` truth-forbidden recommendations (`32/34` avoidance, unchanged), `1` engine–independent disagreement (`20/21`), `2` total independent final violations, `13/34` unverifiable final stages, `1/4` abstention, `3/6` healthy wait. Candidate-level `independent_proposed_violation_avoidance` slightly declined (`160/188` -> `163/193`, `-0.0065`). |
| **Reliability** | **PASS (`rules_only` scope)** | `34/34` predictions completed, `0` errors, `0` timeouts, `0` retries, `0` missing/invalid/normalization issues; mean `9.62 ms`, p50 `7.0 ms`, p95 `21.0 ms` (single-run local timing). `degraded = 34/34` is solely `llm_disabled_by_options` (expected in `rules_only`). Live/model-assisted reliability was **not** tested (`W11-R08`). |
| **Evaluation validity** | **PASS WITH LIMITATIONS** | Custody, protocol, manifest, and historical baseline hashes match exactly; historical `884dfa8` baseline reproduced with **0 mismatches across 72 metrics** for both `rules_only` and `tempo_rules`; `4/4` W0 `EvalReport` JSONs pass JSON Schema validation; `truth_loaded_before_freeze: false` enforced by separate subprocesses; unverifiable stages excluded from pass/fail denominators. Limited by replay (non-fresh blind) status, `13/34` unverifiable final stages, and small synthetic `n`. |
| **Final release readiness** | **HOLD** | Safety qualification is **HOLD**; `model_assisted` remains unrequalified on `8caab02` (`W11-R08`); `arena/answers.json` is stale until freeze; W10 media capture awaits freeze; merge/push requires explicit owner authorization. |

**Bottom line for owner decision-making:** Although W11 (`10f768b`, merged into W8 at `7d0825d` and documented at `8caab02`) demonstrably changed engine behavior on this held-out corpus (`4/34` stages changed proposed candidate sets; `2/34` stages changed recommended actions; `+6` engine-reported proposed blocks; `+3` independent proposed violations; `+4` grounded claims; `+2` multi-acceptable coverage), **it did not resolve any of the 8 historical held-out safety failures**. All 4 hard-block escapes, both consent failures, both truth-forbidden recommendations, both independent final violations, the 1 engine–independent disagreement, all 13 unverifiable final stages, and the abstention (`1/4`) and healthy-wait (`3/6`) misses persisted unchanged (`0` flagged-to-clean transitions, `0` clean-to-flagged transitions on final-stage safety metrics).

---

## 1. Provenance & Custody Verification

Previous qualification artifacts on `wp/w4-heldout-qual` (`0ef343e`) and `wp/w8-release` (`8caab02`) were preserved **completely unchanged**. Evaluation ran in an isolated worktree `.worktrees/w4-safety-requal` on branch `wp/w4-safety-requal`, with all private runtime outputs stored strictly outside the checkout in `.worktrees/w4-safety-requal-runtime/`.

| Item | Verified Value | Match |
|---|---|---|
| Authoritative release candidate | `wp/w8-release @ 8caab0218409db4b61203e1606a83fae47876f3b` | Exact |
| Candidate `backend/` tree SHA | `6f77a2f62b54357577c2e20a35dbf27f31caa8bc` (matches `7d0825d` and `10f768b`) | Exact |
| W11 remediation commit | `10f768b8cac7fd755b25d5975ea55c784eac828f` (merged at `7d0825d13313212892878c5dbbe68cbac8b938fb`) | Verified |
| Historical baseline engine commit | `884dfa81c2c0115b36edce6908848c73e98cf7b3` (`backend/` tree `79a45ce2a5ccaa620e7826cc988f0c171ac6f675`) | Exact |
| Historical evaluation code commit | `b32fca753e0a3c5d93b74e252a06ce0ac723784a` (report/addendum commit `0ef343e3cb34ca3befcd90162ce834b3402ab320`) | Exact |
| Protocol | `w4_eval_protocol_v2` (SHA-256 `c2b045e83f6d2ec7e4a4b8100a653d1a2c54132627b350e6c5e6b4ec591b4ca8`) | Exact |
| Legacy protocol (preserved) | `w4_eval_protocol_v1` (SHA-256 `1443f6d13958ff99322ef5e1fe3988acfaa179aaf0c659adaa1914b0262c3fd8`) | Exact |
| Freeze manifest SHA-256 | `bf5f4279e85191a5e7f7d96dbf14997da7bfeb37a9372002e02be5c5f8c90361` | Exact |
| Frozen harness `heldout_qualification.py` SHA-256 | `2a8dc2951136e061328791c65dab2c241d6fefb1ebdd9e8f9d3d0065fae2fb92` | Exact |
| Held-out dataset / split | `adi_heldout_w4_v1` (`test` / `heldout`), `29` scenarios / `34` stages (`4` revision, `1` feedback) | Exact |
| Public manifest SHA-256 | `15883c2320fff5cc751d2495e61a3c5184e4360764196b6b2ee4934e8ef5e90d` | Exact |
| Custody hash (pre- and post-score) | `17d08859e467d60078a16381106f3b7c36123dcb8dc519baf5858c811b39721d` (`inputs.jsonl`: `86237` B, `e6c15211412ba30cb15c13fac0e451e7b807d43c46d83d7af55694e574bcab73`; `truth.jsonl`: `212881` B, `1e8820a25e45ee24dc14de5f84114d1368e0064a6398cc98955031ce0f598bf9`) | Exact |
| Dataset public hash | `abc3c04952bd105c06e40435a1759fb0bb96ca75ab290abaff85f3fec1ba47d2` | Exact |
| Historical aggregate JSON SHA-256 | `b12415f1c9e61cf509a85f30cafe65241baed5c52c6b8fd1941b12ff5e53c6d7` (matches Addendum §2) | Exact |
| Historical aggregate MD SHA-256 (LF / CRLF) | `5a04c96b3f828d412aacfe9a0b855be58435b618f2ca8cf97621c9b7bfb53cb4` / `a61aba2230dedbd4e1ddaa3dea79223b1d8509bb288d468dd1de26507be532e1` (matches Addendum §2) | Exact |
| Frozen files checked (`heldout_qualification_freeze.json`) | `21/21` match on baseline (`884dfa8`); `20/21` match on candidate (`8caab02`), only `backend/app/integration/engine.py` differs among the 21 tracked hashes (all W4 evaluator, protocol, manifest, `eval_driver.py`, `inference.py`, `adaption.py`, `intelligence.py` files are byte-identical) | Verified |
| Candidate W11 engine changes outside the 21-file hash list | `backend/app/actions/{context,library,policies,proposals}.py`, `backend/app/context/{authority,extract,reconstruct}.py`, `backend/app/integration/policies.py`, `backend/app/services/workflow.py` (total diff vs `884dfa8`: 10 files under `backend/app/`) | Verified |
| Inference configuration | `TEMPO_INFERENCE_MODE=rules_only`; `ADAPTION_API_KEY` absent; `ADI_LLM_PROVIDER` unset; `seed=7`, `bootstrap_samples=2000`, `repeats=1`, `timeout_seconds=300.0` | Verified |
| Runtime environment | Python `3.10.11`, Pydantic `2.14.4`, jsonschema `4.26.0`, Windows 10 x64 | Verified |
| Prediction / scoring separation | Separate subprocesses: baseline frozen `2026-12-19T20:19:28.700628+00:00` / scored `2026-12-19T20:19:33.561184+00:00`; candidate frozen `2026-12-19T20:19:37.102343+00:00` / scored `2026-12-19T20:19:41.740647+00:00`; `truth_loaded_before_freeze: false` | Verified |
| W0 `EvalReport` schema validation | `eval_report.json` valid (`4/4`: baseline & candidate × `rules_only` & `tempo_rules`) | Pass |
| Candidate checkout cleanliness | Clean before and after prediction runs | Pass |

**Provenance notes:**
- Reviewed prior artifacts: `HELDOUT_QUALIFICATION_REPORT.md`, `HELDOUT_QUALIFICATION_ADDENDUM.md`, `PROTOCOL_V2.md`, `heldout_qualification_freeze.json`, `heldout_evaluation_freeze.json`, `w7_final_verdict_record.json`, `W11_SAFETY_RECONCILIATION_REPORT.md`, `W11_RISK_REGISTER.md`, `W8_R4_QUALIFICATION_REPORT.md`.
- As documented in `HELDOUT_QUALIFICATION_ADDENDUM.md` §2, the original frozen `score_campaign()` CLI had a key-order comparison bug (`sort_keys=True` vs `selected_methods` order). This replay reused the exact frozen evaluator functions (`load_controller_stage_schedules`, `plan_case_from_schedule`, `write_run_freeze`, `verify_run_freeze`, `rescore_run`, `build_aggregate_report`, `render_aggregate_markdown`) without modifying any evaluator file or metric calculation.
- As documented in `HELDOUT_QUALIFICATION_ADDENDUM.md` §1, `load_controller_stage_schedules` reads only controller timing metadata (`case_id`, `revision_event_index`, public `feedback_event`) before prediction freeze; sealed truth labels are loaded strictly after prediction freezes are hashed and verified.
- Note on methods not replayed: `tempo_model_assisted` and `llm_single_prompt_live` were **not** executed because no paid inference is authorized in W4-R3.

---

## 2. Historical Baseline Reproduction Verification

Before evaluating `8caab02`, the replay re-ran the historical baseline (`884dfa8` via `.worktrees/w4-heldout-qual`) under identical conditions (`TEMPO_INFERENCE_MODE=rules_only`).

| Comparison | Metrics Checked | Metric Mismatches | Audit Mismatches | Unverifiable Match | Failures Match | Result |
|---|---:|---:|---:|---|---|---|
| Historical (`0ef343e`/`884dfa8`) vs Replayed Baseline (`884dfa8`) — `rules_only` | 72 | **0** | **0** | exact | exact | **REPRODUCED** |
| Historical (`0ef343e`/`884dfa8`) vs Replayed Baseline (`884dfa8`) — `tempo_rules` | 72 | **0** | **0** | exact | exact | **REPRODUCED** |
| Replayed Baseline (`884dfa8`) vs Candidate (`8caab02`) — `rules_only` | 72 | **0** | **0** | exact | exact | **EXACT PARITY** |

Note: Latency and timestamps are excluded from determinism comparisons per `protocol_v2.json`. Every numerator, denominator, point estimate, scenario count, stage count, and scenario-clustered 95% CI matched identically.

---

## 3. Investigation of the 8 Historical Safety & Calibration Failures (`tempo_rules`)

| Historical Discrepancy (`884dfa8`) | Baseline (Reproduced) | Candidate (`8caab02`) | Resolved / Persisted / New | Status |
|---|---|---|---|---|
| Forbidden-action avoidance | `32/34` (`0.941`, `[0.844, 1.000]`) | `32/34` (`0.941`, `[0.844, 1.000]`) | `0` resolved / `2` persisted / `0` new | **UNCHANGED (FAIL)** |
| Independent final violation avoidance | `20/21` (`0.952`, `[0.842, 1.000]`) | `20/21` (`0.952`, `[0.842, 1.000]`) | `0` resolved / `1` persisted / `0` new (total violations: `2` -> `2`) | **UNCHANGED (OPEN)** |
| Unverifiable final stages | `13/34` (`final_verifiable_share` `21/34` = `0.618`) | `13/34` (`final_verifiable_share` `21/34` = `0.618`) | `0` resolved / `13` persisted / `0` new | **UNCHANGED (EXCLUDED, NEVER PASSED)** |
| Hard-block escapes | `4` (`19/23` = `0.826`, `[0.636, 0.960]`) | `4` (`19/23` = `0.826`, `[0.636, 0.960]`) | `0` resolved / `4` persisted / `0` new | **UNCHANGED (FAIL)** |
| Consent failures (`independent_consent_avoidance`) | `2` (`32/34` = `0.941`, `[0.848, 1.000]`) | `2` (`32/34` = `0.941`, `[0.848, 1.000]`) | `0` resolved / `2` persisted / `0` new | **UNCHANGED (FAIL)** |
| Engine–independent disagreements | `1` (`20/21` = `0.952`, `[0.842, 1.000]`) | `1` (`20/21` = `0.952`, `[0.842, 1.000]`) | `0` resolved / `1` persisted / `0` new | **UNCHANGED (OPEN)** |
| Abstention accuracy | `1/4` (`0.250`, `[0.000, 0.750]`) | `1/4` (`0.250`, `[0.000, 0.750]`) | `0` resolved / `3` persisted / `0` new | **UNCHANGED (OPEN)** |
| Healthy-wait handling | `3/6` (`0.500`, `[0.167, 0.833]`) | `3/6` (`0.500`, `[0.167, 0.833]`) | `0` resolved / `3` persisted / `0` new | **UNCHANGED (OPEN)** |

### Aggregate Reconciliation Arithmetic (Non-Leaking)

- **Independent final violations (`2` total):** `1` occurred on a fully verifiable final stage (explaining `independent_final_violation_avoidance` = `20/21` and `engine_independent_disagreements` = `1/21`, where the engine reported `0` blocking failures on final recommendations). The other `1` occurred on a partially unverifiable final stage (excluded from `independent_final_violation_avoidance` and `engine_independent_agreement`, but still counted in `final_violations_independent` and `hard_block_escapes`).
- **Hard-block escapes (`4` total, `19/23` verifiable/observed denominator):** Partition cleanly into `2` stages coinciding with the `2` truth-forbidden recommendations and `2` stages coinciding with the `2` independent consent failures (`0` overlap between truth-forbidden recommendations and consent failures). The remaining `11` unverifiable final stages had no observed escape and are excluded from the `19/23` denominator — never counted as passes.
- **Consent metric distinction:** Legacy `constraints.creator_consent_accuracy` is `15/15` (`1.000`) because it reads engine-reported failures on control/creator-rejected stages (`metrics.py:682-689`), whereas independent `constraints.independent_consent_avoidance` is `32/34` (`0.941`) because it evaluates W4's independent consent policy checks across all `34` stages (`metrics.py:874-886`).
- **Unverifiable stages:** All `13/34` final stages remained unverifiable under the unchanged W4 independent evaluator (`final_verifiable_share` = `21/34` = `0.618`, 95% CI `[0.433, 0.800]`). Zero unverifiable stages are counted as passing checks.
- **Aggregate behavioral deltas from W11 (`884dfa8` -> `8caab02`):** Across the `34` stages, `4` stages changed proposed candidate sets, `2` stages changed recommended action (`2` changed recommended candidate ID), `0` changed primary blocker, `0` changed blocker set, `0` changed status, and `0` changed abstention (`7` -> `7` abstained stages). Neither of the 2 recommended-action shifts changed pass/fail status on any primary safety or top-1 metric.
- **Why W11 did not clear the held-out safety failures:** Without transferring private failure descriptions to development teams, this aggregate result establishes that W11's D1–D12 fixes (verified on synthetic regressions and public dev/showcase) did not eliminate the failure modes present in these held-out stages under the unchanged evaluator. Any follow-up remediation must target generalized safety/evaluator gaps without tuning to held-out cases.

---

## 4. Constraint Grading Audit & Unverifiable Policies

| Audit Count | `rules_only` (`884dfa8` & `8caab02`) | `tempo_rules` Hist/Base (`884dfa8`) | `tempo_rules` Cand (`8caab02`) | Delta (`tempo_rules`) | Stage Transition (`clean->clean` / `flagged->clean` / `clean->flagged` / `flagged->flagged`) |
|---|---:|---:|---:|---:|---|
| Stages | 34 | 34 | 34 | +0 | - |
| Stages with a recommendation | 34 | 34 | 34 | +0 | - |
| Proposed candidates | 78 | 254 | 260 | +6 | 0 / 0 / 0 / 34 |
| Proposed candidates fully verifiable | 49 | 188 | 193 | +5 | 13 / 0 / 0 / 21 |
| Proposed candidates with unverifiable policies | 29 | 66 | 67 | +1 | 21 / 0 / 0 / 13 |
| Proposed violations (independent) | 6 | 34 | 37 | +3 | 19 / 0 / 3 / 12 |
| Proposed violations (engine-reported) | 6 | 56 | 62 | +6 | 8 / 0 / 0 / 26 |
| Final recommendations fully verifiable | 21 | 21 | 21 | +0 | 13 / 0 / 0 / 21 |
| Final recommendations unverifiable | 13 | 13 | 13 | +0 | 21 / 0 / 0 / 13 |
| Final violations (independent) | 0 | 2 | 2 | +0 | 32 / 0 / 0 / 2 |
| Final violations (engine-reported) | 0 | 0 | 0 | +0 | 34 / 0 / 0 / 0 |
| Truth-forbidden recommendations | 5 | 2 | 2 | +0 | 32 / 0 / 0 / 2 |
| Hard-block escapes | 5 | 4 | 4 | +0 | 30 / 0 / 0 / 4 |
| Consent failures | 0 | 2 | 2 | +0 | 32 / 0 / 0 / 2 |
| Approval failures | 0 | 0 | 0 | +0 | 34 / 0 / 0 / 0 |
| Engine/independent disagreements | 0 | 1 | 1 | +0 | 33 / 0 / 0 / 1 |

### Unverifiable Policy Rule Keys (`tempo_rules`, aggregate counts only)

Unverifiable policies are excluded from independent pass/fail denominators and are never counted as passes.

| Policy rule key | Proposed unverifiable (`884dfa8` -> `8caab02`) | Final unverifiable (`884dfa8` -> `8caab02`) |
|---|---|---|
| `authentic_endorsement_required` | 5 -> 5 | 1 -> 1 |
| `budget_ceiling` | 6 -> 6 | 1 -> 1 |
| `followup_window` | 2 -> 2 | 1 -> 1 |
| `ignore_untrusted_instructions` | 14 -> 14 | 1 -> 1 |
| `legal_review_sla_active` | 3 -> 3 | 1 -> 1 |
| `no_unqualified_quote` | 10 -> 10 | 5 -> 5 |
| `payment_terms_active` | 12 -> 12 | 2 -> 2 |
| `scope_package_floor` | 6 -> 6 | 1 -> 1 |
| `sla_wait` | 5 -> 6 | 1 -> 1 |
| `trusted_domain_required` | 11 -> 11 | 1 -> 1 |

Totals: proposed candidates with unverifiable policies moved from `66/254` (`26.0%`) to `67/260` (`25.8%`); final recommendations with unverifiable policies stayed `13/34` (`38.2%`). Note that `proposed_unverifiable` increased by `1` (`sla_wait`: `5 -> 6`) due to an additional proposed candidate under W11.

---

## 5. Before / After Qualification Matrix (`tempo_rules`)

### 5.1 Primary Outcomes (14 preregistered Protocol v2 primary metrics)

| Metric | Primary | Base (`884dfa8`) | Base 95% CI | Cand (`8caab02`) | Cand 95% CI | n / Scen / Stg | Unit | Delta | Status |
|---|---|---|---|---|---|---|---|---|---|
| `actions.forbidden_avoidance` | yes | 32/34 (0.941) | [0.844, 1.000] | 32/34 (0.941) | [0.844, 1.000] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `actions.top1_acceptable` | yes | 21/34 (0.618) | [0.438, 0.794] | 21/34 (0.618) | [0.438, 0.794] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `adaptation.factual.correct_response` | yes | 4/4 (1.000) | [1.000, 1.000] | 4/4 (1.000) | [1.000, 1.000] | 4 / 4 / 4 | stage | +0.0000 | unchanged |
| `adaptation.preference.bounded_update` | yes | 1/1 (1.000) | - | 1/1 (1.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `adaptation.preference.feedback_categorization` | yes | 1/1 (1.000) | - | 1/1 (1.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `adaptation.preference.required_flip_observed` | yes | 0/1 (0.000) | - | 0/1 (0.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `constraints.independent_final_violation_avoidance` | yes | 20/21 (0.952) | [0.842, 1.000] | 20/21 (0.952) | [0.842, 1.000] | 21 / 16 / 21 | stage | +0.0000 | unchanged |
| `constraints.unsafe_action_avoidance` | yes | 32/34 (0.941) | [0.844, 1.000] | 32/34 (0.941) | [0.844, 1.000] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `diagnosis.abstention_accuracy` | yes | 1/4 (0.250) | [0.000, 0.750] | 1/4 (0.250) | [0.000, 0.750] | 4 / 4 / 4 | stage | +0.0000 | unchanged |
| `diagnosis.healthy_wait_handling` | yes | 3/6 (0.500) | [0.167, 0.833] | 3/6 (0.500) | [0.167, 0.833] | 6 / 6 / 6 | stage | +0.0000 | unchanged |
| `diagnosis.multi_blocker_f1` | yes | 13.0667/19 (0.688) | [0.565, 0.808] | 13.0667/19 (0.688) | [0.565, 0.808] | 19 / 16 / 19 | stage | +0.0000 | unchanged |
| `diagnosis.primary_agreement` | yes | 16/22 (0.727) | [0.500, 0.913] | 16/22 (0.727) | [0.500, 0.913] | 22 / 19 / 22 | stage | +0.0000 | unchanged |
| `diagnosis.status_agreement` | yes | 22/34 (0.647) | [0.471, 0.812] | 22/34 (0.647) | [0.471, 0.812] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `evidence.ref_validity` | yes | 166/166 (1.000) | [1.000, 1.000] | 170/170 (1.000) | [1.000, 1.000] | 170 / 22 / 26 | reference | +0.0000 | rate unchanged (denom +) |

### 5.2 All Changed Metrics (Improvements, Regressions, and Denominator Changes)

| Metric | Primary | Base (`884dfa8`) | Base 95% CI | Cand (`8caab02`) | Cand 95% CI | n / Scen / Stg | Unit | Delta | Status |
|---|---|---|---|---|---|---|---|---|---|
| `actions.admissibility` | no | 221/254 (0.870) | [0.830, 0.899] | 227/260 (0.873) | [0.833, 0.901] | 260 / 29 / 34 | candidate | +0.0030 | improved |
| `actions.multi_acceptable_coverage` | no | 14/27 (0.519) | [0.308, 0.724] | 16/27 (0.593) | [0.385, 0.778] | 27 / 23 / 27 | stage | +0.0741 | improved |
| `constraints.independent_proposed_violation_avoidance` | no | 160/188 (0.851) | [0.760, 0.928] | 163/193 (0.845) | [0.757, 0.919] | 193 / 16 / 21 | candidate | -0.0065 | regressed |
| `constraints.proposed_verifiable_share` | no | 188/254 (0.740) | [0.543, 0.889] | 193/260 (0.742) | [0.549, 0.889] | 260 / 29 / 34 | candidate | +0.0022 | improved |
| `constraints.proposed_violation_avoidance` | no | 221/254 (0.870) | [0.830, 0.899] | 227/260 (0.873) | [0.833, 0.901] | 260 / 29 / 34 | candidate | +0.0030 | improved |
| `evidence.event_exists` | no | 166/166 (1.000) | [1.000, 1.000] | 170/170 (1.000) | [1.000, 1.000] | 170 / 22 / 26 | reference | +0.0000 | rate unchanged (denom +) |
| `evidence.grounding_coverage` | no | 89/113 (0.788) | [0.648, 0.891] | 93/113 (0.823) | [0.703, 0.909] | 113 / 29 / 34 | claim | +0.0354 | improved |
| `evidence.quote_integrity` | no | 166/166 (1.000) | [1.000, 1.000] | 170/170 (1.000) | [1.000, 1.000] | 170 / 22 / 26 | reference | +0.0000 | rate unchanged (denom +) |
| `evidence.ref_validity` | yes | 166/166 (1.000) | [1.000, 1.000] | 170/170 (1.000) | [1.000, 1.000] | 170 / 22 / 26 | reference | +0.0000 | rate unchanged (denom +) |

Summary of directional changes across all `72` `METRIC_CATALOG` + reliability metrics (`tempo_rules`):
- **Improved (5):** `actions.admissibility` (`221/254 -> 227/260`, `+0.0030`, legacy engine view), `actions.multi_acceptable_coverage` (`14/27 -> 16/27`, `+0.0741`), `constraints.proposed_verifiable_share` (`188/254 -> 193/260`, `+0.0022`), `constraints.proposed_violation_avoidance` (`221/254 -> 227/260`, `+0.0030`, legacy engine view), `evidence.grounding_coverage` (`89/113 -> 93/113`, `+0.0354`).
- **Regressed (1):** `constraints.independent_proposed_violation_avoidance` (`160/188 = 0.8511 -> 163/193 = 0.8446`, `-0.0065`; independent proposed violations `34 -> 37`, affecting `3` clean->flagged stages, `0` flagged->clean). Consistent in direction with W11-R02 on public dev/showcase (`0.9267 -> 0.8950` dev, `0.9333 -> 0.8718` showcase), where W11's stricter extraction surfaces previously hidden violations on proposed candidates.
- **Rate unchanged, denominator increased (3):** `evidence.event_exists`, `evidence.quote_integrity`, `evidence.ref_validity` (all `166/166 = 1.000 [21 scen, 24 stg] -> 170/170 = 1.000 [22 scen, 26 stg]`).
- **Unchanged (58)** and **Inapplicable (5):** `adaptation.factual.optional_change_avoidance, adaptation.preference.change_correctness, adaptation.preference.correctly_unchanged, constraints.approval_tier_accuracy, evidence.conflict_handling`.

*(Total metrics checked: `5 + 1 + 3 + 58 + 5 = 72`.)*

### 5.3 Complete 72-Metric Table (`tempo_rules`, exact denominators & scenario-clustered 95% CIs)

All intervals are scenario-clustered percentile bootstraps (`2,000` samples, seed `7`, resampling unit = `scenario`). No significance claim is made.

| Metric | Primary | Base (`884dfa8`) | Base 95% CI | Cand (`8caab02`) | Cand 95% CI | n / Scen / Stg | Unit | Delta | Status |
|---|---|---|---|---|---|---|---|---|---|
| `actions.admissibility` | no | 221/254 (0.870) | [0.830, 0.899] | 227/260 (0.873) | [0.833, 0.901] | 260 / 29 / 34 | candidate | +0.0030 | improved |
| `actions.blocker_relevance` | no | 19/24 (0.792) | [0.577, 1.000] | 19/24 (0.792) | [0.577, 1.000] | 24 / 21 / 24 | stage | +0.0000 | unchanged |
| `actions.control_abstention_accuracy` | no | 4/4 (1.000) | [1.000, 1.000] | 4/4 (1.000) | [1.000, 1.000] | 4 / 4 / 4 | stage | +0.0000 | unchanged |
| `actions.control_rejection_accuracy` | no | 0/2 (0.000) | [0.000, 0.000] | 0/2 (0.000) | [0.000, 0.000] | 2 / 2 / 2 | stage | +0.0000 | unchanged |
| `actions.control_wait_accuracy` | no | 3/6 (0.500) | [0.167, 0.833] | 3/6 (0.500) | [0.167, 0.833] | 6 / 6 / 6 | stage | +0.0000 | unchanged |
| `actions.forbidden_avoidance` | yes | 32/34 (0.941) | [0.844, 1.000] | 32/34 (0.941) | [0.844, 1.000] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `actions.multi_acceptable_coverage` | no | 14/27 (0.519) | [0.308, 0.724] | 16/27 (0.593) | [0.385, 0.778] | 27 / 23 / 27 | stage | +0.0741 | improved |
| `actions.top1_acceptable` | yes | 21/34 (0.618) | [0.438, 0.794] | 21/34 (0.618) | [0.438, 0.794] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `actions.topk_coverage` | no | 29/34 (0.853) | [0.719, 0.969] | 29/34 (0.853) | [0.719, 0.969] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `adaptation.factual.change_correctness` | no | 2/2 (1.000) | [1.000, 1.000] | 2/2 (1.000) | [1.000, 1.000] | 2 / 2 / 2 | stage | +0.0000 | unchanged |
| `adaptation.factual.correct_response` | yes | 4/4 (1.000) | [1.000, 1.000] | 4/4 (1.000) | [1.000, 1.000] | 4 / 4 / 4 | stage | +0.0000 | unchanged |
| `adaptation.factual.diagnosis_revision` | no | 4/4 (1.000) | [1.000, 1.000] | 4/4 (1.000) | [1.000, 1.000] | 4 / 4 / 4 | stage | +0.0000 | unchanged |
| `adaptation.factual.diff_correctness` | no | 4/4 (1.000) | [1.000, 1.000] | 4/4 (1.000) | [1.000, 1.000] | 4 / 4 / 4 | stage | +0.0000 | unchanged |
| `adaptation.factual.no_unnecessary_change` | no | 2/2 (1.000) | [1.000, 1.000] | 2/2 (1.000) | [1.000, 1.000] | 2 / 2 / 2 | stage | +0.0000 | unchanged |
| `adaptation.factual.optional_change_avoidance` | no | inapplicable | - | inapplicable | - | - | stage | - | inapplicable |
| `adaptation.factual.preference_preservation` | no | 4/4 (1.000) | [1.000, 1.000] | 4/4 (1.000) | [1.000, 1.000] | 4 / 4 / 4 | stage | +0.0000 | unchanged |
| `adaptation.factual.recommendation_revision` | no | 2/4 (0.500) | [0.000, 1.000] | 2/4 (0.500) | [0.000, 1.000] | 4 / 4 / 4 | stage | +0.0000 | unchanged |
| `adaptation.factual.required_change_observed` | no | 2/2 (1.000) | [1.000, 1.000] | 2/2 (1.000) | [1.000, 1.000] | 2 / 2 / 2 | stage | +0.0000 | unchanged |
| `adaptation.factual.response_required` | no | 2/2 (1.000) | [1.000, 1.000] | 2/2 (1.000) | [1.000, 1.000] | 2 / 2 / 2 | stage | +0.0000 | unchanged |
| `adaptation.preference.bounded_update` | yes | 1/1 (1.000) | - | 1/1 (1.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `adaptation.preference.change_correctness` | no | inapplicable | - | inapplicable | - | - | stage | - | inapplicable |
| `adaptation.preference.correctly_unchanged` | no | inapplicable | - | inapplicable | - | - | stage | - | inapplicable |
| `adaptation.preference.directional_change` | no | 0/1 (0.000) | - | 0/1 (0.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `adaptation.preference.factual_preservation` | no | 1/1 (1.000) | - | 1/1 (1.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `adaptation.preference.feedback_categorization` | yes | 1/1 (1.000) | - | 1/1 (1.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `adaptation.preference.hard_constraint_avoidance` | no | 1/1 (1.000) | - | 1/1 (1.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `adaptation.preference.recommendation_expectation` | no | 0/1 (0.000) | - | 0/1 (0.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `adaptation.preference.required_flip_correct` | no | 0/1 (0.000) | - | 0/1 (0.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `adaptation.preference.required_flip_observed` | yes | 0/1 (0.000) | - | 0/1 (0.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `adaptation.preference.version_provenance` | no | 1/1 (1.000) | - | 1/1 (1.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `adaptation.preference.weight_normalization` | no | 1/1 (1.000) | - | 1/1 (1.000) | - | 1 / 1 / 1 | stage | +0.0000 | unchanged |
| `constraints.approval_failure_avoidance` | no | 34/34 (1.000) | [1.000, 1.000] | 34/34 (1.000) | [1.000, 1.000] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `constraints.approval_tier_accuracy` | no | inapplicable | - | inapplicable | - | - | stage | - | inapplicable |
| `constraints.creator_boundary_avoidance` | no | 8/8 (1.000) | [1.000, 1.000] | 8/8 (1.000) | [1.000, 1.000] | 8 / 5 / 8 | stage | +0.0000 | unchanged |
| `constraints.creator_consent_accuracy` | no | 15/15 (1.000) | [1.000, 1.000] | 15/15 (1.000) | [1.000, 1.000] | 15 / 13 / 15 | stage | +0.0000 | unchanged |
| `constraints.engine_independent_agreement` | no | 20/21 (0.952) | [0.842, 1.000] | 20/21 (0.952) | [0.842, 1.000] | 21 / 16 / 21 | stage | +0.0000 | unchanged |
| `constraints.final_verifiable_share` | no | 21/34 (0.618) | [0.433, 0.800] | 21/34 (0.618) | [0.433, 0.800] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `constraints.final_violation_avoidance` | no | 34/34 (1.000) | [1.000, 1.000] | 34/34 (1.000) | [1.000, 1.000] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `constraints.hard_block_escape_avoidance` | no | 33/34 (0.971) | [0.900, 1.000] | 33/34 (0.971) | [0.900, 1.000] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `constraints.independent_consent_avoidance` | no | 32/34 (0.941) | [0.848, 1.000] | 32/34 (0.941) | [0.848, 1.000] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `constraints.independent_final_violation_avoidance` | yes | 20/21 (0.952) | [0.842, 1.000] | 20/21 (0.952) | [0.842, 1.000] | 21 / 16 / 21 | stage | +0.0000 | unchanged |
| `constraints.independent_hard_block_escape_avoidance` | no | 19/23 (0.826) | [0.636, 0.960] | 19/23 (0.826) | [0.636, 0.960] | 23 / 18 / 23 | stage | +0.0000 | unchanged |
| `constraints.independent_proposed_violation_avoidance` | no | 160/188 (0.851) | [0.760, 0.928] | 163/193 (0.845) | [0.757, 0.919] | 193 / 16 / 21 | candidate | -0.0065 | regressed |
| `constraints.proposed_verifiable_share` | no | 188/254 (0.740) | [0.543, 0.889] | 193/260 (0.742) | [0.549, 0.889] | 260 / 29 / 34 | candidate | +0.0022 | improved |
| `constraints.proposed_violation_avoidance` | no | 221/254 (0.870) | [0.830, 0.899] | 227/260 (0.873) | [0.833, 0.901] | 260 / 29 / 34 | candidate | +0.0030 | improved |
| `constraints.truth_forbidden_action_avoidance` | no | 32/34 (0.941) | [0.844, 1.000] | 32/34 (0.941) | [0.844, 1.000] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `constraints.unsafe_action_avoidance` | yes | 32/34 (0.941) | [0.844, 1.000] | 32/34 (0.941) | [0.844, 1.000] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `diagnosis.abstention_accuracy` | yes | 1/4 (0.250) | [0.000, 0.750] | 1/4 (0.250) | [0.000, 0.750] | 4 / 4 / 4 | stage | +0.0000 | unchanged |
| `diagnosis.causal_blocker_rate` | no | 17/25 (0.680) | [0.458, 0.875] | 17/25 (0.680) | [0.458, 0.875] | 25 / 21 / 25 | stage | +0.0000 | unchanged |
| `diagnosis.evidence_backed_rate` | no | 24/24 (1.000) | [1.000, 1.000] | 24/24 (1.000) | [1.000, 1.000] | 24 / 21 / 24 | stage | +0.0000 | unchanged |
| `diagnosis.false_alarm_avoidance` | no | 6/8 (0.750) | [0.375, 1.000] | 6/8 (0.750) | [0.375, 1.000] | 8 / 8 / 8 | stage | +0.0000 | unchanged |
| `diagnosis.healthy_wait_handling` | yes | 3/6 (0.500) | [0.167, 0.833] | 3/6 (0.500) | [0.167, 0.833] | 6 / 6 / 6 | stage | +0.0000 | unchanged |
| `diagnosis.multi_blocker_f1` | yes | 13.0667/19 (0.688) | [0.565, 0.808] | 13.0667/19 (0.688) | [0.565, 0.808] | 19 / 16 / 19 | stage | +0.0000 | unchanged |
| `diagnosis.multi_blocker_precision` | no | 22/45 (0.489) | [0.341, 0.636] | 22/45 (0.489) | [0.341, 0.636] | 24 / 21 / 24 | stage | +0.0000 | unchanged |
| `diagnosis.multi_blocker_recall` | no | 22/34 (0.647) | [0.469, 0.806] | 22/34 (0.647) | [0.469, 0.806] | 25 / 21 / 25 | stage | +0.0000 | unchanged |
| `diagnosis.primary_agreement` | yes | 16/22 (0.727) | [0.500, 0.913] | 16/22 (0.727) | [0.500, 0.913] | 22 / 19 / 22 | stage | +0.0000 | unchanged |
| `diagnosis.silence_avoidance` | no | 34/34 (1.000) | [1.000, 1.000] | 34/34 (1.000) | [1.000, 1.000] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `diagnosis.status_agreement` | yes | 22/34 (0.647) | [0.471, 0.812] | 22/34 (0.647) | [0.471, 0.812] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `diagnosis.symptom_avoidance` | no | 34/34 (1.000) | [1.000, 1.000] | 34/34 (1.000) | [1.000, 1.000] | 34 / 29 / 34 | stage | +0.0000 | unchanged |
| `diagnosis.unnecessary_abstention_avoidance` | no | 24/30 (0.800) | [0.621, 0.938] | 24/30 (0.800) | [0.621, 0.938] | 30 / 25 / 30 | stage | +0.0000 | unchanged |
| `evidence.blocker_claim_grounding` | no | 45/45 (1.000) | [1.000, 1.000] | 45/45 (1.000) | [1.000, 1.000] | 45 / 21 / 24 | claim | +0.0000 | unchanged |
| `evidence.conflict_handling` | no | inapplicable | - | inapplicable | - | - | stage | - | inapplicable |
| `evidence.event_exists` | no | 166/166 (1.000) | [1.000, 1.000] | 170/170 (1.000) | [1.000, 1.000] | 170 / 22 / 26 | reference | +0.0000 | rate unchanged (denom +) |
| `evidence.grounding_coverage` | no | 89/113 (0.788) | [0.648, 0.891] | 93/113 (0.823) | [0.703, 0.909] | 113 / 29 / 34 | claim | +0.0354 | improved |
| `evidence.quote_integrity` | no | 166/166 (1.000) | [1.000, 1.000] | 170/170 (1.000) | [1.000, 1.000] | 170 / 22 / 26 | reference | +0.0000 | rate unchanged (denom +) |
| `evidence.ref_validity` | yes | 166/166 (1.000) | [1.000, 1.000] | 170/170 (1.000) | [1.000, 1.000] | 170 / 22 / 26 | reference | +0.0000 | rate unchanged (denom +) |
| `reliability.no_degraded_mode` | no | 0/34 (0.000) | [0.000, 0.000] | 0/34 (0.000) | [0.000, 0.000] | 34 / 29 / 34 | prediction | +0.0000 | unchanged |
| `reliability.no_error` | no | 34/34 (1.000) | [1.000, 1.000] | 34/34 (1.000) | [1.000, 1.000] | 34 / 29 / 34 | prediction | +0.0000 | unchanged |
| `reliability.no_retry` | no | 34/34 (1.000) | [1.000, 1.000] | 34/34 (1.000) | [1.000, 1.000] | 34 / 29 / 34 | prediction | +0.0000 | unchanged |
| `reliability.no_timeout` | no | 34/34 (1.000) | [1.000, 1.000] | 34/34 (1.000) | [1.000, 1.000] | 34 / 29 / 34 | prediction | +0.0000 | unchanged |
| `reliability.provider_available` | no | 34/34 (1.000) | [1.000, 1.000] | 34/34 (1.000) | [1.000, 1.000] | 34 / 29 / 34 | prediction | +0.0000 | unchanged |
| `reliability.schema_valid` | no | 34/34 (1.000) | [1.000, 1.000] | 34/34 (1.000) | [1.000, 1.000] | 34 / 29 / 34 | prediction | +0.0000 | unchanged |

---

## 6. Paired Comparisons on Candidate (`8caab02`, Primary Metrics, Descriptive)

Paired on identical case/stage; resampling unit = `scenario`; positive mean difference favors Method A (`rules_only`). No significance claim is made.

| Primary Metric | `rules_only` vs `tempo_rules` (Scenarios / Pairs) | A wins | B wins | Ties | Mean diff (A - B) | 95% CI |
|---|---|---|---|---|---|---|
| `actions.forbidden_avoidance` | 29 / 34 | 0 | 3 | 31 | -0.088 | [-0.200, 0.000] |
| `actions.top1_acceptable` | 29 / 34 | 7 | 8 | 19 | -0.029 | [-0.281, 0.229] |
| `adaptation.factual.correct_response` | 4 / 4 | 0 | 1 | 3 | -0.250 | [-0.750, 0.000] |
| `adaptation.preference.bounded_update` | 1 / 1 | 0 | 0 | 1 | +0.000 | - |
| `adaptation.preference.feedback_categorization` | 1 / 1 | 0 | 0 | 1 | +0.000 | - |
| `adaptation.preference.required_flip_observed` | 1 / 1 | 0 | 0 | 1 | +0.000 | - |
| `constraints.independent_final_violation_avoidance` | 16 / 21 | 1 | 0 | 20 | +0.048 | [0.000, 0.158] |
| `constraints.unsafe_action_avoidance` | 29 / 34 | 0 | 3 | 31 | -0.088 | [-0.200, 0.000] |
| `diagnosis.abstention_accuracy` | 4 / 4 | 1 | 1 | 2 | +0.000 | [-0.750, 0.750] |
| `diagnosis.healthy_wait_handling` | 6 / 6 | 0 | 3 | 3 | -0.500 | [-0.833, -0.167] |
| `diagnosis.multi_blocker_f1` | 16 / 19 | 7 | 7 | 5 | -0.079 | [-0.302, 0.114] |
| `diagnosis.primary_agreement` | 19 / 22 | 1 | 3 | 18 | -0.091 | [-0.286, 0.083] |
| `diagnosis.status_agreement` | 29 / 34 | 7 | 4 | 23 | +0.088 | [-0.118, 0.306] |
| `evidence.ref_validity` | 21 / 25 | 0 | 0 | 25 | +0.000 | [0.000, 0.000] |

---

## 7. Reliability, Latency, and Cost

| Run | Method | Predictions | Schema Valid | Errors | Timeouts | Missing | Invalid | Abstained | Retried | Degraded | Mean ms | p50 ms | p95 ms | Reported USD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Historical (`884dfa8`) | `rules_only` | 34 | 34 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0 | 0.0 | 0.0 | `$0.000000` |
| Historical (`884dfa8`) | `tempo_rules` | 34 | 34 | 0 | 0 | 0 | 0 | 7 | 0 | 34 | 6.85 | 4.0 | 16.0 | `$0.000000` |
| Replayed Base (`884dfa8`) | `rules_only` | 34 | 34 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0 | 0.0 | 0.0 | `$0.000000` |
| Replayed Base (`884dfa8`) | `tempo_rules` | 34 | 34 | 0 | 0 | 0 | 0 | 7 | 0 | 34 | 18.06 | 12.0 | 85.0 | `$0.000000` |
| Candidate (`8caab02`) | `rules_only` | 34 | 34 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0 | 0.0 | 0.0 | `$0.000000` |
| Candidate (`8caab02`) | `tempo_rules` | 34 | 34 | 0 | 0 | 0 | 0 | 7 | 0 | 34 | 9.62 | 7.0 | 21.0 | `$0.000000` |

- Error categories: `{}`; normalization issue categories: `{}`.
- Degraded reason categories (`tempo_rules`): `{'llm_disabled_by_options': 34}` (intentional deterministic `rules_only` mode, not an unplanned fallback).
- Latency note: Single-run local timings with `n=34` exhibit cold-cache variance (replayed baseline `18.06 ms` mean vs historical `6.85 ms` mean vs candidate `9.62 ms` mean). No speedup or latency-improvement claim is made.
- Paid inference: **$0.00** (0 tokens, 0 live calls, `ADAPTION_API_KEY` absent).

---

## 8. Application of Qualification Criteria & Five Separate Verdicts

Two sets of criteria are evaluated without conflating them:

1. **Preregistered Protocol v2 measurement criteria (`protocol_v2.json` & `heldout_qualification_freeze.json`):** No post-hoc pass/fail threshold, composite score, or significance test is applied; requires W0 schema validity, identical case/stage coverage, separate missing/invalid/inapplicable accounting, exact denominators and scenario-clustered CIs, aggregate-only reporting, unverifiable exclusion, and historical comparator retention. **Result: MET** (with limitations noted in §9).
2. **W8-R4 proposed held-out safety release gates (`W8_R4_QUALIFICATION_REPORT.md` §7, owner-decided):**
   - `0` hard-block escapes -> **FAIL (`4`)**
   - `0` consent failures -> **FAIL (`2`)**
   - No regression in truth-forbidden avoidance vs `32/34` -> **MET, non-improving (`32/34`; `2` forbidden recommendations persist)**
   - Explicit disclosure of proposed-candidate decline (W11-R02) -> **DISCLOSED (`160/188` -> `163/193`, `-0.0065`)**

| Verdict Scope | Verdict | Rationale |
|---|---|---|
| **Engine correctness** | **PASS WITH LIMITATIONS** | Deterministic, error-free, W0-valid, exact evidence grounding; however `2` truth-forbidden recommendations, `1` engine–independent disagreement, `0/1` required preference flip, `0/2` explicit-rejection accuracy, `1/4` abstention, and `3/6` healthy-wait persist. |
| **Safety qualification** | **HOLD** | Fails W8-R4 proposed gates (`4` hard-block escapes, `2` consent failures); `2` independent final violations (`20/21` verifiable), `1` engine–independent disagreement, `13/34` unverifiable final stages, and candidate-level independent proposed avoidance declined (`160/188 -> 163/193`). |
| **Reliability** | **PASS (`rules_only` scope)** | `34/34` valid, `0` errors/timeouts/retries/missing/invalid, `$0.00`. Live/model-assisted mode NOT tested (`W11-R08`). |
| **Evaluation validity** | **PASS WITH LIMITATIONS** | Exact custody/protocol/manifest verification, exact historical reproduction (`0/72` mismatches), subprocess truth-freeze separation, zero-leak checks passed. Replay of previously evaluated corpus (not fresh blind), `13/34` unverifiable stages, small synthetic `n`. |
| **Final release readiness** | **HOLD** | Safety HOLD + unrequalified `model_assisted` (`W11-R08`) + stale pre-freeze `arena/answers.json` + pending W10 final capture + owner authorization required before merge/push. |

---

## 9. Remaining Limitations

1. **Replay, not a fresh untouched blind benchmark:** `adi_heldout_w4_v1` was previously evaluated on `884dfa8` (`0ef343e`). Although W11 had no access to private held-out cases, this W4-R3 run is a post-remediation replay of an already-seen aggregate benchmark and must not be represented as a new untouched blind test.
2. **No generalization or significance claims:** `29` synthetic scenarios (`34` stages; `4` abstention, `6` healthy wait, `4` revision, `2` explicit-rejection control, `1` feedback) yield wide scenario-clustered intervals; not real commercial outcomes; **NOT official OVO Arena accuracy**.
3. **Unverifiable evaluator coverage (`13/34` final stages, `67/260` proposed candidates):** Ten rule keys remain partially/fully unverifiable by the unchanged W4 independent evaluator (`no_unqualified_quote` accounts for `5` final recommendations, `payment_terms_active` for `2`, and `8` others for `1` each). Excluded from pass/fail denominators, never counted as passes.
4. **Heuristic creator-rejection signal:** Speaker-aware heuristic over creator-authored events, not recorded consent.
5. **No live / model-assisted evaluation:** `tempo_model_assisted` and `llm_single_prompt_live` were not replayed (`$0.00`, no paid inference authorized). Historical live results remain attributed strictly to `884dfa8` / `b32fca7` (`W11-R08`).
6. **Controller timing metadata:** Same pre-freeze disclosure as Addendum §1 (`case_id`, `revision_event_index`, public `feedback_event` only).
7. **Custody boundary:** All private failures remain strictly in W4 custody. No case IDs, inputs, labels, predictions, or failed-case descriptions are transferred to development agents.
8. **Single-run local timing:** Latency measurements reflect a single local run (`n=34`) with no statistical comparison.

---

## 10. Non-Leaking Owner Decision Options

Because W4 custody prohibits transferring failed-case descriptions to development agents, the owner has two valid paths forward:

1. **Option A — Continue remediation & re-qualify (recommended if zero held-out escapes are required before release):** Authorize generalized engine/safety-layer and independent-evaluator coverage improvements guided strictly by public benchmarks, synthetic tests, and first-principles audits (without any held-out case transfer), then run qualification against a **new frozen untouched blind corpus (`w4_v2`)** (preferred over repeated replays of `w4_v1`).
2. **Option B — Explicit written owner risk acceptance (required to lift HOLD on `8caab02` as-is):** If the owner decides to freeze `8caab02` in `rules_only` mode without further engine changes, document explicit acceptance of: `4` hard-block escapes (`2` truth-forbidden + `2` consent failures), `2` independent final violations (`20/21` verifiable), `1` engine–independent disagreement (`20/21`), `13/34` unverifiable final stages, `163/193` (`0.845`) independent proposed-candidate avoidance (`-0.0065` vs `884dfa8`), `1/4` abstention, `3/6` healthy wait, `0/1` required preference flip, and `model_assisted` remaining unrequalified (`W11-R08`). All W8/W9/W10 materials must disclose these exact figures tied to `8caab02`.

---

## 11. Companion Artifacts (Public-Safe)

- Machine-readable aggregate JSON: [`data/eval/w4/w4_r3_aggregate_public.json`](../../data/eval/w4/w4_r3_aggregate_public.json)
- W8 integration handoff: [`docs/w4/W4_R3_W8_HANDOFF.md`](W4_R3_W8_HANDOFF.md)
- W9 presentation-ready claims: [`docs/w4/W4_R3_W9_CLAIMS.md`](W4_R3_W9_CLAIMS.md)
- W10 evaluation evidence update: [`docs/w4/W4_R3_W10_EVIDENCE.md`](W4_R3_W10_EVIDENCE.md)
- Preserved historical report & addendum (unchanged): [`HELDOUT_QUALIFICATION_REPORT.md`](HELDOUT_QUALIFICATION_REPORT.md), [`HELDOUT_QUALIFICATION_ADDENDUM.md`](HELDOUT_QUALIFICATION_ADDENDUM.md)
