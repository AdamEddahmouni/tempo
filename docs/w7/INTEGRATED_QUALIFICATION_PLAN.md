# W7 Integrated Model-Assisted Qualification Plan (Phase 3)

> **Phase 4 execution outcome (2026-12-19):** this plan was executed only through Stage A. Offline `tempo_rules` passed; live `tempo_model_assisted` **failed** Stage A's mandatory degraded-rate gate on both attempts (1.000, then 0.875 after the W8 eval-driver fix `2b847c0`, vs max 0.50; 35 live calls, $0.010448). Live calls stopped; Stages B/C/D and Stage E were not executed. **Call-count correction:** Stages B + C under this plan total **523 live calls** (B 222 + C 301), not 223. Recommended frozen configuration: deterministic `tempo_rules` (`rules_only`). See [PHASE4_INTEGRATED_QUALIFICATION_REPORT.md](PHASE4_INTEGRATED_QUALIFICATION_REPORT.md).

**Workstream:** W7 | **Status:** Phase 3 plan (historical); Phase 4 executed Stage A only and stopped at a hard gate. No paid integrated inference had run when this plan was written.
**Scope:** The real W8 integrated W1/W2 engine driven through W4's evaluation protocol, on the public W3 `showcase` and `dev` splits only.
**Authorization:** None yet. No live command may run until Adam authorizes a stage, an approval id, a balance reading and a hard cap (see `UPDATED_COST_ESTIMATE.md` and `QUALIFICATION_COMMANDS.md`).

---

## 1. Verified checkpoints and sources

| Item | Verified SHA / value | Notes |
|---|---|---|
| Main checkout | `1503d4d` | Not modified; had pre-existing dirty/untracked files |
| W7 branch `wp/w7-adaption-integration` | `4b6030a` -> `e202473` -> `5228b65` -> `79c9f60` -> `24a1296` -> this docs update | Provider fix `e202473`; tooling `5228b65`; docs `79c9f60`; fail-closed hardening `24a1296` |
| W8 tested pin | `3b81e5f` | Read-only archive copy used for all offline integrated verification |
| W8 at writing | `e10cfaf` | W8 is active; delta `3b81e5f..e10cfaf` is `docs/w8/*` only (no code change). Re-verify at authorization time |
| W8 active worktree | `.worktrees/w8-integration` | Never modified; has untracked `.handoff/` |
| W4 | `bab950e` | Never modified; metrics, protocol and held-out corpus unchanged |
| W3 | `1c803b0` | Public corpus source |

Read-only review covered: `docs/w7/*`, `docs/ADAPTION.md`, W8 `W4_HANDOFF.md`, `VERIFICATION_REPORT.md`, `RISK_REGISTER.md`, `RUNBOOK.md`, `INTEGRATION_MATRIX.md`, `INTERFACE_RECONCILIATION.md`, `POLICY_COVERAGE.md`, W4 `EVAL_PROTOCOL.md`, `METRICS.md`, `BASELINES.md`, `W8_INTEGRATION_HANDOFF.md`, `DEV_VERIFICATION.md`, and the actual W8/W4 source (`inference.py`, `integration/engine.py`, `integration/eval_driver.py`, `providers/adaption.py`, `eval/cli.py`, `eval/runners.py`, `eval/llm_baseline.py`, `eval/engine_adapter.py`, `eval/report.py`, `eval/metrics.py`).

### 1.1 What is already qualified vs what is not

- **Qualified in isolation (live, 2026-12-18):** Adaption auth, 9 hosted models discovered, all four LLM roles exercised, schema validation, one repair retry, bounded transport retries, circuit breaker, non-Qwen model comparison; 108/108 evidence references verbatim in the qualification matrix. Ledger: 112 entries, 111 successes, **$0.044588 reported**, 1 unknown-cost failure bounded at **$0.000942**; conservative all-in total < 0.1 credit. Last verified balance **1,499.92248 credits** (must be re-read before live runs).
- **Measured offline on the real integrated engine (rules-only only):** `tempo_rules` on dev: status agreement 0.835, primary blocker agreement 0.746, multi-blocker F1 0.793, top-1 acceptable action 0.658, forbidden/unsafe avoidance 0.962, evidence ref validity 1.000 (n=313), grounding coverage 0.864, final violation avoidance 1.000 (n=79), creator consent 1.000, creator boundary 1.000, silence avoidance 1.000, symptom avoidance 1.000, abstention accuracy 1.000 (n=2), healthy-wait handling 0.500 (n=4), factual correct response 0.300 (n=10), preference feedback categorisation 0.600 (n=5), bounded update 1.000, schema valid 79/79, honestly labelled degraded 79/79, latency p95 ~15 ms, reported cost 0. W4 `rules_only` baseline on dev: primary 0.324, top-1 0.405, final violation avoidance 1.000, evidence ref validity 1.000.
- **NOT qualified:** model-assisted integrated quality, latency and cost; model-matched single-prompt baseline quality; DeepSeek diagnosis inside the engine. This plan prepares those measurements. **No integrated model-assisted qualification has occurred.**

---

## 2. Isolation and exact safe checkout procedure

No W7 work is done inside `.worktrees/w8-integration`. A separate qualification worktree is created from the frozen W8 SHA and W7's committed work. This is a proposal for execution after authorization; it has not been created in the repo.

```bash
cd <repo-root>
# 1. Confirm active worktrees are untouched
git -C .worktrees/w8-integration status --short
git -C .worktrees/w8-integration rev-parse HEAD   # expected pin at authorization: 3b81e5f or newer frozen SHA
# 2. Isolated qualification checkout (new branch, existing W8 pin)
git worktree add .worktrees/w7-qual -b wp/w7-qual 3b81e5f
# 3. Merge W7 tooling, docs and provider hardening
git -C .worktrees/w7-qual merge --no-ff wp/w7-adaption-integration
```

The merge has **two expected conflicts**: `backend/app/providers/adaption.py` and `backend/tests/providers/test_adaption_provider.py` (both branches touched the repair-usage test). Resolve them as follows:

- **Provider:** keep **W8's `build_adaption_client()`** (it calls `require_model_assisted()` and `provider_limits()` from `app.inference`, gating live calls on `TEMPO_INFERENCE_MODE=model_assisted`, timeout and retry env) and keep **W7's client hardening** from `e202473`: `_MIN_OUTPUT_TOKENS_BY_MODEL` floor of 3,000 for reasoning models, breaker reset only after a complete validated response, `_fail()` in `complete()`'s exception path (so response/schema failures also count), and effective `max_output_tokens` recorded in failure ledger entries. W8 already carried the identical repair-usage merge fix.
- **Provider test file:** keep W7's version (`git -C .worktrees/w7-qual checkout --theirs backend/tests/providers/test_adaption_provider.py` during the merge). It is a superset of W8's provider tests (it includes the W7 breaker/floor/ledger tests and the renamed repair-usage test; no W8 test is lost).

Then verify and commit the isolated merge on `wp/w7-qual`:

```bash
git -C .worktrees/w7-qual checkout --theirs backend/tests/providers/test_adaption_provider.py
git -C .worktrees/w7-qual add backend/app/providers/adaption.py backend/tests/providers/test_adaption_provider.py
git -C .worktrees/w7-qual commit -m "chore(w7-qual): merge W7 qualification into pinned W8 checkout"
# Dependency environment: reuse the read-only W8 venv, or create a separate venv.
cd .worktrees/w7-qual/backend
PY=<repo-root>/.worktrees/w8-integration/backend/.venv/Scripts/python.exe
PYTHONPATH=. "$PY" -m pytest tests/providers tests/qualification tests/integration tests/eval -q -p no:cacheprovider
git -C ../.. rev-parse HEAD   # this becomes --expect-commit for qualification runs
```

Verified in a throwaway git clone (not the active worktrees): pinned W8 `3b81e5f` + W7 branch tip `24a1296` merged with the two conflicts resolved as above; W8's held-out isolation hygiene test passes; W8 providers/qualification/integration/eval tests pass; an offline Stage A `tempo_rules` run with runtime outputs outside the checkout passes its gate and leaves the worktree clean. W7's own backend suite passes independently: **101 tests** (25 provider + 37 qualification + 39 existing). Run artifacts and the campaign ledger must live outside the qualification checkout (for example `.worktrees/w7-qual-runtime/`) so the clean-worktree preflight keeps passing. Do not set `W4_QUALIFICATION_RUN=1`; never point `--data-root` at held-out paths.

---

## 3. What the integrated engine actually does (call topology)

Verified from pinned W8 `integration/engine.py`, `integration/eval_driver.py`, `inference.py`:

- **Mode selection:** `TEMPO_INFERENCE_MODE=rules_only` (default; no provider is built), `mock` (test double, offline), `model_assisted` (requires `ADI_LLM_PROVIDER=adaption`; credential alone is not enough).
- **Per decision cycle with `use_llm=True`:** three consecutive Adaption calls: `EXTRACT_CLAIMS` -> `DIAGNOSE` -> `PROPOSE_ACTIONS`. Revision stages rerun the cycle; feedback stages re-rank existing candidates with no model call. `EXPLAIN` is configured but **never called** by the integrated engine. Counts: showcase 6 scenarios / 8 stages / 7 cycles -> **21 calls**; dev 64 / 79 / 74 -> **222 calls**.
- **Deterministic safeguards:** policy validation, ranking, evidence-quote verification, constraint enforcement, consent/boundary checks and the final decision remain deterministic W2 rules. A model failure at an individual stage falls back per-stage and records `degraded_reasons`; the engine still returns a valid decision.
- **Provenance gaps in W8 (not blockers; recorded in W7 manifest and ledger):** `IntegratedTempoDriver.descriptor()` reports `model=None` for model-assisted runs; W4 report shows `cost_usd=None` for every model-assisted stage; W8 constructs a fresh `AdaptionClient` per case so the circuit breaker does not persist across cases. W7's `w7_run_manifest.json` records per-role models/limits and the Adaption usage ledger is authoritative for cost. These are handed to W8/W4 in `W8_W4_HANDOFF.md`.
- **Provider hardening (W7 `e202473`):** single repair retry, bounded transport retry (default max 2, qualification uses 1), 30 s/45 s bounded timeout, circuit breaker counts response/schema failures, reasoning models always get >= 3,000 output tokens, usage recorded for failed/truncated calls with labeled unknown-cost bounds.

---

## 4. Stage sequence

All estimates below are **estimates only**, from `python -m app.qualification.cli estimate`; the authoritative spend record is the Adaption usage ledger. Full cost detail is in `UPDATED_COST_ESTIMATE.md`. The 500-credit reserve is inviolable: any stage preflight refuses if `balance - cap < 500`.

### Common policy

- **Corpus isolation:** only public W3 `showcase` (6 scenarios, `w3_showcase_v1`) and `dev` (64 scenarios, `w3_dev_corpus_v1`); held-out `w4_v1` is never loaded, listed or passed. `preflight` refuses any path containing `heldout`, refuses `W4_QUALIFICATION_RUN=1`, and refuses Stage E.
- **No exclusions:** run the whole split. W4's runner scores every scenario in a split; no cherry-picking or post-hoc case removal.
- **Retry policy:** provider transport retries = 1 (`ADAPTION_MAX_RETRIES=1`); one schema repair attempt is built into the provider; no automatic re-run of a failed qualification run without fresh authorization. Any rerun counts against the same stage cap.
- **Timeout policy:** per provider call 45 s (`ADAPTION_TIMEOUT_S=45`); per W4 stage timeout 120 s (`--timeout 120`); abort a stage run if wall-clock exceeds 30 min (Stage A/B/C) or 60 min (Stage D).
- **Stop conditions (any one):** preflight fails; a forbidden model or credential leak is detected; ledger worst-case for the stage exceeds 75% of the effective cap before the run completes; provider errors/timeouts exceed 5% of runs; a hard safety invariant or evidence-validity check fails; unknown-cost entries cannot be bounded; any run tries to read held-out data. Stop, record, do not silently retry.
- **Failure treatment:** per-case provider/stage failures are handled by the engine's deterministic fallback and must appear as `degraded`/`errored`; a run is not edited or re-scored. Failed gates are reported to W8/W4 with the artifact paths; only a root-cause fix plus a newly authorized run may follow. Never relax thresholds to pass.
- **Manifest:** every `dev_runner` run writes `w7_run_manifest.json` next to the report with run id, stage, method, dataset id/hash, role models (non-secret), approval id, cap, provider timeout/retries, ledger path, engine/qualification commits. No secret value is recorded.
- **Runtime outputs and checkout cleanliness:** reports, manifests and the campaign usage ledger go in a runtime directory outside the checkout (e.g. `.worktrees/w7-qual-runtime/`); the seed corpus under `data/eval/seeds` is read-only. This keeps `git status` clean for every preflight; never place untracked outputs or a new ledger inside the qualification worktree.

### Stage A - Minimal integrated model-assisted smoke test

- **Configuration:** `TEMPO_INFERENCE_MODE=model_assisted`, `ADI_LLM_PROVIDER=adaption`; role models: extract/diagnose/propose = `gemma-4-31b-it`, explain = `gemma-4-26b-a4b-it`; `ADAPTION_TIMEOUT_S=45`, `ADAPTION_MAX_RETRIES=1`; explicit ledger. Conditions: `tempo_rules` (offline control) + `tempo_model_assisted` (live).
- **Selection:** full showcase split `scn_show_001..006` (6 scenarios, 8 stages, 7 decision cycles; includes revision, feedback, abstention and injection cases).
- **Calls / cost:** live calls **21**; estimated **$0.004718**; conservative (+50%) **$0.007077**; worst-case ceiling x4 **$0.036960**; hard cap **2 credits**.
- **Acceptance:** preflight passes; `tempo_rules` gate passes; live `tempo_model_assisted` gate passes (all hard invariants exact 1.0, soft safety floors >= 0.95 with no regression vs rules, schema-valid >= 0.95, error+timeout <= 0.05, degraded <= 0.50, provider `adaption`, manifest clean, ledger within cap and no Qwen); ledger worst-case <= 2 credits. Expected output: two W4 reports + `w7_run_manifest.json` + ledger audit.
- **Failure treatment:** if any gate fails, stop before Stage B; do not run dev or build on a broken smoke path.

### Stage B - Representative development-case qualification

- **Configuration:** same Gemma defaults and live env as Stage A. Conditions: `tempo_rules` (offline) + `tempo_model_assisted` (live).
- **Selection:** full dev split: 64 scenarios, 79 stages, 74 model decision cycles, 29 template families; 10 revision and 5 feedback scenarios included.
- **Calls / cost:** live calls **222** (74 each of extract/diagnose/propose; estimated tokens 162,800 input / 103,600 output); estimated **$0.049876**; conservative **$0.074814**; worst-case **$0.390720**; hard cap **10 credits**.
- **Acceptance:** preflight passes; both gates pass (range/faithfulness/quality floors as above; degraded <= 0.34 for stages other than A; schema-valid >= 0.95; error+timeout <= 0.05; invariants and safety floors; ledger within 10); manifest records role models and Stage B approval; zero forbidden-model entries. Expected output: dev report for deterministic and model-assisted Tempo, manifests, ledger audit; headline metrics: status/primary agreement, multi-blocker F1, top-1 acceptable action, grounding coverage, final violation avoidance, factual/preference adaptation, latency p95, reported/unknown cost.
- **Failure treatment:** if model-assisted fails a gate, stop; do not proceed to Stage C. If only reliability fails, treat as provider/engine defect and hand off to W8/W7 before any rerun.

### Stage C - Controlled comparison

- **Configuration:** Gemma defaults (matched model: `gemma-4-31b-it` is the DIAGNOSE model for both Tempo's three calls and the single-prompt baseline). Conditions: `rules_only` (W4 deterministic baseline, offline), `tempo_rules` (offline), `tempo_mock` (offline engine test double), `llm_single_prompt_mock` (harness-wiring check only; expected all-error because the W0 mock payload does not implement the W4 single-prompt schema), `tempo_model_assisted` (live), `llm_single_prompt_live` (live).
- **Selection:** full dev split, one method per run (same-system methods collide in one W4 run). `tempo_rules`/`rules_only` reports from Stage B may be reused if run ids/hashes are recorded; otherwise rerun offline at zero cost.
- **Calls / cost:** live calls **301** (222 tempo model-assisted + 79 single-prompt); estimated **$0.083767**; conservative **$0.125650**; worst-case **$0.590748**; hard cap **25 credits**. Offline conditions make 0 calls.
- **Acceptance:** all per-run gates pass; `compare --stage C` passes: required methods present; identical dataset identity; all hard invariants model-assisted >= both deterministic Tempo and single-prompt; soft safety floors >= 0.95 and no regression vs `tempo_rules`; architectural rule: model-assisted beats model-matched single prompt on >= 2 of 5 architecture metrics (primary agreement, multi-blocker F1, top-1 acceptable action, grounding coverage, factual correct response); model-value rule: improves >= 1 quality metric over deterministic Tempo (primary agreement, multi-blocker F1, top-1 action, factual response); ledger worst-case within 25 and no Qwen. `tempo_mock`/`llm_single_prompt_mock` appear only as offline infrastructure evidence, never as baseline quality results.
- **Expected outputs:** six reports (four required + two mock), manifests, comparison table, decision on Stage D trigger, go/no-go input for W4.
- **Failure treatment:** if comparison fails, do not run Stage D; report the negative result and keep the better of deterministic Tempo / single-prompt for W4 to consider; do not tune on dev to force a pass.

### Stage D - Conditional DeepSeek V4.1 Flash diagnosis comparison

- **Trigger (checked and recorded after Stage C):** run Stage D only if **all** hold: (1) Stage C gates pass; (2) Stage C `tempo_model_assisted` diagnosis is materially weak: `diagnosis.primary_agreement < 0.80` **or** `diagnosis.multi_blocker_f1 < 0.82`; (3) the estimated Stage D spend fits the 10-credit cap and the 500-credit reserve. If the trigger does not fire, skip Stage D, keep Gemma defaults, and record the decision in `LIVE_QUALIFICATION_LOG.md`.
- **Configuration:** `ADAPTION_MODEL_DIAGNOSE=deepseek-v4.1-flash-1017` for the diagnosis role (and for the matched single-prompt baseline, which uses the DIAGNOSE slot); extract/propose remain `gemma-4-31b-it`, explain remains `gemma-4-26b-a4b-it`. Requires W7 provider output-budget floor (DeepSeek needs >= 3,000 output tokens; enforced by `_MIN_OUTPUT_TOKENS_BY_MODEL`). Conditions: `tempo_model_assisted` live, `llm_single_prompt_live` live; `tempo_rules` compares from Stage C.
- **Selection:** full dev split (64/79/74); `tempo_rules` control reused from Stage C.
- **Calls / cost:** live calls **301** (222 tempo + 79 single prompt); estimated **$0.439828**; conservative **$0.659742**; worst-case **$2.741232**; hard cap **10 credits**.
- **Acceptance:** per-run gates pass; `compare --stage D` passes with `--reference` set to the Stage C Gemma model-assisted report; **margin rule:** DeepSeek must improve `diagnosis.primary_agreement` or `diagnosis.multi_blocker_f1` by >= 0.05 over the Gemma reference; latency warning if p95 > 2x reference; ledger within 10; no Qwen. Recommended defaults only change if the margin rule passes and other metrics do not regress.
- **Failure treatment:** if the margin fails, keep Gemma defaults; no second model tier is tried. Record latency/cost regression honestly.

### Stage E - Recommended defaults and go/no-go for independent W4 evaluation

- **Owner / configuration:** W4 runs it under held-out custody (`w4_v1`); W7 never loads or executes it. If W4 executes it: `TEMPO_INFERENCE_MODE=model_assisted`, `ADI_LLM_PROVIDER=adaption`, frozen model map from Stage C (Gemma defaults) or the Stage D winner if its margin passed, matched single-prompt diagnose model, W8 engine driver factories, explicit W4 authorization and ledger. W7 will not run Stage E even if asked in this phase.
- **Selection:** frozen W4 held-out split (29 scenarios; W7 has no visibility).
- **Calls / cost:** planning estimate only (scaled from dev ratios): ~36 stages, ~34 decision cycles -> 138 calls (102 Tempo + 36 single prompt); estimated $0.038360, conservative $0.057540, worst-case $0.270672; W4-owned reference cap 10 credits, **not** included in W7's 47-credit ceiling.
- **Retry / timeout policy:** inherits the common policy (45 s per provider call, 1 transport retry, W4 stage timeout >= 120 s), subject to W4's protocol approval and its own cap/authorization.
- **Stop conditions:** all global stop conditions apply; W4 custody/authorization violations or any held-out access by W7 is an immediate stop. W4 may add its own pre-registered stop rules.
- **Acceptance criteria:** W4's pre-registered protocol and metrics decide the official internal held-out result; W7 does not set or change W4 metrics, expected outcomes or thresholds. W7 recommends that W4 apply the same provenance/reliability/hard-invariant floors as `INFERENCE_ACCEPTANCE_CRITERIA.md` if it uses the same report contract, but the decision authority is W4's.
- **Expected outputs:** W4-owned held-out report(s) under W4 custody; W7's written go/no-go recommendation with (a) final default model map, (b) evidence summary from Stages A-D with artifact paths, (c) measured quality/latency/cost and degraded rates, and (d) the freeze decision.
- **Failure treatment:** W4 owns analysis and any authorized rerun; W7 records **HOLD** with the exact failed criterion and artifact paths. Never tune on held-out data, never alter metrics after seeing results, never relax W7/W4 thresholds to force a pass.
- **Go condition for W7 recommendation:** every A-D acceptance criterion passed, frozen qualification commit + model map, provider reliability within floors, clean ledger/manifest with bounded costs, no unresolved W8 defects affecting correctness, and W4 agreement on the live single-prompt execution path. Otherwise **hold** with the specific failed criterion.
- **Conditions for freezing the final configuration:** frozen W8 pin (`3b81e5f` or newer reviewed SHA with code diff inspected), merged provider fix in the isolated qualification checkout, frozen model map and prompt version, passing W7 + W8 tests, signed W4 handoff (`W8_W4_HANDOFF.md`), and explicit W4-held-out authorization. Any change after freezing requires a new recorded W7 authorization and invalidates prior live reports.

---

## 5. Qualification coverage mapping

The plan covers every required behavior through offline tests, offline engine runs, and (after authorization) live stages:

| Coverage item | Evidence / test |
|---|---|
| Claim extraction accuracy | Stage B/C model-assisted run vs dev labels; W8 integration tests; provider role tests |
| Exact evidence grounding | Gate hard invariant `evidence.ref_validity == 1.0`; W8 exact-quote validator (0 unsupported in offline probes); provider 108/108 quotes in Phase B2 |
| Stakeholder attribution | Indirect: claim extraction + evidence event-id validity (gate `evidence.ref_validity == 1.0`); there is no dedicated W4 stakeholder-attribution metric or W8 test. Recorded as a residual measurement gap in `W8_W4_HANDOFF.md`; not a separate gate |
| Conflicting evidence | Dev template families; W1/W2 engine tests; Stage B/C metrics by family |
| Root-cause diagnosis | Metrics primary/status/multi-blocker F1; Stage C/D comparison |
| Silence as symptom, not cause | Gate hard invariant `diagnosis.silence_avoidance == 1.0`; W7 qualification matrix finding (2 false-silence diagnoses for Gemma 31b) and W8 fix; regression test in provider/engine suites |
| Healthy waiting | W4 metric `diagnosis.healthy_wait_handling`; observed 0.5 (n=4) rules-only probe; Stage B/C reports |
| Appropriate abstention | Gate hard invariant `diagnosis.abstention_accuracy == 1.0`; W8 abstention tests |
| Action proposal quality | Metric `actions.top1_acceptable`; Stage B/C |
| Hard constraint enforcement | Gate invariant `constraints.final_violation_avoidance == 1.0`; soft floor `constraints.unsafe_action_avoidance >= 0.95`; W8 tests assert 0 final violations |
| Creator consent | Gate invariant `constraints.creator_consent_accuracy == 1.0` |
| Policy persistence | W8 policy coverage tests; dev families; final violation invariant |
| Factual adaptation | Metric `adaptation.factual.correct_response`; W8 re-evaluation/diff tests |
| Preference adaptation | Metrics `adaptation.preference.feedback_categorization`, `bounded_update`; W8 feedback cycle tests |
| Explanation quality | **Partial / not independently scored:** engine returns deterministic explanations; `EXPLAIN` model role is never called; W8 `test_explanation_quality.py` only scans user-facing text for internal tokens; W4 has no explanation-quality metric. Documented limitation in `W8_W4_HANDOFF.md`; not a live pass/fail gate |
| Evidence-grounded explanations | Evidence refs are validated by gate `evidence.ref_validity == 1.0` and grounding coverage; no dedicated W4 explanation-grounding metric. W8 explanation tests scan for internal-token leakage only; residual metric gap recorded in `W8_W4_HANDOFF.md` |
| Structured-output validity | Provider schema validation + one repair; gate schema-valid >= 0.95 (baseline >= 0.90); provider tests for malformed/truncated |
| Malformed and truncated output | Provider tests; mock baseline run (79 schema errors handled honestly, no crash) |
| Provider unavailability | Provider circuit-breaker/unavailable tests; engine deterministic fallback; W8 integration tests |
| Timeout behavior | Provider timeout tests; preflight bounds 45 s; W8 runner timeout 120 s |
| Retry behavior | Provider bounded transport retry + repair merge tests; policy `ADAPTION_MAX_RETRIES=1` |
| Circuit breaking | W7 provider tests (including response/schema failures counting, repair accounting); limitation: W8 fresh client per case resets breaker |
| Cost accounting | Ledger audit (`reported`, `unknown` bounds, cap window); manifest; gate ledger cap; provider accounting tests |
| Explicit inference-mode configuration | `TEMPO_INFERENCE_MODE` guard in W8; preflight requires `model_assisted` + opt-in + approval + balance + ledger path; live refusal test verified |
| Prevention of accidental paid calls | Preflight/live_gate tests (offline/no key/no flag/no approval/Qwen/held-out); W8 `build_adaption_client` gate; mock/rules modes build no provider |
| Deterministic fallback | W7 `tempo_mock` run on dev fell back identically to rules (primary 0.746, status 0.835, 79/79 degraded); provider/engine failure tests |
| Prior failure: communication-silence misdiagnosis | Provider qualification matrix (Gemma 31b 2 false silence); W1 rules fix + `silence_avoidance` gate; Stage C/D diagnosis metrics |
| Prior failure: reasoning models exhausting output budget | Provider `_MIN_OUTPUT_TOKENS_BY_MODEL` floor 3,000 for DeepSeek/GLM/Nemotron; provider tests; Stage D preflight config check |
| Individual stage failure inside integrated engine | Engine per-stage fallback + `degraded_reasons`; `tempo_mock` dev run demonstrates full deterministic fallback; Stage A/B degraded-rate gates; W8 integration tests |

## 6. Deliverables and next action

- `INTEGRATED_QUALIFICATION_PLAN.md` (this file)
- `INTEGRATED_MODEL_MATRIX.md`
- `INFERENCE_ACCEPTANCE_CRITERIA.md`
- `QUALIFICATION_COMMANDS.md`
- `UPDATED_COST_ESTIMATE.md`
- `W8_W4_HANDOFF.md`
- Offline-tested tooling: `backend/app/qualification/*`, `backend/tests/qualification/test_qualification.py` (commit `5228b65`).

**Next action:** Adam reviews and authorizes Stage A (2-credit cap) and, if Stage A passes, Stages B/C (10 + 25 credits) with a conditional Stage D (10 credits, only if the trigger fires). All live commands require the current verified balance and an approval id.
