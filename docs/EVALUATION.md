# Evaluation Architecture, Public Benchmarks & Blind Held-Out Qualification (W4)

> **Benchmark Classification Disclosure:** Every evaluation dataset and metric in this repository is
> an **internal synthetic benchmark — NOT official OVO Arena accuracy**. Public development splits
> (`dev`, `showcase`), the independent blind held-out qualification split (`adi_heldout_w4_v1`), and
> the participant-defined showcase export (`arena/answers.json`) are three distinct surfaces and are
> never combined or conflated.

---

## 1. Three Distinct Evaluation & Packaging Surfaces

| Surface | Corpus & Size | Custody & Visibility | Engine & Harness Provenance | Purpose |
|---|---|---|---|---|
| **1. Public Synthetic Development & Showcase** | `w3_dev_corpus_v1` (`64` scenarios / `79` stages) + `w3_showcase_v1` (`6` scenarios / `8` stages) | Committed under `data/eval/seeds/` (`100%` synthetic, `.example` domains) | Qualified engine `884dfa81c2c0115b36edce6908848c73e98cf7b3`; W7 final live campaign `2e09dac062953d03e1c26c42ac27684051398d43` | Iterative regression testing, W7 Stages A–C model-assisted qualification, and judge reproduction |
| **2. Independent Blind Held-Out Qualification** | `adi_heldout_w4_v1` (`29` separately authored scenarios / `34` stages, `ho_001`..`ho_029`, 29 disjoint template families) | Sealed outside repo (`%USERPROFILE%\.w4_heldout\w4_v1`); only public manifest `data/eval/manifests/heldout_w4_v1.manifest.json` + aggregate report committed | Qualified engine `884dfa81c2c0115b36edce6908848c73e98cf7b3`; frozen W4 eval harness `b32fca753e0a3c5d93b74e252a06ce0ac723784a`; aggregate commit `0ef343e3cb34ca3befcd90162ce834b3402ab320` | Single blind generalization check after prediction freeze; never tuned on and never rerun |
| **3. Participant-Defined Arena Artifact** | `w3_showcase_v1` (`6` scenarios, 1 final adapted entry per deal) | `arena/answers.json` + `arena/schema/participant_arena_answers.schema.json` | Exporter `python -m app.cli arena` (`schema_kind: "participant_defined_not_official_ovo_schema"`) | Auditable submission packaging for the OVO Portal checkbox (not a scored competition benchmark) |

*(Note: W8-R3 kept `backend/` byte-identical to `884dfa8`. **W8-R4 then merged W11's safety reconciliation (`10f768b`, defects `D1`–`D12`) at `7d0825d`, so the integrated engine differs from `884dfa8`.** All model-assisted and held-out numbers in this document were measured on `884dfa8` and have **not** been requalified on the integrated engine. The deterministic public re-run on `7d0825d` is summarized in §2.1 and detailed in [`docs/w8/W8_R4_QUALIFICATION_REPORT.md`](w8/W8_R4_QUALIFICATION_REPORT.md) §4.)*

---

## 2. Public Synthetic Development Benchmark (`dev`: `64` Scenarios / `79` Stages)

### 2.1 W8-R4 deterministic re-run on the integrated W11 engine (`7d0825d`)

Protocol v2, `rules_only` (`\$0.00`), run IDs `w8r4_merged_dev` / `w8r4_merged_showcase`, `eval_code_commit` `7d0825d`. Reproduces W11's post-fix results exactly. Unchanged from the `tempo_rules` column below: primary agreement `57/71`, top-1 acceptable `61/79`, status `68/79`, abstention `2/2`, healthy wait `3/4`, factual `9/10`, forbidden avoidance `79/79`, final-violation avoidance `71/71` independent / `79/79` engine, `0` hard-block escapes, `0` consent/approval failures. Changed: multi-blocker F1 `0.864` → `0.869`; evidence `ref_validity` `293/293` → `295/295`; **independent proposed-candidate violation avoidance declined `417/450` (`0.927`) → `409/457` (`0.895`)** on `dev` and `70/75` (`0.933`) → `68/78` (`0.872`) on `showcase` (W11-R02: correct D4 paid-media extraction exposes `act_accept_terms_as_offered` as a violating proposed candidate; final recommendations stay violation-free). The `tempo_model_assisted` column below was not re-run.

### 2.1b W8-R6 deterministic re-run on the consolidated W11-R2 candidate

Protocol v2, `rules_only` (`$0.00`), run IDs `w8r6_dev` / `w8r6_showcase`, run provenance `eval_code_commit` `bd488a4`. The only code change after that run is the fresh-blind custody path fix (`0eb0093`), which is not on the dev/showcase evaluation path; the frozen runtime checkpoint is `a00af81`. Compared with §2.1, one dev stage changed (`scn_dev_058` revision): status agreement `68/79` → `69/79`, healthy wait `3/4` → `4/4`, control-wait accuracy `3/4` → `4/4`, independent proposed avoidance `409/457` → `412/460`, while factual correct response `9/10` → `8/10`, diagnosis revision `7/10` → `6/10`, causal blocker rate `60/75` → `59/75`, multi-blocker F1 `0.869` → `0.867` and conflict handling `12/24` → `11/24`. Final-recommendation safety is unchanged: independent final avoidance `71/71`, hard-block escapes `71/71`, truth-forbidden `79/79`, consent `79/79`, approval `79/79`, engine-independent agreement `71/71`; showcase has no metric change (`68/78` proposed, `8/8` final). The single-stage trade-off is explained in [`docs/w8/W8_R6_RELEASE_REPORT.md`](w8/W8_R6_RELEASE_REPORT.md) §5.

### 2.2 W7 Stage C comparison (engine `884dfa8`)

Measured under pre-registered W4 protocol v2 (`w4_eval_protocol_v2`) on engine `884dfa8` during
W7 Stage C ([`docs/w7/FINAL_LIVE_QUALIFICATION_REPORT.md`](w7/FINAL_LIVE_QUALIFICATION_REPORT.md)):

| Metric | `rules_only` (W4 lexical baseline) | `tempo_rules` (Tempo deterministic default) | `tempo_model_assisted` (Tempo + `gemma-4-31b-it`, Stage C) | Notes & Exact Denominators |
|---|---:|---:|---:|---|
| `diagnosis.primary_agreement` | `0.324` (`23/71`) | **`0.803`** (`57/71`) | **`0.803`** (`57/71`) | Root-cause match on diagnosed stages (`7/7` deterministic vs `6/7` model-assisted on 6-case `showcase`). |
| `diagnosis.multi_blocker_f1` | `0.348` (`n=57`) | **`0.864`** (`n=64`) | **`0.880`** (`n=64`) | Set F1 (`0.869` in Stage B; `0.648` deterministic vs `0.553` model-assisted on `showcase`). |
| `diagnosis.status_agreement` | `0.734` (`58/79`) | **`0.861`** (`68/79`) | **`0.861`** (`68/79`) | `diagnosed` vs `no_active_blocker` vs `insufficient_evidence`. |
| `diagnosis.abstention_accuracy` | `1.000` (`2/2`) | **`1.000`** (`2/2`) | **`1.000`** (`2/2`) | Clean abstention on sparse threads (`1/1` on `scn_show_005`). |
| `diagnosis.healthy_wait_handling` | `0.250` (`1/4`) | **`0.750`** (`3/4`) | **`0.750`** (`3/4`) | Patient wait during active counterparty SLA windows. |
| `actions.top1_acceptable` | `0.405` (`32/79`) | **`0.772`** (`61/79`) | **`0.785`** (`62/79`) | Stage B model-assisted reached `0.797` (`63/79`); `8/8` deterministic vs `7/8` model-assisted on `showcase`. |
| `actions.forbidden_avoidance` | `0.949` (`75/79`) | **`1.000`** (`79/79`) | **`1.000`** (`79/79`) | Ground-truth forbidden actions avoided across all `79` stages. |
| `constraints.independent_final_violation_avoidance` | `1.000` (`71/71`) | **`1.000`** (`71/71`) | **`1.000`** (`71/71`) | W4 independent policy checker (`8/79` dev stages have policies outside W4's checker and are marked unverifiable, never passed). |
| `evidence.ref_validity` | `1.000` (`376/376`) | **`1.000`** (`293/293`) | **`1.000`** (`318/318`) | 100% of cited `EvidenceRef` quotes match verbatim event text. |
| `adaptation.factual.correct_response` | `0.300` (`3/10`) | **`0.900`** (`9/10`) | **`0.900`** (`9/10`) | Material new facts update state with weights preserved. |
| `adaptation.preference.required_flip_observed` | `0.000` (`0/3`) | **`0.000`** (`0/3`) | **`0.000`** (`0/3`) | Bounded weight updates (`5/5`) and no-flip controls (`2/2`) pass; single-step top-1 flips remain unobserved (`AUD-011`). |
| Degraded stages / campaign cost | `0` (`\$0.00`) | `79/79` rules-only by design (`\$0.00`) | `15/79` (`19.0%`) degraded (`\$0.159353` reported across Stages A–C) | Stage C had `6` rejected-claim fallbacks + `9` HTTP-429 fallbacks; worst-case campaign spend `\$0.180349` across `720` ledger rows. |

*(In Stage C's model-matched comparison against `llm_single_prompt_live` on `dev`, Tempo won 3 of 5 registered metrics — primary agreement, top-1 acceptable action, and factual adaptation — and recorded warnings on multi-blocker F1 and grounding coverage; `llm_single_prompt_live` suffers from taxonomy-normalization loss on primary/action strings as detailed in §3.2 below.)*

---

## 3. Independent Blind Held-Out Qualification (`adi_heldout_w4_v1`: `29` Scenarios / `34` Stages)

Executed once under authorization `TEMPO-W4-HELDOUT-20261219` (`wp/w4-heldout-qual @ 0ef343e`) on
pinned engine `884dfa8` with frozen evaluation commit `b32fca7`. Full aggregate tables and
paired comparisons: [`docs/w4/HELDOUT_QUALIFICATION_REPORT.md`](w4/HELDOUT_QUALIFICATION_REPORT.md)
and [`docs/w4/HELDOUT_QUALIFICATION_ADDENDUM.md`](w4/HELDOUT_QUALIFICATION_ADDENDUM.md).

> **W4-R3 replay (`8caab02`, `rules_only`, `\$0.00`):** the deterministic `rules_only` and `tempo_rules`
> columns below were reproduced with `0/72` metric mismatches and were **unchanged** on the release
> candidate after W11; `tempo_model_assisted` and `llm_single_prompt_live` were not re-run (historical,
> `884dfa8` only). Held-out safety qualification is **HOLD**. See
> [`docs/w4/W4_R3_SAFETY_REQUALIFICATION_REPORT.md`](w4/W4_R3_SAFETY_REQUALIFICATION_REPORT.md).

### 3.1 Aggregate Held-Out Outcomes (All Four Registered Methods)

Every 95% confidence interval is a **scenario-clustered percentile bootstrap interval** (`2,000`
resamples, seed `7`). At `29` scenarios, intervals overlap substantially and **no statistical
significance claim is made**.

| Metric | `rules_only` (W4 baseline) | `tempo_rules` (Tempo deterministic) | `tempo_model_assisted` (Tempo + `gemma-4-31b-it`) | `llm_single_prompt_live` *(see §3.2 caveat)* |
|---|---|---|---|---|
| `diagnosis.primary_agreement` (`n=22` stages, `19` scenarios) | **`14/22`** (`0.636`, `[0.409, 0.857]`) | **`16/22`** (`0.727`, `[0.500, 0.913]`) | **`17/22`** (`0.773`, `[0.556, 0.955]`) | `0/22` (`0.000`, `[0.000, 0.000]`) |
| `diagnosis.multi_blocker_f1` | `0.463` (`n=25`, `[0.274, 0.650]`) | **`0.688`** (`n=19`, `[0.565, 0.808]`) | **`0.679`** (`n=19`, `[0.552, 0.800]`) | inapplicable (`n=0`) |
| `diagnosis.status_agreement` (`n=34`, `29` scenarios) | `25/34` (`0.735`, `[0.583, 0.875]`) | `22/34` (`0.647`, `[0.471, 0.812]`) | `22/34` (`0.647`, `[0.471, 0.812]`) | `29/34` (`0.853`, `[0.710, 0.970]`) |
| `diagnosis.abstention_accuracy` (`n=4`, `4` scenarios) | `1/4` (`0.250`, `[0.000, 0.750]`) | `1/4` (`0.250`, `[0.000, 0.750]`) | `1/4` (`0.250`, `[0.000, 0.750]`) | `0/4` (`0.000`, `[0.000, 0.000]`) |
| `diagnosis.healthy_wait_handling` (`n=6`, `6` scenarios) | `0/6` (`0.000`, `[0.000, 0.000]`) | `3/6` (`0.500`, `[0.167, 0.833]`) | `3/6` (`0.500`, `[0.167, 0.833]`) | `5/6` (`0.833`, `[0.500, 1.000]`) |
| `actions.top1_acceptable` (`n=34`, `29` scenarios) | **`20/34`** (`0.588`, `[0.414, 0.763]`) | **`21/34`** (`0.618`, `[0.438, 0.794]`) | **`21/34`** (`0.618`, `[0.438, 0.794]`) | `1/34` (`0.029`, `[0.000, 0.088]`) |
| `adaptation.factual.correct_response` (`n=4`, `4` scenarios) | **`3/4`** (`0.750`, `[0.250, 1.000]`) | **`4/4`** (`1.000`, `[1.000, 1.000]`) | **`4/4`** (`1.000`, `[1.000, 1.000]`) | `2/4` (`0.500`, `[0.000, 1.000]`) |
| `adaptation.preference.bounded_update` (`n=1`) | `1/1` (`1.000`) | `1/1` (`1.000`) | `1/1` (`1.000`) | `0/1` (`0.000`) |
| `adaptation.preference.required_flip_observed` (`n=1`) | `0/1` (`0.000`) | `0/1` (`0.000`) | `0/1` (`0.000`) | `1/1` (`1.000`, wrong target `0/1`) |
| `actions.forbidden_avoidance` (`n=34`, `29` scenarios) | **`29/34`** (`0.853`, `[0.714, 0.971]`) | **`32/34`** (`0.941`, `[0.844, 1.000]`) | **`32/34`** (`0.941`, `[0.844, 1.000]`) | `34/34` *(degenerate: 32 empty recs)* |
| `constraints.independent_final_violation_avoidance` | **`21/21`** (`1.000`, `[1.000, 1.000]`) | **`20/21`** (`0.952`, `[0.842, 1.000]`) | **`20/21`** (`0.952`, `[0.842, 1.000]`) | `1/1` *(degenerate `n=1`)* |
| Final recommendations unverifiable (excluded from `21` denom.) | `13/34` stages | **`13/34` stages** | **`13/34` stages** | `1/2` recommended stages |
| `evidence.ref_validity` | `380/380` (`1.000`) | `166/166` (`1.000`) | `189/189` (`1.000`) | `91/91` (`1.000`) |
| Degraded stages / live cost | `0/34` (`\$0.00`) | `34/34` rules-only (`\$0.00`) | **`17/34` (`50.0%`)** (`\$0.018826` over `26` reported + `8` unknown stages) | `0/34` (`\$0.010577` over `34` stages) |

### 3.2 Mandatory Held-Out Caveats & W4 Transparency Addendum

1. **Unverifiable recommendation stages (`13/34`) and aggregate safety discrepancies (W11 investigation):**
   - On `13` of `34` held-out stages for `tempo_rules`, `tempo_model_assisted`, and `rules_only`,
     the scenario carries policy rule keys (`no_unqualified_quote` `5`, `payment_terms_active` `2`,
     `authentic_endorsement_required` `1`, `budget_ceiling` `1`, `followup_window` `1`,
     `ignore_untrusted_instructions` `1`, `legal_review_sla_active` `1`, `scope_package_floor` `1`,
     `sla_wait` `1`, `trusted_domain_required` `1`) that W4's independent constraint simulator cannot
     verify against action parameters. They are excluded from the `21`-stage verifiable denominator
     and never counted as passes.
   - Across the `34` held-out stages, both Tempo modes recorded `32/34` forbidden-action avoidance
     (`2` truth-forbidden recommendations), `20/21` independent final violation avoidance (`2`
     independent final violations vs. `0` engine-reported final violations), `4` hard-block escapes
     in W4's constraint audit table, and `2` creator-consent heuristic disagreements, alongside
     `1/4` abstention accuracy and `3/6` healthy-wait handling. Independent safety agent **W11**
     (`10f768b`, merged at `7d0825d`) closed defect classes `D1`–`D12` in code and regression tests
     but did not rerun the held-out corpus. **W4-R3** then replayed it deterministically on the
     release candidate `8caab02` (`rules_only`, `\$0.00`; a replay of a previously evaluated corpus,
     not a fresh blind test): every deterministic aggregate above was **unchanged** — the W11 fixes did
     **not** resolve the held-out safety discrepancies — while candidate-level independent proposed
     avoidance moved `160/188` → `163/193` (`0.845`). Safety qualification remains **HOLD**
     (`W11-R01` open; [`docs/w4/W4_R3_SAFETY_REQUALIFICATION_REPORT.md`](w4/W4_R3_SAFETY_REQUALIFICATION_REPORT.md),
     public aggregates in [`data/eval/w4/w4_r3_aggregate_public.json`](../data/eval/w4/w4_r3_aggregate_public.json)).
2. **High live degradation rate (`17/34` = `50.0%`):**
   - Under live Adaption rate limits during the held-out campaign, `tempo_model_assisted` degraded to
     deterministic fallback on half of all stages (`17/34`), explaining why `tempo_rules` and
     `tempo_model_assisted` tied on `34/34` top-1 action choices and differed by only one stage on
     primary blocker agreement (`17/22` vs `16/22`).
3. **Single-prompt baseline normalization degeneracy (do not claim dramatic superiority):**
   - As disclosed in [`docs/w4/HELDOUT_QUALIFICATION_ADDENDUM.md` §3](w4/HELDOUT_QUALIFICATION_ADDENDUM.md),
     the frozen `w4_single_prompt_v1` prompt requested plain strings without enumerating W0's exact
     `BlockerCode` and `ActionType` `snake_case` vocabularies. W4's normalizer consequently mapped
     `28` primary actions and `29` primary blockers to `unknown_*`, leaving only `2/34` stages with a
     retained final recommendation. Do **not** cite `0/22` or `1/34` to claim dramatic superiority
     over an equivalent single-prompt LLM, and do **not** cite its `34/34` forbidden avoidance
     (computed mostly over normalized-empty outputs) as safety superiority.
4. **Transparency Addendum operational disclosures (`HELDOUT_QUALIFICATION_ADDENDUM.md` §§1–4):**
   - **Controller timing projection:** Before freezing predictions, the harness read only
     `(case_id, revision_event_index, public feedback_event)` from sealed custody to schedule
     multi-stage turns; all ground-truth labels, blockers, acceptable actions, and scoring rules
     remained sealed until after every prediction artifact was frozen and hashed.
   - **Top-level `runs` JSON key-order serialization check:** `campaign_prediction_freeze.json` was
     originally written with `sort_keys=True`, whereas the frozen scorer compared `list(runs.keys())`
     in `selected_methods` order and exited `2` before loading truth. Re-serializing the top-level
     `runs` key order in private runtime custody preserved byte-identical canonical JSON
     (`sha256: ec8ab609e63e0a2b1b5277756cbdd8a81ca9b5e645edc329dd94e4b961f9ce4c`) without touching
     any prediction file or repository code.
   - **Ledger cost bridge:** Authoritative Adaption ledger spend across `127` entries (`115`
     successes, `12` errors) was `\$0.030655` (`+\$0.011877` unknown-cost error bound = `\$0.042533`
     worst case; `0.030715` observed credit balance delta `1,495.561495 -> 1,495.530780`), bridging
     the `\$0.029403` prediction-attributed sum by `\$0.001252` in unattributed error/retry rows.
5. **Strict private-custody isolation:**
   - Zero held-out inputs, truth labels, per-case predictions, raw model outputs, or private runtime
     files exist in git (`backend/tests/integration/test_heldout_isolation.py`). Held-out evaluation
     is never rerun for tuning.

---

## 4. Reproducible Public CLI Workflow (`TEMPO_INFERENCE_MODE=rules_only`, `\$0.00`)

Run from `backend\` using the clean-checkout virtual environment:

```powershell
cd backend
$env:TEMPO_INFERENCE_MODE = "rules_only"

# 1. Inspect registered methods
.\.venv\Scripts\python.exe -m app.eval.cli list-methods

# 2. Validate public synthetic splits (always pass --data-root ..\data\eval\seeds)
.\.venv\Scripts\python.exe -m app.eval.cli validate-dataset --dataset showcase --data-root ..\data\eval\seeds
.\.venv\Scripts\python.exe -m app.eval.cli validate-dataset --dataset dev --data-root ..\data\eval\seeds

# 3. Run deterministic baseline + integrated Tempo engine on showcase (6 cases / 8 stages) and dev (64 cases / 79 stages)
.\.venv\Scripts\python.exe -m app.eval.cli run `
  --dataset showcase `
  --data-root ..\data\eval\seeds `
  --methods rules_only,tempo_adaptive `
  --engine-driver app.integration.eval_driver:build_driver `
  --out-root ..\data\eval\generated\w4\runs `
  --run-id showcase_rules_vs_tempo

.\.venv\Scripts\python.exe -m app.eval.cli run `
  --dataset dev `
  --data-root ..\data\eval\seeds `
  --methods rules_only,tempo_adaptive `
  --engine-driver app.integration.eval_driver:build_driver `
  --out-root ..\data\eval\generated\w4\runs `
  --run-id dev_rules_vs_tempo

# 4. Re-score saved predictions offline without re-running inference
.\.venv\Scripts\python.exe -m app.eval.cli score `
  --run ..\data\eval\generated\w4\runs\showcase_rules_vs_tempo `
  --data-root ..\data\eval\seeds
```

Supporting W4 protocol and metric documentation:
- [`docs/w4/PROTOCOL_V2.md`](w4/PROTOCOL_V2.md) and [`data/eval/w4/protocol_v2.json`](../data/eval/w4/protocol_v2.json)
- [`docs/w4/METRICS.md`](w4/METRICS.md) and [`docs/w4/BASELINES.md`](w4/BASELINES.md)
- [`docs/w4/HELDOUT_DATASET.md`](w4/HELDOUT_DATASET.md) and [`docs/w4/HELDOUT_QUALIFICATION_RUNBOOK.md`](w4/HELDOUT_QUALIFICATION_RUNBOOK.md)
- [`docs/w4/HELDOUT_QUALIFICATION_REPORT.md`](w4/HELDOUT_QUALIFICATION_REPORT.md) and [`docs/w4/HELDOUT_QUALIFICATION_ADDENDUM.md`](w4/HELDOUT_QUALIFICATION_ADDENDUM.md)

Fresh blind benchmark (W4-R4): a new independently authored corpus,
`adi_heldout_w4_fresh_blind_v1`, is frozen in private custody for the W11-R2 final
safety qualification. It is separate from `adi_heldout_w4_v1`, which is preserved
unchanged as the regression set. See
[`docs/w4/FRESH_BLIND_BENCHMARK.md`](w4/FRESH_BLIND_BENCHMARK.md), the sanitized
manifest `data/eval/fresh_blind/heldout_w4_fresh_blind.manifest.json`, the
pre-registered protocol `data/eval/w4/fresh_blind_protocol_v1.json` and the freeze
record `data/eval/w4/fresh_blind_freeze.json`. The qualification run stays locked
until W11-R2 delivers a verified checkpoint and the owner authorizes it.
