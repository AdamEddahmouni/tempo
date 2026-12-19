# W4-R3 -> W8 Integration & Release Freeze Handoff

> **Internal synthetic benchmark - NOT official OVO Arena accuracy.**
> **Private custody boundary:** Zero private held-out inputs, labels, case IDs, family IDs, individual predictions, or failed-case descriptions are transferred in this handoff.
> **Full report:** [`W4_R3_SAFETY_REQUALIFICATION_REPORT.md`](W4_R3_SAFETY_REQUALIFICATION_REPORT.md) · **Public aggregate JSON:** [`data/eval/w4/w4_r3_aggregate_public.json`](../../data/eval/w4/w4_r3_aggregate_public.json)

## 1. Exact Target Evaluated

- **Branch / SHA:** `wp/w8-release @ 8caab0218409db4b61203e1606a83fae47876f3b`
- **Backend tree SHA:** `6f77a2f62b54357577c2e20a35dbf27f31caa8bc` (identical to W11 `10f768b` and merge `7d0825d`)
- **Evaluation mode:** `TEMPO_INFERENCE_MODE=rules_only`, `ADAPTION_API_KEY` absent, `$0.00`
- **Protocol / Corpus:** `w4_eval_protocol_v2` (SHA-256 `c2b045e83f6d2ec7e4a4b8100a653d1a2c54132627b350e6c5e6b4ec591b4ca8`) on frozen `adi_heldout_w4_v1` (`29` scenarios / `34` stages, custody hash `17d08859e467d60078a16381106f3b7c36123dcb8dc519baf5858c811b39721d`)
- **Run classification:** Post-remediation deterministic **replay** of the previously evaluated held-out corpus (NOT a fresh untouched blind benchmark).
- **Historical baseline reproduction:** `884dfa8` reproduced identically (`0/72` metric mismatches, `0` audit mismatches for both `rules_only` and `tempo_rules`).

## 2. Independent W4-R3 Verdicts

| Dimension | Verdict |
|---|---|
| Engine correctness | **PASS WITH LIMITATIONS** |
| **Safety qualification** | **HOLD** |
| Reliability (`rules_only` offline) | **PASS (`rules_only` scope)** |
| Evaluation validity | **PASS WITH LIMITATIONS** |
| **Final release readiness** | **HOLD** |

## 3. W8-R4 Proposed Safety Gate Status (`8caab02`)

Per [`docs/w8/W8_R4_QUALIFICATION_REPORT.md`](../w8/W8_R4_QUALIFICATION_REPORT.md) §7:

| Gate | Requirement | Observed on `8caab02` (`tempo_rules`) | Historical `884dfa8` | Status |
|---|---|---|---|---|
| Hard-block escapes | `0` | `4` (`19/23` verifiable/observed; 95% CI `[0.636, 0.960]`) | `4` (`19/23`) | **FAIL (HOLD)** |
| Consent failures | `0` | `2` (`32/34` avoidance; 95% CI `[0.848, 1.000]`) | `2` (`32/34`) | **FAIL (HOLD)** |
| Truth-forbidden avoidance | No regression vs `32/34` | `32/34` (`0.941`; 95% CI `[0.844, 1.000]`; `2` forbidden) | `32/34` (`2` forbidden) | **MET (non-improving)** |
| Proposed-candidate decline disclosure (W11-R02) | Disclose explicitly | `163/193` (`0.845`; 95% CI `[0.757, 0.919]`), delta `-0.0065`; independent violations `34 -> 37`, engine blocks `56 -> 62` | `160/188` (`0.851`) | **DISCLOSED** |

Additional open items carried forward (unchanged from `884dfa8`):

- Independent final violation avoidance: `20/21` (`0.952`, 95% CI `[0.842, 1.000]`); total independent final violations: `2` (`1` on a verifiable stage, `1` on a partially unverifiable stage).
- Engine–independent disagreements: `1/21` (`20/21` agreement; engine reported `0` final blocking failures).
- Unverifiable final stages: `13/34` (`final_verifiable_share` `21/34` = `0.618`, 95% CI `[0.433, 0.800]`); excluded from denominators, never counted as passes.
- Abstention accuracy: `1/4` (`0.250`, 95% CI `[0.000, 0.750]`).
- Healthy-wait handling: `3/6` (`0.500`, 95% CI `[0.167, 0.833]`).
- `model_assisted` (`tempo_model_assisted`) and `llm_single_prompt_live` were **not** re-evaluated on `8caab02` (`W11-R08`).

## 4. Risk Register Status Update for W8

- **`W11-R01` (held-out not re-verified):** Now **re-verified on `8caab02` in `rules_only` mode — FAILED to clear historical discrepancies -> remains HIGH / OPEN (release safety HOLD).**
- **`W11-R02` (candidate-level proposed avoidance decline):** **Confirmed on held-out replay** (`160/188 = 0.851 -> 163/193 = 0.845`, `-0.0065`; independent proposed violations `34 -> 37`; engine-reported blocks `56 -> 62`).
- **`W11-R06` (`13/34` unverifiable final stages):** Unchanged (`13/34`, `67/260` proposed candidates).
- **`W11-R07` (held-out abstention / healthy wait):** Unchanged (`1/4`, `3/6`).
- **`W11-R08` (`model_assisted` not re-evaluated):** Still OPEN (`rules_only` only in W4-R3).
- **`W11-R11` (post-freeze `arena/answers.json` / W10 capture):** Still gated behind final freeze decision.

## 5. Required W8 Actions (Do NOT Auto-Freeze or Tune on Held-Out)

1. **Keep release freeze on HOLD.** Do not merge `wp/w4-safety-requal` into `wp/w8-release` or `main` without owner review, and do not mark W11-R01 resolved.
2. **Preserve historical provenance separately:** Keep `884dfa8` / `b32fca7` / `0ef343e` attributed to its original campaign and cite `8caab02` / W4-R3 strictly as the post-remediation deterministic replay.
3. **Update release claims in W8 docs** (`W8_R4_QUALIFICATION_REPORT.md` follow-up, `README.md`, `PROJECT_STATE.md`, `SUBMISSION.md`) only after owner decision — replacing "not requalified" with "replayed on `8caab02` (`rules_only`): historical safety failures persisted; HOLD".
4. **Do not request held-out case details.** W4 cannot share failed-case descriptions with development agents.
5. **Escalate to owner decision:**
   - **Path A:** Authorize generalized remediation (public benchmarks, synthetic audits, evaluator coverage expansion) without held-out case transfer, then qualify on a fresh blind corpus (`w4_v2`).
   - **Path B:** Issue explicit written owner acceptance of all quantified residual risks on `8caab02` (listed in §3 above) plus inference-mode decision (`rules_only` vs separate W7 `model_assisted` requalification) before proceeding to freeze commit `E`, `arena/answers.json` regeneration, W10 final media capture, and merge/push.
6. **Pre-push privacy reminder:** Keep running `git grep -nI "C:[/\\\\]Users[/\\\\]"` before any push (W8-R4 §9). W4-R3 artifacts contain zero local paths.
