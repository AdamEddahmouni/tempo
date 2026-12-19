# Specialized-Model Decision Gate

**Workstream:** W7 | **Status:** GATE DEFINED - current decision is **NO-GO** until the evidence below exists
**Rule:** no training is launched in this phase; no Qwen-based training without Adam's separate approval.

---

## 1. What the gate decides

Whether an AutoScientist SFT model for one narrow task (blocker diagnosis or structured claim extraction) would beat the prompted baseline **after accounting for reliability, economics, deployment complexity and deadline risk**.

## 2. Non-Qwen candidates (from the documented supported-models list)

| Candidate | Size | Min rows | Methods | Why consider it |
|---|---|---|---|---|
| `openai/gpt-oss-20b` | 20B | 1,000 | SFT/DPO LoRA | Cheapest capable reasoning model; 1k rows; warm start |
| `mistralai/Mistral-7B-Instruct-v0.2` | 7B | 1,000 | SFT/DPO LoRA | Smallest supported model, lowest training cost |
| `google/gemma-3-4b-it` | 4B | 1,000 | SFT/DPO LoRA/full | Small and cheap; same family as our inference default |
| `meta-llama/Llama-3.3-70B-Instruct-Reference` | 70B | 1,000 | SFT/DPO LoRA/full | Highest-capacity 1k-row option |
| `google/gemma-4-31B-it` | 31B | 10,000 | SFT/DPO LoRA/full | Matches our hosted default family; expensive data requirement |

Qwen models are supported but are **not** considered here: Qwen-based training is a separate product decision.

**No limitation applies** - several suitable non-Qwen base models are officially supported.

## 3. Evidence required before GO

All of the following must be true:

1. **Baseline ceiling is measurable.** The prompted default (`gemma-4-31b-it`) has a documented failure on a narrow task across >= 20 dev cases - e.g., diagnosis agreement below an agreed threshold, or a specific repeated error class (silence confusion, creator-consent misses).
2. **Data exists and is clean.** >= 1,000 validated training rows with exact labels from W3 specs, family-separated from held-out, no evidence-integrity violations.
3. **Expected gain is defined and pre-registered.** e.g., "+15 percentage points top-1 on held-out, or equal quality at >= 50% lower cost".
4. **Cost is known and capped.** The app's real order summary for the run (augmentation + training) is <= the cap Adam sets; the MCP/API has no estimate mode, so the app is mandatory.
5. **Time box fits.** Launch no later than ~12 hours before the submission target, with a cancel deadline.
6. **Deployment path exists.** Local serving behind `LLMClient` is verified (checkpoint download is documented; hosted serving is `OPEN`).
7. **Fallback is wired.** The prompted provider remains the default; the trained model is an optional `ADAPTION_VARIANT`.

## 4. NO-GO conditions (any one blocks training)

- Fewer than 1,000 validated rows, or labels not independently checked.
- No app estimate, or estimate above the cap.
- Baseline is already good enough on the target metric (no headroom).
- The gain would come from data leakage or from tuning on held-out cases.
- The model cannot be served before the deadline.
- The run would eat the 500-credit reserve.
- Any planned task is constraint validation or ranking (forbidden - must stay deterministic).

## 5. Value comparison axes

| Axis | Prompted Gemma baseline | Specialized model |
|---|---|---|
| Quality | 71% agreement (n=14, dev) | Unknown until trained |
| Reliability | Provider outages possible | Runs locally once served |
| Rules safeguards | Unchanged | Unchanged (must not replace them) |
| Evidence grounding | 100% exact quotes with our validator | Must be re-verified with the same validator |
| Inference economics | ~$0.0001/diagnose | Local compute; zero marginal provider cost |
| Deployment complexity | Low | Checkpoint download + serving + versioning |
| Deadline risk | Low | High (hours-long training, undocumented serving) |

## 6. Current decision

**NO-GO.** The conditions in section 3 are not met: the dev corpus is not frozen, only 14 diagnosis cases were measured per model, and the prompted default already solves the clear cases. The silence-confusion failure should first be addressed with deterministic W1 rules, which is cheaper and more reliable than training.

## 7. Re-evaluation triggers

- W3 corpus frozen with >= 40 dev scenarios and >= 1,000 training-ready rows.
- W4 reports held-out evidence that the prompted system plateaus on one narrow task.
- Adam authorizes a training cap and a launch window.
- Adaption confirms hosted serving, or local serving is proven.

When any trigger fires, run the gate again and write the result into `docs/w7/SPECIALIZED_MODEL_GATE.md` with the measured numbers.
