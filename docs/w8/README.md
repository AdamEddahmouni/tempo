# W8 — System Integration, Release Consolidation & Reliability

W8 owns integration, release assembly and shared wiring. **Latest published checkpoint: W8-R8** (W11-R3 recovery, W4 governance, the R7 signoff/refusal safety fix, W16 viability and W19 intervention integrated). The repository remains a **pre-submission candidate**, not the final frozen submission. The final freeze is on **HOLD**: held-out safety is not cleared, model-assisted mode is not requalified, and owner decisions remain. See the [W8-R7 release report](W8_R7_RELEASE_REPORT.md) and the [W8-R8 review findings](W8_R8_REVIEW_FINDINGS.md). Historical W8-R6 and earlier reports are preserved below.

| Document | Contents |
|---|---|
| [W8_R7_RELEASE_REPORT.md](W8_R7_RELEASE_REPORT.md) | **W8-R7 recovery record:** W11-R3 and W4 governance integration, signoff/refusal safety findings, reproduced public metrics with denominator changes, qualification limits and verification |
| [W8_R8_INTEGRATION_REPORT.md](W8_R8_INTEGRATION_REPORT.md) | **W8-R8 report:** W16/W19 mounts, review corrections, real API outputs, live browser evidence, tests and rollback |
| [W8_R8_REVIEW_FINDINGS.md](W8_R8_REVIEW_FINDINGS.md) | Independent review of W16/W19 before correction: findings, recorded limitations and the planned fixes |
| [W8_R6_RELEASE_REPORT.md](W8_R6_RELEASE_REPORT.md) | **Authoritative W8-R6 report:** W11-R2 + W4-R4 integration, lineage, conflict decisions, reproduced public metrics, factual-response investigation, full verification, frozen runtime config, blockers and handoffs |
| [W4_R4_QUALIFICATION_HANDOFF.md](W4_R4_QUALIFICATION_HANDOFF.md) | Exact W4 candidate SHA, fresh-blind authorization preconditions, no-truth-access rules and reproduction commands |
| [W15_PUBLICATION_HANDOFF.md](W15_PUBLICATION_HANDOFF.md) | What changed since the published checkpoint, privacy review and incremental publication sequence |
| [W10_CAPTURE_READINESS.md](W10_CAPTURE_READINESS.md) | Capture HOLD status, mandatory labels, changed UI surfaces and capture do-nots |
| [W8_R4_QUALIFICATION_REPORT.md](W8_R4_QUALIFICATION_REPORT.md) | **Authoritative W8-R4 report:** W11 merge, full re-qualification on `7d0825d`, public evaluation comparison, D1–D12 + held-out safety clearance matrix, W4/W7/W9/W10 handoffs, GO/HOLD verdict |
| [W8_R3_RELEASE_REPORT.md](W8_R3_RELEASE_REPORT.md) | Historical W8-R3 release consolidation report: checkpoint lineage, `884dfa8` backend tree-equivalence proofs, W10 observation fixes, consolidated W7/W4/E2 evidence, `AUD-001`..`AUD-022` closure matrix, and W11 release gate |
| [W10_DEMO_HANDOFF.md](W10_DEMO_HANDOFF.md) | Final W8-R3 -> W10 demo beats, W10 provisional observation fixes, top-anchored crop rules (`$y = 0`), dark-theme Playwright compatibility, and qualification disclosures |
| [RUNBOOK.md](RUNBOOK.md) | Clean-checkout install, `TEMPO_INFERENCE_MODE` configuration (`rules_only` default vs optional `model_assisted`, qualified at `884dfa8` only), reproducible demo, and verification commands |
| [W8_R2_FINAL_RELEASE_REPORT.md](W8_R2_FINAL_RELEASE_REPORT.md) | Historical W8-R2 pre-qualification release report at engine checkpoint `884dfa8` |
| [W8_R2_RELEASE_REPORT.md](W8_R2_RELEASE_REPORT.md) / [W8_R2_INTEGRATION_INVENTORY.md](W8_R2_INTEGRATION_INVENTORY.md) | Historical W8-R2 branch reconciliation and remediation inventory |
| [INTEGRATION_MATRIX.md](INTEGRATION_MATRIX.md) / [INTERFACE_RECONCILIATION.md](INTERFACE_RECONCILIATION.md) | Original W0–W7 workstream merge order and 25 interface reconciliations |
| [POLICY_COVERAGE.md](POLICY_COVERAGE.md) / [RISK_REGISTER.md](RISK_REGISTER.md) | Supported policy catalog, enforcement semantics, and risk guards |
| [VERIFICATION_REPORT.md](VERIFICATION_REPORT.md) / [W4_HANDOFF.md](W4_HANDOFF.md) | Initial W8 integration verification scenarios and W4 driver handoff |

## Historical W8-R3 readiness summary

- **Visual & Commercial Integration Complete:** W6-V2 obsidian dark executive frontend (`8f913a8`) is merged (`50b94ae`) with all four W10 provisional capture observations resolved and covered by `80` passing frontend tests (`7` files), clean `tsc --noEmit`, clean production Vite build, and live Playwright browser qualification.
- **Backend Provenance (W8-R3):** `backend` and `contracts` were byte-identical to `884dfa8` through W8-R3 (`719` tests). **W8-R4** merged W11's safety fixes, so the integrated backend now differs from `884dfa8` (`745` passed, `14` skipped, `ruff` clean; held-out and model-assisted results stay attributed to `884dfa8`).
- **Qualification Evidence Consolidated:** Public-safe W7 live qualification (`2e09dac`, Stages A–C PASS, modest gains, `$0.159353` reported / `$0.180349` worst case), W4 blind held-out qualification (`0ef343e` + transparency addendum, `29` scenarios / `34` stages, `$0.030655` reported / `$0.042533` worst case), and sanitized W7 E2 Adaptive Data pilot (`b3cc89b`, `60` rows generated, `0` accepted, `4.0` credits, declined, no training) are integrated with zero private data or rejected raw rows.
- **Active Release Gate (W8-R4):** GO for the integrated candidate; HOLD for the final freeze (`W8_R4_QUALIFICATION_REPORT.md` §1, §11), followed by one-step `arena/answers.json` post-freeze regeneration (`W8_R3_RELEASE_REPORT.md` §7).
