# Prospective Protocol Corrections - Proposal Only

**Status:** Proposed for a future protocol version. **Not applied** to
`w4_fresh_blind_protocol_v1`, its gates, its scores or its `not_qualified`
verdict.
**Date:** 2026-12-19
**Context:** [`FRESH_BLIND_QUALIFICATION_REPORT.md`](FRESH_BLIND_QUALIFICATION_REPORT.md)

These corrections are written after the run and are therefore retrospective
in origin. They are deliberately kept out of the v1 record. Applying any of
them would require a new protocol version, a new pre-registration and owner
authorization, and could not change the recorded v1 result.

| Id | Area | One-line proposal |
|---|---|---|
| PC-01 | Authorization | Record authorization id, candidate and engine SHAs before the run; refuse to start otherwise |
| PC-02 | Custody | Pre-build a sealed schedule artifact instead of reading truth metadata at run time |
| PC-03 | G3 | Declare and enforce one metric unit/denominator; report the other basis descriptively |
| PC-04 | G7 | Require an explicit interval status for single-cluster metrics instead of an impossible interval |
| PC-05 | Gate computation | Require every gate condition to map to a named check and be recomputable from the aggregate |
| PC-06 | Publication | Add a sanitization check for per-case, per-family and raw-output leakage |
| PC-07 | Revision truth | Freeze post-revision expectations before the run |
| PC-08 | Multiplicity | Pre-register confirmatory versus descriptive comparisons |
| PC-09 | Baseline | Pre-register baseline semantics and how differing denominators are compared |
| PC-10 | Run ledger | Emit a machine-readable hash-chained run ledger and public aggregate companion |
| PC-11 | Re-runs | Tag any repeat on an observed corpus as a regression rerun that cannot qualify |
| PC-12 | Disclosures | Separate gate status from explicit owner risk acceptance |

---

## PC-01 - Authorization is a first-class pre-run record

**Observed issue.** The run exists with candidate
`a00af815890c2aca8d3ea136ad815e4c9b0d0e04`, but the frozen protocol and freeze
record still read `PENDING` / null for `authorization_id`,
`candidate_checkpoint` and the W11-R2 checkpoint. No authorization id was
issued.

**Proposed correction.** A future protocol should require an authorization
addendum written *before* the run, recording: authorization id; authorizing
owner; timestamp; candidate SHA; engine SHA; evaluation-checkout SHA; run id;
inference mode; whether paid inference is authorized; and the dataset,
protocol and manifest hashes. The runner should refuse to start without a
valid addendum, and the addendum hash should be published with the aggregate.

**Rationale.** An authorization that exists only as prose in run metadata is
hard to audit and easy to conflate with the run it authorized. Binding it to a
hash makes the chain explicit.

**Not applied to v1.** The v1 records remain exactly as frozen.

## PC-02 - Sealed schedule artifact instead of a truth-metadata read

**Observed issue.** Before the prediction freeze, the controller read sealed
`truth.jsonl` metadata (`case_id`, revision index, public feedback event) to
build the stage schedule. The read was authorized and disclosed, no labels
were retained, and G0 passed; owner acceptance of the disclosure is still
open.

**Proposed correction.** At corpus freeze time, derive a separate sealed
`schedule.jsonl` containing only the fields needed to plan stages, hash it, and
give it its own custody controls. Scoring truth should remain inaccessible
until the prediction freeze. If a direct truth-file read is unavoidable, a
pre-registered custody-exception record should be required before the run,
with a field allowlist, a no-retention attestation, dual control, and explicit
owner acceptance. G0 should require that record rather than a disclosure-only
check.

**Rationale.** "Read metadata but not labels" is a defensible distinction, but
it should be enforced by artifact separation, not by discipline alone.

**Not applied to v1.**

## PC-03 - Declare and enforce one metric unit and denominator

**Observed issue.** `diagnosis.primary_agreement` was pre-registered at
scenario unit with denominator 17, but the executed metric counted 19 stage
observations (17 initial + 1 revision + 1 feedback). The executed value is
9/19 = 0.4737; the initial-stage reconciliation is 8/17 = 0.4706. Both fail the
0.65 threshold, but the denominator drift was only explained in the gate note.

**Proposed correction.** Declare each metric's unit, denominator, aggregation
and applicability rule in the protocol, and have the scorer consume that
declaration rather than infer it. For diagnosis primary agreement, either:

- keep the scenario-level initial-stage basis (denominator 17) and grade
  revision and feedback separately; or
- explicitly register the stage-level basis (denominator 19) with
  scenario-clustered intervals.

The gate should use exactly one pre-declared basis; the other should be
reported descriptively and labelled. A denominator mismatch should be a hard
configuration error, not a note attached to a FAIL.

**Rationale.** Retaining both numbers is honest, but the protocol should not
leave the choice ambiguous before results are seen.

**Not applied to v1.** Both v1 results remain recorded.

## PC-04 - Explicit interval status for single-cluster metrics

**Observed issue.** G7 requires an interval for every metric, but 33 metric
entries (17 candidate, 16 baseline) have a one-scenario denominator, for which
the scenario-clustered bootstrap is undefined. The protocol's descriptive-only
clause exempts metrics with denominator below 3 "except where explicitly
listed"; G7 lists every metric, creating a conflict.

**Proposed correction.** Define a `ci_required` set as metrics with at least
two scenario clusters. For single-cluster metrics, require an explicit
`ci_status: undefined_single_scenario` together with value, numerator and
denominator, and treat them as descriptive under the existing clause. If an
interval is still wanted, use a named small-sample method (for example an exact
binomial interval) and label it as a different method - never mix methods
silently. G7 should check presence of an interval *or* a registered undefined
status.

**Rationale.** The current gate can never pass for any run that has
single-scenario metrics, which is every run at this sample size.

**Not applied to v1.**

## PC-05 - Every gate condition maps to a named check

**Observed issue.** Gate outcomes are recorded in prose notes plus a partial
`checks` map. Some conditions (for example owner acceptance of the G0
disclosure, or all components of the G2 requirement) are not represented as
individually named boolean checks.

**Proposed correction.** For each gate, enumerate every requirement as a named
check with an expected value and an observed value. Compute the gate status
only from those checks. Require that the aggregate record alone is sufficient
to reproduce each status, without reading the prose note.

**Rationale.** Reproducibility and auditability; prevents a prose note from
carrying part of the verdict.

**Not applied to v1.**

## PC-06 - Publication sanitization check

**Observed issue.** The private report contains per-template-family breakdowns.
The protocol's public-reporting section says per-family breakdowns must be
excluded from publication. G7 did not test this.

**Proposed correction.** Add a publication check that scans every artifact
intended for public release for case ids, family ids, template names, raw
outputs and per-family tables. Private reports stay in custody. Only a
sanitized aggregate may be marked public.

**Rationale.** A reporting gate should cover the reporting contract, not only
interval presence.

**Not applied to v1.** No per-family data is reproduced in this governance
record.

## PC-07 - Freeze post-revision expectations before the run

**Observed issue.** Revision stages are graded against truth revision
expectations, but the correct post-revision diagnosis has been an open
W3/W4 definition question, and the aggregate records two revision stages with
mixed outcomes.

**Proposed correction.** Before any run, freeze the expected post-revision
state, acceptable actions and stale-action rules for each revision case, and
publish aggregate applicability counts. If the ground truth is not settled,
mark revision metrics exploratory rather than gating.

**Rationale.** A gate should not depend on a definition that is still moving.

**Not applied to v1.**

## PC-08 - Pre-register confirmatory versus descriptive comparisons

**Observed issue.** The aggregate contains many paired comparisons, none
multiplicity-adjusted, with no significance claim. Point estimates can still be
cherry-picked.

**Proposed correction.** Pre-register which comparisons are confirmatory and
which are descriptive. If confirmatory, specify the family and the multiplicity
control. Otherwise label all comparisons descriptive and forbid ranking claims
based on them.

**Rationale.** Prevents post-hoc selection of favorable comparisons.

**Not applied to v1.**

## PC-09 - Baseline semantics and differing denominators

**Observed issue.** The baseline is a deterministic keyword heuristic floor,
and its candidate counts differ from the candidate's (52 versus 142), so some
metric denominators differ (for example multi-blocker F1 21 versus 15). A
delta of point estimates across different denominators is not a paired effect.

**Proposed correction.** Pre-register the baseline(s), their role, and the
rule for comparing metrics with different applicability or denominators. Report
paired metrics only on identical units, and keep unpaired point estimates
clearly labelled.

**Rationale.** The baseline is a floor, not a model competitor; the comparison
should not be over-read.

**Not applied to v1.**

## PC-10 - Machine-readable hash-chained run ledger

**Observed issue.** Run artifacts are spread across the checkout, private
custody and a runtime directory; this governance record had to assemble the
hash chain by hand.

**Proposed correction.** Have the runner emit a single machine-readable ledger
containing the hashes of the dataset, manifest, protocol, prediction freeze,
predictions, rich predictions, stage plans, aggregate and report, plus the
authorization addendum (PC-01). Commit an aggregate-only public companion and
keep the private paths out of it.

**Rationale.** Makes the append-only record verifiable rather than narrative.

**Not applied to v1.**

## PC-11 - Re-runs are regression reruns, never qualifications

**Observed issue.** Once results are known, a repeat on the same corpus is no
longer blind, and repeating until a pass would invalidate the qualification.

**Proposed correction.** Tag any run on an already-observed corpus as
`regression_rerun`. It must disclose the prior run, must report both results,
must never replace the original verdict, and cannot be cited as a qualification
result. A new qualification requires a new corpus (or corpus version), a new
pre-registration and owner authorization. Allow at most one initial
qualification run per corpus version.

**Rationale.** Preserves the meaning of "independent qualification".

**Not applied to v1.**

## PC-12 - Separate gate status from owner risk acceptance

**Observed issue.** G0 is recorded PASS with a disclosed schedule read, while
the owner decision whether to accept that read as satisfying G0 remains open.

**Proposed correction.** Record gate status and owner risk acceptance as
separate fields. A disclosure acceptance should be an explicit governance
entry (accepted / not accepted / accepted with conditions), never inferred from
a PASS.

**Rationale.** A technical check and an owner's risk decision are different
things.

**Not applied to v1.**

---

## Explicit non-effects

None of these proposals:

- changes a v1 gate from FAIL to PASS or the reverse;
- changes the v1 verdict (`not_qualified`);
- changes a v1 metric, denominator, interval or claim;
- authorizes another run, an engine change or paid inference.

They are inputs to a future protocol version only.
