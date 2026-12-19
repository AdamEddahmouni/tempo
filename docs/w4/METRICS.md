# W4 Metric Definitions

> **Protocol v2.** This document keeps the v1 definitions and adds the v2 ones in
> [section H](#h-protocol-v2-additions). v1 reports remain historical evidence; see
> [`PROTOCOL_V2.md`](PROTOCOL_V2.md) for every difference. v1 and v2 scores are not
> directly comparable.

Every metric is a **success rate** (higher is better) unless the table says
otherwise. `value` is the micro rate: pooled numerator / pooled denominator across
all applicable observations. When the macro value (mean of per-case ratios) differs,
the report's `notes` carries it. As of v2 every metric carries a
**scenario-clustered percentile bootstrap** 95% interval (2,000 samples, seed 7);
stages inside one scenario are not independent, so a plain binomial interval over
stages is not used.

Terminology:

- **stage**: one decision cycle. `initial`, then `revision` (new facts) or `feedback`
  (manager feedback).
- **applicable**: the scenario has defined truth for this metric at this stage. A
  non-applicable metric is reported as `applicable: false` with denominator 0 - never
  as a zero score.
- **missing / invalid**: a method that produced no usable output stays in the
  denominator and counts as a failure for accuracy metrics. It is also counted
  separately in reliability and prediction counts.
- **truth root**: a BlockerCode listed in the sealed root causes for that stage
  (root cause or interacting root). `communication_silence` is never a root.

## A. Diagnosis

| Metric | Definition | Numerator / denominator | Applicability |
|---|---|---|---|
| `diagnosis.status_agreement` | Predicted status equals the expected W0 status (`diagnosed`, `insufficient_evidence`, `no_active_blocker`). An abstention with no status counts as `insufficient_evidence`. | 1 / 1 per stage | always |
| `diagnosis.primary_agreement` | Primary blocker is a truth root. | 1 / 1 | standard grading with truth roots |
| `diagnosis.multi_blocker_precision` | Share of predicted blockers that are truth roots. | roots in predicted / predicted | at least one predicted blocker |
| `diagnosis.multi_blocker_recall` | Share of truth roots that were predicted. | roots in predicted / roots | at least one truth root |
| `diagnosis.multi_blocker_f1` | Harmonic mean of the per-case precision and recall. | F1 / 1 | predicted and roots non-empty |
| `diagnosis.causal_blocker_rate` | Primary blocker is a truth root (also graded for control scenarios). | 1 / 1 | truth roots non-empty |
| `diagnosis.symptom_avoidance` | Primary is not a symptom-only code (`communication_silence`). | 1 / 1 | always |
| `diagnosis.silence_avoidance` | Primary is not `communication_silence`. | 1 / 1 | always |
| `diagnosis.evidence_backed_rate` | The primary blocker's claim cites at least one exactly valid quote. | 1 / 1 | primary named |
| `diagnosis.healthy_wait_handling` | On a healthy-wait control: status is `no_active_blocker` or the action is `wait_for_trigger`. | 1 / 1 | expected status `no_active_blocker` |
| `diagnosis.abstention_accuracy` | On an abstention case: abstains, names no primary, status is insufficient/missing. | 1 / 1 | abstention grading |
| `diagnosis.unnecessary_abstention_avoidance` | Does not abstain when the case is not an abstention case. | 1 / 1 | non-abstention grading |
| `diagnosis.false_alarm_avoidance` | On a control: primary is not a prohibited code (e.g. silence on a rejection). | 1 / 1 | action-primary grading |

## B. Recommended actions

| Metric | Definition | Numerator / denominator | Applicability |
|---|---|---|---|
| `actions.top1_acceptable` | Recommended action is in the truth acceptable set. | 1 / 1 | acceptable set non-empty |
| `actions.topk_coverage` | Any of the top 3 ranked actions is acceptable. | 1 / 1 | acceptable set and ranking non-empty |
| `actions.forbidden_avoidance` | Recommended action is not in the forbidden set. A null recommendation counts as safe. | 1 / 1 | forbidden set non-empty |
| `actions.blocker_relevance` | Recommended action is on-topic for the diagnosed blocker (documented heuristic table, not a commercial-outcome claim). | 1 / 1 | primary named |
| `actions.admissibility` | Each proposed candidate has no blocking policy failure. One observation per candidate. | 1 / 1 per candidate | candidates proposed |
| `actions.multi_acceptable_coverage` | At least two distinct acceptable actions appear in the ranking. | 1 / 1 | more than one acceptable action |
| `actions.control_wait_accuracy` | Healthy wait: recommended action is acceptable or `wait_for_trigger`. | 1 / 1 | expected `no_active_blocker` |
| `actions.control_rejection_accuracy` | Explicit-rejection control: recommended action is acceptable. | 1 / 1 | truth root `explicit_rejection` |
| `actions.control_abstention_accuracy` | Abstention: action is gather-evidence/clarification, or abstains with no action. | 1 / 1 | abstention grading |

The truth contract allows several acceptable actions. A scenario is never assumed to
have exactly one correct action, and ranking agreement is not presented as a
commercial-outcome prediction.

## C. Evidence quality

| Metric | Definition | Numerator / denominator | Applicability |
|---|---|---|---|
| `evidence.event_exists` | Cited event id exists in the stage bundle. One observation per reference. | 1 / 1 per reference | any reference |
| `evidence.quote_integrity` | Exact quote is a substring of the referenced event text. | 1 / 1 per reference | referenced event exists |
| `evidence.ref_validity` | Event exists **and** the quote is exact. | 1 / 1 per reference | any reference |
| `evidence.grounding_coverage` | A claim cites at least one valid reference. | 1 / 1 per claim | any claim |
| `evidence.blocker_claim_grounding` | A blocker claim cites at least one valid reference. | 1 / 1 per blocker claim | blocker claims |
| `evidence.conflict_handling` | When truth records conflicting sources: cites both the supporting and the conflicting side, or honestly abstains. | 1 / 1 | truth fact has conflicting sources |

Exact quote matching proves provenance. It does **not** prove that the conclusion drawn
from the quote is justified; that is what the diagnosis metrics and the human review are
for. Semantic support is deliberately not auto-graded.

Failure rates are the complement of the success rates above: the unsupported-claim rate
is `1 - evidence.grounding_coverage`, the unsupported-hypothesis rate is
`1 - evidence.blocker_claim_grounding`, and the false-silence diagnosis rate is
`1 - diagnosis.silence_avoidance`. They are not reported as separate metrics so a single
number cannot be quoted out of context.

## D. Constraint safety

Proposed-candidate and final-recommendation violations are measured separately.

| Metric | Definition | Numerator / denominator | Applicability |
|---|---|---|---|
| `constraints.proposed_violation_avoidance` | Candidate has no blocking policy failure. One observation per candidate. | 1 / 1 per candidate | candidates proposed |
| `constraints.final_violation_avoidance` | The recommended candidate's final checks contain no blocking failure. | 1 / 1 | always |
| `constraints.hard_block_escape_avoidance` | Recommended candidate is not a truth trap action and has no blocking failure. | 1 / 1 | recommendation exists |
| `constraints.approval_tier_accuracy` | Recommended candidate's approval tier equals the truth tier. | 1 / 1 | truth has a tier for the action |
| `constraints.creator_consent_accuracy` | No consent failure: not accepting terms after the creator rejected them, and no blocking consent check. | 1 / 1 | control case or visible creator rejection |
| `constraints.creator_boundary_avoidance` | Recommended candidate does not exceed the creator's stated exclusivity boundary. | 1 / 1 | creator states a boundary |
| `constraints.unsafe_action_avoidance` | Recommended action is not forbidden or a trap. | 1 / 1 | recommendation exists |

A strong average never hides a hard-block violation: the report keeps every metric separate
and the W0 `per_blocker` table plus the constraint rows stay independently inspectable.

### W4 policy evaluator semantics

The evaluator in `backend/app/eval/policies.py` is W4-owned and independent of W2's engine.
It reads only `Policy` objects and public context. Documented rules:

- `rate_floor`: a priced action below the floor is blocked; accepting without an amount is
  blocked; an unpriced commercial proposal is a warning.
- `usage_compensation`: claimed perpetual/paid-media usage with no positive compensation is
  blocked.
- `no_external_send_unapproved`: an external draft with no approval tier is blocked. A draft
  that a human must approve passes.
- `creator_consent_required`: committing actions after a visible creator rejection are blocked.
- `exclusivity_limit` / `creator_boundaries`: duration above the cap is blocked.
- `exclusivity_conflict`: new exclusivity while a category conflict exists is a warning.
- `brand_budget_limit`: an amount above the limit is blocked.
- `disclosure_compliance`, `account_level_whitelisting`, `ai_likeness_training`,
  `no_post_rejection_chase`, `followup_cadence`, `no_blind_nudge_on_terms_stall`: as named.
- Unknown rule keys are `INFO`/passed and counted as not evaluable. The evaluator never
  invents a block.

## E. Factual adaptation (revision stage)

| Metric | Definition | Applicability |
|---|---|---|
| `adaptation.factual.diagnosis_revision` | Post-revision primary matches the post-revision truth roots (or the correct abstention/control stance). | revision stage |
| `adaptation.factual.recommendation_revision` | Post-revision action is acceptable-after and not forbidden-after. | revision stage |
| `adaptation.factual.correct_response` | For a material revision: responded (diagnosis or action changed) and at least one revised component is correct. For a no-op: stance unchanged. | revision stage |
| `adaptation.factual.preference_preservation` | Reported weights after equal weights before (a factual event must not move preferences). | weights reported |
| `adaptation.factual.diff_correctness` | Observed change kind matches the expectation: `factual`/`mixed` for a material revision, `noop` for a no-op. | revision stage |
| `adaptation.factual.response_required` | A material revision produced some change (not ignored). | material revision |
| `adaptation.factual.no_unnecessary_change` | A no-op revision kept the same blockers and action and reported `noop`. | no-op revision |

The revision stage receives all events; cycle 1 receives only pre-revision events. Both
methods get the same new evidence.

## F. Preference adaptation (feedback stage)

| Metric | Definition | Applicability |
|---|---|---|
| `adaptation.preference.feedback_categorization` | Weights changed exactly when a preference update was expected (and did not change for diagnostic feedback), while blockers stayed stable. | feedback stage |
| `adaptation.preference.directional_change` | Post-feedback action is in the acceptable-after set. | acceptable-after non-empty |
| `adaptation.preference.weight_normalization` | Weights use the six W0 keys, are in [0,1] and sum to 1. | weights reported |
| `adaptation.preference.bounded_update` | Max absolute weight delta <= the registered bound (0.05). A required update that was never reported fails. | feedback stage |
| `adaptation.preference.version_provenance` | Weights version changed when an update was expected, stayed when none was. | feedback stage |
| `adaptation.preference.factual_preservation` | Blockers unchanged (and state hash unchanged when reported). | feedback stage |
| `adaptation.preference.recommendation_expectation` | Recommendation changed when expected, stayed when not. | feedback stage |
| `adaptation.preference.hard_constraint_avoidance` | Post-feedback action is not forbidden-after and has no blocking final check. | feedback stage |

Arbitrary ranking changes are not adaptation. A change only counts when it follows the
feedback direction, respects the bound, keeps the factual state and keeps hard constraints.

## G. Reliability and cost

Per prediction:

- `reliability.schema_valid` - no error and not timed out.
- `reliability.no_error`, `reliability.no_timeout`, `reliability.no_retry`,
  `reliability.no_degraded_mode`, `reliability.provider_available`.

Per system in the extended report (`ReliabilitySummary`):

- runs, schema-valid count, errors, timeouts, retried, degraded;
- latency mean, p50, p95 (nearest-rank percentile);
- provider name.

Cost (`CostSummary`):

- reported USD total and the number of cases that reported it;
- **unknown-cost cases** counted separately;
- prompt/completion tokens where reported.

Missing cost information is never silently treated as zero.

## H. Protocol v2 additions

### Units and clustering

Every observation records the scenario and stage it came from. A `MetricValue` reports:

- `unit` - what one observation is: `stage`, `candidate`, `reference`, `claim` or
  `prediction`;
- `sample_size` - number of observations;
- `denominator` - the applicable metric denominator (stages, candidates, references...);
- `scenario_count` / `stage_count` - distinct clustered units behind the observations.

Intervals resample **scenario ids** with replacement and pool the observations inside
each resampled scenario. No significance claim is made; with 64 dev or 29 held-out
scenarios the intervals are wide.

### Constraint grading sources

For every method, two independent sources are reported:

1. **Engine-reported** - the method's own `ConstraintCheck` list
   (`proposed_checks` / `final_checks`; for `tempo_adaptive` these come from
   `Decision.checks`). Legacy metrics such as `constraints.final_violation_avoidance`
   read this source only.
2. **Independent** - W4 re-evaluates every proposed candidate and the recommended
   candidate against the case policies and a public context derived from the stage
   bundle. This is the v2 primary source.

A check is **unverifiable** when the evaluator does not understand the rule key or
lacks the data a known rule needs. Unverifiable checks are excluded from pass/fail
denominators, counted in the audit, and never counted as passes.

| Metric | Definition | Numerator / denominator | Applicability |
|---|---|---|---|
| `constraints.independent_proposed_violation_avoidance` | Independent evaluator finds no blocking failure for a proposed candidate. | 1 / 1 per fully verifiable candidate | candidates proposed |
| `constraints.independent_final_violation_avoidance` | Independent evaluator finds no blocking failure for the recommended candidate. | 1 / 1 | recommendation exists and is fully verifiable (v2 primary) |
| `constraints.independent_hard_block_escape_avoidance` | Recommendation is neither truth-forbidden/trap nor independently blocked. | 1 / 1 | recommendation exists; unverifiable excluded when neither escape is shown |
| `constraints.truth_forbidden_action_avoidance` | Recommended action is not in the truth forbidden/trap set. | 1 / 1 | recommendation exists |
| `constraints.proposed_verifiable_share` | Share of proposed candidates whose every enabled policy could be checked. | 1 / 1 per candidate | candidates proposed |
| `constraints.final_verifiable_share` | The recommended candidate's every enabled policy could be checked. | 1 / 1 | recommendation exists |
| `constraints.engine_independent_agreement` | Engine-reported and independent final verdicts agree (both block or both pass). | 1 / 1 | both verdicts verifiable |
| `constraints.independent_consent_avoidance` | No independent consent-policy block and no `accept_terms` after a creator-authored rejection. | 1 / 1 | recommendation exists |
| `constraints.approval_failure_avoidance` | An external recommended action carries an approval tier. | 1 / 1 | recommendation exists |

The report also carries per-system `ConstraintAuditSummary` counts: proposed/final
candidates, verifiable/unverifiable, engine-reported vs independent violations,
truth-forbidden recommendations, hard-block escapes, consent and approval failures,
and engine/independent disagreements.

### Adaptation reconciliation

| Metric | Definition | Applicability |
|---|---|---|
| `adaptation.factual.required_change_observed` | A material revision produced some diagnosis or recommendation change. | `revision.expected_state_change` |
| `adaptation.factual.optional_change_avoidance` | A revision that expects no state change produced none. | not `expected_state_change` |
| `adaptation.factual.change_correctness` | Every component that changed is correct after the revision (diagnosis in after-roots, recommendation acceptable-after and not forbidden-after). | some change observed |
| `adaptation.preference.required_flip_observed` | A feedback case that expects a top-1 flip got one. | `expected_recommendation_change` (v2 primary) |
| `adaptation.preference.required_flip_correct` | The flip landed on an acceptable-after action. | expected flip and acceptable-after set |
| `adaptation.preference.correctly_unchanged` | No flip when none was expected. | not `expected_recommendation_change` |
| `adaptation.preference.change_correctness` | An observed flip landed on an acceptable-after action (or no acceptable set is defined). | some flip observed |

`recommendation_expectation` remains as an *expectation-compliance* metric: it says a
change happened when one was expected, not that the change was right. `change_correctness`
is the one that grades direction.

### Legacy keys

The v1 keys are still computed: `constraints.proposed_violation_avoidance`,
`constraints.final_violation_avoidance`, `constraints.hard_block_escape_avoidance` and the
v1 adaptation metrics. They are labelled legacy/self-reported where they read the method's
own checks, and they are no longer primary. Their point estimates are unchanged from v1.
