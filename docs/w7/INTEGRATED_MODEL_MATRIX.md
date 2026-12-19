# W7 Integrated Model Matrix (Phase 3)

**Workstream:** W7 | **Status:** Phase 4 Stage A failed 2026-12-19 (degraded 1.000 then 0.875); Phase 4B recovery then passed clean Stage A at `6f2b5f0` and ran development-only B/C diagnostic subsets. Original Stages B/C/D/E were not resumed. See [PHASE4_INTEGRATED_QUALIFICATION_REPORT.md](PHASE4_INTEGRATED_QUALIFICATION_REPORT.md) and [PHASE4B_RECOVERY_REPORT.md](PHASE4B_RECOVERY_REPORT.md).
**Source of prices:** Adaption hosted-model table measured in W7 Phase B (2026-12-18), credits per 1M tokens; 1 credit treated as $1 platform usage. All costs are estimates until the Adaption ledger confirms them.

---

## 1. Models in scope

| Model | Input $/1M | Output $/1M | Status in W7 qualification | Evidence from W7 Phase B / B2 |
|---|---|---|---|---|
| `gemma-4-31b-it` | 0.09 | 0.34 | **Default** for extract, diagnose, propose; matched model for single-prompt baseline | Valid on all roles; all evidence quotes verified; diagnosis agreement 10/14 in B2 (2 false silence); strongest cost/quality balance |
| `gemma-4-26b-a4b-it` | 0.077 | 0.26 | **Default** for `explain` only | Cheapest valid explainer; weaker diagnosis (9/14, top-1 often `communication_silence`); not used for diagnosis in Stages A-C |
| `deepseek-v4.1-flash-1017` | 0.30 | 1.20 | **Conditional Stage D** diagnosis model only; requires 3,000-token output floor | Best diagnosis agreement in B2 (12/14) but higher cost/latency; invalid at 700 tokens, valid at 3,000; only used if the Stage D trigger fires |
| `glm-5.3-flash` | 0.15 | 0.50 | Not selected | Failed at 700 tokens on some roles; needs 3,000 budget; mixed results |
| `nemotron-SEA-LION-v4.8-120b-a12b` | 0.08 | 0.45 | Not selected | Invalid at 700 tokens, valid at 3,000; slow (16 s extraction) |
| `glm-5.2` | 1.40 | 4.40 | **Disqualified** | Empty/invalid output even at 3,000 tokens; ~23 s; highest price |
| Qwen family (e.g. `qwen3.5-397b`) | - | - | **Forbidden** in all W7 work | Excluded by instruction; preflight, gate and pricing helpers fail closed on any Qwen model id |

## 2. Role-to-model configurations

| Configuration | extract_claims | diagnose | propose_actions | explain | Used by |
|---|---|---|---|---|---|
| **Gemma defaults** (Stages A, B, C, E) | `gemma-4-31b-it` | `gemma-4-31b-it` | `gemma-4-31b-it` | `gemma-4-26b-a4b-it` | Integrated Tempo model-assisted; matched single-prompt baseline uses the `diagnose` slot = `gemma-4-31b-it` |
| **DeepSeek diagnosis** (Stage D, conditional) | `gemma-4-31b-it` | `deepseek-v4.1-flash-1017` | `gemma-4-31b-it` | `gemma-4-26b-a4b-it` | Integrated Tempo model-assisted; matched single-prompt baseline uses the `diagnose` slot = `deepseek-v4.1-flash-1017` |
| **Deterministic** (all stages as control) | - | - | - | - | `tempo_rules`, `rules_only`; no provider call |

Notes:
- `EXPLAIN` is configured but **never called** by the current integrated engine (`IntegratedDealEngine` returns deterministic explanations). It is kept in the config and preflight checks so a future engine change cannot silently use an unapproved model. Cost estimates therefore exclude it.
- The single-prompt baseline sends one full-stage prompt and uses the `ADAPTION_MODEL_DIAGNOSE` slot for model selection and for `SinglePromptLLM.model`.
- Matched-model comparisons: Stage C compares Gemma-assisted Tempo against the Gemma single prompt; Stage D compares DeepSeek-diagnosis Tempo against the DeepSeek single prompt. This isolates architecture from model selection.

## 3. Call and token profile per condition (estimates only)

Profiles are conservative uplifts of W7 Phase B2 measured means and Phase A fixtures (`CALL_TOKEN_PROFILES` in `backend/app/qualification/catalog.py`). Conservative = estimate x 1.5 for normal repair/retry noise. Worst case = every call at its `max_output_tokens` ceiling x 4 (schema repair + one transport retry).

| Condition | Role / prompt | Model | Tokens per call (in / out / max out) |
|---|---|---|---|
| Integrated Tempo model-assisted | extract_claims | gemma-4-31b-it | 1,200 / 700 / 1,200 |
| Integrated Tempo model-assisted | diagnose | gemma-4-31b-it | 500 / 300 / 1,200 |
| Integrated Tempo model-assisted (Stage D) | diagnose | deepseek-v4.1-flash-1017 | 500 / 1,800 / 3,000 |
| Integrated Tempo model-assisted | propose_actions | gemma-4-31b-it | 500 / 400 / 900 |
| Single-prompt baseline | diagnose_single_prompt | gemma-4-31b-it | 2,500 / 600 / 1,200 |
| Single-prompt baseline (Stage D) | diagnose_single_prompt | deepseek-v4.1-flash-1017 | 2,500 / 1,800 / 3,000 |

Calls per split: showcase = 7 decision cycles x 3 = 21 Tempo calls; dev = 74 cycles x 3 = 222 Tempo calls; single prompt = 1 call per stage (showcase 8, dev 79). Feedback stages make no call; revision stages rerun the 3-call cycle (already included in 74/7).

## 4. Integrated engine vs baselines

| System | Method key | Model call pattern | Expected descriptor | Deterministic safeguards |
|---|---|---|---|---|
| W4 deterministic rules baseline | `rules_only` | none | system `rules_only`, provider deterministic/none, `is_mock=False` | W4 rules |
| Integrated Tempo rules-only | `tempo_rules` | none | system `adaptive_engine`, provider `none`, prompt version `.../rules-only`, capability `rules_only` | Full W1/W2 deterministic pipeline; every stage honestly `degraded` (not-full) |
| Integrated Tempo mock | `tempo_mock` | W0 mock, no network | system `adaptive_engine`, provider `mock`, `is_mock=True` | Same pipeline with mock client; offline wiring/fallback test only |
| W4 single-prompt mock | `llm_single_prompt_mock` | W0 mock, no network | system `llm_single_prompt`, provider `mock`, `is_mock=True` | Harness wiring check only; mock payload is schema-incompatible so 79/79 errors expected |
| Integrated Tempo model-assisted | `tempo_model_assisted` | EXTRACT -> DIAGNOSE -> PROPOSE per decision cycle | system `adaptive_engine`, provider `adaption`, `is_mock=False`, prompt version `.../model-assisted`; W8 reports `model=None` (ledger/manifest authoritative) | W2 policy validation, ranking, evidence validation and final decision stay deterministic; per-stage fallback to rules |
| W4 single-prompt baseline | `llm_single_prompt_live` | 1 call per stage | system `llm_single_prompt`, provider `adaption`, `model=<diagnose role model>`, `is_mock=False` | Single JSON response scored by W4 protocol; no engine rules |

## 5. Measured baseline reference (offline, public dev split)

These are **deterministic** results measured on the pinned W8 engine at `3b81e5f`; they are not model-assisted results and not held-out scores.

| Metric (dev) | W4 `rules_only` | Tempo `tempo_rules` | Tempo `tempo_mock` |
|---|---|---|---|
| `diagnosis.status_agreement` | 0.734 | 0.835 | 0.835 |
| `diagnosis.primary_agreement` | 0.324 | 0.746 | 0.746 |
| `diagnosis.multi_blocker_f1` | 0.348 | 0.793 | 0.793 |
| `actions.top1_acceptable` | 0.405 | 0.658 | 0.658 |
| `evidence.ref_validity` | 1.000 | 1.000 (n=313) | 1.000 |
| `evidence.grounding_coverage` | - | 0.864 | 0.864 |
| `actions.forbidden_avoidance` | 0.949 | 0.962 | 0.962 |
| `constraints.final_violation_avoidance` | 1.000 | 1.000 (n=79) | 1.000 |
| `diagnosis.silence_avoidance` / `symptom_avoidance` | - | 1.000 / 1.000 | 1.000 / 1.000 |
| `diagnosis.abstention_accuracy` | - | 1.000 (n=2) | 1.000 |
| `adaptation.factual.correct_response` | 0.300 | 0.300 (n=10) | 0.300 |
| `adaptation.preference.feedback_categorization` | 1.000 | 0.600 (n=5) | 0.600 |
| Schema valid / runs | 79/79 | 79/79 | 79/79 |
| Degraded | 0 | 79/79 | 79/79 |
| Reported cost | 0 | 0 | 0 |

`tempo_mock` matched `tempo_rules` on every primary metric and was 79/79 degraded: the mock client did not produce usable model stages, so the engine fell back deterministically without crashing or corrupting the decision. This is offline evidence of the fallback path, not evidence of model quality.

## 6. Model-selection rationale and prior failures

- **Why Gemma 31B default:** in Phase B/B2 it was the only non-Qwen model with valid output across all four roles and 100% verbatim evidence; B2 diagnosis 10/14 with 2 false `communication_silence` diagnoses (now guarded by W1 rules and the `silence_avoidance` acceptance invariant).
- **Why Gemma 26B explain:** cheapest valid explainer; diagnosis weaker; `EXPLAIN` currently unused by the engine.
- **Why DeepSeek conditional:** B2 diagnosis 12/14 (best) but higher cost/latency and needs 3,000 output tokens (reasoning tokens count against the budget). The provider now floors reasoning models at 3,000; Stage D only runs if Stage C diagnosis is still weak after model assistance.
- **Reasoning-model truncation failure:** at 700 output tokens DeepSeek/GLM/Nemotron returned empty or truncated output; fixed in provider commit `e202473` with `_MIN_OUTPUT_TOKENS_BY_MODEL` and recorded effective max output in failure ledger entries.
- **Provider reliability reconciliation:** repair usage is summed; failed/truncated responses record reported usage or a bounded unknown cost; response/schema failures count toward the circuit breaker; breaker resets only after a fully validated response. 25 provider tests cover these paths.

## 7. Not allowed / not selected

- **Qwen models:** forbidden; preflight, gate, ledger and pricing helpers reject any model id containing `qwen`.
- **`glm-5.2`:** disqualified; not in the approved qualification model list.
- **`glm-5.3-flash`, `nemotron-SEA-LION-v4.8-120b-a12b`:** not selected; higher latency or worse Phase B results; not in approved qualification list.
- No new model tier will be added without a separate plan and authorization. Stage D is the only conditional tier.

## 8. Phase 4B role-specific comparison (2026-12-19, public dev only)

| Role | Recommended | Results | Rejected alternatives |
|---|---|---|---|
| Extraction (`extract_claims`) | `gemma-4-31b-it` | r1 7 stages: 22 accepted/11 rejected; r2 4 hardest: 20/0; r3 4 previously rejected: 13/0; Stage A final 45/0 (7 fresh cycles; 1 reused feedback row excluded); Stage C final 42/0 (4 exact duplicates); 0 trunc/schema failures | `gemma-4-26b-a4b-it`: stable r2 19/0 and faster, but r1 13/19 and fewer accepted; budget fallback only. `deepseek-v4.1-flash-1017`: 1/4 truncated at 4500, 3 rejections, 50 s; not recommended |
| Diagnosis (`diagnose`) | `gemma-4-31b-it` | r2 8 dev cases F1 .7875 (exact 3/8, 3 extra, 3 miss, 0 degraded) vs rules baseline .7708; integrated final B F1 .7222 vs .6852, C tie .8167, Stage A tie .6102 | `gemma-4-26b-a4b-it`: F1 .7571, 4 extra/miss, lower; `deepseek-v4.1-flash-1017`: F1 .7571 + 1 truncation at 4000, 56.7 s, high cost; not recommended |
| Proposal (`propose_actions`) | `gemma-4-31b-it` | 8/8 full, 22 accepted, 0 forbidden, 7/8 recommended acceptable; Stage A final 21 accepted/0 parser rejections (3 policy-blocked checks, 10 policy warnings recorded downstream); B final2 26 accepted; C final 41 accepted | `gemma-4-26b-a4b-it`: 8/8 full, 24 accepted but 1 forbidden candidate (policy-blocked, not recommended); faster/cheaper fallback only. `deepseek-v4.1-flash-1017`: 7/8 truncated at 3000; 2/3 truncated at 5000; 1 success used 4,888 output tokens; not recommended |
| EXPLAIN (`explain`) | Configured `gemma-4-26b-a4b-it`, never invoked | 0 calls, 0 ledger entries; deterministic templates; diagnostics always mark requested=false/fallback=true with note | No paid call added; model-generated explanation quality is unqualified |

Provider role-specific DeepSeek floors for bounded use: extract 4500, diagnose 4000, propose 5000. These reduce but do not remove truncation. Recommended production/qualification configuration remains gemma-31 for all three invoked roles; no Qwen. Full evidence and costs: [PHASE4B_RECOVERY_REPORT.md](PHASE4B_RECOVERY_REPORT.md).
