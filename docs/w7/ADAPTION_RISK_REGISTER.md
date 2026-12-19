# W7 Adaption Risk Register

**Workstream:** W7 | **Scale:** likelihood/impact = low/medium/high | Review at every phase gate
**Convention:** each risk has an owner, a trigger, a mitigation, and a fallback that keeps the product working.

---

## 1. Access, authentication and account

| ID | Risk | L | I | Evidence | Mitigation | Fallback | Owner |
|---|---|---|---|---|---|---|---|
| A1 | Live Adaption use not yet authorized for integrated qualification (credential exists) | Medium | High | Provider qualified in isolation Phase A/B/B2; integrated model-assisted qualification not authorized (`VERIFIED` in plan) | Keep explicit opt-in gates: `TEMPO_INFERENCE_MODE=model_assisted`, `--authorize-live`, approval id, balance and cap | Mock/rules path; offline verification only until authorized | Adam / W7 |
| A2 | Credit balance differs from the reported ~1,500 | Medium | High | `REPORTED` only | Check the app before every phase; record in `CREDIT_BUDGET.md` | Scale Phase C/D caps down; preserve reserve | Adam |
| A3 | MCP OAuth needs a browser sign-in unavailable in an agent session | Medium | Medium | OAuth flow is browser-based (`VERIFIED`) | Use an API key with the MCP server, or have Adam perform the sign-in | Use the Python SDK with an API key instead of MCP | W7 / Adam |
| A4 | Account/org mismatch (key bound to another organization) | Low | Medium | Keys are org-bound (`VERIFIED`) | Confirm the org in the app before the smoke test | Re-issue the key in the right org | Adam |

## 2. Cost and credits

| ID | Risk | L | I | Evidence | Mitigation | Fallback | Owner |
|---|---|---|---|---|---|---|---|
| C1 | Adaptation/invent price unknown until estimated | High | Medium | Only the estimate mechanism is documented | `estimate=True` every time; hard per-phase caps | Skip the experiment | W7 |
| C2 | Training cost unknown and potentially large | High | High | No public price; no MCP estimate | Read the app order summary; `max_iterations <= 2`; approval gate | Skip Phase D | Adam / W7 |
| C3 | Augmentation silently costs 1 credit/100 rows | Medium | Medium | `VERIFIED` for Expand | Pass explicit small counts | Train on 1,000 rows with a small model | W7 |
| C4 | Retried costly call charges twice | Medium | Medium | Idempotency exists for a reason | `idempotency_key` on every costly call | Reconcile from the app balance | W7 |
| C5 | Long-running job continues after the agent moves on | Medium | Medium | Timeouts stop waiting, not the job (`VERIFIED`) | Job registry + explicit cancel | Cancel via `autoscientist.cancel` / app | W7 |

## 3. Technical and reliability

| ID | Risk | L | I | Evidence | Mitigation | Fallback | Owner |
|---|---|---|---|---|---|---|---|
| T1 | No structured-output parameter; JSON drift | High | Medium | Not in the create reference (`VERIFIED`) | Instruct with schema, parse, validate, one repair retry | Degrade to rules-only and mark the decision | W7 |
| T2 | Latency spikes / timeouts | Medium | Medium | No SLO published | 60s timeout, bounded retries, circuit breaker | Other systems continue | W7 |
| T3 | Rate limiting (429) | Low | Low | Mentioned in MCP troubleshooting | Backoff with jitter | Defer to a later poll | W7 |
| T4 | Model ID deprecation / availability varies by key | Medium | Medium | Docs say availability can vary by API key | `models.list()` at startup; IDs in config | Fall back to another listed model | W7 |
| T5 | Output non-determinism undermines reproducibility | High | Medium | `temperature=0` exists but no seed/determinism guarantee | Record model + response IDs + token counts; repeat runs; report variance | Use mock for regression tests | W4 / W7 |
| T6 | SDK/API version drift (docs reference >=0.7/0.9/0.16) | Medium | Medium | Version notes throughout | Pin the installed SDK version; adapter talks HTTP directly by default | Update adapter | W7 |
| T7 | Hosted serving of a trained checkpoint is not supported | Medium | High | Not documented (`OPEN`) | Confirm with support before depending on it | Download and serve locally behind `LLMClient` | W7 |

## 4. Data and privacy

| ID | Risk | L | I | Evidence | Mitigation | Fallback | Owner |
|---|---|---|---|---|---|---|---|
| D1 | Real creator/brand data sent to a third-party API | Low | High | Our fixtures are synthetic | Send only synthetic eval data; review every upload; `.example` domains only | Do not upload | W7 / W8 |
| D2 | API key leaked into logs, ledger, or repo | Low | High | - | Key read by env name only; adapter never logs headers; W8 secret scan | Rotate key in the app | W7 / W8 |
| D3 | Downloaded model/dataset contains licensing limits | Medium | Medium | Export rights not fully documented (`OPEN`) | Keep private; disclose in `DISCLOSURES.md`; check terms | Do not redistribute | W9 / W7 |
| D4 | Prompt/response retention on Adaption's side | Low | Medium | `store=false` default; 30-day retention only if stored (`VERIFIED`) | Always `store=false`; no real data | - | W7 |

## 5. Training and evaluation

| ID | Risk | L | I | Evidence | Mitigation | Fallback | Owner |
|---|---|---|---|---|---|---|---|
| E1 | Training improves Adaption's internal win rate but not our held-out metrics | High | High | Win rate is computed on data derived from our own dataset (`VERIFIED`) | W4 held-out qualification; pre-registered thresholds | Report the negative result; keep prompted baseline | W4 / W7 |
| E2 | Leakage between training and held-out sets | Medium | High | Template families exist for this reason | W4 custody; family-level split; no held-out uploads | Discard the run | W4 / W3 |
| E3 | Small dataset (1,000 rows) overfits | High | Medium | Docs recommend 20k for quality | LoRA, 1-2 iterations, early stop on dev split | Use the prompted baseline | W7 |
| E4 | Specialized model silently degrades abstention | Medium | High | Abstention is a scored behavior | Explicit calibration checks on ambiguous dev cases | Do not promote the model | W4 |
| E5 | Experiment blows the time box | High | Medium | 36h event, hours-long training | Launch early, poll asynchronously, cancel deadline | Ship without the specialized model | W7 |

## 6. Integration and product

| ID | Risk | L | I | Evidence | Mitigation | Fallback | Owner |
|---|---|---|---|---|---|---|---|
| I1 | Adaption becomes a critical dependency | Medium | High | - | Provider protocol + mock + circuit breaker | Full offline operation | W7 / W5 |
| I2 | Scope creep into unnecessary Adaption features | High | Medium | Many shiny capabilities | Ranked plan; mandatory list only | Cut optional experiments | W7 |
| I3 | Judges see Adaption as a checkbox | Medium | High | Sponsor track expectations | Show a real before/after: provider swap, measured quality/cost, honest negative results if any | Emphasize the engine and the disciplined use | W10 / W7 |
| I4 | Time spent on Adaption hurts other workstreams | High | High | Solo build | Time-box: docs first, adapter second, experiments only if gated | Stop Adaption work at the Phase gate | Adam |
| I5 | W8 eval driver reports `model=None` and `cost=None` for model-assisted runs | Medium | Medium | Verified in pinned W8 `integration/eval_driver.py` | W7 manifest records role models/limits; Adaption usage ledger is authoritative; gate treats null model/cost as documented warning/info | Hand off to W8; do not claim W4 report cost provenance alone | W8 / W4 |
| I6 | Fresh W8 client per case resets circuit breaker between cases | Low | Medium | Verified in pinned W8 driver | Per-call timeout/retries + post-run reliability and error-rate gates | Set breaker limitation via hardware selection; document in W7 handoff | W8 / W7 |
| I7 | W4 CLI allows `llm_single_prompt` only with `--llm mock` | Medium | High | Verified in W4 `eval/cli.py`; live baseline needs separate authorized path | W7 `dev_runner` runs matched live single prompt on dev/showcase with guards; W4 must approve/authorize held-out live single-prompt path | W4 decides; W7 never runs held-out | W4 / W7 |
| I8 | W8/W4 code changes after W7 offline verification invalidate estimates or labels | Medium | Medium | W8 active branch; pinned at `3b81e5f` for verification | Freeze W8 SHA before qualification; inspect diff and rerun offline checks/estimates if code changes; `--expect-commit` pins checkout | Stop and re-qualify offline before any live run | W7 / W8 |

## 7. Competition and disclosure

| ID | Risk | L | I | Evidence | Mitigation | Fallback | Owner |
|---|---|---|---|---|---|---|---|
| K1 | Adaption scores presented as OVO Arena accuracy | Medium | High | Rules and internal-only contract | `EvalReport.is_internal` contract; labels in UI; disclosure text | Correct the claim before submission | W9 / W4 |
| K2 | Rules require disclosure of sponsor usage | High | Medium | Devpost requires AI-tool disclosure | Update `DISCLOSURES.md` with models, SDKs, dataset IDs, and roles | - | W9 |
| K3 | Team/eligibility rules change | Low | Medium | Draft rules | W9 re-checks before submission | - | W9 |

---

## Top five risks to watch right now

1. **A1** - live integrated qualification is not yet authorized (gates and approvals are ready).
2. **C2/E5** - training cost and duration unknown inside a 36-hour event.
3. **T1** - JSON discipline without a structured-output API.
4. **E1** - Adaption win rate not transferring to held-out performance.
5. **I1** - accidental critical dependency.

All five already have mitigations in place (mock provider, estimate-first rule, client-side validation, W4 qualification, provider abstraction).

## Phase 4B residual risks and limitations (2026-12-19)

| ID | Risk | L | I | Evidence | Mitigation | Fallback | Owner |
|---|---|---|---|---|---|---|---|
| P4B-1 | Model value is modest/mixed; model-assisted may not beat deterministic rules on formal Stage C gate metrics | Medium | Medium | Final Stage A F1/top-1 tie, admissibility .8807 vs .8824 (earlier Stage A .8889 vs .8824); B targeted F1 .7222 vs .6852; C independent F1/top-1 tie, admissibility .8477 vs .8182; only 8-17 stages per subset | Run full pre-registered Stage B/C before any freeze; do not claim model advantage from development subsets | Keep deterministic `tempo_rules` as safe default | W7 / W4 |
| P4B-2 | Unconfirmed model diagnosis suggestions could be mistaken for blockers or enter control flow | Low | Medium | Pre-fix Stage B F1 .636 vs .685; audit found model-only `explicit_rejection` could enter terminal control flow; fixed in `6f2b5f0` by isolating `model_hyps` from all rule control flow | Keep them in notes/`model_unconfirmed` only; regression test covers every `BlockerCode`; rules remain authoritative | Rules-only diagnosis | W7 / W8 |
| P4B-3 | Verifier anchor vocabulary is heuristic and may reject/accept edge cases | Medium | Medium | Extended anchors fixed SLA/compliance/exclusivity false rejects; negative tests cover unrelated anchor/wrong value | Keep exact quote, speaker, injection, forwarded-history and numeric checks authoritative; tune only for model compliance | Treat rejected LLM claims as inferred/partial; do not relax checks | W7 |
| P4B-4 | DeepSeek reasoning costs/truncation at bounded budgets | High | Medium | Extraction 1/4 truncated at 4500; diagnosis 1/8 at 4000; proposal 2/3 at 5000 (one success at 4888 output) | Do not use DeepSeek for default roles; Stage D remains conditional and unrun | Gemma-31 default; gemma-26 budget fallback | W7 |
| P4B-5 | Provider rate limiting (HTTP 429) invalidates a live quality run and adds unknown cost | Medium | Medium | 17 consecutive 429s in one Stage B attempt after a large Stage C; no safety issue; unknown bound $0.016117 | Sequential runs with cooldown after large batches; ledger worst-case cap checks; retry bounds stay finite | Deterministic fallback marks stages degraded honestly; rerun only with stated hypothesis | W7 |
| P4B-6 | EXPLAIN role remains unused and explanation quality unqualified | Certain | Low | Final Stage A: 7 fresh cycles requested 0, fallback 7 deterministic-template note (plus 1 reused feedback row); 0 ledger entries | Do not claim model explanation quality; add only funded/grounded integration with updated estimates | Deterministic templates | W7 / W8 |
| P4B-7 | Live latency and cost grow with model calls | Medium | Medium | Final Stage A mean 12.3 s/p95 22.1 s vs 11 ms rules (earlier 10.2/18.8 s); campaign worst-case $0.206778 vs cap $15 | Keep timeout 45 s, retries 1, per-stage caps and ledger audit; reserve 500 untouched | Fall back to rules on provider failure | W7 |
| P4B-8 | Development subsets and synthetic data limit generalization; no held-out evaluation | High | High | Phase 4B used only public dev/showcase (A 8 stages, B 10, C 17); no held-out data | Resume pre-registered full Stage B/C/D with fresh authorization; W4 owns Stage E custody | Rules-only freeze until gates pass | Adam / W4 |
| P4B-9 | Run-to-run live model variability can shift quality/admissibility/latency between otherwise identical clean runs | Medium | Medium | Two clean Stage A runs both PASS: earlier 49 claims/.8889 admissibility/10.2 s vs final 45 claims/.8807/12.3 s; unconfirmed notes 7 vs 6 | Base acceptance on pre-registered full splits and gates, not single-run deltas; report per-run counts; cooldown/sequential pacing | Deterministic rules fallback; freeze best supported config | W7 / W4 |
