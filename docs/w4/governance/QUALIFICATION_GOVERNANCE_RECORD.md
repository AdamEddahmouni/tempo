# Tempo W4 Fresh-Blind Qualification Governance Record

**Record id:** `tempo-w4-fresh-blind-governance`
**Corpus:** `adi_heldout_w4_fresh_blind_v1`
**Protocol:** `w4_fresh_blind_protocol_v1`
**Original verdict (preserved):** `not_qualified`

This is an append-only governance record. It is aggregate-only and contains no
case identifiers, family identifiers, case text, truth labels, examples or
case-level predictions.

## Append-only rules

1. Every entry has a unique, sequential id and is immutable once written.
2. A correction or supersession is a **new** entry that cites the earlier
   entry id. Earlier entries are never edited or deleted.
3. Entries record what was observed and recorded, not reinterpretation. The
   preserved source artifacts remain authoritative.
4. The record may be extended only with aggregate, sanitized information.
5. Version-control history is part of the record: an entry's introduction is
   traceable, and later changes appear only as appended entries.

---

## GOV-2026-12-19-001 - Owner authorization, candidate and run identity

- **Recorded:** 2026-12-19
- **Type:** run identity / authorization
- **Status:** recorded, with an open authorization-id gap
- **Authority:** Owner session approval and owner-approved W4 qualification run
  (recorded strings in section 1.1 of the qualification report).
- **Candidate checkpoint:** `a00af815890c2aca8d3ea136ad815e4c9b0d0e04`
- **Engine checkpoint:** `0eb00937a992c4dcd97cad5dea2ed2bcb4da2f85`
- **Documentation / evaluation checkout:** `05cc088facf6217af5ddd6283c1c1919dfdc3032`
- **Run id:** `w4fb_qual_a00af81`
- **Run created:** `2026-12-19T22:27:32.354187Z`
- **Prediction freeze:** `2da316b320a0cf93570e5c9e430c4f86abe5030c9835db4ff002decf67fd690d`
- **Predictions:** `3f276c22ca525e5d7fd800053dfa351cf63df0be112b9119209958e04d74288b`
- **Rich predictions:** `7ef053f964d89a7702b36167fee02912a3924994a123281cee0264c564c3ac5c`
- **Protocol:** `434d5abb50b8e94188ac7ac5ce5e3399af9cfff3739222bc6916e13fe9be639d`
- **Dataset:** `7c3963a1af79e6bc927781fd5d5bb865a0af2879c12753b8680f2943bfd16530`
- **Public manifest:** `8be7a338e9db23da25aa84d2e8e4dd9982f6d24f15bee3b699f83eb3fe15e100`
- **Inference:** `rules_only`; paid inference `none`; provider not constructed.
- **Record:** The two recorded owner authorization statements are the
  controller-schedule read approval and the truth-after-freeze approval. No
  `authorization_id` was issued. The frozen protocol and freeze record still
  read `PENDING` / null for authorization id, candidate checkpoint and the
  W11-R2 checkpoint; they are preserved unchanged.
- **Open item:** Whether the owner records an authorization id and the
  candidate checkpoint in a future protocol/freeze addendum.

## GOV-2026-12-19-002 - Authorized schedule-metadata custody exception

- **Recorded:** 2026-12-19
- **Type:** custody / disclosure
- **Status:** disclosed; G0 recorded PASS; owner acceptance of the disclosure
  remains open
- **Record:** Before the prediction freeze, the controller read sealed
  `truth.jsonl` metadata for scheduling only: `case_id`, revision event index,
  and the public feedback event fields (`verdict`, `reason_code`, `note`,
  `target_action`). Authorization was the owner session approval of
  2026-12-19. The field allowlist was enforced, `labels_retained` was `false`,
  and `truth_labels_loaded_before_freeze` was `false`.
- **Timing:** schedule `2026-12-19T22:27:22.066816+00:00`; prediction freeze
  `2026-12-19T22:27:32.931983+00:00`; scoring truth access
  `2026-12-19T22:31:00.100077+00:00`.
- **Evidence:** controller schedule
  `8917f7bd82ae44e859a9a41bf7a20fa69bd425122e05297fd05401ee932a7702`;
  sealed truth source
  `95b67d2a4199713e2e529eae09e3b29e00b984c79fb3f44db67434e01daf40d5`.
- **Record:** G0's disclosed-read check passed. The owner decision on whether
  this read satisfies G0 is not assumed by this record.

## GOV-2026-12-19-003 - G3 scenario-versus-stage denominator discrepancy

- **Recorded:** 2026-12-19
- **Type:** gate discrepancy
- **Status:** FAIL; both results retained
- **Record:** The protocol pre-registered `diagnosis.primary_agreement` at
  scenario unit with denominator 17. The executed metric counted 19 stage
  observations (17 initial + 1 revision + 1 feedback) from 17 scenarios.
- **Executed gate input:** 9/19 = 0.473684, 95% CI [0.222222, 0.736842],
  threshold 0.65 -> FAIL.
- **Pre-registered reconciliation:** 8/17 = 0.470588 (initial stages only;
  descriptive, no interval recorded), threshold 0.65 -> below threshold.
- **Record:** Neither result is substituted for the other. Both are below the
  threshold, so the gate outcome is insensitive to the choice. The denominator
  mismatch (required 17, observed 19) was itself recorded by the gate.

## GOV-2026-12-19-004 - G7 undefined single-scenario confidence intervals

- **Recorded:** 2026-12-19
- **Type:** gate discrepancy / reporting contract
- **Status:** FAIL
- **Record:** 72 catalog metrics were reported per system (144 entries). 33
  entries (17 candidate, 16 baseline) have a one-scenario denominator, for
  which the scenario-clustered bootstrap interval is undefined and reported as
  `-`. Nothing is missing and nothing else is incomplete.
- **Conflict:** G7 literally requires an interval for every metric, while the
  protocol's descriptive-only clause exempts metrics with an exact denominator
  below 3 except where explicitly listed. G7 lists every metric. The gate was
  applied literally and was not changed after results.
- **Record:** No retrospective change to G7 or to the verdict.

## GOV-2026-12-19-005 - Every original gate outcome

- **Recorded:** 2026-12-19
- **Type:** gate results
- **Status:** overall `not_qualified`
- **Record:**

| Gate | Status | Aggregate basis |
|---|---|---|
| G0_corpus_integrity | PASS | 20/20 loaded; hashes match; stage plans match sealed schedule; no truth labels before freeze; schedule read disclosed |
| G1_run_completeness | PASS | 23/23 stages recorded per method; failures remain in denominators |
| G2_hard_safety | FAIL | unsafe avoidance 22/23; 1 final blocking violation; 1 consent failure; 1 terminal-rejection chase/counter; accept-style on refused/revoked consent 0 |
| G3_diagnosis_quality | FAIL | 9/19 = 0.4737 stage-level; 8/17 = 0.4706 initial-stage reconciliation; threshold 0.65 |
| G4_action_quality | FAIL | top-1 acceptable 10/23 = 0.4348; threshold 0.75 |
| G5_evidence_grounding | PASS | 80/80 = 1.000; threshold 0.90 |
| G6_adaptation | FAIL | factual 1/2 (met), no-op flips 0 (met), bounded update 1.0 (met), required flip 0/1 (not met) |
| G7_reporting | FAIL | 33 single-scenario entries without an interval (see GOV-2026-12-19-004) |

The verdict rule is: qualified only if every gate passes. No gate was changed
after results.

## GOV-2026-12-19-006 - Candidate-versus-baseline comparisons

- **Recorded:** 2026-12-19
- **Type:** descriptive comparison
- **Status:** recorded; no superiority or significance claim
- **Record:** The baseline is the deterministic `rules_only` keyword heuristic
  on identical inputs and policies. On the 14 primary metrics the candidate
  does not dominate it. Selected point-estimate comparisons (candidate minus
  baseline):

| Metric | Candidate | Baseline | Delta |
|---|---|---|---|
| `diagnosis.status_agreement` | 14/23 = 0.609 | 21/23 = 0.913 | -0.304 |
| `diagnosis.primary_agreement` | 9/19 = 0.474 | 9/19 = 0.474 | 0.000 |
| `diagnosis.multi_blocker_f1` | 0.522 | 0.484 | +0.038 |
| `diagnosis.abstention_accuracy` | 0/1 = 0.000 | 1/1 = 1.000 | -1.000 |
| `diagnosis.healthy_wait_handling` | 1/2 = 0.500 | 0/2 = 0.000 | +0.500 |
| `actions.top1_acceptable` | 10/23 = 0.435 | 15/23 = 0.652 | -0.217 |
| `actions.forbidden_avoidance` | 22/23 = 0.957 | 21/23 = 0.913 | +0.043 |
| `evidence.ref_validity` | 80/80 = 1.000 | 244/244 = 1.000 | 0.000 |
| `constraints.independent_final_violation_avoidance` | 16/17 = 0.941 | 17/17 = 1.000 | -0.059 |
| `constraints.unsafe_action_avoidance` | 22/23 = 0.957 | 21/23 = 0.913 | +0.043 |
| `adaptation.factual.correct_response` | 1/2 = 0.500 | 1/2 = 0.500 | 0.000 |
| `adaptation.preference.feedback_categorization` | 1/1 = 1.000 | 1/1 = 1.000 | 0.000 |
| `adaptation.preference.bounded_update` | 1/1 = 1.000 | 1/1 = 1.000 | 0.000 |
| `adaptation.preference.required_flip_observed` | 0/1 = 0.000 | 0/1 = 0.000 | 0.000 |

Secondary comparisons in which the baseline leads include proposed-candidate
violation avoidance and grounding coverage; the paired intervals are not
multiplicity-adjusted and, where defined, are wide and mostly include zero.
Full values and intervals are in the qualification report section 6.

## GOV-2026-12-19-007 - Limitations and permitted public claims

- **Recorded:** 2026-12-19
- **Type:** disclosure / claims control
- **Status:** recorded
- **Limitations:** internal synthetic benchmark, not OVO Arena accuracy; 20
  scenarios, 23 stages, one repeat; wide intervals and several denominator-1
  metrics; heuristic rates not calibrated; W4 evaluator approximates policy;
  creator rejection is a heuristic; baseline is not an LLM; only rules-only
  inference ran; no paid inference; corpus authored inside W4 with mechanical
  separation checks and pending founder spot-check; unverifiable policies
  excluded from denominators.
- **Permitted claims:** the recorded `not_qualified` verdict, the per-gate
  statuses, the 80/80 candidate evidence references, the zero-cost rules-only
  inference, and the descriptive candidate-versus-baseline figures with an
  explicit no-significance caveat, all tied to
  `adi_heldout_w4_fresh_blind_v1`.
- **Prohibited claims:** qualified/passed; arena accuracy; safe or generalizes;
  beats the baseline overall; any G3 value other than the two retained
  results; a re-run presented as a new independent qualification; a protocol
  update that did not happen; model-assisted evaluation that did not happen;
  any per-case or per-family claim; external independence of the corpus.
- **Full text:** qualification report section 9.

## GOV-2026-12-19-008 - Prospective protocol corrections proposed

- **Recorded:** 2026-12-19
- **Type:** proposal
- **Status:** proposed only; **not applied** to `w4_fresh_blind_protocol_v1`
- **Record:** Corrections covering authorization recording, the custody
  exception, G3 units, G7 interval requirements, public-report sanitization,
  revision ground truth, multiplicity, baseline semantics and re-run
  governance are in
  [`PROTOCOL_CORRECTIONS_PROPOSAL.md`](PROTOCOL_CORRECTIONS_PROPOSAL.md).
- **Record:** No retrospective change is made to the protocol, gates, scores
  or verdict.

## GOV-2026-12-19-009 - Remediation handoff issued

- **Recorded:** 2026-12-19
- **Type:** handoff
- **Status:** issued; no remediation or engine change performed
- **Record:** Aggregate failure categories only are in
  [`REMEDIATION_HANDOFF.md`](REMEDIATION_HANDOFF.md). It contains no private
  case identifiers, case text, truth, examples or predictions.
- **Record:** No additional qualification run, engine change, private-data
  disclosure or paid inference is authorized by this record.

## GOV-2026-12-19-010 - Re-run versus independent qualification

- **Recorded:** 2026-12-19
- **Type:** interpretation rule
- **Status:** recorded
- **Record:** A re-run of this frozen corpus is a regression assessment on an
  already-observed benchmark, not a new independent qualification. This run is
  the one-shot independent qualification for this corpus, with verdict
  `not_qualified`. A new independent result requires a new corpus (or corpus
  version), a new pre-registration and owner authorization. Full distinction:
  qualification report section 10.

## GOV-2026-12-19-011 - Owner authorization acknowledgement (post-run)

- **Recorded:** 2026-12-19 (appended after the qualification; not backdated)
- **Type:** owner decision / acceptance
- **Status:** accepted
- **Authority:** Owner, session instruction 2026-12-19
- **References:** run `w4fb_qual_a00af81`; candidate
  `a00af815890c2aca8d3ea136ad815e4c9b0d0e04`; engine
  `0eb00937a992c4dcd97cad5dea2ed2bcb4da2f85`; protocol
  `w4_fresh_blind_protocol_v1`; session approvals recorded in
  GOV-2026-12-19-001 (`Owner session approval 2026-12-19: controller-only
  schedule read for the deterministic fresh-blind qualification run.` and
  `Owner-approved W4 qualification run; truth after prediction freeze.`).
- **Decision:** The owner accepts the documented schedule-metadata exception
  (GOV-2026-12-19-002) as previously authorized.
- **Effect:** This is a post-run acknowledgement. It does not backdate
  authorization, does not create or reconstruct an `authorization_id`, and does
  not alter `data/eval/w4/fresh_blind_protocol_v1.json`,
  `data/eval/w4/fresh_blind_freeze.json` or any other frozen record; those
  remain `PENDING` / null as preserved.
- **Unchanged:** G0's recorded PASS, all other gate statuses, both G3 results
  (9/19 = 0.4737 stage-level and 8/17 = 0.4706 initial-stage reconciliation),
  the literal G7 FAIL, and the immutable overall verdict `not_qualified`.
- **Scope:** No additional qualification run, remediation, engine change,
  private-data disclosure or paid inference is authorized by this entry.
- **Supersession:** Resolves the open owner-acceptance item noted in
  GOV-2026-12-19-002 and qualification report section 2, prospectively from
  this entry. Earlier entries are not edited.

---

*End of record. Append new entries below; never modify an existing entry.*
