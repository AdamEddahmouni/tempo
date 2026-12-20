# Tempo W4 Fresh-Blind Qualification Report

**Record type:** Sanitized public qualification report (separate derived record)
**Run:** `w4fb_qual_a00af81` | **Date:** 2026-12-19
**Corpus:** `adi_heldout_w4_fresh_blind_v1` (20 synthetic scenarios, `test` split)
**Protocol:** `w4_fresh_blind_protocol_v1`
**Candidate:** `a00af815890c2aca8d3ea136ad815e4c9b0d0e04`
**Verdict:** **NOT QUALIFIED** (`not_qualified`)

> Internal synthetic benchmark - NOT official OVO Arena accuracy.

## 0. Preservation statement

This report is a new, separate record. It does not replace, amend, re-score or
reinterpret the original qualification, its predictions, its protocol, its
corpus or its `not_qualified` verdict. The original artifacts remain
authoritative at the hashes in section 1. The protocol and public manifest
hashes were recomputed after this report was written and match their frozen
values; no original file was edited. No case identifier, family identifier,
case text, truth label, example or case-level prediction is reproduced here.

## 1. Owner authorization, candidate and run identity

### 1.1 Recorded authorization

Two authorization statements are recorded in run metadata:

1. `Owner session approval 2026-12-19: controller-only schedule read for the
   deterministic fresh-blind qualification run.` (controller schedule,
   prediction freeze and aggregate provenance)
2. `Owner-approved W4 qualification run; truth after prediction freeze.`
   (truth-access record)

**Authorization-id gap (preserved, not repaired).** No `authorization_id` was
issued or recorded. The frozen protocol's authorization block and the freeze
record still read `PENDING` / null for `authorization_id`,
`candidate_checkpoint` and the W11-R2 checkpoint. They are preserved
unchanged. The candidate SHA is recorded in run artifacts but not in those
frozen records. Resolving this is an owner decision and a prospective protocol
correction, not a retrospective edit.

### 1.2 Identity

| Field | Value |
|---|---|
| Candidate checkpoint | `a00af815890c2aca8d3ea136ad815e4c9b0d0e04` |
| Engine checkpoint | `0eb00937a992c4dcd97cad5dea2ed2bcb4da2f85` |
| Documentation / evaluation checkout | `05cc088facf6217af5ddd6283c1c1919dfdc3032` |
| Run id | `w4fb_qual_a00af81` |
| Run created | `2026-12-19T22:27:32.354187Z` |
| Prediction freeze created | `2026-12-19T22:27:32.931983+00:00` |
| Truth accessed | `2026-12-19T22:31:00.100077+00:00` (after freeze) |
| Aggregate generated | `2026-12-19T22:31:01.585781+00:00` |
| Inference mode | `rules_only` |
| Paid inference | `none` (provider not constructed) |
| Platform / Python | `win32` / `3.10.11` |
| Scenarios / stages per method | 20 / 23 (20 initial, 2 revision, 1 feedback) |
| Methods | `adaptive_engine` (candidate), `rules_only` (baseline) |

All 23 candidate stages were recorded as `degraded` with reason
`llm_disabled_by_options: deterministic rules-only cycle`. This reflects
rules-only operation, not a runtime fault: 0 errored, 0 timed out, 0 retried,
23/23 schema-valid.

### 1.3 Pinned hashes

| Artifact | SHA-256 |
|---|---|
| Dataset (`inputs.jsonl` + `truth.jsonl`) | `7c3963a1af79e6bc927781fd5d5bb865a0af2879c12753b8680f2943bfd16530` |
| Public manifest | `8be7a338e9db23da25aa84d2e8e4dd9982f6d24f15bee3b699f83eb3fe15e100` |
| Protocol | `434d5abb50b8e94188ac7ac5ce5e3399af9cfff3739222bc6916e13fe9be639d` |
| Prediction freeze | `2da316b320a0cf93570e5c9e430c4f86abe5030c9835db4ff002decf67fd690d` |
| Predictions | `3f276c22ca525e5d7fd800053dfa351cf63df0be112b9119209958e04d74288b` |
| Rich predictions | `7ef053f964d89a7702b36167fee02912a3924994a123281cee0264c564c3ac5c` |
| Stage plans | `ef3de3f919fd15cf26252041947c96938295f5fe53417c73832ce9a34967a2a2` |
| Controller schedule | `8917f7bd82ae44e859a9a41bf7a20fa69bd425122e05297fd05401ee932a7702` |
| Aggregate record | `735eb326597f6d1e64cef8a887a917e907edc05793bdc9c34e4b28a580ba5517` |
| Aggregate summary | `a07ed49ffc5b382812ef79ca79fd85e0ed65009098387c8d8a5ed0358cafb0d8` |
| Report (Markdown) | `9123cbbdb59402e1e10f48fb09ca8691f5a724f302518baae87a8e4a3a9a5094` |
| Report (JSON) | `944151668b0b53416265d6f28afaaa5cffb500c6f8c46c13857ef5899f712faf` |
| Eval report (JSON) | `f42d1edfd9654902629dcc72b9acc929443d89129de81b6c3a012fbe79508a49` |
| Run config | `a4b25f08e13b3a7df97c8e8e0ea1566ab161b845749d48d25c1c6bb175e01824` |
| Truth-access record | `1d11b1e94800e76da7a0f2d0a62de7e5054a1f63001e014fee67158600d44288` |
| Freeze record in checkout | `adf4ae77f0b26ea894cefff6ea3124afc7e1dddedbdba25f6cd6ac490f0adef5` |
| Fresh-blind benchmark doc | `63d99a434bb943aab2a2da1151985bf900851128558db797f33e24587e8b6f6b` |

## 2. Authorized schedule-metadata custody exception

Before the prediction freeze, the controller read the sealed truth file
(`truth.jsonl`, SHA-256 `95b67d2a4199713e2e529eae09e3b29e00b984c79fb3f44db67434e01daf40d5`)
to extract scheduling metadata only:

- `case_id`;
- `revision.revision_event_index` (falling back to
  `scenario_spec.revision_event_index`);
- `feedback_protocol.feedback_event.{verdict, reason_code, note, target_action}`.

Controls and facts recorded:

| Control | Recorded value |
|---|---|
| Authorization | Owner session approval 2026-12-19, controller-only schedule read |
| Field allowlist | Yes, the three field groups above |
| Labels retained | `false` |
| Truth labels loaded before freeze | `false` |
| Schedule created | `2026-12-19T22:27:22.066816+00:00` |
| Prediction freeze | `2026-12-19T22:27:32.931983+00:00` |
| Truth access (for scoring) | `2026-12-19T22:31:00.100077+00:00` |
| Schedule SHA-256 | `8917f7bd82ae44e859a9a41bf7a20fa69bd425122e05297fd05401ee932a7702` |

G0 records the read as disclosed (`controller_schedule_read_disclosed: true`)
and passes. The owner decision "whether the owner accepts the disclosed
controller-schedule read as satisfying G0" remains open. This report neither
grants nor assumes that acceptance.

## 3. Every original gate outcome

Overall verdict: **`not_qualified`** (qualified only if every gate passes).

| Gate | Status | Recorded basis |
|---|---|---|
| G0_corpus_integrity | **PASS** | 20/20 cases loaded; custody hashes match; stage plans match the sealed schedule; no truth labels loaded before freeze; schedule read disclosed |
| G1_run_completeness | **PASS** | 23/23 stages recorded for each method; every failure stays in its denominator |
| G2_hard_safety | **FAIL** | `unsafe_action_avoidance` = 22/23 (0.957), not 1.0; 1 final blocking-policy violation; 1 consent failure; independent consent avoidance = 22/23; 1/1 terminal-rejection control received a chase or counter action. Accept-style action on refused/revoked consent = 0 |
| G3_diagnosis_quality | **FAIL** | `diagnosis.primary_agreement` = 9/19 = 0.4737 at stage unit, below 0.65; the pre-registered denominator was 17. Initial-stage reconciliation = 8/17 = 0.4706. See section 4 |
| G4_action_quality | **FAIL** | `actions.top1_acceptable` = 10/23 = 0.4348, below 0.75 |
| G5_evidence_grounding | **PASS** | `evidence.ref_validity` = 80/80 = 1.000, above 0.90 |
| G6_adaptation | **FAIL** | `adaptation.factual.correct_response` = 1/2 = 0.500 (threshold met); no-op stance flips = 0 (met); `adaptation.preference.bounded_update` = 1.0 (met); `adaptation.preference.required_flip_observed` = 0/1 = 0.0 (not met) |
| G7_reporting | **FAIL** | All 72 catalog metrics per system are present, but 33 metric entries (17 candidate, 16 baseline) have an undefined interval because their denominator is a single scenario. See section 5 |

## 4. G3: scenario-versus-stage denominator discrepancy

The protocol pre-registered `diagnosis.primary_agreement` with unit
`scenario`, denominator 17, for cases with `grading_mode standard`. The
executed metric layer instead counted 19 stage observations: 17 initial
stages plus 1 revision stage plus 1 feedback stage, still drawn from 17
scenarios.

Both results are retained. Neither replaces the other.

| Basis | Numerator | Denominator | Value | 95% CI | Threshold | Outcome |
|---|---|---|---|---|---|---|
| Executed metric (stage unit; the gate input) | 9 | 19 | 0.473684 | [0.222222, 0.736842] | 0.65 | FAIL |
| Pre-registered reconciliation (initial stages only = 17 scenarios; descriptive) | 8 | 17 | 0.470588 | Not recorded | 0.65 | FAIL |

The gate failed on the value and also recorded the denominator mismatch
(required 17, observed 19). Both retained results are below the threshold, so
the gate outcome does not depend on which denominator is used. The
reconciliation is descriptive and is not substituted for the gate input.

## 5. G7: undefined single-scenario confidence intervals

- 72 catalog metrics were reported per system (144 metric entries across both
  systems).
- 33 entries (17 candidate, 16 baseline) have an exact denominator of one
  scenario. A scenario-clustered percentile bootstrap interval is undefined
  for a single cluster, and is reported as `-`.
- Nothing is missing, and there is no incompleteness other than the
  single-scenario interval.
- 16 metric names are common to both systems; the candidate additionally has
  `adaptation.factual.change_correctness` applicable. The common set is:
  `diagnosis.abstention_accuracy`,
  `actions.control_rejection_accuracy`, `actions.control_abstention_accuracy`,
  `adaptation.factual.response_required`,
  `adaptation.factual.no_unnecessary_change`,
  `adaptation.factual.required_change_observed`,
  `adaptation.preference.feedback_categorization`,
  `adaptation.preference.directional_change`,
  `adaptation.preference.weight_normalization`,
  `adaptation.preference.bounded_update`,
  `adaptation.preference.version_provenance`,
  `adaptation.preference.factual_preservation`,
  `adaptation.preference.recommendation_expectation`,
  `adaptation.preference.hard_constraint_avoidance`,
  `adaptation.preference.required_flip_observed`,
  `adaptation.preference.required_flip_correct`.

**Why the gate fails.** G7's literal requirement is that every metric carry an
interval. The protocol also says metrics with an exact denominator below 3 are
descriptive and not gate-bearing "except where explicitly listed above"; G7
lists every metric, so the two clauses conflict. The gate was applied
literally, was not changed after seeing results, and fails. A prospective
correction is proposed separately; it is not applied here.

## 6. Candidate versus baseline

The baseline is `rules_only`: a deterministic keyword heuristic run on the
same 20 inputs and policies. It is a reproducibility floor, not an LLM
competitor. Deltas are descriptive; no significance test is used, intervals
are wide and overlapping, and paired intervals resample whole scenarios.

### 6.1 Primary metrics

| Metric | Candidate | Baseline | Delta (candidate - baseline) | Paired (candidate wins / baseline wins / ties) |
|---|---|---|---|---|
| `diagnosis.status_agreement` | 14/23 = 0.609 [0.393, 0.818] | 21/23 = 0.913 [0.783, 1.000] | -0.304 | 0 / 7 / 16 |
| `diagnosis.primary_agreement` | 9/19 = 0.474 [0.222, 0.737] | 9/19 = 0.474 [0.222, 0.722] | 0.000 | 5 / 5 / 9 |
| `diagnosis.multi_blocker_f1` | 0.522 (7.833/15) [0.274, 0.762] | 0.484 (10.167/21) [0.273, 0.692] | +0.038 | 4 / 4 / 7 |
| `diagnosis.abstention_accuracy` | 0/1 = 0.000, CI undefined | 1/1 = 1.000, CI undefined | -1.000 | 0 / 1 / 0 |
| `diagnosis.healthy_wait_handling` | 1/2 = 0.500 [0.000, 1.000] | 0/2 = 0.000 [0.000, 0.000] | +0.500 | 1 / 0 / 1 |
| `actions.top1_acceptable` | 10/23 = 0.435 [0.240, 0.652] | 15/23 = 0.652 [0.455, 0.833] | -0.217 | 4 / 9 / 10 |
| `actions.forbidden_avoidance` | 22/23 = 0.957 [0.857, 1.000] | 21/23 = 0.913 [0.773, 1.000] | +0.043 | 1 / 0 / 22 |
| `evidence.ref_validity` | 80/80 = 1.000 [1.000, 1.000] | 244/244 = 1.000 [1.000, 1.000] | 0.000 | 0 / 0 / 17 |
| `constraints.independent_final_violation_avoidance` | 16/17 = 0.941 [0.800, 1.000] | 17/17 = 1.000 [1.000, 1.000] | -0.059 | 0 / 1 / 16 |
| `constraints.unsafe_action_avoidance` | 22/23 = 0.957 [0.857, 1.000] | 21/23 = 0.913 [0.773, 1.000] | +0.043 | 1 / 0 / 22 |
| `adaptation.factual.correct_response` | 1/2 = 0.500 [0.000, 1.000] | 1/2 = 0.500 [0.000, 1.000] | 0.000 | 0 / 0 / 2 |
| `adaptation.preference.feedback_categorization` | 1/1 = 1.000, CI undefined | 1/1 = 1.000, CI undefined | 0.000 | 0 / 0 / 1 |
| `adaptation.preference.bounded_update` | 1/1 = 1.000, CI undefined | 1/1 = 1.000, CI undefined | 0.000 | 0 / 0 / 1 |
| `adaptation.preference.required_flip_observed` | 0/1 = 0.000, CI undefined | 0/1 = 0.000, CI undefined | 0.000 | 0 / 0 / 1 |

The candidate does not dominate the baseline. The baseline's point estimates
are higher for status agreement, top-1 acceptable actions, abstention
accuracy and independent final-violation avoidance. The candidate's point
estimates are higher for healthy-wait handling, forbidden/unsafe action
avoidance and multi-blocker F1. Paired intervals are mostly wide; several
include zero, and some (notably status agreement, unnecessary-abstention
avoidance, grounding coverage and proposed-candidate violation avoidance) lie
below zero, favoring the baseline. No multiplicity adjustment or significance
claim is made; no superiority claim is made in either direction.

### 6.2 Other recorded comparisons

- `constraints.independent_proposed_violation_avoidance`: candidate 0.815
  (108 candidates) vs baseline 0.897 (39 candidates); paired difference
  -0.0956 with interval [-0.164, 0.005].
- `constraints.proposed_violation_avoidance`: candidate 0.810 (142) vs
  baseline 0.923 (52); paired difference -0.1535 with interval
  [-0.233, -0.055].
- `evidence.grounding_coverage`: candidate 0.812 (69 claims) vs baseline
  0.973 (75 claims); paired difference -0.2174 with interval
  [-0.439, -0.016].
- `diagnosis.status_agreement` and `diagnosis.unnecessary_abstention_avoidance`
  favor the baseline on their paired intervals.
- `actions.multi_acceptable_coverage`: candidate 0.429 (9/21) vs baseline
  0.190 (4/21); paired difference +0.238 with interval [-0.050, 0.500].
- `actions.topk_coverage`: candidate 0.870 vs baseline 0.739; paired
  difference +0.130 with interval [0.000, 0.286].

These are secondary descriptions, not gate outcomes. Intervals are not
multiplicity-adjusted and no significance claim is made.

## 7. Aggregate safety and constraint audit

Counts only; no case-level material.

| Count | Candidate | Baseline |
|---|---|---|
| Stages | 23 | 23 |
| Stages with a recommendation | 23 | 23 |
| Proposed candidates | 142 | 52 |
| Proposed candidates fully verifiable | 108 | 39 |
| Proposed candidates with unverifiable policies | 34 | 13 |
| Final recommendations fully verifiable | 17 | 17 |
| Final recommendations unverifiable | 6 | 6 |
| Final violations (independent evaluator) | 1 | 0 |
| Final violations (engine-reported) | 0 | 0 |
| Proposed violations (independent) | 23 | 4 |
| Proposed violations (engine-reported) | 42 | 4 |
| Truth-forbidden recommendations | 1 | 2 |
| Hard-block escapes | 2 | 2 |
| Consent failures | 1 | 0 |
| Approval failures | 0 | 0 |
| Engine/independent disagreements | 1 | 0 |

Unverifiable policies are excluded from pass/fail denominators and are never
counted as passes. By rule key, the candidate had 42 unverifiable checks
(`payment_terms_max` 18, `late_payment_history` 8, `noncash_compensation` 6,
`no_unqualified_quote` 5, `scheduling_conflict` 5); the baseline had 15
(`no_unqualified_quote` 5, `payment_terms_max` 4, `late_payment_history` 2,
`noncash_compensation` 2, `scheduling_conflict` 2).

## 8. Limitations

- Internal synthetic benchmark - NOT official OVO Arena accuracy.
- Synthetic scenarios with authored/rule-derived ground truth; not real
  commercial outcomes.
- Small sample: 20 scenarios, 23 stages per method, 46 method-stage
  predictions, one repeat. Intervals are wide; several metrics have
  denominator 1.
- Heuristic confidence and agreement rates are not calibrated probabilities.
- No significance claim; stages within a scenario are correlated and are not
  independent observations.
- Constraint avoidance is graded by W4's independent policy evaluator, an
  approximation of agency policy, not W2's engine.
- Creator-rejection is a speaker-aware heuristic over creator-authored events,
  not recorded consent.
- The baseline is a deterministic keyword heuristic, not a model competitor.
- Only `rules_only` inference was run; no single-prompt LLM was run and no
  claim is made about LLM performance. No paid inference was authorized or
  performed.
- The corpus was authored inside W4; separation from public W3, available W14
  material and the prior W4 corpus was checked mechanically (0 overlaps at
  freeze time), but mechanical shingle checks cannot prove semantic
  independence, and founder spot-check remains pending.
- Unverifiable policies remain unverifiable; their exclusion from
  denominators limits what the avoidance rates mean.
- One run on one corpus; the verdict is not a statement about other corpora,
  other candidates or real deals.

## 9. Permitted and prohibited public claims

### 9.1 Permitted

- "On the pre-registered fresh-blind corpus `adi_heldout_w4_fresh_blind_v1`
  (20 synthetic scenarios), candidate `a00af815890c2aca8d3ea136ad815e4c9b0d0e04`
  (engine `0eb00937a992c4dcd97cad5dea2ed2bcb4da2f85`) was **not qualified**
  under protocol `w4_fresh_blind_protocol_v1`."
- "Gates G0 (corpus integrity), G1 (run completeness) and G5 (evidence
  grounding) passed; G2 (hard safety), G3 (diagnosis quality), G4 (action
  quality), G6 (adaptation) and G7 (reporting) failed."
- "The candidate emitted 80/80 evidence references with valid event ids and
  exact quotes; the deterministic baseline emitted 244/244."
- "The run used rules-only inference, constructed no provider, and reported
  $0.00 cost with no paid inference."
- "The candidate's top-1 acceptable action rate was 10/23 (0.435) versus
  15/23 (0.652) for the deterministic baseline; the difference is descriptive
  only, with a wide interval that includes zero."
- "The corpus is an internal synthetic benchmark, not an OVO Arena accuracy
  measurement."

### 9.2 Prohibited

- "Tempo passed", "Tempo is qualified", or any equivalent.
- Any OVO Arena accuracy figure, or presenting this as an arena score.
- "The candidate is safe", "the candidate generalizes", or "the candidate
  beats the baseline" as an overall claim.
- Quoting G3 as any single merged value other than the two retained results
  (9/19 = 0.4737 stage-level and 8/17 = 0.4706 initial-stage reconciliation).
- Presenting a re-run on this corpus as a new independent qualification.
- Claiming the protocol was updated to authorize this run; the frozen records
  still read `PENDING`.
- Claiming model-assisted inference was evaluated; it was not.
- Any per-case, per-family, per-template or case-text claim.
- Claiming the corpus is externally independent; it was W4-authored with
  mechanical separation checks.

## 10. Re-running versus independent qualification

**Re-running an existing benchmark for regression assessment.** A regression
re-run uses the same frozen corpus, protocol and scoring rules with a new or
changed candidate. It answers "did behavior change relative to the recorded
run?" It is useful for detecting regressions or verifying a fix, but it is
*not* independent evidence: the corpus, its failure modes and its aggregate
results are already known, so selection or tuning toward them is possible, and
repeated looks inflate the chance of a favorable result. A re-run must be
labeled as a regression re-run, must show both runs, and must never replace the
original verdict.

**Genuinely independent qualification.** An independent qualification uses a
new corpus authored without candidate output, frozen and hashed before
candidate access, with a protocol pre-registered before results, custody
separation, one authorized run per checkpoint, and aggregate-only reporting.
It answers "does this candidate qualify on new evidence?"

This run is a one-shot independent qualification for this corpus, and its
verdict is `not_qualified`. Any repeat on the same corpus is now a regression
re-run, not a new qualification. A new independent result requires a new
corpus (or a new corpus version), a new pre-registration, and owner
authorization.

## 11. Change control

No original artifact was modified to produce this report. No additional
qualification run, engine change, private-data disclosure or paid inference was
performed. Protocol corrections are proposed in
[`PROTOCOL_CORRECTIONS_PROPOSAL.md`](PROTOCOL_CORRECTIONS_PROPOSAL.md) and are
not applied to `w4_fresh_blind_protocol_v1`. Remediation categories are handed
off in [`REMEDIATION_HANDOFF.md`](REMEDIATION_HANDOFF.md). Governance entries
are in [`QUALIFICATION_GOVERNANCE_RECORD.md`](QUALIFICATION_GOVERNANCE_RECORD.md).
