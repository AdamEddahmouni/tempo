# Experience specification (concept D)

## Journeys

**Morning triage**

```
Open Operations -> read the top row and why -> glance at its gap
  -> Review the decision  |  Open the deal  |  next row (J)
```

**Unblocking a stalled deal (the demo path)**

```
Queue -> Deal: see the gap -> click a quote, check the source
      -> Decision: recommended, outranked, blocked -> Approve (simulated)
      -> new brand reply arrives -> diff: facts changed, ranking changed
      -> Lab: feedback moved the weights; hard rules did not move
```

**When the system is wrong**

```
Decision -> Reject with reason (or Edit) -> new preference snapshot
  -> "weights changed" notice -> re-ranked list, previous order still viewable
```

**When it does not know**

```
Diagnosis = insufficient evidence -> no primary blocker named
  -> questions to ask, each with owner -> approve an information request
```

## Information architecture

| Route | Question it answers | Content, in order |
|---|---|---|
| `/` Operations | What should I focus on now, and why? | Ranked queue; preview of the selected deal |
| `/deals/:id` Deal | What is preventing movement? | Lead lens; blockers; unknowns; dependencies; record |
| `/deals/:id/decision` Decision | What next, and what else is possible? | Ranked and blocked actions; checks; evidence; trade-off; draft; triggers; approval |
| `/lab` Intelligence lab | Does it adapt, and can I check it? | Facts diff; preference diff; checks; benchmark |

Secondary, deferred: relationship drawer, policy editor, command search.

## Adaptive behaviour

| Signal | What adapts | What never changes |
|---|---|---|
| Blocker type | Which lens leads the deal page | Navigation, record position |
| Evidence strength | Weak or insufficient: ask-for-information leads, approve-to-send is hidden | Access to every option |
| Urgency | Queue order and due time prominence | No flashing, no auto-navigation |
| Deal complexity (more than one open blocker) | Trade-off table opens by default | |
| Approval tier | Commercial or legal actions show consent requirement and a confirm step | Human approval is always required to send |
| Manager feedback | Ranking weights, announced with the change and its reason | Hard policies |

Rules: nothing reorders while the manager is reading it. A re-ranking shows a notice and applies on request, except after an action the manager took.

## Components

Build order: P0 is needed for the demo.

| Component | Priority | Job | Key states |
|---|---|---|---|
| `QueueRow` | P0 | Deal, cause, next move, due, strength | selected, changed, read-only |
| `TermGap` | P0 | Two positions per term on a line | no overlap, overlap, aligned, position unknown |
| `EvidenceQuote` | P0 | Source words that jump to the record | supports, contradicts, source missing |
| `EventRecord` | P0 | Chronological events with highlights | lit, superseded collapsed |
| `StatusTag` | P0 | verified, inferred, conflicting, unknown; pass, warn, block | shape plus word |
| `ActionRankList` | P0 | Recommended, outranked, blocked | selected, blocked (not approvable) |
| `PolicyCheckList` | P0 | Policy id, outcome, reason | pass, warn, block |
| `ApprovalBar` + `FeedbackDialog` | P0 | Approve, edit, reject with reason | pending, recorded, failed |
| `DecisionDiffView` | P0 | Facts changed, ranking changed | no change (say so) |
| `WeightChange` | P1 | Before, after, explanation | unchanged |
| `TradeoffTable` | P1 | Objective by objective for two actions | |
| `BenchmarkTable` | P1 | Metric by system with sample size | not run |
| `AsyncState` | P0 | loading, empty, error, degraded | |

### TermGap rules

- Numeric terms (days, cents) use a scale. Yes/no terms (perpetual) show two labelled positions with no implied scale.
- Brand is a square, creator a circle, and both are labelled. Hatching means no overlap.
- A position with no evidence is drawn as unknown, never guessed.
- It carries a one-sentence text alternative.

## Interaction rules

- **Informational** actions (select, open, expand) are links or outline buttons. **Consequential** actions (approve, edit, reject) sit together in one bar; only approve is filled.
- Approve opens a confirm step that says what is recorded and that nothing is sent.
- Blocked actions can be inspected, never approved.
- The product offers no undo until the API has one. The prototype's Undo is mockup-only.
- Keys: `J`/`K` move in the queue, `Enter` opens, `A`/`E`/`R` act only when the approval bar has focus, `?` lists keys. The prototype implements tab arrows only.
- Scores are labelled as ranking scores. Confidence reads `Strong, 0.82 heuristic`. Proposed bands: Strong at 0.75 or more, Moderate at 0.5 or more, else Weak (W1 to confirm).
- `relationship_risk` is displayed as "Relationship safety (higher is safer)".
- The lab always shows: internal synthetic evaluation, not official OVO Arena accuracy.
- Compliance content carries "Not legal advice".

### States

| State | What the manager sees |
|---|---|
| Loading | Skeleton in the final layout; after a few seconds, what is being done |
| Empty queue | "No deal needs you" and when it was last checked |
| Insufficient evidence | The question list, not a blank diagnosis |
| Model unavailable | "Rules-only result" banner; policy checks still run (needs a response field) |
| Error | What failed, what is still safe, a retry |
| Stale decision | "A newer event exists" with a re-run button; approval disabled |

## Accessibility (target WCAG 2.2 AA)

- Meaning never depends on colour: shape, word or position repeats it.
- Token text pairs measure 4.8:1 or higher.
- Pointer targets 24 px or more; no drag-only interaction.
- Workspaces are reachable by keyboard with visible focus; navigation in the real app uses links with `aria-current`.
- Dialogs trap and return focus; Escape cancels without recording.
- Changes to ranking are announced in a polite live region.
- Highlighting a source moves focus to the event.
- Tables are real tables; graphics have text equivalents.
- `prefers-reduced-motion` removes all motion.

Still to verify in the real build: screen reader pass, 200% and 400% zoom, forced colours.

## Responsive behaviour

| Width | Layout |
|---|---|
| Above 900 px | Two columns |
| 900 px and below | One column: lens, blockers, record; action list above detail; term rows stack |

Phone use is for reading and approving, not for comparing many options. No page-level horizontal scroll; wide tables scroll inside their own box.
