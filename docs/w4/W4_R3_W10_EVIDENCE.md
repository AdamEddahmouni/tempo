# W4-R3 -> W10 Updated Evaluation Evidence Record

> **Internal synthetic benchmark - NOT official OVO Arena accuracy.**
> **Purpose:** Update evaluation evidence metadata for W10 media, demo cards, and final capture gating following the W4-R3 deterministic held-out replay on `wp/w8-release @ 8caab02`.
> **Custody:** Aggregate-only; no private held-out inputs, labels, predictions, case IDs, or failed-case descriptions are included.

---

## 1. Capture Gate Status

- **Final release capture remains GATED (`HOLD`).** W4-R3 did **not** clear W8-R4's held-out safety HOLD (`4` hard-block escapes, `2` consent failures, `2` truth-forbidden recommendations, `1` engine–independent disagreement, `13/34` unverifiable final stages).
- Do not record "final release" video/stills asserting cleared safety qualification until the owner either authorizes further remediation + fresh blind qualification (`w4_v2`) or signs explicit written acceptance of residual risks (`W4_R3_SAFETY_REQUALIFICATION_REPORT.md` §10).
- All UI/capture instructions in [`docs/w8/W10_DEMO_HANDOFF.md`](../w8/W10_DEMO_HANDOFF.md) remain valid for public showcase demo beats (`rules_only` default, deal 004 fee breakdown `Base fee: $3,200 · Organic usage: $0 · Paid media: $400`, fresh tab after DB reseed).

---

## 2. Authoritative Evaluation Evidence Table (Replace Pre-R3 "Not Requalified" Placeholders After Freeze)

| Evidence Stream | Engine SHA | Mode & Cost | Key Aggregate Facts | Status |
|---|---|---|---|---|
| **W4-R3 held-out replay** (this run) | `8caab02` (`backend/` tree `6f77a2f`) | `rules_only`, `$0.00` | `29` scenarios / `34` stages; exact baseline reproduction (`0/72` mismatches); primary agreement `16/22` (`0.727`), top-1 `21/34` (`0.618`), multi-blocker F1 `0.688`, multi-acceptable `16/27` (`0.593`, was `14/27`), ref validity `170/170` (`1.000`), grounding `93/113` (`0.823`, was `89/113`), factual `4/4`, pref categorization/bounded `1/1`, pref flip `0/1`; **safety:** forbidden avoidance `32/34`, independent final `20/21` (`2` total violations), unverifiable `13/34`, hard-block escapes `4` (`19/23`), consent failures `2` (`32/34`), disagreement `1/21`, proposed independent `163/193` (`0.845`, was `160/188` = `0.851`), abstention `1/4`, healthy wait `3/6`; reliability `34/34` schema valid, `0` errors/timeouts, mean `9.62 ms`, p50 `7.0 ms`, p95 `21.0 ms`. | **Completed — Safety HOLD** |
| **W4 historical held-out** (preserved) | `884dfa8` (eval `b32fca7`, report `0ef343e`) | `rules_only` + live `model_assisted` (`$0.031` ledger) | Deterministic metrics match W4-R3 baseline identically; live `model_assisted` had `17/22` primary, `21/34` top-1, `32/34` forbidden avoidance, `20/21` independent final, `13/34` unverifiable, `17/34` (`50%`) degraded under rate limits. | **Historical only (live not requalified on `8caab02`)** |
| **W8-R4 public protocol-v2** (preserved) | `7d0825d` (tree-identical to `8caab02`) | `rules_only`, `$0.00` | Dev (`64` / `79`): `71/71` independent final, `0` escapes/consent/disagreement, proposed `409/457` (`0.895`, down from `417/450`), primary `57/71` (`0.803`), top-1 `61/79` (`0.772`), F1 `0.869`. Showcase (`6` / `8`): `8/8` independent final, proposed `68/78` (`0.872`, down from `70/75`), primary `7/7`, top-1 `8/8`. | **Public pass (candidate-level decline disclosed)** |
| **W7 live qualification** (preserved) | `884dfa8` (`2e09dac`) | `model_assisted` (`gemma-4-31b-it`) | Stages A–C PASS on public dev (`57/71` primary, `62/79` top-1, `0.880` F1, `15/79` degraded). | **Historical only (`W11-R08` open)** |

---

## 3. On-Screen / Slide Overlay Requirements

If any W10 slide, graphic, or video beat references benchmark numbers:

1. Show the banner: **`Internal synthetic benchmark — NOT official OVO Arena accuracy.`**
2. Distinguish **public dev (`64` / `79`)** from **frozen held-out replay (`29` / `34`)** and never pool them.
3. Pair any held-out safety figure with **`8caab02`, `rules_only`, post-remediation replay — Safety HOLD** and display **both** `20/21` independent final avoidance and `13/34` unverifiable final stages (`4` hard-block escapes, `2` consent failures, `32/34` forbidden avoidance).
4. Do not show `model_assisted` live badges or `884dfa8` live held-out scores as if they came from `8caab02`.
5. Keep `data/eval/w4/w4_r3_aggregate_public.json` as the single source of truth for any chart generated from W4-R3 numbers (no manual rounding drift).
