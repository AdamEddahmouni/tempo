# W7 Credit Budget & Final Ledger Reconciliation

**Workstream:** W7 / W4 | **Status:** Final reconciled ledger (`2026-12-19`, W8-R3 consolidated)
**Account:** `~1,500` credits at activation -> **`1,495.530780` credits remaining** (`VERIFIED` via free Adaption `estimate=True` balance probe after W4 held-out completion; `4.469220` credits total spent across all phases; `500.0`-credit reserve floor intact).

## Final post-qualification reconciliation (`data/adaption/BUDGET_LOG.md`)

- **Phase A + B + B2 initial verification (`2026-12-18`):** `$0.044588` reported across `112` calls; balance `1,499.922480`.
- **Phase 4B / E1 development probes (`2026-12-18..19`):** `0.201284` credits balance delta; balance `1,499.721196`.
- **Phase 5A — E2 Adaptive Data pilot (`wp/w7-adaptive-data @ b3cc89b`):** `4.000000` credits (`adapt_with_expand` `2.0` + `invent` `2.0`, `60` rows generated, `0` accepted, corpus declined, no training); balance `1,495.721196`.
- **W7 Final integrated live qualification Stages A–C (`wp/w7-final-qual @ 2e09dac`, engine `884dfa8`):** `720` ledger rows (`693` success, `27` HTTP-429), `$0.159353` reported (`+$0.020996` unknown-cost 429 bound = `$0.180349` worst case; `0.159701` actual balance delta); balance `1,495.561495`.
- **W4 Single blind held-out qualification (`wp/w4-heldout-qual @ 0ef343e`, engine `884dfa8`):** `127` ledger rows (`115` success, `12` errors), `$0.030655` ledger reported (`+$0.011877` unknown-cost bound = `$0.042533` worst case; `0.030715` observed balance delta); final balance **`1,495.530780` credits**.

*(Historical pre-spend planning proposal preserved below for audit traceability.)*

---

## 1. What is actually known

| Item | Value | Evidence |
|---|---|---|
| Credits on the account | ~1,500 (at activation) | `REPORTED` |
| Credit value | 1 credit = $1 platform usage | `REPORTED`; docs express prices in credits |
| Expiry | None; balance carries over | `VERIFIED` (FAQ) |
| Hosted inference | Per 1M tokens, model table | `VERIFIED` |
| Expand / augmentation | 1 credit per 100 rows per block | `VERIFIED` (Adaptive Data `expand`) |
| Dataset adaptation | Per request, `estimate=True` quote | `VERIFIED` mechanism, price `OPEN` |
| Dataset generation (invent) | Per request, `estimate=True` quote | `VERIFIED` mechanism, price `OPEN` |
| AutoScientist training | No public estimate endpoint; app order summary | `VERIFIED` absence, price `OPEN` |
| Quality evaluation | Not separately priced in docs | `OPEN` |

Current balance: **1,499.92248 credits** - `VERIFIED` 2026-12-18 from the free invent-estimate response (`available_credits`). Re-check before every phase.

**Measured 2026-12-18 (Phase A+B complete):** 46 successful inference calls, **$0.009831 (~0.01 credits)**. Credentials were later corrected (the first key was rejected 401 and cost nothing).

**Measured 2026-12-18 (Phase B2 complete):** 66 qualification calls, **$0.034758**. Ledger cumulative: 112 entries, 111 successes, **$0.044588 reported**; 1 recorded failure with unknown cost bounded at **$0.000942**. Balance delta from 1,500 (if the start was exact): 0.07752 credits, i.e. ~0.033 unreported failure/retry cost (`ASSUMPTION` on the start balance). Conservative all-in total stays **below 0.1 credits**. The 500-credit reserve is untouched.

**Verified pricing signal:** invented dataset generation is ~**0.1 credit/row** (free estimates: 4 credits for 40 rows, 20 for 200). `expand` is 1 credit/100 rows. Adaptation and training prices remain `OPEN` until estimated per job.

---

## 2. Cost model

### 2.1 Inference (known unit prices)

`cost = input_tokens/1e6 * input_rate + output_tokens/1e6 * output_rate`

Assumed decision-cycle token profile (`ASSUMPTION`, to be replaced by the ledger after Phase B):

| Role | Input tokens | Output tokens |
|---|---|---|
| EXTRACT_CLAIMS | 2,500 | 600 |
| DIAGNOSE | 3,000 | 700 |
| PROPOSE_ACTIONS | 3,500 | 800 |
| EXPLAIN | 3,000 | 600 |
| **Total** | **12,000** | **2,700** |

Per decision:

| Model mix | Input cost | Output cost | Total |
|---|---|---|---|
| All `qwen3.5-397b` | 12,000 x 0.55/1M = 0.0066 | 2,700 x 3.50/1M = 0.00945 | **~$0.016** |
| All `gemma-4-31b-it` | 12,000 x 0.09/1M = 0.00108 | 2,700 x 0.34/1M = 0.00092 | **~$0.002** |
| Mixed (qwen + gemma explain) | ~0.0059 | ~0.0088 | **~$0.015** |

With a 20% retry allowance, ~$0.02 per decision on the strong model. 100 decisions ~ 2 credits; 1,000 decisions ~ 20 credits. **Inference is cheap relative to the credit pool** - quality should win over penny-pinching here, but the ledger decides.

### 2.2 Dataset work (unknown per row; known for Expand)

- Adapt/invent: request `estimate=True`; spend only if `estimated_credits <= cap`.
- Expand: rows/100 credits. Examples: 500 rows = 5 credits; 2,000 = 20; 8,000 = 80; 20,000 = 200.
- Consequence: AutoScientist augmentation toward 20,000 rows is a **200+ credit decision by itself** and must be justified against the 1,500 pool. Prefer the 1,000-row minimum path for a small model.

### 2.3 Training (unknown)

No formula is published. Planning envelope only: **150-300 credits** for a small-model, 1-2 iteration, ~1,000-row LoRA run, based on the augmentation component plus an unknown training component. This is an `ASSUMPTION`, not a quote. The run is authorized only after Adam reads the app's real estimate.

---

## 3. Phased allocation proposal

Caps are per phase; unused amounts roll into the reserve. All spending requires Adam's authorization.

| Phase | Purpose | Cap (credits) | Gate |
|---|---|---|---|
| **A - Verification & smoke** | Provider adapter live: 4 roles x 1 call, auth/usage check, dataset `estimate=True` calls (free) | **5** | Key configured |
| **B - Baseline inference** | E1 + E1b on ~10-20 dev scenarios; latency/cost table | **40** | A passes, JSON valid |
| **C - Data quality** | E2 adaptation + expansion + quality eval on dev corpus | **200** | W3 dev corpus frozen; W4 held-out frozen; estimate under cap |
| **D - Specialized model** | E3 AutoScientist (only if B/C justify it) | **300** | Baseline evidence, real app estimate, explicit approval |
| **E - Qualification** | Held-out runs of Adaption variants through W4; repeat for variance | **60** | Frozen test set; D done or skipped |
| **F - Reserve** | Final eval, demo, variance, surprises | **500 minimum** | Held until the end |

Total planned ceiling: 605 credits + 500 reserve = 1,105, leaving ~395 unallocated buffer against the reported 1,500. If the verified balance is lower, scale C and D down first; never touch F.

### Decision rules

1. No phase starts if the verified balance minus the phase cap would fall below 500.
2. Phase D is skipped if E1 shows the prompted model already meets quality thresholds, or if the training estimate exceeds its cap.
3. Any single job over 50 credits needs a fresh estimate and a fresh "go" from Adam.
4. Stop-all trigger: two consecutive failed/aborted experiments, or the ledger shows > 25% of spend with no measurable quality gain.

---

## 4. Unexpected-charge risks

| Risk | Mitigation |
|---|---|
| Augmentation rows billed beyond the plan (Expand 1 credit/100 rows) | Always pass explicit small counts; never "target 20k" by default |
| Retries double-charging an adapt/invent job | `idempotency_key` on every costly call |
| Evaluation runs billed separately | Read estimate; small `max_rows` first |
| Training iterations each billed | `max_iterations <= 2`; cancel on time box |
| Long jobs continuing after an agent stops waiting | Record job IDs; poll via registry; cancel explicitly when abandoning |
| Balance already lower than reported | Check the app before every phase |

---

## 5. Accounting

Every spend is appended to `data/adaption/usage.jsonl` (inference) and `data/adaption/jobs.jsonl` (jobs) with: timestamp, phase, experiment ID, job/response ID, model or operation, credits/USD, balance after if known. `data/adaption/BUDGET_LOG.md` keeps the running total and the authorization trail (who approved, when, cap).

---

## 6. What we will not do

- Spend credits because they exist.
- Buy credits or subscriptions.
- Launch training without an estimate and approval.
- Put Adaption on the critical path of the demo.
- Count Adaption's internal win rate as competition performance.
