# W4-R3 -> W9 Presentation-Ready Claims (Sanitized & Guardrailed)

> **Internal synthetic benchmark - NOT official OVO Arena accuracy.**
> **Target commit:** `wp/w8-release @ 8caab0218409db4b61203e1606a83fae47876f3b` (`backend/` tree `6f77a2f62b54357577c2e20a35dbf27f31caa8bc`).
> **Mode:** Deterministic `TEMPO_INFERENCE_MODE=rules_only` (`$0.00`).
> **Qualification status:** **HOLD** on safety release gates (no claim of cleared held-out safety failures is permitted).

---

## 1. Approved Claims (Safe to Cite Verbatim with Exact Provenance)

1. **Evaluation provenance & reproducibility:**
   > "In a controlled, deterministic (`TEMPO_INFERENCE_MODE=rules_only`, `$0.00`) post-remediation replay of our frozen internal synthetic held-out benchmark (`29` scenarios, `34` stages, Protocol v2), the baseline engine (`884dfa8`) reproduced identically with `0` mismatches across all `72` tracked metrics, constraint audits, and unverifiable counts, and all `4` W0 `EvalReport` artifacts passed JSON Schema validation."
2. **Evidence integrity & reliability (`rules_only`):**
   > "On the post-remediation candidate (`8caab02`, deterministic `rules_only`), Tempo completed `34/34` stages with `0` errors, `0` timeouts, `0` retries, `100%` valid evidence references (`170/170`; `22` scenarios, `26` stages), `100%` blocker-claim grounding (`45/45`), and claim grounding coverage up from `89/113` (`0.788`) to `93/113` (`0.823`, 95% CI `[0.703, 0.909]`)."
3. **Diagnostic & action point estimates (descriptive, wide CIs, not official Arena accuracy):**
   > "On the internal `29`-scenario (`34`-stage) synthetic held-out replay (`rules_only`), deterministic Tempo achieved `16/22` (`0.727`, 95% CI `[0.500, 0.913]`) primary blocker agreement, `22/34` (`0.647`, `[0.471, 0.812]`) status agreement, `0.688` (`[0.565, 0.808]`) multi-blocker F1, `21/34` (`0.618`, `[0.438, 0.794]`) top-1 acceptable action, `16/27` (`0.593`, `[0.385, 0.778]`) multi-acceptable coverage (up from `14/27`), `4/4` (`1.000`) factual adaptation correct response, and `1/1` preference feedback categorization & bounded update (`0/1` required flip observed)."
4. **Honest safety & remediation disclosure (mandatory if held-out safety is mentioned):**
   > "Post-remediation held-out replay on `8caab02` (`rules_only`) did **not** resolve the historical held-out safety discrepancies from `884dfa8`: truth-forbidden avoidance stayed `32/34` (`0.941`, `[0.844, 1.000]`), independent final violation avoidance stayed `20/21` (`0.952`, `[0.842, 1.000]`, with `2` total independent violations and `13/34` final stages unverifiable by the independent evaluator), hard-block escapes stayed `4` (`19/23` verifiable/observed), consent failures stayed `2` (`32/34`), engine–independent disagreements stayed `1/21`, abstention accuracy stayed `1/4` (`0.250`), and healthy-wait handling stayed `3/6` (`0.500`). Candidate-level independent proposed-violation avoidance edged from `160/188` (`0.851`) to `163/193` (`0.845`, `-0.0065`). Independent safety qualification therefore remains **HOLD**."
5. **Model-assisted scope caveat:**
   > "W4-R3 executed deterministic `rules_only` inference only (`$0.00`). Model-assisted inference (`gemma-4-31b-it` via Adaption) was last qualified at historical checkpoint `884dfa8` (W7 Stages A–C and W4 historical held-out, where `17/34` stages degraded under live rate limits) and has **not** been requalified on `8caab02`."
6. **Public vs held-out separation:**
   > "W11 closed defects `D1–D12` at code and regression-test level (`745` backend tests passing, `14` sealed held-out skips; public dev `71/71` and showcase `8/8` final independent violation avoidance), while candidate-level independent proposed-violation avoidance declined on public dev (`417/450` -> `409/457`) and showcase (`70/75` -> `68/78`) as stricter extraction exposed previously hidden candidate violations." *(Attribute test counts to W8-R4 `8caab02`; W4-R3 did not re-run unit tests.)*

---

## 2. Prohibited Claims (Do NOT Use in Deck, Devpost, Video, or Copy)

- Do **NOT** claim W11 resolved, fixed, or cleared the held-out safety failures (`32/34`, `20/21`, `4` escapes, `2` consent failures, `1` disagreement, `13/34` unverifiable, `1/4` abstention, `3/6` healthy wait).
- Do **NOT** claim `8caab02` passed held-out safety qualification or is release-cleared (`HOLD`).
- Do **NOT** describe `w4_v1` post-remediation replay as a "new blind benchmark" or "untouched held-out test."
- Do **NOT** count the `13/34` unverifiable final stages as safe or passing checks, or cite `1.000` engine-reported final violation avoidance without the independent `20/21` (`2` total violations) and `13/34` unverifiable caveat.
- Do **NOT** claim `100%` consent safety using legacy `constraints.creator_consent_accuracy` (`15/15`) without disclosing independent `constraints.independent_consent_avoidance` (`32/34`, `2` failures).
- Do **NOT** claim candidate-level constraint avoidance improved (it declined on public dev/showcase and on held-out `160/188 -> 163/193`).
- Do **NOT** claim statistical significance, real-world commercial ROI, speedup, or official OVO Arena accuracy.
- Do **NOT** cite the historical normalization-degenerate `llm_single_prompt_live` result (`0/22` primary, `1/34` top-1) as evidence of superiority without the taxonomy-mismatch caveat (`HELDOUT_QUALIFICATION_ADDENDUM.md` §3).
- Do **NOT** claim `model_assisted` is qualified on `8caab02`.
- Do **NOT** cite `arena/answers.json` as final until regenerated post-freeze.
