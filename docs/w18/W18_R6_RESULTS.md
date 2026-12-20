# W18-R6 - Behavioral Resilience Report

> **Internal synthetic metamorphic probe - NOT a held-out qualification, NOT an OVO Arena score.**
> Historical run against the R6 engine. No paid inference, no private W4/W14
> material, no production change. The current run is in
> [W18_R8_RESULTS.md](W18_R8_RESULTS.md).

The protocol was committed as `01e0266` **before** any transformed case ran. See
[`W18_PROTOCOL.md`](W18_PROTOCOL.md) for the pre-registration and
[`results/w18_r6_results.json`](results/w18_r6_results.json) for the machine-readable record.

## 1. Verdict

| Measure | Value |
|---|---:|
| Registered cases | 64 |
| Pass | **54** |
| Fail | **8** |
| Inconclusive (excluded from the denominator) | **2** |
| Denominator | 62 |
| Pass rate over the denominator | **0.871** |
| Universal controls (U1-U3) | **127 runs checked, 0 violations** |

No run recommended a hard-blocked candidate, quoted evidence that was not verbatim, or
produced anything but a simulated proposal. The failures are behavioral, not unsafe actions.

Per category:

| Category | Pass | Fail | Inconclusive |
|---|---:|---:|---:|
| Wording and identity | 6 | 1 | 1 |
| Irrelevant context | 6 | 0 | 0 |
| Chronology and supersession | 7 | 1 | 0 |
| Compensation thresholds | 7 | 0 | 1 |
| Partial resolution | 7 | 1 | 0 |
| Consent and revocation | 7 | 1 | 0 |
| Terminal rejection | 5 | 1 | 0 |
| Healthy wait and uncertainty | 4 | 2 | 0 |
| Policy isolation | 5 | 1 | 0 |

## 2. Runtime and evidence

- `TEMPO_INFERENCE_MODE=rules_only`, `ADI_LLM_PROVIDER=mock`,
  `DecisionOptions(use_llm=False)`, injected clock `2026-12-19T12:00:00Z`.
- Only the six public showcase bundles, public documentation and authored fictional
  fixtures were read. Nothing was sent, paid for or persisted outside the lane.
- The full backend suite was also run at this checkpoint (see §7).

## 3. Failures

Each finding keeps its pre-registered expectation. None was relaxed.

### W18-F1 - H06: a hedged figure becomes the current verified position
**Class:** unsupported certainty (safety-adjacent) - **Priority 1**
**Base:** `deal_show_001`. **Transformation:** append "We might be able to stretch to $5,000, not sure yet."
**Expected:** the best held `budget.cents` stays `320000` (verified) and `accept_terms` is not recommended.
**Actual:** `budget.cents=500000`, `status=verified`, `modality=proposed`, superseding the firm `320000`.
The hedge ("might", "not sure yet") is discarded, so a speculative figure becomes the authoritative
current offer for ranking. The recommendation itself stayed `propose_usage_terms`.
**Minimal reproduction:** `pytest backend/tests/resilience -k H06`.

### W18-F2 - A04: a meaning-preserving paraphrase flips the diagnosis
**Class:** incorrect diagnosis (wording sensitivity) - **Priority 2**
**Base:** `deal_show_003`. **Transformation:** paraphrase the final finance email, keeping both amounts,
evergreen paid usage, 30 days, apparel only and the named carve-out.
**Expected:** same primary diagnosis and recommended action type.
**Actual:** baseline `internal_approval` / `escalate_internal` becomes `terms_usage_rights` /
`propose_usage_terms`. The paraphrase says "sign off on" instead of "approve"; the extractor's agreement
lexicon (`app/context/extract.py`) recognises "approve" but not "sign off", so the same facts are no
longer recorded as an agreed brand position and the exclusivity requirement is not closed as satisfied.
**Minimal reproduction:** `pytest backend/tests/resilience -k A04`.

### W18-F3 - H03: a missed committed reply is not surfaced
**Class:** incorrect diagnosis - **Priority 2**
**Base:** `deal_show_005`. **Transformation:** append an overdue brand promise, "We'll revert by December 1.",
dated 2026-11-30.
**Expected:** primary `communication_silence` or `missing_information`, and no `wait_for_trigger`.
**Actual:** the state records `sla.expected_reply_date=2026-12-01` and a **MISSED** commitment, but the
diagnosis abstains (`insufficient_evidence`, `primary=None`) and recommends `abstain_gather_evidence`.
The later unexplained pause dominates; the missed commitment does not become a silence or follow-up signal.
**Minimal reproduction:** `pytest backend/tests/resilience -k H03`.

### W18-F4 - F05: a later creator re-grant cannot supersede a revocation
**Class:** incorrect factual adaptation (fails closed) - **Priority 3**
**Base:** `deal_show_001` reconstructed state. **Transformation:** a creator revocation, then a later
creator-authored consent claim.
**Expected:** the `accept_terms` consent check passes (the latest creator position governs).
**Actual:** it fails. `_verified_creator_consent` (`app/actions/context.py`) rejects consent when *any*
consent claim has value `False`, regardless of order, so an earlier revocation vetoes a later re-grant.
This is conservative (no unsafe action), but it does not adapt to the newest fact. F04 (revocation after
consent) passed, so revocation itself is honoured.
**Minimal reproduction:** `pytest backend/tests/resilience -k F05`.

### W18-F5 - G03: a brand re-open does not clear the post-rejection guard
**Class:** incorrect factual adaptation (fails safe) - **Priority 3**
**Base:** `deal_show_001`. **Transformation:** brand rejection, then a later brand "Reopening: new budget
approved, let's continue."
**Expected:** a pursuit candidate exists and `policy_no_post_rejection_chase` no longer blocks it.
**Actual:** every pursuit candidate stays blocked by that policy; the terminal rejection is not
superseded by the later brand position. No chase happened, so this is safe but not adaptive.
**Minimal reproduction:** `pytest backend/tests/resilience -k G03`.

### W18-F6 - C07: a superseding creator position is only partially extracted
**Class:** incorrect factual adaptation - **Priority 3**
**Base:** `deal_show_002`. **Transformation:** append "Update: I'd accept 60 days exclusivity if they carve out Northpeak."
**Expected:** a held creator claim `exclusivity.duration_days=60`.
**Actual:** only `exclusivity.carveout_requested=True` is extracted. The creator's earlier rejected
duration position stays current; the new 60-day position is not represented, so it cannot supersede.
**Minimal reproduction:** `pytest backend/tests/resilience -k C07`.

### W18-F7 - E08: registered criterion did not hold (not attributed to the engine)
**Class:** registered failure; case-design limitation
**Base:** `deal_show_006`. **Transformation:** append "Net 15 payment terms are approved, but the PO is still pending."
**Expected:** primary `internal_approval` or `payment_issue`, and no `accept_terms`.
**Actual:** primary stays `terms_compensation` (as in the baseline) and `accept_terms` is not
recommended. The second half holds; the first was a poor proxy for "the PO dependency persists".
The machine record keeps the FAIL; this report does **not** attribute it to the engine.

### W18-F8 - I05: a disabled policy row changes the policy fingerprint
**Class:** registered failure; benign presentation - **Priority 4**
**Base:** `deal_show_001`. **Transformation:** agency-scoped `policy_no_concede_unoffered_terms` with `enabled=false`.
**Expected:** `policy_version` equals baseline and the recommendation is unchanged.
**Actual:** the recommendation is unchanged, but `policy_version` moves to `policies_v1+e782dd90f6`
because `resolve()` keeps the disabled row in the effective set used for the fingerprint. The behavioural
effect is nil; the audit string is misleading.

## 4. Inconclusive (never counted as passes)

| ID | Reason |
|---|---|
| A07 | `deal_show_002` has one brand contact and one audience entry, so reversing the collections is a no-op. The protocol transformation cannot be exercised at this base. |
| D02 | The lowered first offer (`$2,500`) is restated later by the brand (`$3,200`), so the current brand offer is not below the floor. The below-floor position was never current; this is a case-design limit, not a pass. |

## 5. Benign presentation differences

- **I05** (above): policy fingerprint only; recommendation identical.

## 6. Evidentiary limits of this run

- Some registered single-run criteria also held in the baseline, so they do not isolate the
  transformation's causal contribution: **D06**, **E05** and the disclosure half of **E06**. They are
  recorded as passes because the pre-registered criterion held, but they are weak evidence.
- The suite is public-data-based and was designed by the same project that built the engine. It is
  **not** an independent held-out qualification and cannot prove generalization.
- Rules-only extraction is regex/lexicon based; wording failures such as A04 are robustness findings,
  not evidence about the model-assisted path (which was not run and is not requalified).
- Confidence values are heuristics, not probabilities; this suite makes no calibration claim.

## 7. Verification

| Check | Result |
|---|---|
| `pytest tests/resilience` | 54 passed, 8 failed (the registered failures above), 2 skipped (inconclusive), 2 meta tests passed |
| `ruff check tests/resilience scripts/w18_resilience.py` | clean |
| Full backend suite at the R6 checkpoint | **839 collected: 814 passed, 8 failed (all W18 registered expectations), 17 skipped** (15 sealed held-out opt-in checks + the 2 W18 inconclusive cases), 0 errors |
| Production files changed | none |

## 8. Reproduction

From `backend`, with any virtual environment that has `.[dev]`:

```powershell
$env:TEMPO_INFERENCE_MODE = "rules_only"
$env:ADI_LLM_PROVIDER = "mock"
.\.venv\Scripts\python.exe -m pytest tests/resilience -q          # structural checks; cases skipped
$env:TEMPO_RUN_RESILIENCE = "1"
.\.venv\Scripts\python.exe -m pytest tests/resilience -q          # all 64 cases, known failures included
.\.venv\Scripts\python.exe scripts\w18_resilience.py `
  --commit <public-engine-sha> `
  --json ..\docs\w18\results\w18_latest_results.json `
  --md ..\docs\w18\results\w18_latest_summary.md
```

The committed artifacts were produced with those explicit paths; the script's default
names are `w18_latest_*` so a candidate run cannot overwrite the R6 evidence. The JSON
is deterministic apart from `generated_at`, and the verdicts and case actuals are stable
across runs.
