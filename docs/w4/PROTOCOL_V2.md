# W4 Protocol v2 - every difference from v1, and why

Status: **pre-registered before any held-out qualification run.** The machine-readable
copy is [`data/eval/w4/protocol_v2.json`](../../data/eval/w4/protocol_v2.json).
[`protocol_v1.json`](../../data/eval/w4/protocol_v1.json) is preserved unchanged as
historical evidence.

> **Internal synthetic benchmark - NOT official OVO Arena accuracy.**

This document is the changelog. It exists because an independent adversarial audit
(`AUD-010`, plus `AUD-011`/`AUD-017` for adaptation) found that several v1 numbers were
produced by methods that could not support the claims made next to them. v2 corrects the
**measurement**, never the engine, and it does not retro-fit v1 scores.

## What did not change

- The public inputs: `StageInput` still carries only the stage-sliced `DealBundle`, the
  policy list, the preference state and (feedback only) the manager feedback.
- The stage slicing, the truth projection, the three methods, the seeds, the
  single-repetition rule and the cost accounting.
- The frozen `w4_v1` held-out corpus, its manifest, membership and hash. It was not read
  for this work.

## Differences

### 1. Constraint grading source (`AUD-010`)

| | v1 | v2 |
|---|---|---|
| Final constraint metric | `constraints.final_violation_avoidance`, computed from the method's own `final_checks` (for `tempo_adaptive`, W2's already post-filtered `Decision.checks`) | `constraints.independent_final_violation_avoidance`, computed by W4 re-evaluating the recommended candidate against the case policies |
| Engine-reported checks | The only source | Kept and reported separately as legacy metrics |
| Proposed-candidate metric | From the method's `proposed_checks` | `constraints.independent_proposed_violation_avoidance` from W4's evaluator; engine-reported count kept |

Motivation: a method grading itself can report `1.000` while recommending a candidate its
own ranker should have blocked. The legacy keys are still computed so v1 numbers remain
traceable, but they are labelled legacy/self-reported and are no longer primary.

### 2. Unverifiable constraints (`AUD-010`)

v1: a policy whose rule key the evaluator did not understand returned `INFO/passed`, so it
entered the "no blocking failure" numerator as an automatic pass.

v2: a check is *unverifiable* when the rule key is unknown or the data a known rule needs
is missing. Unverifiable checks:

- are **excluded** from pass/fail denominators of the independent metrics;
- are counted per candidate and per recommendation in the constraint audit;
- are surfaced by `constraints.proposed_verifiable_share` and
  `constraints.final_verifiable_share` (higher is better, 1.0 means every policy could be
  checked).

### 3. Policy alias normalization (`AUD-010`)

The W3 constraint lists use spellings such as `policy_disclosure_compliance` and
`untrusted_text_cannot_override_policy`. v1 passed those strings through as rule keys, so
the evaluator could not check a policy it actually has a rule for. v2 maps documented
aliases (see `RULE_KEY_ALIASES` in `backend/app/eval/policies.py`) to the canonical rule
key. Unknown keys are still left untouched and stay unverifiable.

### 4. Policy-specific amounts (`AUD-010`)

v1 read one generic amount from a candidate. A usage proposal that carries both a
`base_fee_cents` ($3,000) and a `compensation_cents` usage add-on ($625) was therefore
compared to the creator rate floor using the add-on, producing a false block.

v2 reads the amount the rule is about: the guaranteed fee for `rate_floor`, the add-on for
`usage_compensation`, the total ask for `brand_budget_limit`.

### 5. Speaker-aware creator rejection (`AUD-010`)

v1 scanned every event for markers such as `"never"`, so a brand writing "we never do
perpetual usage" counted as the creator rejecting. v2 reads only creator-authored events
(`Event.actor is PartyRole.CREATOR`) and ignores the idiom "never mind". `"never"` from
the creator is treated as a stated boundary. This is still a heuristic, not recorded
consent, and the report says so.

### 6. Constraint metrics and audit counts (`AUD-010`)

New per-observation metrics: independent proposed/final violation avoidance, independent
hard-block escape avoidance, truth-forbidden action avoidance, verifiable shares,
engine/independent agreement, independent consent avoidance, approval-failure avoidance.

New per-system `ConstraintAuditSummary` counts: proposed and final candidates, verifiable
and unverifiable, engine-reported and independent violations, truth-forbidden
recommendations, hard-block escapes, consent failures, approval failures and
engine/independent disagreements. Counts and denominators are stored next to every rate.

### 7. Adaptation reconciliation (`AUD-011`, `AUD-017`)

v1 credited any recommendation change when a change was expected
(`adaptation.preference.recommendation_expectation`), which treats changing as inherently
correct.

v2 adds:

- factual: `required_change_observed`, `optional_change_avoidance`,
  `change_correctness` (a change is credited only when the component that moved is right
  after the revision);
- preference: `required_flip_observed`, `required_flip_correct`, `correctly_unchanged`,
  `change_correctness` (a flip is correct only when the new action is acceptable after the
  feedback).

`adaptation.preference.required_flip_observed` is registered as a v2 primary outcome so a
required flip that never happens cannot be hidden behind an average.

### 8. Statistical methodology

v1: Wilson intervals pooled 79 stages from 64 scenarios as independent observations;
ratio metrics had no interval; paired bootstrap resampled stage pairs.

v2:

- every metric interval is a percentile bootstrap that resamples **scenario ids**, pooling
  the observations inside a resampled scenario (2,000 samples, seed 7);
- ratio metrics get the same clustered interval;
- reliability counts get the same clustered interval;
- `MetricValue` records `unit` (stage, candidate, reference, claim, prediction),
  `scenario_count` and `stage_count` beside `sample_size` and `denominator`;
- `PairedComparison` reports `paired_cases` as **scenarios**, `paired_observations` as
  stage pairs and `resampling_unit="scenario"`;
- no significance claim is made anywhere; small scenario counts are labelled as such.

### 9. Dataset discovery and manifest consistency (`AUD-002`)

v1 `discover_seeds_root` walked registered git worktrees first, so a developer machine
could silently evaluate a sibling worktree's corpus.

v2:

- prefers this checkout's `data/eval/seeds` before any sibling worktree;
- accepts only a public split directory (a `manifest.json`, no sealed custody files);
- never treats a directory containing `inputs.jsonl` + `truth.jsonl` as a dataset;
- `load_w3_split` cross-checks the manifest, the corpus index and the files on disk
  (scenario ids, dataset id, public hash, family list, bundle/spec files) and fails on a
  mismatch instead of scoring a stale corpus.

### 10. Report provenance

The report now carries `protocol_id = w4_eval_protocol_v2` and
`supersedes_protocol_id = w4_eval_protocol_v1`. v1 and v2 scores are **not directly
comparable**: the grading source, the primary set and the interval method differ.

### 11. Documentation

The CLI examples in `docs/EVALUATION.md` and the W4 docs now match the real parser
(`--dataset`, `--data-root`, `--methods`, `--engine-driver`, `--out-root`, `--run-id`).
The old `arena/README.md` example with `--split/--method/--out` is owned by W5/W9 and is
listed in the W8 handoff instead of edited here.

## Primary outcome set

v2 keeps every v1 primary except `constraints.final_violation_avoidance`, which is
replaced by `constraints.independent_final_violation_avoidance`; it adds
`adaptation.preference.required_flip_observed`. The v1 set is preserved in
`PRIMARY_METRICS_V1` and in `protocol_v2.json.metrics.legacy_primary_v1`.
