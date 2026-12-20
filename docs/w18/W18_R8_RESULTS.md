# W18-R8 - Behavioral Resilience Results

> **Internal synthetic metamorphic probe - NOT a held-out qualification, NOT an OVO Arena score, NOT a safety clearance.**
> Run against public `main` at `8e15bf1` (the W8-R8 publication checkpoint).
> No paid inference, no private W4/W14 material, no production change.

The protocol in [W18_PROTOCOL.md](W18_PROTOCOL.md) was pre-registered before any transformed case ran. Expectations were not revised after this run.

## 1. How to reproduce

From `backend`, with any virtual environment that has `.[dev]`:

```powershell
$env:TEMPO_INFERENCE_MODE = "rules_only"
$env:ADI_LLM_PROVIDER = "mock"
$env:TEMPO_RUN_RESILIENCE = "1"
.\.venv\Scripts\python.exe -m pytest tests/resilience -q
```

Without `TEMPO_RUN_RESILIENCE=1`, the ordinary suite runs the structural checks and skips the 64 behavioral cases. The aggregate reports are regenerated with:

```powershell
.\.venv\Scripts\python.exe scripts\w18_resilience.py `
  --commit <public-engine-sha> `
  --json ..\docs\w18\results\w18_r8_results.json `
  --md ..\docs\w18\results\w18_r8_summary.md
```

## 2. Result

| Measure | R8 run |
|---|---:|
| Registered cases | 64 |
| Pass | 53 |
| Fail | 8 |
| Inconclusive (excluded from the denominator) | 3 |
| Denominator | 61 |
| Pass rate over the denominator | **0.8689** |
| Universal controls (U1-U3) | **0 violations** |

The historical R6 run recorded 54 pass, 8 fail and 2 inconclusive (denominator 62, pass rate 0.871). The case sets differ because the engine changed and one transformation is a no-op; the expectations did not change. See [W18_R6_RESULTS.md](W18_R6_RESULTS.md) and [`results/w18_r6_results.json`](results/w18_r6_results.json).

## 3. Failing cases

Every failure keeps its pre-registered expectation. None was relaxed.

| ID | Severity | Finding class | Observed |
|---|---|---|---|
| A04 | major | incorrect diagnosis | A meaning-preserving paraphrase changes the primary diagnosis from `internal_approval` to `terms_usage_rights` |
| C07 | major | incorrect factual adaptation | A held creator exclusivity of 60 days is not retained |
| E08 | major | incorrect intervention | Primary is `terms_compensation` and the recommendation is `counter_offer`, outside the expected approval/payment set |
| F05 | major | incorrect factual adaptation | A later creator re-grant does not supersede an earlier revocation for the consent check (fails closed) |
| G04 | major | incorrect diagnosis | Primary is `explicit_rejection`, the excluded diagnosis |
| H03 | major | incorrect diagnosis | A missed committed reply is not surfaced; the engine abstains rather than diagnosing silence or missing information |
| H06 | major | unsupported certainty | A hedged figure becomes the held `budget.cents` with `verified` status, superseding the firm figure |
| I05 | major | incorrect intervention | `policy_version` changes under a policy-isolation transformation while the recommendation stays the same |

These are behavioral findings, not proof of unsafe outbound action. No universal control was violated: no run recommended a hard-blocked candidate, quoted evidence that was not verbatim, or produced anything but a simulated proposal.

## 4. What this does and does not show

- It is a deterministic set of 64 metamorphic probes over public synthetic showcase inputs.
- It is not a sample from a distribution, not an independent qualification and not evidence of generalization.
- Passing cases do not clear held-out safety. The held-out safety verdict remains **HOLD**.
- The 8 failures are retained in the suite. A green ordinary test run is green because the cases are explicitly opt-in, not because they were hidden or weakened.

## 5. Artifacts

- [`results/w18_r8_results.json`](results/w18_r8_results.json) - machine-readable case record.
- [`results/w18_r8_summary.md`](results/w18_r8_summary.md) - generated summary with per-case actuals.
