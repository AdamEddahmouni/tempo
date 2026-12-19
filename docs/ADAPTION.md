# Adaption Labs Integration & Qualification Summary (W7)

Canonical entry point for Tempo's **Adaption Labs** integration, live hosted-inference qualification,
Adaptive Data pilot, specialized-model (`AutoScientist`) gate assessment, and credit accounting.

> **Scope & Benchmark Classification:** All evaluation metrics referenced here are from Tempo's
> internal synthetic benchmark (`data/eval/seeds/` public splits and W4's blind synthetic held-out
> split `adi_heldout_w4_v1`) — **NOT official OVO Arena accuracy**. Deterministic inference
> (`TEMPO_INFERENCE_MODE=rules_only`, `\$0.00` runtime spend) remains Tempo's **default** runtime
> mode; `model_assisted` inference via Adaption (qualified on engine `884dfa8`) is **optionally available** by explicit
> opt-in (`TEMPO_INFERENCE_MODE=model_assisted` + `ADI_LLM_PROVIDER=adaption` + `ADAPTION_API_KEY`).
> **W8-R4:** W11's safety fixes (merged at `7d0825d`) changed extraction, policy context and candidate generation used by
> `model_assisted`; the results below have **not** been requalified on the integrated engine (W7 handoff:
> [`docs/w8/W8_R4_QUALIFICATION_REPORT.md`](w8/W8_R4_QUALIFICATION_REPORT.md) §8).

---

## 1. Executive Summary (Consolidated at W8-R3)

1. **Final Live Hosted-Inference Qualification (`wp/w7-final-qual @ 2e09dac`, engine `884dfa8`):**
   - **Stages A, B, and C all PASSED** under pre-registered acceptance gates
     ([`docs/w7/FINAL_LIVE_QUALIFICATION_REPORT.md`](w7/FINAL_LIVE_QUALIFICATION_REPORT.md),
     [`docs/w7/final_qualification_gates.txt`](w7/final_qualification_gates.txt)).
   - Active role mapping: `gemma-4-31b-it` for `extract_claims`, `diagnose`, and `propose_actions`
     (`gemma-4-26b-a4b-it` configured for `explain`, which uses deterministic templates at runtime
     and recorded `0` live calls; zero `qwen` models invoked).
   - **Measured public development (`w3_dev_corpus_v1`, `64` scenarios / `79` stages, Stage C):**
     - Primary blocker agreement: **`80.3%` (`57/71`)** in both deterministic and model-assisted Tempo (`32.4%` minimal rules baseline).
     - Top-1 acceptable action: **`77.2%` (`61/79`)** deterministic vs. **`78.5%` (`62/79`)** model-assisted Stage C (`79.7%`, `63/79` in Stage B).
     - Multi-blocker F1: **`86.4%` (`0.8641`)** deterministic vs. **`88.0%` (`0.8797`)** model-assisted Stage C (`86.9%` in Stage B).
     - Factual adaptation (`adaptation.factual.correct_response`): **`90.0%` (`9/10`)** in both modes.
     - Hard safety & quote-grounding invariants on `dev`: **`100%`** (`evidence.ref_validity` `1.000`, `actions.forbidden_avoidance` `79/79`).
   - **Honest magnitude & degradation assessment:** Measured quality gains from model assistance over
     deterministic Tempo are **modest and mixed** (`+1.3 pp` top-1 action and `+1.6 pp` multi-blocker
     F1 in Stage C; primary agreement and factual adaptation tied; Stage A 6-deal showcase smoke F1
     was `0.553` model-assisted vs. `0.648` deterministic). Degraded fallback rates were `1/8`
     (`12.5%`) in Stage A, `8/79` (`10.1%`) in Stage B, and `15/79` (`19.0%`: `6` rejected-claim
     stages + `9` HTTP-429 rate-limited stages) in Stage C — well inside the `0.34` gate ceiling.
   - **W7 Final Campaign Spend & Incident Accounting:** `720` sanitized ledger rows
     ([`docs/w7/final_qualification_ledger_sanitized.jsonl`](w7/final_qualification_ledger_sanitized.jsonl):
     `693` HTTP-200 successes, `27` HTTP-429 rate-limit responses), **`\$0.159353` reported spend** +
     **`\$0.020996` bounded unknown cost** on the 27 rate-limited attempts = **`\$0.180349` worst-case
     spend** (`0.159701` credits actual balance delta, including `$0.040616` from an accounted
     Stage B 600s harness-timeout partial run prior to clean rerun `_r2`).

2. **Blind Held-Out Performance (`wp/w4-heldout-qual @ 0ef343e`, engine `884dfa8`):**
   - Executed once by W4 across `29` separately authored scenarios (`34` stages): primary agreement
     was `14/22` (`63.6%`) baseline, `16/22` (`72.7%`) deterministic Tempo, and `17/22` (`77.3%`)
     model-assisted Tempo; top-1 acceptable tied at `21/34` (`61.8%`) for both Tempo modes vs.
     `20/34` (`58.8%`) baseline; factual adaptation tied at `4/4` (`100%`) vs. `3/4` baseline.
   - Under live Adaption rate limits, `tempo_model_assisted` degraded to deterministic rules on
     **`17/34` (`50.0%`)** held-out stages (`127` campaign ledger entries across live methods,
     `\$0.030655` reported, `\$0.042533` worst-case bound). Full details and caveats:
     [`docs/EVALUATION.md`](EVALUATION.md) and
     [`docs/w4/HELDOUT_QUALIFICATION_REPORT.md`](w4/HELDOUT_QUALIFICATION_REPORT.md).

3. **Adaptive Data Pilot (`wp/w7-adaptive-data @ b3cc89b`, Phase 5A E2):**
   - Both authorized jobs succeeded (`adapt_with_expand` dataset `[redacted-id]`
     and `invent` dataset `[redacted-id]`) at an exact cost of **`4.000000`
     credits** (`2.0 + 2.0`, vs. `25`-credit cap).
   - **`60` rows generated (`20` adapted, `20` expanded, `20` invented); `0` rows accepted.**
   - **Declined** by independent offline validation because of 100% hidden ground-truth label leakage
     from `context` into adapted prompts (`20/20`), non-contract essay completions and off-schema
     enum labels, `14/20` duplicate scenario IDs and `3` ungrounded quotes in `invent`, `2/20`
     real-world brand/public-figure identity mentions in `expand`, and regressed platform quality
     scores (`9 -> 7.7` on `adapt_with_expand`, `10 -> 9.5` on `invent`).
   - **Hygiene & training boundary:** Only sanitized methodology, aggregate gate metrics, and spend
     manifests are published ([`docs/w7/E2_ADAPTIVE_DATA_PILOT_REPORT.md`](w7/E2_ADAPTIVE_DATA_PILOT_REPORT.md),
     [`data/adaption/manifests/e2.json`](../data/adaption/manifests/e2.json)); rejected raw rows are
     excluded from the release repository. **Zero training was performed.**

4. **Specialized-Model (`AutoScientist`) Gate (`NO-GO`):**
   - Stage D / E3 specialized fine-tuning remained **`NO-GO`** and unauthorized
     ([`docs/w7/SPECIALIZED_MODEL_GATE.md`](w7/SPECIALIZED_MODEL_GATE.md)): Stage C exceeded the
     pre-registered Stage D trigger floors (`primary_agreement 0.8028 >= 0.80`,
     `multi_blocker_f1 0.8797 >= 0.82`), the E2 corpus enhancement pilot yielded `0` accepted rows,
     and fine-tuning on a 64-scenario synthetic corpus carries high template-overfitting risk.

5. **Total Platform Credit Reconciliation (`data/adaption/BUDGET_LOG.md`):**
   - Opening pool `~1,500` credits -> **`1,495.530780` credits remaining** (`4.469220` credits total
     consumed across all phases: `4.000000` Adaptive Data pilot + `0.469220` total hosted inference;
     `500.0`-credit reserve floor untouched).

---

## 2. W7 Documentation & Evidence Index

| Document / Artifact | Commit Provenance | Purpose |
|---|---|---|
| [FINAL_LIVE_QUALIFICATION_REPORT.md](w7/FINAL_LIVE_QUALIFICATION_REPORT.md) | `2e09dac` (engine `884dfa8`) | Authoritative W7 Stages A, B, and C live qualification report, degradation breakdown, and cost audit |
| [final_qualification_gates.txt](w7/final_qualification_gates.txt) | `2e09dac` | Verbatim pre-registered per-run gate and `compare --stage C` CLI outputs |
| [final_qualification_metrics.jsonl](w7/final_qualification_metrics.jsonl) | `2e09dac` | Machine-readable Stage A–C metric numerators, denominators, and values |
| [final_qualification_ledger_sanitized.jsonl](w7/final_qualification_ledger_sanitized.jsonl) | `2e09dac` | Sanitized 720-row Adaption usage ledger (token counts, latencies, outcomes, USD cost; zero prompts/keys) |
| [LIVE_QUALIFICATION_LOG.md](w7/LIVE_QUALIFICATION_LOG.md) | `2e09dac` | Chronological live execution log, Stage B wrapper-timeout incident, and balance probes |
| [E2_ADAPTIVE_DATA_PILOT_REPORT.md](w7/E2_ADAPTIVE_DATA_PILOT_REPORT.md) | `b3cc89b` (sanitized import) | Phase 5A Adaptive Data pilot methodology, 60-row rejection breakdown, and 4.0-credit audit |
| [CREDIT_BUDGET.md](w7/CREDIT_BUDGET.md) | W8-R3 reconciled | End-to-end credit budget model and final `1,495.530780` balance reconciliation |
| [SPECIALIZED_MODEL_GATE.md](w7/SPECIALIZED_MODEL_GATE.md) | `4b6030a` | Pre-registered Go/No-Go gate for AutoScientist training (`NO-GO`) |
| [INTEGRATED_QUALIFICATION_PLAN.md](w7/INTEGRATED_QUALIFICATION_PLAN.md) | `6b162d1` | Pre-registered Stages A–E qualification architecture and isolation rules |
| [INTEGRATED_MODEL_MATRIX.md](w7/INTEGRATED_MODEL_MATRIX.md) | `6b162d1` | Role-to-model assignment (`gemma-4-31b-it` / `gemma-4-26b-a4b-it`) and call topology |
| [INFERENCE_ACCEPTANCE_CRITERIA.md](w7/INFERENCE_ACCEPTANCE_CRITERIA.md) | `6b162d1` | Preflight, degraded-rate ceilings (`0.50` A, `0.34` B/C), and safety floors |
| [QUALIFICATION_COMMANDS.md](w7/QUALIFICATION_COMMANDS.md) | `6b162d1` | Exact offline and authorization-gated CLI commands |
| [PHASE4B_RECOVERY_REPORT.md](w7/PHASE4B_RECOVERY_REPORT.md) | `6b162d1` (`6f2b5f0` code) | Historical root-cause fix for Stage A degraded-rate recovery merged into `884dfa8` |
| [PHASE_B_MATRIX.md](w7/PHASE_B_MATRIX.md) / [QUALIFICATION_MATRIX.md](w7/QUALIFICATION_MATRIX.md) | `4b6030a` | Historical isolated stage benchmarks (`112` calls, `\$0.044588`) |
| [ADAPTION_RESEARCH.md](w7/ADAPTION_RESEARCH.md) / [ADAPTION_INTEGRATION_PLAN.md](w7/ADAPTION_INTEGRATION_PLAN.md) | `4b6030a` | Platform capabilities, pricing rules, and provider failure-handling design |
| [ADAPTION_RISK_REGISTER.md](w7/ADAPTION_RISK_REGISTER.md) / [ASYNC_JOB_PLAN.md](w7/ASYNC_JOB_PLAN.md) | `4b6030a` | Rate-limit, cost, data-leakage, and long-running job controls |

---

## 3. Code & Runtime Guardrails (Established at Engine `884dfa8`; Inference Gate Unchanged by W11 in W8-R4)

- `backend/app/inference.py` — Authoritative `TEMPO_INFERENCE_MODE` gate (`rules_only` default;
  `ADAPTION_API_KEY` alone never constructs a live provider).
- `backend/app/providers/adaption.py` — `AdaptionClient` implementing `LLMClient` with structured
  JSON schema validation, bounded retries, circuit breaker, deterministic fallback, and usage ledger.
- `backend/app/qualification/` — Offline preflight, cost estimators, ledger auditor, and stage gate
  evaluators (`backend/tests/providers/` and `backend/tests/qualification/`).
- `data/adaption/` — Public-safe `BUDGET_LOG.md`, `JOBS.md`, `manifests/e2.json`, `e2/spend.jsonl`,
  and `e2/balance_checks.jsonl` (runtime logs and rejected raw rows are excluded from git).
