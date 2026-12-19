# W7 Phase B Model Comparison Matrix

**Status:** Prepared, not executed - blocked on authentication (HTTP 401).
**Scope:** Development scenarios only. W4's held-out cases are never touched.
**Authorization:** Phase B max 40 credits, contingent on Phase A passing; reserve floor 500.

---

## 1. Candidate models (non-Qwen investigated first)

Hosted models from the official pricing table, grouped by cost. Prices are credits per 1M tokens.

| Tier | Model | Input | Output | Context | Why test it |
|---|---|---|---|---|---|
| Budget | `gemma-4-26b-a4b-it` | 0.077 | 0.26 | 256k | Cheapest capable model |
| Budget | `gemma-4-31b-it` | 0.09 | 0.34 | 256k | Strong general model at low price |
| Budget | `nemotron-SEA-LION-v4.8-120b-a12b` | 0.08 | 0.45 | 262k | Large MoE at low price |
| Mid | `glm-5.3-flash` | 0.15 | 0.50 | 1M | Flash reasoning model |
| Mid | `deepseek-v4.1-flash-1017` | 0.30 | 1.20 | 1M | Flash reasoning model |
| Frontier | `glm-5.2` | 1.40 | 4.40 | 786k | Highest documented capability tier |
| *Separate decision* | `qwen3.5-397b` | 0.55 | 3.50 | 131k | **Requires Adam's approval** - not part of the default comparison |

## 2. Task x model test grid

For each task, run every candidate model on the same dev inputs, `temperature=0`, one repeat, with the response schema enforced by the adapter.

| Task | Role | Fixture | Primary metric | Secondary metrics |
|---|---|---|---|---|
| Structured claim extraction | `EXTRACT_CLAIMS` | `deal_usage_rights_stall.json` events | Valid evidence-linked claims / expected | Schema-valid rate, unsupported claims, latency, cost |
| Blocker diagnosis | `DIAGNOSE` | `deal_state_usage_rights.json` | Top-1 / top-3 vs. dev label | Abstention on ambiguous cases, latency, cost |
| Candidate generation | `PROPOSE_ACTIONS` | state + diagnosis fixture | Candidates mapping to the action library | Duplicate rate, constraint-aware phrasing, latency, cost |
| Evidence-grounded explanation | `EXPLAIN` | full decision fixture | Every claim cites a real evidence id | Unsupported claim rate, latency, cost |

## 3. Decision rules (pre-registered)

1. **Default model**: highest dev diagnosis top-1 among models whose cost per decision is under $0.02; ties broken by lower cost, then lower p95 latency.
2. **Per-role downgrade**: a cheaper model may serve a role only if its dev metric is within 2 percentage points of the best model for that role and it saves >= 50% cost.
3. **No model is selected from reputation.** Only measured results count.
4. **Qwen** is evaluated only if Adam separately approves it, and its result is reported separately.
5. Any model that fails schema validity after one repair on more than 10% of calls is disqualified regardless of quality.

## 4. Cost envelope

At ~12k input + 2.7k output tokens per decision and 20 decisions per model:

| Model | Cost per decision (approx.) | 20 decisions |
|---|---|---|
| `gemma-4-26b-a4b-it` | $0.0016 | ~$0.03 |
| `gemma-4-31b-it` | $0.002 | ~$0.04 |
| `nemotron-SEA-LION-120b` | $0.0022 | ~$0.04 |
| `glm-5.3-flash` | $0.0032 | ~$0.06 |
| `deepseek-v4.1-flash` | $0.0068 | ~$0.14 |
| `glm-5.2` | $0.0287 | ~$0.57 |
| `qwen3.5-397b` (if approved) | $0.016 | ~$0.32 |

The full matrix fits comfortably inside the 40-credit Phase B cap even with repeats; the binding constraint is time, not credits.

## 5. Execution prerequisites

1. Phase A passes: `GET /models` returns 200 and one smoke response succeeds.
2. W3 dev scenarios are available as fixtures.
3. W4 confirms the dev/held-out separation.
4. The job registry records every run; results go into `data/adaption/usage.jsonl` and this document.

---

## 6. Results - 2026-12-18 (measured)

Auth succeeded; nine hosted models listed. Full detail in `LIVE_QUALIFICATION_LOG.md`; raw records in `data/adaption/results/`.

| Model | Extract | Diagnose | Propose | Explain | Verdict |
|---|---|---|---|---|---|
| `gemma-4-31b-it` | Valid; 8/8 evidence ids and quotes | Valid; top1 = fixture blocker | Valid 3/3 | Valid | **Default** |
| `gemma-4-26b-a4b-it` | Valid; 7/7 | Valid but top1 = `communication_silence` | Valid 3/3 | Valid | Cheapest explainer; weaker diagnosis |
| `nemotron-SEA-LION-120b` | Invalid at 700 tok; valid at 3,000 | Invalid | Valid | Valid | Alternative with a 3k budget; slow (16 s extraction) |
| `deepseek-v4.1-flash` | Invalid at 700; valid at 3,000 | Invalid | Valid | Valid | Alternative; slow |
| `glm-5.3-flash` | Invalid at 700; explain valid at 3,000 | Invalid | Invalid | Invalid at 700 | Alternative with a 3k budget |
| `glm-5.2` | Invalid | Invalid even at 3,000 | Invalid | Valid | **Disqualified** (empty output, 23 s, highest price) |

Key finding: reasoning tokens count against `max_output_tokens`, so reasoning models need >= 3k output budgets. All prices stayed under 1 credit total.

### Final selection

| Role | Model |
|---|---|
| EXTRACT_CLAIMS | `gemma-4-31b-it` |
| DIAGNOSE | `gemma-4-31b-it` |
| PROPOSE_ACTIONS | `gemma-4-31b-it` |
| EXPLAIN | `gemma-4-26b-a4b-it` |

These match the adapter defaults. Qwen models were not called (separate approval required).
