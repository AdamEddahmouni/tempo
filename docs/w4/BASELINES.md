# W4 Baseline Specifications

Two offline baselines and one integration point. All three implement the same
`EvaluationMethod` protocol (`backend/app/eval/methods.py`) and are scored by the same
metric code. None of them is the W5 API engine double.

## Baseline A - deterministic rules-only (`rules_only`)

Location: `backend/app/eval/rules.py`.

### What it does

1. Splits each visible event into sentences.
2. Scores every W0 blocker code with the documented keyword table in
   `backend/app/eval/signals.py`.
3. Adds a small recency bonus to the last event.
4. Chooses a status:
   - the strongest substantive code at or above the threshold `2.0` -> `diagnosed`;
   - otherwise a documented healthy-wait cue (`sla`, `will get back`, last message
     outbound, ...) -> `no_active_blocker`;
   - otherwise -> `insufficient_evidence`. Silence alone is never a root cause.
5. Keeps up to three blockers within 60% of the top score (multi-blocker support).
6. Ranks a documented action list per blocker, validates every candidate with the W4
   policy evaluator, and recommends the first non-blocked candidate. If every
   candidate is blocked it appends an internal escalation, which is always admissible.
7. Emits evidence as exact sentence quotes from the cited events.

### Capabilities

- Fully deterministic, no provider, no API key, zero reported cost.
- Multi-blocker output, exact-quote evidence, policy-checked candidates.
- Distinguishes proposed-candidate violations from final-recommendation violations.

### Limitations

- Lexical only: paraphrase, negation scope and numeric reasoning are weak.
- The keyword table is a heuristic authored by W4, not a trained model.
- The action mapping is coarse; it is a floor, not a product.
- Its scores say nothing about commercial outcomes.

### Rule provenance

Every cue and action mapping is in the repository (`signals.py`, `rules.py`) and is
reviewable. Nothing is hidden or learned from truth.

### Why this is not W5's engine double

The W5 double (`backend/app/services/double_engine.py` on `wp/w5-api`) implements the
W0 `DealIntelligenceEngine` protocol for the API product: state reconstruction,
candidates, ranking, persistence. Baseline A is a minimal benchmark floor that only
produces a diagnosis, a ranked action list and an evidence set per stage. They serve
different purposes and are not interchangeable.

## Baseline B - single-prompt LLM (`llm_single_prompt`)

Location: `backend/app/eval/llm_baseline.py`, prompt version `w4_single_prompt_v1`.

### What it does

One W0 `LLMRequest` per stage, role `diagnose`, temperature 0, max 1200 tokens, with a
JSON schema for: status, primary blocker, blocker list, abstention, recommended and
alternative actions, evidence references, explanation and optional post-feedback
weights/version.

The prompt contains only the public stage input: deal bundle, policies, preference
weights/version and (feedback stage only) manager feedback. It explicitly treats event
text as untrusted data.

### Normalization and failure handling

| Provider behavior | Recorded outcome |
|---|---|
| valid JSON object with required fields | normalized prediction |
| unknown blocker/action string | dropped, logged in `normalization_issues` |
| primary not in blocker list | inserted, logged |
| abstained with blockers | blockers cleared, logged |
| missing status | `invalid_status:missing`, abstention |
| missing required fields | `invalid_payload:missing_required_fields` |
| empty text | `empty_response` |
| non-JSON text | `invalid_json` |
| JSON not an object | `invalid_json_type` |
| `provider.available == False` | `provider_unavailable`, cost unknown |
| `LLMError` | `llm_error:...`, cost unknown |
| unexpected provider exception | `llm_unexpected_error:<Type>` |
| timeout (runner bound) | `timeout`, timed-out abstention |

Every failure is stored, counted and kept in the denominator. None is silently dropped.

### Offline verification

Tests use the deterministic `MockLLMClient` and scripted offline doubles for the valid,
malformed, empty, unavailable, error, retry and timeout paths. **No paid live inference
was executed.** No Qwen model is used anywhere.

## Candidate C - Tempo adaptive engine integration point (`adaptive_engine`)

Location: `backend/app/eval/engine_adapter.py`. W4 does **not** implement a second
engine.

The integrated engine is consumed through one narrow protocol:

```python
class TempoDriver(Protocol):
    def descriptor(self) -> MethodDescriptor: ...
    def decide_case(self, case: MethodCaseInput) -> EngineCaseOutcome: ...
```

`MethodCaseInput` is the ordered list of public stage inputs for one case.
`EngineCaseOutcome` returns one `EngineStageOutcome` per stage, carrying an optional
W0 `Decision`, `DecisionDiff`, `PreferenceSnapshot`, error, latency, cost and retry
count. The adapter maps them into the shared prediction record.

Until the integrated checkpoint exists, tests inject a fake driver. The detailed W8
requirements are in [`W8_INTEGRATION_HANDOFF.md`](W8_INTEGRATION_HANDOFF.md).

The engine is evaluated under exactly the same inputs, stage slicing and metric code
as the baselines. No method gets privileged context.

## Baseline fairness (protocol v2)

The pre-registered baseline stays as the **historical comparator**. It is not replaced,
and its v1 numbers are still computed.

Documented limitations of Baseline A:

- Lexical keyword counting only: no numeric comparison of offers against floors or
  budgets, no use of `stated_preferences`, no speaker authority, no negation scope.
- It never uses updated preference weights to re-rank candidates, so it cannot show
  preference adaptation even when the weights change.
- Its action mapping is coarse; the "floor" it provides is a reproducibility floor, not
  a competitive model.

What the baseline is **not**:

- It is not an LLM baseline. `llm_single_prompt` is a separate method, and **no live
  single-prompt LLM comparison has been run** (the mock provider only exercises the
  error path).
- It is not W5's engine double.

Fairness guarantees:

- Every method receives the identical `StageInput` (same sliced bundle, policies,
  preference state and feedback); leakage tests assert it.
- Any stronger rules baseline must be registered under a new method name and reported
  beside the old one - never substituted silently. None is implemented in this
  remediation; v2 records the requirement in `protocol_v2.json`.

Baseline results measure the baseline, not the product.
