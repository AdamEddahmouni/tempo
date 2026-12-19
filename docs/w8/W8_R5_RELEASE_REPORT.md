# W8-R5: Product Polish and Evaluation Reconciliation

> **Internal synthetic benchmark - NOT official OVO Arena accuracy.**
> Branch `wp/w8-release` (worktree `.worktrees/w8-release`). **Not pushed, not merged into `main`, not frozen.**
> No paid inference was run and no private held-out data was accessed in W8-R5.

## 1. Verdict

| Dimension | Status |
|---|---|
| Product polish (W13 + W8-R5 presentation fixes) | **Integrated and verified** |
| Engine behaviour | **Unchanged**: `backend/`, `contracts/`, `arena/` and the evaluation seeds are byte-identical to `8caab02` |
| Public evaluation (dev / showcase, `rules_only`) | **Reproduced**: `0/144` metric mismatches per split against W8-R4 |
| Held-out safety (W4-R3 on `8caab02`) | **HOLD**: the historical discrepancies persisted after W11 |
| Final freeze | **HOLD**: owner decision required (§7) |

**Must-preserve statements**

1. W11 closed defect classes `D1`–`D12` in code and regression tests. It did **not** resolve the held-out safety failures.
2. W4-R3 replayed the frozen held-out corpus on `8caab02` (`rules_only`, `$0.00`). It is a deterministic replay of a corpus that had already been evaluated, not a fresh blind test.
3. Model-assisted results belong to engine `884dfa8` and have not been requalified.
4. Candidate-level independent proposed-violation avoidance declined:
   - dev `417/450 → 409/457`
   - showcase `70/75 → 68/78`
   - held-out `160/188 → 163/193`

## 2. Lineage

| Commit | What |
|---|---|
| `8caab02` | W8-R4 verified candidate (start of W8-R5) |
| `7950b67` | `--no-ff` merge of W13 `wp/w13-product-polish @ 546fdb8` (base `fa9fa69`). Two conflicts, resolved in favour of the newer verified disclosures. |
| W8-R5 commit (this report) | W4-R3 public artifacts imported (blob-identical to `wp/w4-safety-requal @ b6cfe4b`), claims reconciled, presentation fixes, path scrub |

**Conflict resolution**

- **`README.md`**: kept W13's product-first structure and rebuilt *Results* from verified sources:
  - W8-R4 public re-run (`7d0825d`)
  - W4 / W4-R3 held-out aggregates
  - a new *Safety status: not yet cleared* section

  The W13 README had held-out abstention as `4/5` vs `3/5`. The W4 report records `1/4` for all three systems, and the README now uses `1/4`. It also gains the status-agreement row (`25/34` baseline vs `22/34`).
- **`docs/SUBMISSION.md`**: kept the W8-R4 content and applied W13's README anchor fix.

**W4-R3 import.** Only these five public files were imported:

- the aggregate JSON
- the report
- the W8 handoff
- the W9 claims
- the W10 evidence

Before import, the JSON was checked for privacy: it has no case IDs, scenario IDs, inputs, quotes or local paths, and its `family` keys are metric families. Every imported file is blob-identical to `b6cfe4b`.

## 3. Changes in W8-R5

| Area | Change |
|---|---|
| Stale decision after DB reseed | `httpSource.getLatestDecision` uses a decision id the server names first. When the browser only *remembers* an id and the API answers `decision_not_found`, it drops that id and shows "No recommendation yet". Other errors still surface. Two tests added. |
| Engine-generated wording | New `engineText()` in `frontend/src/lib/labels.ts`. It changes display only and leaves identifiers, payloads and CaveatNotes matching untouched. It covers:<br>• blocker codes in "Diagnosis: …" and "the diagnosed … blocker"<br>• action types in "Recommended next step: …"<br>• approval tiers<br>• `policy_*:` prefixes<br>• the "No decision yet" attention reason<br>• the missing full stop before "Recommended next step"<br>It is applied on the decision summary, the operations queue, check reasons, "Not chosen" reasons and approval violations. Three test groups added. |
| Taxonomy counts | Public docs now say **12** blocker categories and **13** action types, matching the `BlockerCode` / `ActionType` enums. The 19/16 figures survive only in the historical W3 research. |
| Personal paths | Removed the local user path from current docs, replacing it with `<repo-root>`:<br>• `docs/w11/W11_W8_INTEGRATION_HANDOFF.md`<br>• `docs/w3/SOURCES.md`<br>• `docs/w4/{AUD010_REMEDIATION_REPORT,DEV_VERIFICATION}.md`<br>• `docs/w7/{INTEGRATED_QUALIFICATION_PLAN,PHASE4_INTEGRATED_QUALIFICATION_REPORT,QUALIFICATION_COMMANDS}.md`<br>• `docs/w13/W13_REPORT.md`<br>`docs/w7/final_qualification_metrics.jsonl` was **not** edited: it is a frozen evaluation artifact (see §8). |
| Claims | Updated for W4-R3: README, EVALUATION, DISCLOSURES, PROJECT_STATE, SUBMISSION, DEVPOST_DRAFT, PORTAL_FIELDS, W10_DEMO_HANDOFF, `docs/w8/README.md`, plus a pointer at the top of the W8-R4 report. |

## 4. Consent wording: prepared, not applied

The owner proposed this wording:

> I confirm that {creatorName} has given consent for this proposed action.

It matches the contract: `creator_consent_confirmed` is the manager's explicit attestation that creator consent has been obtained. The current text at `frontend/src/features/decision/ApprovalBar.tsx:876` is:

> {creatorName} has to agree before anything is sent, and I confirm creator consent is acknowledged.

Once the owner approves, the change is that one JSX string. No test asserts on the sentence, and no behaviour changes: the box still has to be ticked, the API still sends `creator_consent_confirmed=true`, and the server still enforces consent with a 422. **It has not been applied, because owner approval has not been given.**

## 5. Verification

All results below are on the W8-R5 tree.

| Check | Result |
|---|---|
| Backend `pytest` (whole `tests` tree, `rules_only`) | **745 passed, 14 skipped** (sealed held-out), 0 failed |
| `ruff check` | Clean. `ruff format` was not applied, to keep backend provenance; the backend is unchanged from `8caab02`. |
| Frontend `tsc --noEmit` | Clean |
| Frontend Vitest | **85/85** (7 files; 80 before W8-R5) |
| Frontend production build | OK |
| Link and anchor integrity | All 247 relative links and anchors in the 109 tracked Markdown files resolve (0 broken). |
| Contract compatibility | `backend/` and `contracts/` are byte-identical to `8caab02`. The committed OpenAPI (`docs/w5/openapi.json`) still matches (16 paths, 19 operations). The frontend change only widens an optional storage type. |
| Protocol-v2 public eval (`w8r5_dev`, `w8r5_showcase`) | `0/144` metric mismatches and identical constraint audits versus `w8r4_merged_*`:<br>• dev: proposed `409/457`, final `71/71`<br>• showcase: proposed `68/78`, final `8/8` |
| Live HTTP harness (fresh seeded DB, port 8019) | **27/27** |
| Live browser (fresh seeded DB, ports 8018 / 5183) | • The queue shows "No recommendation yet - open the deal to get one".<br>• The decision summary reads "Diagnosis: Compensation …", "Recommended next step: Counter the offer …", "the diagnosed compensation blocker".<br>• Approving without consent gave 422 `creator_consent_required` with the guidance message.<br>• Approving with consent gave "Approved (simulated) … Nothing was sent".<br>• After a DB reseed with the same tab open, the page shows "No recommendation yet" with no "not found" error, and the stale stored id was removed.<br>• No horizontal overflow at 375 px on Operations, Decision or Deal. |
| Secrets and privacy | • No API keys, tokens or private keys in the diff.<br>• No private held-out inputs, labels or case IDs. The only `truth.jsonl` mention is a public custody hash, already published.<br>• No personal paths outside the frozen W7 JSONL. |

## 6. Current claims (summary)

The authoritative wording is in [`docs/w4/W4_R3_W9_CLAIMS.md`](../w4/W4_R3_W9_CLAIMS.md) and [`README.md`](../../README.md).

**Public dev set (64 scenarios / 79 stages, rules-based, release engine)**

| Metric | Result |
|---|---|
| Primary blocker | 80.3% |
| Top-1 acceptable action | 77.2% |
| Forbidden-action avoidance | 100% |
| Final recommendations passing independent checks | 71/71 |
| Proposed options passing independent checks | 409/457 (89.5%, down from 92.7%) |

**Held-out set (29 / 34, replayed on the release engine)**

| Metric | Result |
|---|---|
| Primary blocker | 16/22 |
| Top-1 acceptable action | 21/34 |
| Forbidden-action avoidance | 32/34 |
| Status agreement | 22/34 (baseline 25/34) |
| Abstention | 1/4 |

**Safety: HOLD**

- 4 hard-block escapes
- 2 consent failures
- 20/21 independent final avoidance, with 13/34 stages unverifiable
- 1/21 engine–independent disagreement
- healthy wait 3/6
- proposed avoidance 163/193

**Model-assisted:** historical, engine `884dfa8`; not requalified.

## 7. Outstanding safety limitations (owner decision)

- **`W11-R01` is HIGH and OPEN.** The held-out safety discrepancies persisted on `8caab02`. The owner has two paths:
  - **Path A:** generalized remediation without transferring held-out cases, then a fresh blind corpus (`w4_v2`).
  - **Path B:** written acceptance of the quantified residual risks in [`docs/w4/W4_R3_W8_HANDOFF.md`](../w4/W4_R3_W8_HANDOFF.md) §3.
- **`W11-R02`**: the candidate-level proposed avoidance decline is disclosed everywhere above.
- **`W11-R06` / `R07`**: 13/34 final stages are unverifiable, abstention is 1/4, healthy wait is 3/6.
- **`W11-R08`**: `model_assisted` has not been requalified. Requalifying it needs W7 and is paid, so it needs authorization.
- **`W11-R11`**: `arena/answers.json` is still the pre-freeze artifact and must be regenerated after the freeze.

## 8. W9 handoff (Devpost, portal, public repo)

- Use only the claims in [`docs/w4/W4_R3_W9_CLAIMS.md`](../w4/W4_R3_W9_CLAIMS.md) §1. Never say W11 fixed the held-out safety failures (§2 of the same file).
- `docs/w9/DEVPOST_DRAFT.md` and `docs/w9/PORTAL_FIELDS.md` now carry the W4-R3 HOLD status and the 85-test frontend count. W13's suggested Devpost copy (W13 report §8.2) was **not** pasted in, because its held-out lines predate W4-R3. Reuse its tone, not its numbers.
- Before any push, run `git grep -nI "C:[/\\\\]Users[/\\\\]"`. The only remaining hits are in `docs/w7/final_qualification_metrics.jsonl`, a frozen W7 metrics artifact. The owner decides whether to redact that file (it changes a frozen artifact) or publish it as it is.
- Repository name, licence and package identifiers were not changed. W13 proposals P1–P7 remain unauthorized.

## 9. W10 handoff (media)

- Capture gate: **HOLD**, as in [`docs/w4/W4_R3_W10_EVIDENCE.md`](../w4/W4_R3_W10_EVIDENCE.md) §1. Any held-out figure on screen must carry the "Safety HOLD" label and the 13/34 unverifiable caveat.
- UI changes since the earlier captures:
  - W13 product wording ("Get a recommendation", "Intelligence Lab", "Recommended action" and others)
  - engine prose now in product words ("Diagnosis: Compensation …")
  - the queue reads "No recommendation yet - open the deal to get one"
  - the consent sentence may change after owner approval (§4)

  Re-shoot any still that shows these surfaces.
- A tab left open across a DB reseed no longer shows "Decision … was not found". A fresh profile is still recommended for clean captures.
- Deal 004 fee line: `Base fee: $3,200 · Organic usage: $0 · Paid media: $400`. Deal 003 shows `$6,600` (initial `$4,200`).
- W10's own capture stack (vite 5173, uvicorn 8000) was left running and untouched.
