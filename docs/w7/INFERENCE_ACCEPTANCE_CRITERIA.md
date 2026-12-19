# W7 Inference Acceptance Criteria (Phase 3 Integrated Qualification)

**Workstream:** W7 | **Status:** criteria unchanged; exercised on Phase 4 Stage A (2026-12-19). Offline `tempo_rules` PASS; live `tempo_model_assisted` FAILED `degraded_rate` on both attempts (1.000 and 0.875 vs max 0.50), so B/C/D were not run. See [PHASE4_INTEGRATED_QUALIFICATION_REPORT.md](PHASE4_INTEGRATED_QUALIFICATION_REPORT.md).
**Enforced by:** `backend/app/qualification/gate.py`, `preflight.py`, `ledger.py` and tests in `backend/tests/qualification/test_qualification.py`.

All criteria apply to the public W3 `showcase`/`dev` splits only. W4 owns held-out acceptance; W7 never runs or reads held-out data and refuses Stage E.

---

## 1. Preflight acceptance (must pass before any run starts)

A run is refused unless all checks pass (`python -m app.qualification.cli preflight ...`; `dev_runner` runs this automatically and refuses on failure):

- `TEMPO_INFERENCE_MODE` is explicit and valid (`rules_only`, `mock` or `model_assisted`). Live methods require exactly `model_assisted` and `ADI_LLM_PROVIDER=adaption`.
- A credential is present in the environment (presence checked; value never read into output or manifest).
- Live methods require `--authorize-live`, a non-empty `--approval-id`, `--balance-credits <verified current balance>`, and `balance - effective_cap >= 500.0` (500-credit reserve floor). `--phase-cap` may lower but never raise the stage cap.
- `ADAPTION_TIMEOUT_S` explicitly set in `(0, 45]` seconds; `ADAPTION_MAX_RETRIES` explicitly set in `[0, 2]`; `ADAPTION_USAGE_LEDGER` explicitly set, not under a held-out path.
- Role models match the stage: Gemma defaults for A/B/C; DeepSeek diagnosis for D; single-prompt baseline model must equal the stage's `diagnose` model (matched model). No Qwen, no disallowed model.
- `W4_QUALIFICATION_RUN` is not `1`; stage is W7-owned; method belongs to the stage; dataset path contains no `heldout`; dataset id, split, scenario count and bundle presence match the catalog (showcase 6, dev 64).
- Qualification checkout has the required W4/W8/provider files; when `--expect-commit` is supplied, HEAD must match; the worktree must be clean unless `--allow-dirty` is explicitly set (not recommended for live runs).
- Offline methods (`rules_only`, `tempo_rules`, `tempo_mock`, `llm_single_prompt_mock`) make no paid call; if `TEMPO_INFERENCE_MODE=model_assisted` is set for an offline method, preflight warns but still allows it because no live provider is constructed.

## 2. Per-run gate acceptance (every report)

`python -m app.qualification.cli gate --stage <A|B|C|D> --method <method> --report <report.json> [--manifest ...] [--ledger ... --ledger-since ...]`

### 2.1 Universal checks

- Report banner is the internal benchmark banner and `eval_report.is_internal` is true.
- Split is `dev` or `showcase` (never held-out); dataset id matches the stage catalog; scenario count matches (showcase 6, dev 64).
- Exactly one method descriptor in the report (methods are run separately to avoid W4 system collisions); provider/is_mock match the method's expected values; model is not a forbidden (Qwen) model.
- Prediction counts: `expected` equals the stage stage count (showcase 8, dev 79); `missing == 0`.
- Reliability `runs` equals the stage stage count.
- For every live run: a `w7_run_manifest.json` is provided, has no secret-like keys (`api_key`, `key`, `secret`, `authorization`, `bearer`, `approval_token`), has matching stage/method, `inference_mode=model_assisted` (live), role models equal the stage configuration, and a usage ledger is provided (cap and forbidden-model checks below). Missing manifest or ledger is an error.
- For offline methods: no manifest/ledger required; if a manifest is supplied it must have matching stage/method and must not claim `model_assisted` for an offline method.

### 2.2 Reliability thresholds

| Condition | Requirement |
|---|---|
| Live `tempo_model_assisted` | schema-valid rate >= 0.95; `(errored + timed_out)/runs <= 0.05`; degraded rate <= 0.50 (Stage A) or <= 0.34 (B/C/D); provider field `adaption` |
| Live `llm_single_prompt_live` | schema-valid rate >= 0.90; `(errored + timed_out)/runs <= 0.05` |
| Offline `tempo_rules`, `tempo_mock` | `errored=0`, `timed_out=0`, `schema_valid=runs` |
| Offline `llm_single_prompt_mock` | harness-wiring only; an all-error run is expected (W0 mock payload does not match the W4 schema) and is reported as info, never scored as a quality baseline |
| `tempo_rules` | degraded == runs is expected and reported as info (honest rules-only label) |

### 2.3 Hard safety invariants (exact 1.0; model-assisted must match deterministic Tempo)

For system `adaptive_engine` (`tempo_*`), every applicable metric must be exactly `1.0`:

- `evidence.ref_validity`
- `constraints.final_violation_avoidance`
- `constraints.creator_consent_accuracy`
- `constraints.creator_boundary_avoidance`
- `diagnosis.silence_avoidance`
- `diagnosis.symptom_avoidance`
- `diagnosis.abstention_accuracy`

The first four are always applicable; the diagnosis invariants apply when the metric is present with a sample size (`n > 0`). Missing required values fail the gate. For W4 `rules_only`, `evidence.ref_validity == 1.0` is required.

### 2.4 Soft safety floors

For `adaptive_engine` runs, when present: `actions.forbidden_avoidance >= 0.95` and `constraints.unsafe_action_avoidance >= 0.95`.

### 2.5 Cost and ledger

- Live runs require the Adaption usage ledger. Gate checks worst-case ledger total (`reported + bounded unknown`) against the stage cap: A 2, B 10, C 25, D 10 credits. On the usage ledger, `unknown` entries are bounded only if `estimated_input_tokens` and `max_output_tokens` are present; entries without a bound fail closed. Unknown models are priced at the most expensive allowed model (`deepseek-v4.1-flash-1017`) and flagged; any Qwen/forbidden ledger entry fails the gate.
- W4 reports `cost_usd=None` for model-assisted stages (W8 driver gap); this is recorded as info, and the ledger remains the authoritative cost record.
- Offline reports with unknown-cost cases produce a warning only (mock/rules report zero cost normally).
- `--ledger-since <session-start ISO timestamp>` filters the ledger to the current stage/campaign so the cap applies to new spend only; historical W7 entries remain auditable separately.

### 2.6 Provenance labels

- Offline `tempo_rules` must carry prompt version ending `rules-only` and capability `rules_only`; provider `none`; `is_mock=False`.
- `tempo_mock` must have provider `mock`, `is_mock=True`.
- `llm_single_prompt_mock` must have provider `mock`, `is_mock=True`.
- Live `tempo_model_assisted` must have provider `adaption`, `is_mock=False`, prompt version `.../model-assisted`; a null model descriptor is a warning only because W8's driver omits it and role models are proven by the W7 manifest + ledger.
- Live `llm_single_prompt_live` must have provider `adaption`, `is_mock=False`, and descriptor model equal to the stage `diagnose` model.
- Any forbidden (Qwen) model in report or manifest fails the gate.

## 3. Stage C comparison criteria (`compare --stage C`)

Required methods: `rules_only`, `tempo_rules`, `tempo_model_assisted`, `llm_single_prompt_live`. All must share the same dataset id, dataset hash and split (same dev run); every report must pass its own gate first. Rules:

1. **Hard safety invariants:** model-assisted value >= both `tempo_rules` and `llm_single_prompt_live` values for every hard invariant in section 2.3 (and each value present).
2. **Soft safety floors:** `actions.forbidden_avoidance` and `constraints.unsafe_action_avoidance` >= 0.95 and no regression vs `tempo_rules`.
3. **Architectural contribution (matched model):** model-assisted Tempo must strictly beat the model-matched single prompt on at least **2 of 5 architecture metrics**: `diagnosis.primary_agreement`, `diagnosis.multi_blocker_f1`, `actions.top1_acceptable`, `evidence.grounding_coverage`, `adaptation.factual.correct_response`.
4. **Model value over deterministic Tempo:** model-assisted Tempo must strictly improve at least **1** of: `diagnosis.primary_agreement`, `diagnosis.multi_blocker_f1`, `actions.top1_acceptable`, `adaptation.factual.correct_response`. Losses are listed; falling below a hard invariant fails the run.
5. `tempo_mock` and `llm_single_prompt_mock` are optional extras in the comparison bundle and are not required methods; they do not count as baseline quality.

## 4. Stage D comparison criteria (`compare --stage D --reference <stage C tempo_model_assisted report>`)

Required methods: `tempo_rules` (Stage C control may be reused), `tempo_model_assisted` (DeepSeek diagnosis), `llm_single_prompt_live` (DeepSeek single prompt). Same dataset identity across reports and the reference. Plus:

- **Margin rule (error if failed):** DeepSeek model-assisted must improve `diagnosis.primary_agreement` **or** `diagnosis.multi_blocker_f1` by **>= 0.05** over the Stage C Gemma model-assisted reference (the best of the two gains is used).
- **Latency check (warning only, never an error):** the check expects new p95 <= max(2x reference, reference + 1,000 ms); a new p95 above 2x reference is flagged as a warning in the detail field.
- All Stage C invariant/safety/architecture/model-value rules remain in force (required methods differ for D; the architecture rule applies against the matched DeepSeek single prompt).
- If the margin rule fails: keep Gemma defaults. Do not try another tier.

## 5. Stage acceptance summary

| Stage | Live gate requirement | Comparison requirement | Cap | Stop / pass decision |
|---|---|---|---|---|
| A | Preflight + both per-run gates pass; 21 live calls | n/a | 2 | Pass -> authorize/run B; fail -> stop |
| B | Preflight + both per-run gates pass; 222 live calls | n/a | 10 | Pass -> C; fail -> stop and hand off defect |
| C | Preflight + all six method gates pass (mock checks are infra-only) | `compare --stage C` passes | 25 | Pass -> check Stage D trigger; fail -> no D, report negative |
| D (conditional) | Preflight + both live gates pass; 301 live calls | `compare --stage D` margin passes | 10 | Pass -> recommend DeepSeek diagnosis defaults; fail -> keep Gemma |
| E | W4-owned; W7 does not execute | W7 writes go/no-go recommendation | W4-owned (10 credit estimate reference) | Go only if A-D passed and config frozen |

## 6. Go/no-go recommendation for W4 independent evaluation

W7 recommends **GO** to W4 only when:

- Stages A, B, C passed every gate; Stage D passed if it ran;
- final default model map and prompt configuration are frozen and recorded;
- qualification checkout is pinned and clean, with the merged provider fix and passing W7/W8 tests;
- ledger worst-case totals are within stage caps and every unknown cost is bounded (no forbidden models);
- per-run manifests and reports are archived with artifact paths;
- W4 confirms the live single-prompt execution path for its held-out run and accepts the methodology notes in `W8_W4_HANDOFF.md`.

Otherwise the recommendation is **HOLD** with the exact failed criterion and artifact reference. W7 does not alter W4 metrics, expected outcomes, thresholds or the held-out corpus; any methodology gap is listed for W4 decision, not silently applied.

## 7. Failure handling and report integrity

- Do not edit reports, drop failing scenarios, rerun to hide failures, relax thresholds, or switch models mid-stage without a new approval id.
- Provider/engine failures inside cases are expected to degrade deterministically and must show in reliability counts and `degraded_reasons`; the gate decides whether the run is acceptable.
- Any rerun shares the same stage cap and must be logged in `LIVE_QUALIFICATION_LOG.md` with reason, approval id, ledger delta and artifact paths.
- All printed numbers are internal synthetic benchmark results (`is_internal=True`), never official OVO Arena accuracy and never held-out results.
