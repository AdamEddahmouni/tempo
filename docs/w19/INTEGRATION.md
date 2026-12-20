# W19 - Intervention planner: integration

> **Status:** module complete, tested and mounted on the Decision workspace by W8-R8.
> No shared contract, style or navigation was edited. The independent review and its
> corrections are recorded in [../w8/W8_R8_REVIEW_FINDINGS.md](../w8/W8_R8_REVIEW_FINDINGS.md).

The intervention planner turns an existing Tempo `Decision` into a practical manager plan:
what to do now, why it matters, who owes what, what is still unknown, one prioritized
question, what should trigger reassessment, what would stop pursuit, and evidence for the
material claims.

It never creates an action, approval or commercial term. The operative step is always the
engine's existing recommended candidate, or a statement that there is none.

## 1. Exact mounting instructions

The module is self-contained under `frontend/src/features/intervention/`. A host passes the
five fields below; nothing else is required.

```tsx
import { InterventionPlan } from '../../features/intervention';

// `detail`, `events`, `stale` and `notes` already exist on the Decision page.
<InterventionPlan
  detail={detail}
  decision={shown}
  events={events}
  stale={stale}
  provenance={notes.provenance}
/>
```

Suggested placements (W8 owns the shared files, so these are instructions, not changes):

1. **Decision workspace (primary).** In `frontend/src/features/decision/DecisionPage.tsx`,
   render it after `<ApprovalBar />` and before or after `<ActionDetail />` in the right-hand
   column. The top of the plan is designed to be readable without expansion.
2. **Deal workspace (secondary).** In `frontend/src/features/deal/DealPage.tsx`, below
   `<Lenses />`, passing `shown` (which may be `null` there). If `shown` is null, render
   nothing; the component requires a `Decision`.
3. **Do not** put it in the shared router or operations queue. It is not a page.

Props are exactly the shared contract:

```ts
interface InterventionPlanProps {
  detail: DealDetailResponse;
  decision: Decision;
  events: readonly Event[];
  stale: boolean;
  provenance: 'live' | 'contract-fixture' | 'illustrative' | 'recomputed';
  className?: string;
}
```

## 2. Public interface

```ts
import {
  InterventionPlan,        // React component
  deriveInterventionPlan,  // pure Decision -> InterventionPlan
  provenanceLabel,         // provenance tag wording
} from '../../features/intervention';
import type {
  RescueContext,          // { detail, decision, events, stale, provenance }
  InterventionPlanModel,   // the derived plan
  PlanMode,                // act | wait | inquire | stop | blocked | reassess
} from '../../features/intervention';
```

`deriveInterventionPlan(context)` is pure and deterministic. The same context always
produces the same plan, and the context is not mutated. The component is presentational: it
calls no API, changes no decision and renders no approval controls.

## 3. Behavior contract

### Mode precedence (highest first)

1. `reassess` - `stale` is true, or `detail.latest_decision_id` names a different decision,
   or the decision is `superseded`. Only reassessment guidance is shown.
2. `stop` - the decision is `approved`, `edited` or `rejected`, the deal is lost/closed, the
   record states an explicit rejection, or the diagnosis is `explicit_rejection`.
3. `blocked` - every generated candidate fails a hard policy.
4. `inquire` - diagnosis is `insufficient_evidence`, the recommended action is
   `abstain_gather_evidence`/`request_clarification`, or no candidate is recommended.
5. `wait` - the recommended action is `wait_for_trigger`, or there is no blocker and no
   recommended action.
6. `act` - an admissible recommended candidate exists.
7. `stop` - the recommended action is `decline_politely`.

### Invariants

- The operative step's `candidateId` is `recommendedAction(decision)?.id`, never a
  hard-policy-blocked candidate. In `blocked`, `reassess` and terminal `stop` modes there is
  no operative candidate.
- A terminal rejection never becomes an outreach plan. If the decision still lists an
  outreach option, the plan says so in its limits and does not use it.
- Missing owner stays `Unassigned`; missing deadline stays `No deadline recorded`.
- Missing consent or approval level stays `null` and is rendered "not stated", never
  "not required".
- An ambiguous pause produces a question from recorded unknowns; no blocker is invented.
- Evidence quotes are shown through the app's `EvidenceQuote`, which marks a quote that
  cannot be found in its source and shows `supports: false` as "Argues against".
- Heuristic confidence is always labelled a ranking signal, never a probability or a
  likelihood of success.
- Preference changes do not mark a decision stale; only new facts, policy changes, a newer
  decision or an explicit stale flag do.

### What the frame preserves

Cents and currency (`money`), durations (`days`), dependency status, commitment status,
party ownership, speaker attribution, evidence polarity, creator consent, approval tier,
policy version and every recorded unknown. Nothing is rounded or converted to a different
unit.

## 4. Shared `RescueContext` contract

No shared `RescueContext` type existed when the module was written. This module
therefore defines it structurally in
`types.ts`:

```ts
interface RescueContext {
  detail: DealDetailResponse;
  decision: Decision;
  events: readonly Event[];
  stale: boolean;
  provenance: 'live' | 'contract-fixture' | 'illustrative' | 'recomputed';
}
```

It is intentionally identical in shape to the five props required by the W19 assignment.
If W8 later introduces a shared `RescueContext`, this one can be replaced by a type alias
without changing any call site.

## 5. Unmet API needs handed to W8

1. **A shared `RescueContext`.** None exists yet. The local one is structurally compatible.
2. **Staleness is host-supplied.** `Decision` has no server staleness field; the host must
   pass `stale` (for example from `isStale(...)` and the server's stale header). The planner
   additionally treats a pinned older `detail.latest_decision_id` as stale.
3. **Dependency owner is required by the contract.** `Dependency.owner: PartyRole`, so an
   unowned dependency can only appear as bad runtime data. The UI tolerates it and shows
   `Unassigned`; making it optional would be a W0/W8 contract change, not a W19 edit.
4. **No structured approval object.** Approval tier and creator-consent requirement are
   read from the candidate. If the engine grows a richer approval contract, pass it through
   the existing `Decision`; the planner reads fields it already knows.
5. **No diff in the context.** The planner detects staleness but cannot show the factual
   diff itself; W8's existing `StaleNotice` and Intelligence Lab already own that.
6. **Mount point.** W8 must add the component to a shared page as described in section 1.
   This lane deliberately made no shared navigation or page edits.

## 6. Licensing note (competition governance)

On 19 December 2026 at 7:36 PM EST, OVO Hack 48 organizer Hrushikesh Gangala answered
"Nope" when asked whether the GitHub repository or project has specific licensing
requirements. This resolves the outstanding competition licensing question.

Consequences for this module:

- Adam's existing proprietary ownership decision is preserved: no open-source licence is
  adopted, and no ownership right is changed.
- Third-party licence compliance is unchanged. The module adds no dependency; it uses
  React, lucide-react and the project's existing Tailwind theme, all already in
  `frontend/package.json`.
- The judge evaluation permission described in `docs/DISCLOSURES.md` §8 is preserved: OVO
  Hack 48 organisers, Adaption Labs and the judges may clone, install, run, inspect and
  evaluate the repository.
- The organizer's confirmation is recorded here as evidence. No repository visibility was
  changed.

## 7. Integration checklist for W8

- [ ] Import from `features/intervention`, not from internal files.
- [ ] Pass the five contract fields; use the host's `Provenance` value for `provenance`.
- [ ] Do not pass a decision that is not the one on screen.
- [ ] Keep `stale` in sync with `StaleNotice`'s calculation.
- [ ] Mount outside the approval dock; the plan has no action controls.
- [ ] Verify the page at 375 px after mounting (no horizontal overflow).
- [ ] Run `npm run typecheck`, `npm test`, `npm run build`.

## 8. Rollback

The module is additive. Revert the publication commit that introduced it (or remove the
mount lines and the import to detach it while keeping the module). No contract, style,
navigation or backend file was changed, so nothing else needs reverting.
