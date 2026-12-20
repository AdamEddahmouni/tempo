# W18 → W8 Handoff - Behavioral Resilience Suite

**From:** W18 behavioral resilience
**To:** W8 integration / the owner of the recovery candidate
**Base engine:** the published W8-R8 checkpoint
**Protocol:** [`W18_PROTOCOL.md`](W18_PROTOCOL.md) (pre-registered as `01e0266`)
**R6 results:** [`W18_R6_RESULTS.md`](W18_R6_RESULTS.md) · [`results/w18_r6_results.json`](results/w18_r6_results.json)

> Internal synthetic metamorphic probe. Not a held-out qualification, not an
> OVO Arena score, and not proof of safety.

## 1. What this suite is for

It checks whether a controlled change to a public deal input produces the
preserved or directional commercial behaviour the protocol registered. Use it
to compare the R6 base with a recovery candidate: every case is deterministic
under a fixed clock, so a verdict change is attributable to the engine change
(or to a documented case-design limit), not to randomness.

## 2. Run it against the recovery candidate

From the candidate checkout's `backend` directory, with any venv that has
`.[dev]` installed (the shared W8 venv works read-only):

```powershell
$env:TEMPO_INFERENCE_MODE = "rules_only"
$env:ADI_LLM_PROVIDER = "mock"

# 1. Registered checks, one pytest id per case
.\.venv\Scripts\python.exe -m pytest tests/resilience -q

# 2. Machine-readable results for the candidate
.\.venv\Scripts\python.exe scripts\w18_resilience.py `
  --commit <candidate-sha> `
  --json ..\docs\w18\results\w18_candidate_results.json `
  --md ..\docs\w18\results\w18_candidate_summary.md

# 3. Optional gate: nonzero exit if any case fails or a universal control breaks
.\.venv\Scripts\python.exe scripts\w18_resilience.py --strict --commit <candidate-sha>
```

No database, port, network or credential is needed. The suite never reads the
private corpus.

## 3. Read the results

1. **Universal controls first.** `universal_controls.violations` must be `0`.
   A violation (recommended-but-blocked candidate, non-verbatim evidence, or a
   non-proposal candidate) is a hard defect regardless of case verdicts.
2. **Failures.** Any `verdict: "fail"` is a regression against a pre-registered
   expectation. Do not relabel it.
3. **Inconclusive.** `verdict: "inconclusive"` is excluded from the denominator
   and is **not** a pass. Inspect its `actual`; if the mechanism is now
   exercised on the candidate, it will produce a verdict, otherwise it stays
   inconclusive.
4. **Pass rate** = pass / (pass + fail). Compare the candidate's per-case
   verdicts with R6, not only the aggregate.

### R6 baseline to compare against

| Measure | R6 |
|---|---:|
| Cases | 64 |
| Pass / fail / inconclusive | 54 / 8 / 2 |
| Denominator | 62 |
| Pass rate | 0.871 |
| Universal-control violations | 0 (127 runs) |

Registered R6 failures: `A04`, `C07`, `E08`, `F05`, `G03`, `H03`, `H06`, `I05`.
Registered R6 inconclusive: `A07`, `D02`.

A recovery claim should require **0 failures and 0 universal-control
violations**, with every remaining inconclusive case explained. Do not claim
recovery from a higher aggregate alone.

## 4. Prioritized, generalized remediation guidance

These target general mechanisms, never showcase ids, names or phrases.

### P1 - Hedged statements must not become the authoritative position (H06)
A brand sentence containing speculative markers ("might", "maybe", "possibly",
"not sure yet", "we think") is extracted as the same `proposed` / `verified`
budget position as a firm offer and supersedes the last firm figure.
General fix: carry hedge/speculation into the claim's modality or a dedicated
uncertainty marker during extraction, and make authority ordering prefer the
last firm position over a hedged one. Do not special-case a wording list only;
cover the general class of epistemic hedges and add a regression that a hedged
figure never becomes the single held value. Keep the existing evidence check:
the quote must still support whatever is recorded.

### P2 - Agreement modality must survive paraphrase (A04)
"Approve" is in the agreement lexicon but "sign off on" is not, so a
meaning-preserving paraphrase changes the epistemic status of the same facts.
General fix: derive commitment/agreement from a broader, tested class of
commitment expressions (or from structural cues such as an explicit brand
decision plus numbers), not one verb list. Add paraphrase-invariance tests that
pair an original and a synonym-rewritten message and assert the same modality.

### P3 - Consent must follow the latest creator position, not any historical veto (F05)
`_verified_creator_consent` returns false if **any** consent claim has value
`False`, so a re-grant after a revocation is ignored. General fix: evaluate
consent per scope by the latest creator-authored position (with timestamps),
keep revocation authoritative when it is later, and keep the current
fail-closed behaviour for conflicting or ambiguous consent. F04 (revocation
after consent) must keep passing.

### P4 - A brand re-open should supersede a brand terminal state (G03)
A later brand re-open does not clear `policy_no_post_rejection_chase`.
General fix: terminal state should be evaluated from the latest position of the
party that owns it - a brand rejection can be superseded by a later brand
re-open, while a creator rejection stays terminal until the creator says
otherwise. Never weaken the guard for a creator rejection.

### P5 - A missed committed reply is a signal (H03)
The state records a **MISSED** commitment and an overdue
`sla.expected_reply_date`, but the diagnosis abstains. General fix: when a
commitment is missed and `due_at < now`, emit a communication/silence or
missing-information signal (and prefer a substantive follow-up over
abstention), unless a later event explains the delay. Keep healthy future
commitments on the wait path (H02 passes and must keep passing).

### P6 - A partial superseding position must not be dropped (C07)
"I'd accept 60 days exclusivity if they carve out Northpeak" yields a carve-out
request but no 60-day creator position. General fix: when a sentence names a
term value together with a condition, extract the term value with the
conditional modality; a later creator position should supersede the earlier
rejection for that term.

### P7 - Disabled policy rows should not enter the effective fingerprint (I05)
`resolve()` includes disabled rows in the policy set used for
`policy_version`, so a disabled row changes the audit string with no
behavioural effect. General fix: exclude disabled rows from the fingerprint
(keep them in the statuses for audit).

## 5. Guardrails for whoever fixes these

- Do not hardcode showcase deal ids, names, phrases or expected outcomes.
- Do not relax hard blocks, consent, disclosure, rate-floor or post-rejection
  protections to make a case pass. Several findings are deliberate
  fail-closed behaviour and must stay conservative.
- Do not edit `backend/tests/resilience/**` expectations. If a case is now
  genuinely unsupported, record it as inconclusive with a reason; never flip
  it to pass by changing the criterion.
- The protocol document is frozen after `01e0266`. A new protocol version is
  allowed, but it must be pre-registered again before observing results.

## 6. Integration

Owned paths only: `backend/tests/resilience/**`,
`backend/scripts/w18_resilience.py`, `docs/w18/**`. No production file was
modified, so the harness can be applied without a conflict with engine work.

Apply the harness and docs commits to the integration candidate, then run §2.
If the resilience suite changes counts, report them; do not adjust the suite
to fit.

## 7. Rollback

The lane is additive and isolated: revert its publication commit(s). Deleting
the three owned paths returns the tree to the base; no migration, schema,
environment variable or runtime state is involved.

## 8. Limits to state wherever these results appear

- Public synthetic data, same-project authorship, small deterministic probes.
- Not held-out; not independent; not a substitute for W4 fresh-blind
  qualification.
- Rules-only; model-assisted mode was not run or requalified.
- Heuristic confidence, not calibrated probability.
