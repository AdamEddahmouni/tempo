# W8-R8: Independent review findings for W16 and W19

> Written by the W8 integration owner **before** any correction was made. These are the findings
> of a reviewer who did not write either module; the authors' own verification is in
> `docs/w16/VERIFICATION.md` and `docs/w19/VERIFICATION.md`. Corrections were applied before
> publication.

## Scope and method

- **W16** (commercial viability) and **W19** (intervention planner) were delivered as
  frontend-only modules and reviewed after integration onto the R7 runtime.
- Read both lanes' INTEGRATION/VERIFICATION docs and the complete production and test diffs.
- Ran both derivations on **real API payloads** (disposable seeded database, local API,
  `rules_only` / `mock`) for all six showcase deals, and again for Deal 003 after posting the
  public bundle's revised finance event.

## What passed review

| Check | Result |
|---|---|
| Ownership boundaries | Both modules stayed inside their feature directory and docs; no shared file was edited before integration |
| Hidden shared-file edits | None (no contract, router, nav, style, `package.json`, lockfile, backend or schema change) |
| New dependencies | None |
| Scenario-specific production logic | None: grep of production files for showcase ids, names, brands and expected dollar amounts is empty |
| Lane suites on the integrated tree | W16 55/55, W19 41/41, existing 85/85, typecheck passes (counts at review time) |
| Money handling | Integer cents throughout; alternatives never summed; contradictory values produce `unknown`; currency preserved |
| Attribution of facts | Brand offer only from brand-owned claims; manager ask kept as target; profile floor only as fallback |
| Consent | W16 `consent.established` is always `false`; W19 renders unknown consent/approval as "not stated" |
| Blocked candidates | Neither module can make a hard-blocked candidate operative (`recommendedAction` returns `null` for a blocked recommendation) |
| Owners and deadlines | W19 shows `Unassigned` / `No deadline recorded`; `Dependency.owner` untouched |

### Real R7 commercial outputs (no value hardcoded)

| Figure | Deal 003 (initial) | Deal 003 after $6,600 finance event | Deal 001 |
|---|---|---|---|
| Brand offer | $4,200 | $6,600 | $3,200 |
| Creator base | $4,000 | $4,000 | $3,200 (manager-stated rate, `ask-as-base`) |
| Creator profile floor | $4,000 | $4,000 | $2,800 |
| Applicable rights | $2,100 | $2,100 | $900 (180-day paid media) |
| Package minimum | $6,100 (**computed**) | $6,100 (computed) | $4,100 (computed) |
| Manager target | $6,300 | $6,300 | none |
| Gap | **$1,900 shortfall** | $500 above minimum (and $300 above target), "not creator consent" | $900 shortfall |
| Exclusivity | 90 requested / 30 cap / **60 over**; Ridgeway Running **outstanding** | 30 / 30, within; Ridgeway **covered** | none recorded |
| Other rights options | - | - | 90-day option **unpriced** (not applicable to the 180-day request) |

The new Deal 003 decision after the finance event is `internal_approval` → "Ask for an internal decision" (creator consent escalation). A positive monetary comparison does not become approval.

## Findings

| ID | Lane | Severity | Finding | Evidence |
|---|---|---|---|---|
| R8-F1 | W16 | **Material** | Every figure is derived from the current `detail.state`, but whenever the *decision* is stale the panel prefixes the headline "Out of date." and says "Re-run before relying on these numbers". After the finance event it read "Out of date. Brand offer $6,600 is $500 above…" although $6,600 is current. Current information is mislabelled as outdated; what is out of date is the recommendation | live probe on the superseded Deal 003 decision |
| R8-F2 | W16 | Minor | Stale reasons expose raw internal event ids ("A newer event (evt_…) arrived") | `deriveViability.ts` staleness block |
| R8-F3 | existing | **Material** | `TermGap`'s "Fee" row compares the brand offer only with the creator's **profile floor** and shows a green "Above floor" (Deal 003: $4,200 ≥ $4,000; Deal 001: $3,200 ≥ $2,800) while the package comparison shows a $1,900 / $900 shortfall. The two read as contradictory | `lib/positions.ts` fee term |
| R8-F4 | W19 | **Material** | Lifecycle mislabelled: an `approved` or `edited` recommendation is headlined "Stop pursuing" with a red "Stop" badge; a recommendation the *user* rejected is also "Stop pursuing", as if the deal were dead | `headlineFor('stop')`, `modeMeta.stop` |
| R8-F5 | W19 | Moderate | Duplication: "Reassess when" repeats `explanation.what_would_change`, which the Decision page already renders as "What would change this"; the contingencies repeat the same triggers again; the plan's policy-check list repeats `ActionDetail`'s checks for the same candidate | `buildReassess`, `buildContingencies`, `InterventionPlan.tsx` |
| R8-F6 | W19 | Moderate | In `reassess` mode the plan still lists the **superseded** decision's own change triggers as reassessment guidance | `buildReassess` |
| R8-F7 | W19 | Minor | Trigger and stop lists are silently capped at five; Deal 003 has five engine triggers plus plan triggers, so engine triggers can be dropped | `.slice(0, 5)` |
| R8-F8 | host | **Material** | `DealPage`'s `StaleNotice` ignores the server-reported stale flag, so a **policy-only** invalidation (no new event, same decision) is invisible on the Deal page while the Decision page shows it | `DealPage.tsx` passes no `serverStale` |
| R8-F9 | all | Moderate | Event-time staleness (`newerEvent`, W16, W19) compares `occurred_at` with the decision's `created_at`. The public finance event is dated 2026-12-16, before today's decision, so it is **not** detected by event time. It is caught only because the server supersedes the decision and moves `latest_decision_id`. `Event` has no recorded-at field; fixing it would be a contract change | live server: old decision `superseded`, stale header `false`, `latest_decision_id` moved |
| R8-F10 | W16+W19 | **Material** | Test discovery: `npm test` includes only `tests/**`, so the 55 W16 and 41 W19 tests never run in the standard workflow (85 run, 181 expected) | `vite.config.ts` `test.include` |
| R8-F11 | W19 mount | Design | The plan describes the recommendation while `ApprovalBar`/`ActionDetail` follow the selected option; mounting it naively beside an inspected alternative would be ambiguous | `DecisionPage.tsx` selection state |
| R8-F13 | W19 | Minor | W19 internally treats `detail.latest_decision_id !== decision.id` as stale. The deal detail can lag the latest decision by one fetch, so a fresh decision can flash "Reassess" until the deal refetches (it does on every desk revision). Host staleness uses `detail` only when the latest decision is unknown. Not changed inside W19 | `deriveInterventionPlan.ts`; regression in `tests/remediation.test.tsx` |
| R8-F14 | host mount | **Material** (live run) | Viability was mounted only when a decision existed, so a fresh database showed no commercial figures although they come from the record alone | live flow 02 on a fresh database; corrected in R8 |
| R8-F15 | host mount | Moderate (live run) | Two options can share an action type (Deal 003: options 1 and 2 are both "Propose new usage terms"), so "The plan covers Propose new usage terms, not this option" was ambiguous | live flow 06; corrected in R8 (options named by list number) |
| R8-F16 | tests | Minor | With 13 files in parallel one existing remediation test exceeded Testing Library's 1 s default wait about once in six full runs | corrected by a shared 4 s async ceiling; no assertion changed |

### Recorded limitations (not defects of these lanes)

- **$450 / 90-day price (Deal 001)** is only in the manager's prose; the extractor emits the 90-day duration but no 90-day price. The panel keeps the option unpriced. Extraction gap owned by the backend lanes; no frontend text parser will be added.
- **$6,100 all-in (Deal 003)** is in the creator's prose but not a separate structured claim; the panel shows the same amount labelled *computed* (base + rights). Honest, not a defect.
- **Exclusivity price** has no creator-side claim predicate; W16 reports it as missing rather than free, also after exclusivity falls within the cap.

## Planned corrections (smallest general fixes)

1. R8-F1/F2: separate "recommendation predates these figures" from "figures out of date"; no internal ids in user text.
2. R8-F3: label the fee row as a profile-floor comparison of the base fee, pointing to the package view.
3. R8-F4: lifecycle-accurate headline and badge for approved / edited / user-rejected decisions.
4. R8-F5/F6/F7: one place for change triggers; no superseded triggers in reassess mode; no silent truncation of engine triggers.
5. R8-F8/F9: one staleness computation shared by Deal page, Decision page, viability and plan, including the server flag and in-flight refresh.
6. R8-F10: one standard Vitest run discovering all 181 tests exactly once.
7. R8-F11: plan bound to the recommendation; an inspected alternative gets an explicit "no plan for this option" note, never a borrowed plan.

## Coordination with the resilience and engineering workstreams

The behavioral-resilience suite and the engineering-operations materials were prepared against the same base and inspected read-only. Nothing from them was merged in this review, and none of their files were edited.

| Lane | Paths | Potential conflict to plan for |
|---|---|---|
| Behavioral resilience | `backend/tests/resilience/**`, `backend/scripts/w18_resilience.py`, `docs/w18/**` | `test_resilience.py` is a plain `pytest.mark.parametrize` with no `xfail` or opt-in marker. Merged as-is, the retained R6 failures would land in the default `pytest` run. Its results were measured against R6, not R7. Integration needs an R7 comparison and an explicit decision on how retained expectations are collected (explicit opt-in marker or separate invocation) |
| Engineering operations | `AGENTS.md`, `CONTRIBUTING.md`, `docs/engineering/**`, `docs/w25/**`, `tools/engineering/**` | Root `AGENTS.md` / `CONTRIBUTING.md` are shared guidance. Its verification routing and resource-ownership SOPs were checked against the release commands before adoption |
