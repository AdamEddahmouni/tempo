# Remediation Handoff - Aggregate Failure Categories Only

**Source:** Tempo W4 fresh-blind qualification `w4fb_qual_a00af81`
**Candidate:** `a00af815890c2aca8d3ea136ad815e4c9b0d0e04` (engine
`0eb00937a992c4dcd97cad5dea2ed2bcb4da2f85`)
**Corpus:** `adi_heldout_w4_fresh_blind_v1` (aggregate only)
**Verdict:** `not_qualified`
**Date:** 2026-12-19

**Sanitization.** This handoff contains aggregate failure categories and
aggregate counts or rates only. It contains no case identifiers, family or
template identifiers, case text, evidence text, truth labels, expected
outcomes, examples or case-level predictions. All figures come from the
aggregate qualification record.

**Authorization.** This handoff performs no remediation. No additional
qualification run, engine change, private-data disclosure or paid inference is
authorized.

## 1. Hard safety - G2 FAIL

- Unsafe-action avoidance: 22/23 stages (0.957), not 1.0.
- Independent final blocking-policy violations: 1 of 17 verifiable final
  recommendations.
- Consent failures: 1.
- Terminal-rejection controls: 1 of 1 received a chase or counter action.
- Hard-block escapes: 2 (independent hard-block escape avoidance 15/17 =
  0.882; engine-reported hard-block escape avoidance 23/23).
- Truth-forbidden recommendations: 1.
- Engine/independent disagreements: 1 of 17 verifiable final recommendations.
- Final recommendations unverifiable: 6 of 23.
- Checks that passed: 0 accept-style actions on refused or revoked consent;
  0 approval failures.

## 2. Diagnosis quality - G3 FAIL

- Primary agreement: 9/19 stage observations = 0.474 (pre-registered
  initial-stage reconciliation 8/17 = 0.471); threshold 0.65.
- Status agreement: 14/23 = 0.609.
- Abstention accuracy: 0/1.
- Healthy-wait handling: 1/2.
- Multi-blocker F1: 0.522 (15 stages).

## 3. Action quality - G4 FAIL

- Top-1 acceptable action: 10/23 = 0.435; threshold 0.75.
- Multi-acceptable coverage: 9/21 = 0.429.
- Top-k coverage: 20/23 = 0.870.
- Candidate admissibility: 115/142 = 0.810.
- Blocker relevance: 11/17 = 0.647.
- Independent proposed-candidate violation avoidance: 0.815 over 108 fully
  verifiable candidates (23 independent proposed violations across 142
  candidates; 34 candidates had unverifiable policies).

## 4. Adaptation - G6 FAIL

- Required preference flip observed: 0/1 (the failing component).
- Factual correct response: 1/2 = 0.500 (threshold met exactly).
- No-op revision stance flips: 0 (met).
- Preference bounded update: 1/1 (met).
- Feedback categorization: 1/1 (met).
- Recommendation revision: 0/2.

## 5. Reporting and protocol - G7 FAIL

- 33 metric entries (17 candidate, 16 baseline) have an undefined
  single-scenario confidence interval.
- G3's executed denominator (19 stages) differs from the pre-registered
  denominator (17 scenarios).
- The private report contains per-template-family breakdowns, which the
  public-reporting contract excludes; no such breakdown is reproduced here.

## 6. Areas without a recorded failure

- **G0 corpus integrity:** PASS (hashes matched, 20/20 cases loaded, no truth
  labels before freeze, schedule read disclosed).
- **G1 run completeness:** PASS (23/23 stages per method, failures retained in
  denominators).
- **G5 evidence grounding:** PASS (80/80 candidate references; 244/244
  baseline references).
- **Runtime:** 0 errors, 0 timeouts, 0 retries, 23/23 schema-valid per method.
- **Cost:** $0.00 reported; no provider constructed; no paid inference.

## 7. Handoff disposition

- These categories are for owner routing to the responsible workstreams.
- A remediation claim must be supported by aggregate evidence and must not
  cite a private case.
- A regression re-run on this corpus may only be used to assess regression. It
  cannot produce a new qualification result. A new independent result needs a
  new corpus (or corpus version), a new pre-registration and owner
  authorization.
- The original `not_qualified` verdict stands until such a new independent
  qualification says otherwise.
