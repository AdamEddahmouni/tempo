# W7 Experiment Proposals

**Workstream:** W7 | **Status:** Proposed - no experiment may launch without Adam's approval and a cost estimate
**Independent evaluation:** W4 owns the held-out framework. W7 never inspects or tunes against held-out answers.

**Ground rules for every experiment below**
- Training data comes only from dev-side sources (W3 dev split, W7-generated synthetic variants of dev templates).
- The held-out set is frozen by W4 before optimization and is read only through W4's runner.
- Adaption internal scores (`best_win_rate`, dataset quality score) are recorded as Adaption-internal, never as OVO Arena accuracy.
- Every experiment has an abort condition, a fallback, and a provenance record (`data/adaption/manifests/`).

---

## 1. Application assessment (all 14 requested applications)

Value classes: **Mandatory** = needed for a credible sponsor integration; **High** = strong expected benefit for effort; **Optional** = nice only if time/credits allow; **Unjustified** = not worth it in this build.

| # | Application | Adaption capability | Value | Feasibility | Credits | Why |
|---|---|---|---|---|---|---|
| 1 | Structured deal information extraction | Hosted inference (EXTRACT_CLAIMS) | **Mandatory** | High - `LLMClient` exists | ~5-15 | Core model call; evidence spans validated deterministically afterward. |
| 2 | Deal-state reconstruction | Mostly deterministic merge + LLM extraction | **High** | High | shared with #1 | Adaption improves extraction quality; state merging stays code. |
| 3 | Blocker diagnosis | Hosted inference (DIAGNOSE) + optional SFT | **High** | High | ~10-30 inference; training conditional | Best candidate for the specialized-model experiment (E3). |
| 4 | Dependency identification | Extraction + rules | **Optional** | High | shared | No dedicated Adaption capability; benefits indirectly. |
| 5 | Evidence-grounded claim generation | Inference + post-validation | **High** | High | shared | Our validator enforces grounding; Adaption is the generator. |
| 6 | Conflicting information detection | Inference + rules | **Optional** | Medium | shared | Conflict logic is deterministic; LLM only tags candidate conflicts. |
| 7 | Candidate intervention generation | Inference (PROPOSE_ACTIONS) | **High** | High | ~5-15 | LLM proposes, library schema constrains. |
| 8 | Action ranking | Deterministic scoring | **Unjustified** | - | 0 | Explicitly deterministic in our design; a model would reduce explainability and could override hard constraints. Never an Adaption task. |
| 9 | Constraint awareness | Deterministic policy engine | **Unjustified** | - | 0 | Hard constraints must not be learned. Adaption may *label* training data, never validate. |
| 10 | Abstention / uncertainty | Prompt + deterministic confidence floor | **High** | High | shared | Instruction-level, evaluated on ambiguous scenarios. |
| 11 | Preference-feedback interpretation | Rules + bounded update; LLM could parse free-text reasons | **Optional** | Medium | shared | The signature adaptation is transparent arithmetic; an LLM parsing `reason_code`/note is a small add-on. |
| 12 | Synthetic scenario diversity | Adaptive Data invent/expand/augment | **High** | High | 50-200 (Expand is 1 credit/100 rows) | Best non-training use of credits: realism and phrasing diversity while W3 keeps ground truth by construction. |
| 13 | Dataset quality | `get_evaluation`, custom evals | **High** | High | small | Measures whether adaptation improved our corpus; cheap and directly reportable. |
| 14 | Inference efficiency | Model tiering + caching + short context | **High** | High | saves credits | Choose cheaper models per role after measuring quality deltas. |

### Ranked summary

1. **Adaption hosted inference behind `LLMClient`** (mandatory, lowest risk).
2. **Adaptive Data enhancement + quality evaluation of the synthetic dev corpus** (high value, known unit economics).
3. **Model-tier experiment for cost/quality** (high value, cheap).
4. **AutoScientist specialized diagnosis/extraction model** (conditional; only with baseline evidence, estimate and approval).
5. **Optional extras** (feedback parsing, invented distractor corpus, inference stack + file_search).
6. **Unjustified**: training/ranking/constraint models, DPO alignment, translation/localization for this English-only product.

---

## 2. E1 - Adaption hosted inference baseline

**Hypothesis.** `AdaptionClient` on `qwen3.5-397b` (explain: `gemma-4-31b-it`) produces schema-valid outputs at least as useful as the conventional single-prompt LLM baseline, with acceptable latency and cost per decision.

**Inputs / outputs.** Dev scenarios (W3) -> the engine's four roles -> valid `LLMResponse.parsed` objects consumed by W1.

**Baseline.** `llm_single_prompt` (W4) and rules-only.

**Procedure.**
1. Run 10 dev scenarios end-to-end with `temperature=0`.
2. Record: schema-valid rate, repair-retry rate, latency p50/p95, cost per decision, diagnosis top-1 vs. rules-only on dev labels.
3. Repeat the same 10 with `gemma-4-31b-it` for all roles (E1b cost tier) and compare.

**Data.** Dev only. **Runtime.** < 1 hour. **Estimated credits.** 5-20.
**Success thresholds.** Schema-valid first pass >= 95% (after one repair >= 99%); cost per decision < $0.05; no increase in unsupported claims vs. baseline.
**Abort.** Auth/credit failure, or schema-valid after repair < 90%.
**Fallback.** Mock provider stays default; record Adaption as unavailable in the eval report.
**Integration.** W5 provider selection; W4 `ADAPTION_VARIANT` records.

---

## 3. E2 - Adaptive Data enhancement of the synthetic dev corpus

**Hypothesis.** Enhancing W3's rendered dev scenarios with Adaptive Data (prompt rephrasing + similar-row expansion + quality evaluation) increases linguistic realism and diversity without changing ground-truth labels, improving the robustness of all LLM systems on held-out scenarios.

**Inputs.** A JSONL of dev scenarios with columns `prompt` (the rendered thread) and `completion` (the expected structured diagnosis/action JSON), plus `context` (the hidden spec ID and labels, kept out of the prompt).
**Outputs.** An adapted dataset, its quality evaluation, and a provenance manifest mapping each adapted row back to its source scenario ID (via a stable join column).

**Baseline.** The unenhanced dev corpus.

**Procedure.**
1. W4 freezes the held-out split first.
2. Upload the dev JSONL, map columns, request `estimate=True`.
3. If estimate <= the authorized cap, run adaptation with `prompt_rephrase=True`, `expand={"similar_rows": N}` only (no domain/general pool rows for this experiment), `max_rows` capped.
4. Read `get_evaluation`: before/after score, improvement, percentile.
5. Re-run E1 with the enhanced corpus as few-shot/context material on dev, then ask W4 to evaluate on the frozen held-out set without modification.
6. Keep the original corpus and the enhanced corpus side by side; never merge them into one split.

**Guards.** Labels are never regenerated by Adaption; adaptation only touches prompt-side text. Rows whose labels do not match their source scenario are dropped and counted. No held-out scenario is ever uploaded.

**Data.** Dev only. **Runtime.** 1-3 hours including polling. **Estimated credits.** 50-200 (unknown per-row adaptation price - estimate first; Expand is 1 credit/100 rows).
**Success thresholds.** Adaption quality improvement > 0 (`VERIFIED` it is reported); held-out diagnosis top-1 improves or is unchanged while unsupported-claim rate does not worsen; cost inside the cap.
**Abort.** Estimate above cap; quality improvement <= 0; any label mismatch > 2%.
**Fallback.** W3's generator remains the only data source; document the negative result.
**Integration.** W3 consumes only the adapted *text* corpus as an optional variant; W4 evaluates; W6 may display the quality delta in the lab.

---

## 4. E3 - AutoScientist specialized model for blocker diagnosis (conditional)

**Hypothesis.** A LoRA SFT on `Qwen/Qwen3.5-4B` (1,000+ effective rows) beats the prompted `qwen3.5-397b` baseline on **blocker top-1** and **evidence-supported rationale rate** for held-out scenarios, at lower inference cost.

**Why this task.** Diagnosis is a bounded taxonomy problem with exact labels by construction, it is the heart of Track 3, and it is small enough to train cheaply. Extraction is the backup task if diagnosis rows are insufficient.

**Inputs / outputs.** Prompt = rendered deal thread + taxonomy + required JSON (`hypotheses[]` with code, confidence, evidence ids). Completion = the ground-truth diagnosis rendered by W3's spec (never hand-labeled).

**Training data.** Dev-side only: at least 1,000 rows from W3 dev scenarios across all 10 blocker codes, with template-family diversity and a no-leakage check that no held-out family appears. Optional Adaptive Data adaptation of the rows first (E2), which also serves as data-quality ablation.

**Baseline.** Same prompt on `qwen3.5-397b` (E1) and the single-prompt baseline (W4).

**Validation.** Internal split within dev: 80/20 by template family. The true qualification is W4's frozen held-out set through W4's runner.

**Procedure.**
1. Confirm E1 quality and cost.
2. Build and validate the training JSONL (labels from specs; drop rows with any invalid evidence reference).
3. `autoscientist.recommend_hyperparams` and read the proposed recipe.
4. Read the app's credit estimate for the run (no MCP estimate exists). If estimate > authorized cap, stop.
5. Launch `autoscientist.create(dataset_id=..., model="Qwen/Qwen3.5-4B", training_method="instruction", max_iterations<=2, idempotency_key=...)`.
6. Poll via the job registry; cancel if it exceeds the time box.
7. Download the checkpoint, serve it locally (or confirm hosted serving with support first), and run W4's held-out evaluation through `ADAPTION_VARIANT`.

**Runtime.** Hours (docs say so). Launch early, work on other deliverables while it runs.
**Estimated credits.** Unknown - minimum 1,000 rows; augmentation to 20k would cost ~200 credits on its own (1 credit/100 rows) plus training. Planning envelope: 150-300 total, hard cap set by Adam.
**Success thresholds.** Held-out top-1 relative improvement >= +10% over prompted baseline, or equal top-1 at >= 50% lower cost; unsupported-claim rate not worse; no regression on `INSUFFICIENT_EVIDENCE` calibration.
**Abort.** No app estimate; estimate above cap; run fails; internal win rate flat; held-out result worse than baseline.
**Fallback.** Ship the prompted Adaption baseline; report the experiment honestly (negative result is acceptable).
**Integration.** If successful, the model is served behind the same `LLMClient` for `DIAGNOSE` only; the engine keeps rules and constraint validation unchanged.

**Explicitly not an experiment:** training a model to replace deterministic hard-constraint validation, or to override ranking weights. Non-negotiable design boundary.

---

## 5. Optional experiments (only with spare time and credits)

| ID | Idea | Cap | Go/no-go |
|---|---|---|---|
| E4 | Invent a distractor corpus (realistic brand emails without labels) to test evidence discipline / red herrings | 30 | Only if E2 finishes early and W3 confirms it can use unlabeled text safely |
| E5 | LLM parsing of free-text feedback notes into `FeedbackReason` | 10 | Only if W2 asks for it |
| E6 | Inference stack + `file_search` over the deal knowledge base as an evidence-retrieval tool | 30 | Only if W1's evidence stage wants retrieval; otherwise unjustified complexity |

---

## 6. Experiment ledger (to fill as runs happen)

| ID | Status | Job ID | Credits spent | Result | Notes |
|---|---|---|---|---|---|
| E1 | **done** (fixture-based) | n/a (sync calls) | ~0.01 | `gemma-4-31b-it` default; see `PHASE_B_MATRIX.md` | Full Phase A/B completed; 12 offline provider tests green |
| E1b | **done** (part of Phase B) | n/a | ~0.01 | `gemma-4-26b-a4b-it` cheaper but weaker diagnosis | Reasoning models need >= 3k output budget |
| E2 | not run - requires separate authorization | - | 0 | - | Adaptive Data enhancement not launched |
| E3 | not run - requires separate authorization | - | 0 | - | No specialized training launched |
