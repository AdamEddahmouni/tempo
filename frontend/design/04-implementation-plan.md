# Frontend implementation plan and contract dependencies

Checked against commit `4dfbea1` (W0). Stack as approved: React 19, Vite, TypeScript, Tailwind, lucide-react, recharts.

## Structure (all inside `frontend/`)

```
src/
  brand.ts              only place with the product name
  api/types.ts          generated from contracts/schemas
  api/source.ts         DataSource interface: fixtures | http
  app/                  shell, routes, demo controls
  features/             operations/ deal/ decision/ lab/
  components/           TermGap, EvidenceQuote, StatusTag, AsyncState, ...
  lib/terms.ts          claims + creator profile -> positions per term
  lib/evidence.ts       locate a quote in an event, whitespace-normalised
  styles/tokens.css     from previews/tokens.css
```

- Pages read only from `DataSource`, so live data replaces fixtures without page changes.
- Routing: a small hash router, so no new runtime dependency.
- Charts: the design needs none for P0. recharts stays optional for the benchmark.
- Self-host the two fonts (confirm their licence files when adding).
- Dev dependencies needing your OK: `json-schema-to-typescript` (types) and `vitest` (tests for `lib/`).

## Order of work

`docs/workstreams.json` estimates W6 at 10 hours. Each slice ends runnable.

1. Shell, tokens, generated types, fixture source.
2. Deal: record, blockers, TermGap.
3. Decision: ranking, checks, approval and feedback.
4. Operations.
5. New event and diff (the demo moment).
6. Lab.
7. States, keyboard, narrow screens, demo path check.

Cut first: command search, policy editor, relationship drawer, the non-term lenses the demo does not use, recharts.

## Contract dependencies

None blocks starting on fixtures. Items 1 to 4 block live data.

| # | Gap | Cheapest fix | Owner |
|---|---|---|---|
| 1 | No way to fetch a deal's current decision; calling POST would create a new one | `latest_decision_id` on `DealDetailResponse` | W0, W5 |
| 2 | `DecisionDiff` arrives only on event creation; feedback returns none; no GET | `diff` on `FeedbackResponse`; fetch by decision id | W0, W5 |
| 3 | Claims carry one value and no party, so positions per term are not structured | Convention, no schema change: one claim per party position, both listed in the conflict; creator limits from the creator profile | W1 |
| 4 | `DealSummary` lacks primary blocker, next action, due date, changed flag | Optional fields | W0, W5 |
| 5 | No draft message | Convention: `ActionCandidate.params.draft_message` | W1/W2 |
| 6 | No approval tier or creator-consent flag (W3 asks too) | Optional fields | W0, W2 |
| 7 | No marker for a rules-only (degraded) decision | Optional `engine_mode` on `Decision` | W0, W1 |
| 8 | `Policy` has no display title | Frontend maps `rule_key` to a label | W6 |
| 9 | No preference reset or undo of feedback | Leave out of the UI until it exists | W2 |

"Changed since last review" can live in browser storage until there is a server field.

## Problems found in the fixtures

A judge who clicks through to the evidence could notice these.

| Problem | Where | Owner |
|---|---|---|
| "Third nudge in five days", but the deal has one outbound email | `decision_usage_rights.json`, cadence check | W0 |
| "The creator requires a 50% uplift" is not in the creator profile or any event | same file, counter rationale | W0 |
| The v1 to v2 weight update changes no rank: 0.750, 0.698, 0.430 | `preference_snapshot_v2.json` with the decision fixture | W2, W10 |
| The limited-usage proposal states a $500 fee but no total | same decision, `act_propose_terms` | W0 |
| Real brand names in synthetic fixtures (W3 flagged it; previews already use fictional ones) | deal and queue fixtures | W0 |

The third matters most. If the demo relies on feedback visibly changing the recommendation, W2 needs a case where the order flips. The new-fact route (offer rises to $6,500) does flip it under the fixture's own stated trigger.
