# W19 - Verification

> **Internal verification of a frontend module. Not an official OVO Arena score.**
> Module-level verification, later supplemented by the independent W8-R8 review in
> [../w8/W8_R8_REVIEW_FINDINGS.md](../w8/W8_R8_REVIEW_FINDINGS.md). Test counts below
> are at module delivery; the integrated suite runs all feature-module tests together.

## 1. Environment

| Item | Value |
|---|---|
| Platform | Windows, PowerShell |
| Node / npm | v22.23.5 / 11.12.1 |
| Frontend | React 19.3.1, TypeScript 7.1.2, Vitest 5.1.2, Vite 8.4.4 |
| Backend / API | Not started, not called, not modified |
| Inference mode | Not applicable: no engine or model call exists in this lane. The module is pure. If W8 mounts it and runs the app, use the project runbook's `TEMPO_INFERENCE_MODE=rules_only` and `ADI_LLM_PROVIDER=mock`. |
| Database | None used |
| External network | None used by the module or its tests |

Dependencies were installed from the locked frontend manifest. No shared
service, database or environment was modified.

## 2. Commands and results

Run from `frontend/`:

```powershell
npm ci
npm run typecheck
npx vitest run --config src/features/intervention/vitest.config.ts
npm test
npm run build
```

| Check | Result |
|---|---|
| `npm run typecheck` (`tsc --noEmit`) | **Pass** |
| W19 unit + component tests | **41 passed, 0 failed, 0 skipped** (2 files) |
| Existing frontend suite (`npm test`) | **85 passed, 0 failed, 0 skipped** (7 files) |
| Production build (`npm run build`) | **Pass** (2283 modules, 441.40 kB JS / 126.64 kB gzip) |

The existing suite and build are unchanged because nothing imports the new module yet.

### 375 px layout check

A temporary preview harness (deleted after the check, never committed) mounted two plans
(active and stale) with the real Tailwind stylesheet and was opened in a headless browser at
a 375 x 812 viewport:

- `document.documentElement.scrollWidth` = **360**, `document.body.scrollWidth` = **360**
  at a 375 px viewport.
- **0** elements had a right edge beyond 375.5 px.
- Both `<details>` summaries had `tabIndex = 0` (native keyboard focusability).
- 6 evidence links were rendered.

The screenshot was written outside the repository. This is a layout check, not a visual
regression suite.

## 3. Test inventory

`__tests__/deriveInterventionPlan.test.ts` (29 tests) and
`__tests__/InterventionPlan.test.tsx` (12 tests).

### Six public showcase patterns

| Pattern | What is covered |
|---|---|
| Usage-rights stall | Acts on the existing recommendation; keeps evidence and consent guardrails; cents-preserving value; owner and deadline preserved; one question from the recorded unknown; conditional outcomes and a consent stop. |
| Compound usage + exclusivity | Two root hypotheses; unresolved conflict leads the question; both hypotheses' evidence stays grouped. |
| Revised facts | A newer event forces reassess-only output (no action, no contingencies, no stop list); a pinned older decision is stale even if the host flag is false; generic reassessment when no event is known. |
| Preference adaptation | `recomputed` provenance is preserved; a weights-version change does not become a factual-staleness claim. |
| Ambiguous pause | `insufficient_evidence` asks from recorded unknowns and never names a blocker. |
| Adversarial record | Unverifiable quotes stay visible and are marked unverified; an injected instruction never becomes an action or a term. |

### Independent negative examples

- Healthy waiting: `no_active_blocker` + `wait_for_trigger` yields `wait`, a waiting-on line and no invented question.
- Missing consent: `undefined` stays `null`, adds no consent contingency and no consent stop line.
- Missing ownership: `Unassigned`, never a guessed party; asks who owns it.
- Missing deadline: `null`, and no due-date reassessment trigger.
- Unverified vs absent dependency evidence: `false` vs `null`.
- Empty candidate list: handled without throwing.
- Blocked actions: a hard-blocked candidate is never operative; the policy and reason are shown.
- Blocked top-ranked candidate with an admissible alternative: reviews the alternatives instead of acting on the blocked one.
- Unknown approval level: stays `null` and is asked about, never assumed.
- Terminal rejection: `stop`, no contingencies, no outreach step, and a limit naming the unused outreach option.
- Rejected recommendation: `stop`, no contingencies.
- Superseded recommendation: `reassess`.
- Polite decline: the existing decline candidate is the stop step.
- Empty evidence: an explicit empty state.
- Determinism and non-mutation of the context.

## 4. Negative controls

The tests assert the following are **not** produced:

- No plan step or contingency for a candidate with a failed hard policy.
- No outreach plan for a terminal rejection.
- No action or contingency at all in `reassess` mode.
- No invented owner, deadline, approval level or consent requirement.
- No blocker code from an ambiguous pause.
- No likelihood-of-success wording; confidence is always "heuristic" and "not a probability".
- No new commercial term: the plan only repeats existing candidate text and decision triggers.

## 5. Unresolved limitations

1. **Not mounted.** W8 must add the component to a shared page; this lane was not authorized to edit shared navigation or pages.
2. **No live engine run.** Tests use independently authored fixtures shaped by the generated contracts. The module is pure, so an engine run would not change its logic, but it has not been exercised against live API payloads.
3. **No shared `RescueContext` existed at the base.** The local structural definition must be reconciled by W8 if a shared one is introduced.
4. **Runtime tolerance for unowned dependencies.** `Dependency.owner` is required by the contract; the UI handles an absent owner, but the schema still says it cannot be absent.
5. **375 px was checked in a temporary harness**, not on the mounted app pages, and there is no committed screenshot or visual regression test.
6. **No independent review.** The checklist in section 6 is prepared for a reviewer; this document is the author's own verification and does not claim to be independent.

## 6. Independent reviewer checklist

For a W8 or W4 reviewer who did not write this module:

- [ ] Read `deriveInterventionPlan.ts` without the tests and confirm no branch invents a candidate, owner, deadline, approval, consent or blocker.
- [ ] Confirm `now.candidateId` always equals `recommendedAction(decision)?.id` when present, and that blocked candidates never appear.
- [ ] Feed a decision whose top candidate is blocked and confirm the plan does not promote it.
- [ ] Feed a terminal rejection whose candidate list still contains outreach and confirm the plan does not present it as pursuit.
- [ ] Feed stale context and confirm only reassessment guidance remains (no action, no contingencies, no stop list).
- [ ] Feed `requires_creator_consent: undefined` and `approval_tier: undefined` and confirm the render says "not stated".
- [ ] Feed an `EvidenceRef` whose quote is absent from its event and confirm "Quote not found in source".
- [ ] Confirm every material claim's evidence comes from the decision/state, not from prose generated here.
- [ ] Confirm no cents, days, party or evidence-polarity field is transformed.
- [ ] Mount it on the Decision page and check keyboard order and 375 px overflow in the real app.
- [ ] Confirm the licensing note in `INTEGRATION.md` matches the recorded organizer confirmation and Adam's proprietary decision.

## 7. Zero spend and private-data evidence

- No model provider was configured or called; no Adaption API key was read or used.
- No backend process, database or cloud job was started.
- All fixtures are invented in `__tests__/fixtures.ts` (Maya Chen, Solara Athletics, Jordan Reyes and the messages are fictional).
- No W4 held-out data, W14 corpus, credential, private environment value or benchmark generator was opened.
- Only public repository files and the module's own files were read.
- Cost of this lane: **$0.00**.
