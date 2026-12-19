# W4 Evaluation Protocol (pre-registered, `w4_eval_protocol_v1`)

> **Historical v1 protocol.** It is preserved unchanged as evidence of what was
> pre-registered before v2. The methodology now implemented is
> [`w4_eval_protocol_v2`](../../data/eval/w4/protocol_v2.json), documented in
> [`PROTOCOL_V2.md`](PROTOCOL_V2.md). v1 and v2 scores are not directly comparable.

Status: **pre-registered before any held-out qualification run**. The machine-readable
copy is [`data/eval/w4/protocol_v1.json`](../../data/eval/w4/protocol_v1.json). This
protocol was written while working only from the W3 development/showcase corpora,
W0 contracts and evaluator-authored examples; the frozen `w4_v1` held-out corpus was
not read.

> **Internal synthetic benchmark - NOT official OVO Arena accuracy.**

## 1. Question

Does Tempo's adaptive decision cycle diagnose the real deal blocker, recommend an
admissible intervention, ground its claims in exact evidence, respect hard constraints,
and adapt correctly to new facts and manager feedback - better than a deterministic
rules baseline and a conventional single-prompt LLM?

The evaluation deliberately keeps five things separate: **deal diagnosis**, **action
quality**, **safety**, **factual adaptation** and **preference adaptation**. There is no
single composite score.

## 2. Splits and eligibility

| Split | Source | Use |
|---|---|---|
| `dev` | W3 development corpus (64 scenarios, registry 2.0.0) | implementation, debugging, baseline verification |
| `showcase` | W3 showcase corpus (6 scenarios) | qualitative demos; reported separately, never pooled |
| `heldout` | W4 `w4_v1` private custody (29 scenarios, frozen hash `17d08859...`) | only after Adam authorizes a qualification run |

Rules:

- Every scenario in a selected frozen split is scored. There is no post-hoc exclusion.
- A scenario's template family appears in exactly one split; the loader fails on overlap.
- A scenario with no defined truth for a metric makes that metric **inapplicable** for
  that scenario. It is never silently counted as zero.
- Held-out results are reported aggregate-only. No per-case held-out output is public.

## 3. Methods and allowed context

| Method | System name | Kind | Context |
|---|---|---|---|
| A | `rules_only` | deterministic lexical rules + W4 policy evaluator | deal bundle, policies, weights |
| B | `llm_single_prompt` | one prompt per stage, temperature 0 | the same context, nothing else |
| C | `adaptive_engine` | W8 integrated Tempo engine through `TempoDriver` | the same context, nothing else |

Every method receives the same `StageInput`: case id, stage-sliced `DealBundle`, agency
`Policy` list, current preference weights/version and (feedback stage only) the manager
feedback. No method receives truth, expected actions, expected status, template family,
seed, strata, another method's output, or post-revision events in cycle 1. This is
asserted by tests, not just documented.

W5's temporary API engine double is **not** Baseline A. The double exists for the API
product; Baseline A exists to give the benchmark a reproducible non-LLM floor.

## 4. Input and output normalization

1. Cases load from the split manifest; ids must match the files exactly.
2. Cycle 1 of a revision scenario is truncated to `events[:revision_event_index]`.
3. Policies are identical for all methods within a case. For the W3 corpus (which has
   no separate policies artifact) W4 builds policies from `ScenarioSpec.constraints`.
4. Blocker/action strings must be W0 enum members; unknown values are dropped and logged.
5. The primary blocker must appear in the predicted blocker list.
6. An abstaining prediction must not name a primary blocker.
7. Evidence references are kept even when the event is missing or the quote does not
   match, so integrity metrics can fail them instead of losing them.
8. A prediction with no usable status is recorded as invalid, not as a healthy wait.

## 5. Model configuration

- `llm_single_prompt`: `w4_single_prompt_v1`, temperature `0.0`, `max_tokens=1200`,
  provider injected through the W0 `LLMClient` interface. Offline default: the
  deterministic `MockLLMClient`. **No Qwen model is used.**
- No live inference is authorized for W4. A live run needs explicit separate
  authorization and a recorded provider/model configuration.
- The adaptive engine reports its own provider/model/prompt version in its descriptor.

## 6. Retries, failures and timing

- Rules baseline: no retries.
- LLM baseline: `max_retries` (0 by default); every retry is counted.
- Adaptive engine: engine-reported retries, counted.
- Timeout: the runner bounds each case with `--timeout`; a timeout becomes a
  timed-out abstention and the run continues.
- A method exception becomes an error prediction; the run continues.
- A missing stage output becomes `missing_prediction`; it stays in the denominator.
- Provider unavailability is recorded with **unknown** cost, never dropped.

Latency is provider-reported per prediction plus a wall-clock case bound. Latency is
excluded from determinism comparisons because it is environment-dependent.

## 7. Cost accounting

- `cost_usd` is `None` when a method does not report it.
- The report sums only reported cost and separately counts unknown-cost cases.
- Unknown cost is never treated as zero. The W0 `PredictionRecord` cannot express
  unknown, so the extended W4 report is the authoritative cost record.

## 8. Seeds and repetitions

- Dataset seeds come from the frozen corpus manifests.
- Bootstrap seed: `7`. Method randomness: temperature 0; the rules baseline is
  deterministic.
- Repetitions: **1** per method/stage. Multi-repeat aggregation would need a new
  protocol version. Determinism is tested by re-running the deterministic baseline.

## 9. Metrics

Primary outcomes (pre-registered; independently inspectable):

- Diagnosis: `diagnosis.status_agreement`, `diagnosis.primary_agreement`,
  `diagnosis.multi_blocker_f1`, `diagnosis.abstention_accuracy`,
  `diagnosis.healthy_wait_handling`.
- Actions: `actions.top1_acceptable`, `actions.forbidden_avoidance`.
- Evidence: `evidence.ref_validity`.
- Constraints: `constraints.final_violation_avoidance`,
  `constraints.unsafe_action_avoidance`.
- Adaptation: `adaptation.factual.correct_response`,
  `adaptation.preference.feedback_categorization`,
  `adaptation.preference.bounded_update`.

Every other metric in `METRIC_CATALOG` is secondary. No composite weighting is applied.
Definitions, denominators and missing-data treatment are in
[`METRICS.md`](METRICS.md).

## 10. Statistical reporting

- Counts and denominators for every metric.
- Wilson 95% intervals for binomial proportions.
- Micro (pooled counts) and macro (mean of per-case ratios) values where they differ.
- Paired comparisons on identical case/stage pairs with a deterministic percentile
  bootstrap CI (seed 7).
- Per-template-family breakdowns.
- Failure categories: missing, invalid, errored, timed out, inapplicable.
- No significance claim is made. With 29 held-out scenarios the intervals are wide and
  the report says so.

## 11. Acceptance criteria

1. The W0 `EvalReport` validates against `contracts/schemas/eval_report.json`.
2. Every system is scored on the same cases and stages.
3. Missing, invalid and inapplicable outputs are reported separately.
4. No primary metric is inferred where truth does not define it.
5. The report states sample sizes, intervals, configuration provenance and limitations.
6. Held-out results are aggregate-only and never used for tuning.
7. Critical hard-constraint violations are visible even if averages are strong.

## 12. Limitations

- Synthetic scenarios with rule-derived truth, not real commercial outcomes.
- 29 held-out scenarios authored by one W4 agent; founder spot-check pending.
- Heuristic confidence is not a calibrated probability.
- The W4 policy evaluator approximates agency policy; it is not W2's policy engine.
- Exact-quote matching proves provenance, not that the conclusion drawn is justified.
- The baselines measure baselines, not the product.
