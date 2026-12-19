# W7 Engineering Handoff

**Workstream:** W7 | **For:** W1, W2, W3, W4, W5, W6, W8, W9, W10 and Adam
**Status:** Historical handoff (early phase). Live access was later restored and isolated qualification Phase A/B/B2 and Phase 4 Stage A were executed; current verified status and required W8/W4/W10 follow-up are in [PHASE4_INTEGRATED_QUALIFICATION_REPORT.md](PHASE4_INTEGRATED_QUALIFICATION_REPORT.md).

---

## 1. One-paragraph summary

Adaption is usable as (a) an inference provider behind the existing `LLMClient`, (b) a dataset lab for enhancing and measuring our synthetic dev corpus, and (c) conditionally, a training platform for one small diagnosis model. It is not mandatory for any runtime feature: the engine, API, UI and evaluation must run with the mock provider and deterministic fallbacks. Inference is cheap (~$0.002-0.016 per decision); dataset expansion is 1 credit per 100 rows; training cost is unpublished and must be read from the app before authorization.

---

## 2. For W1 (engine / state reconstruction)

- Keep calling `LLMClient` only. No Adaption import is allowed in `backend/app/context/**`, `backend/app/diagnosis/**`, or `backend/app/pipeline.py`.
- Treat `LLMError` as a normal branch: produce the rules-only result and mark the degradation in the existing provenance fields.
- When Adaption inference is available, the four roles are `EXTRACT_CLAIMS`, `DIAGNOSE`, `PROPOSE_ACTIONS`, `EXPLAIN`; each has its own model config. Do not add new roles without a W0 contract change.
- Evidence validation stays deterministic: reject any hypothesis or claim citing a non-existent event or a quote that does not occur in the event text (the fixture tests already enforce this).
- `response_schema` is advisory: validate parsed output against your own role schema and treat a mismatch as an abstain/degrade, not a crash.

## 3. For W2 (constraints / ranking / feedback)

- No Adaption model will ever validate constraints or set weights. Keep this boundary explicit in code and in the write-up; it is a competition differentiator ("deterministic guardrails around LLM reasoning").
- Optional only: if you want free-text feedback notes parsed into `FeedbackReason`, say so and W7 can run a tiny E5 experiment. The bounded weight update itself stays arithmetic.
- If an LLM-proposed candidate arrives without a library schema mapping, drop it before constraint checking.

## 4. For W3 (synthetic data)

- Your `ScenarioSpec` JSONL is the input contract for W7 dataset experiments. Please provide for each scenario: `id`, `split`, `template_family`, `difficulty`, rendered `prompt` text, and the expected structured completion, with a stable join column (`scenario_id`).
- W7 will only ever upload the **dev** split. Never include held-out scenarios in a file intended for Adaption.
- Ground truth stays yours: Adapted rows are matched back by `scenario_id`; any row whose label does not match its source scenario is dropped and counted.
- Useful existing hooks: `dataset_prompt` for invent (max 10k chars), `expand.similar_rows` for style-matching, `prompt_rephrase` for phrasing diversity, `get_evaluation` for before/after quality.

## 5. For W4 (independent evaluation)

- Add `ADAPTION_VARIANT` runs only through your runner; W7 provides configs, not evaluation code.
- Keep custody of the frozen held-out set. W7 must never see held-out answers; route every Adaption variant through your interface.
- Capture per-record `latency_ms`, `cost_usd`, and `error`; Adaption reports `usage.cost` per response, but the ledger is the cross-check.
- Label every Adaption-derived number as internal. `best_win_rate` is Adaption's own score on data derived from our dataset - never an OVO Arena number and never equivalent to your held-out metrics.
- Recommended comparisons: rules-only vs. single-prompt LLM vs. adaptive engine (all on the same Adaption model), then optional specialized-model variant.
- Non-determinism: run repeats and report variance; do not assume `temperature=0` is exactly reproducible.

## 6. For W5 (API / persistence)

- Provider selection is config-only (`LLM_PROVIDER`), default `mock`. Expose a read-only provider status (available/not configured/unavailable) - never the key.
- Wire the Adaption usage ledger (JSONL under `data/adaption/`) as an observability source if you build a status endpoint; do not block requests on it.
- All Adaption calls stay behind timeouts and the circuit breaker; a provider outage must degrade to the deterministic path, matching your acceptance criterion.
- Jobs are not HTTP requests: do not hold a request open while polling a dataset or training run. The registry is a file; status can be read synchronously.

## 7. For W6 (frontend)

- Intelligence lab: show Adaption variant rows only with an explicit "Internal evaluation - not OVO Arena" label plus cost and latency columns.
- Provider status chip: "Adaption configured / not configured / unavailable", never the key or org.
- Do not build UI around job polling; jobs are developer-side operations.

## 8. For W8 (security / QA)

- Secret scan: `ADAPTION_API_KEY` must never appear in tracked files, logs, or the usage ledger.
- PII check: only synthetic `.example` data may be uploaded; the adapter must not log prompt text.
- Adversarial tests worth having: malformed JSON from the provider, 401/429/502, timeout, empty `output_text`, schema mismatch, and a provider that returns non-JSON.
- Confirm `store=false` is always sent.

## 9. For W9 (submission / disclosure)

Update `docs/DISCLOSURES.md` with, as used:
- Adaption Labs platform (sponsor), commercial API: hosted inference models (IDs), Python SDK version, Adaptive Data dataset operations, and AutoScientist if a model is trained.
- Any Adaption-generated dataset or model used in the project, with a one-line description.
- The statement that Adaption internal win rates and dataset quality scores are not competition scores.
No API keys, org IDs, or account details in the disclosure.

## 10. For W10 (demo / presentation)

Demo beat that costs nothing and lands well:
1. Show the engine running offline with the mock provider.
2. Swap the provider config to Adaption - same engine, no code change.
3. Show one real decision with evidence.
4. Show the fallback: disable the provider, the decision still resolves with a rules-only marker.
5. If E2/E3 produced results, show them as an internal quality chart with the disclaimer.

Avoid claiming that Adaption trained the whole system; describe exactly what it did.

## 11. For Adam - decisions requested

| # | Decision | Why now |
|---|---|---|
| 1 | Set `ADAPTION_API_KEY` in the environment (never in chat) and restart the session | Unblocks smoke tests and all live verification |
| 2 | Check and report the current credit balance in the app | Every budget number depends on it |
| 3 | Authorize Phase A+B caps (5 + 40 credits) | Enables the first live baseline |
| 4 | Decide whether Phase C (<=200) and Phase D (<=300) are in scope after E1 results | Prevents speculative spend |
| 5 | Confirm the reserve floor (500) | Protects final evaluation/demo |

## 12. Immediate next steps (W7, in order)

1. Implement `backend/app/providers/adaption.py` with injected transport + offline tests (no credits).
2. Add provider/usage-ledger tests under `backend/tests/providers/`.
3. On key availability: Phase A smoke (4 calls), record the ledger.
4. Run E1 on dev scenarios; publish the cost/latency/quality table.
5. Only then request Phase C approval.
