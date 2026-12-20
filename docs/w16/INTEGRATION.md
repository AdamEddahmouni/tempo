# W16 - Commercial viability integration

> **Tested commit:** `0b11da7e312d2bfd56855c9604a0c5c5f4caf7f3`
> (`wp/w16-viability`, parent `05cc088facf6217af5ddd6283c1c1919dfdc3032`).
> Frontend-only, synthetic data, rules-only. No paid inference.

## 1. What it is

A manager-facing read of one deal's commercial position. It answers, in one
panel:

- What has the brand actually offered?
- What is the creator's ordinary base rate?
- What is the applicable rights compensation?
- What is the package minimum (stated all-in, or clearly labelled as computed)?
- What is the manager's target, kept separate from the creator's floor?
- Is there a shortfall or a surplus?
- Does the exclusivity duration fit, and which rival obligations are not
  carved out?
- What is missing or assumed?
- Which claim and quote does every number come from?

It never reports creator consent, commercial permission or "viable" as a
conclusion from a number crossing a threshold.

## 2. Files (all inside the W16 owned path)

```
frontend/src/features/viability/
  types.ts               Public types (MoneyFact, ViabilityAssessment, ...)
  commercialMath.ts      Pure integer-cent helpers and all-in decomposition
  deriveViability.ts     deriveViability(context) - the derivation
  ViabilityPanel.tsx     ViabilityPanel - the React component
  index.ts               Public barrel
  testFixtures.ts        Independently authored fictional fixtures (test helper)
  commercialMath.test.ts
  deriveViability.test.ts
  ViabilityPanel.test.tsx
  vitest.config.ts       Focused runner (shared frontend config untouched)
```

No shared contract, navigation, global style or database file was edited.

## 3. Public interface

```ts
import { deriveViability, type ViabilityContext } from '../viability';

const assessment = deriveViability({
  detail,          // DealDetailResponse
  decision,        // Decision | null (used for staleness only)
  events,          // Event[]
  stale,           // host's stale flag
  provenance,      // 'live' | 'contract-fixture' | 'illustrative' | 'recomputed'
});
```

`ViabilityAssessment` (see `types.ts`) exposes `status`, `headline`,
`brandOffer`, `brandCeiling`, `brandRightsCompensation`, `creatorBaseRate`,
`creatorFloor`, `managerTarget`, `packageMinimum`, `packageMinimumIsDerived`,
`requirementOptions`, `rights`, `applicableRightsTotal`, `shortfallCents`,
`surplusCents`, `exclusivity`, `missing`, `assumptions`, `sources`, `stale`,
`staleReasons`, `provenance` and `consent`.

## 4. Exact W8 integration

The component is **not mounted by W16**. To mount it in
`frontend/src/features/deal/DealPage.tsx`, add:

```tsx
import { ViabilityPanel } from '../viability';
```

and, immediately after the existing `<Lenses ... />` line (around line 193):

```tsx
{shown && (
  <ViabilityPanel
    detail={detail}
    decision={shown}
    events={events}
    stale={isStale(decision.data, events)}
    provenance={source.notesFor(shown).provenance}
  />
)}
```

`isStale` is already exported by `frontend/src/components/StaleNotice.tsx`;
`source` is already in scope from `useDesk()` in `DealPage`.

For `DecisionPage`, pass the same five props from its `detail`, `shown`,
`events`, stale view and `source.notesFor(shown).provenance`.

The props are structurally compatible with the required contract
(`detail: DealDetailResponse`, `decision: Decision`, `events: readonly Event[]`,
`stale: boolean`, `provenance`). No shared type is edited.

## 5. How the numbers are derived

Every rule is generic; no deal id, name, phrase or expected outcome appears in
production code.

1. **Only live, first-hand claims count.** Claims with `valid_to` are
   superseded; `rejected`, `retracted` and `hearsay_relay` are not positions.
2. **Attribution is per fact.** A brand offer must be a brand-owned
   `budget.cents` claim. A creator quoting the brand is not the brand's offer.
   A brand never sets the creator's floor.
3. **All-in totals are counted once.** If a creator total decomposes exactly as
   base + rights, the total is the minimum and the components are not added
   again. If no total is stated, the minimum is explicitly labelled
   `computed` = base + one applicable rights price.
4. **Alternatives are never summed.** Multiple usage prices (or an unpriced
   duration option) are listed as a menu. A total is returned only when one
   price is demonstrably applicable and no different price is still uncertain.
5. **A manager ask is a target.** An ask above the evidenced base + rights is
   shown as a negotiating target, never as a mandatory floor.
6. **Deal-specific talent evidence supersedes the profile.** The creator
   profile is a fallback for the rate floor, the exclusivity cap and the
   perpetual uplift, not an override of the creator's own later statement.
7. **Missing means missing.** Negative, fractional, null, boolean and unsafe
   amounts are ignored with a stated reason. Contradictory active values
   produce `unknown`, not a pick.
8. **No consent conclusion.** The assessment always reports
   `consent.established = false` and says that a monetary threshold is not
   consent or permission.

## 6. Assumptions and limitations

- The structured claim model is the input. The library does **not** parse free
  text for numbers (the same discipline as `lib/positions.ts`). A figure that
  exists only in prose is not invented.
- "Explicit package minimum" means a total present in the claims and provable
  as base + rights. If the all-in figure exists only in prose, the panel shows
  the same amount as **computed**, with the `base-plus-rights` assumption, not
  as a stated total.
- Rights coverage is not itemised by the backend. A single usage price is
  treated as covering the request; several prices stay unresolved and are
  never added.
- The $450 90-day alternative in showcase deal 001 is in the source message but
  is not a structured claim at the pinned base. The library shows the 90-day
  option as an unpriced alternative instead of borrowing $900 or pro-rating it.
- Exclusivity compensation has no creator-side claim predicate in the current
  extractor. When exclusivity is requested and the brand proposal prices it at
  $0, the panel reports that price as missing rather than assuming it is free.
- The component reads context; it does not write, approve or send anything.
- It is decision support, not legal advice.

## 7. Rollback

The lane is additive and isolated. To roll back before integration:

```powershell
git checkout wp/w16-viability
git revert --no-edit <this lane's commits>
```

or simply do not merge the branch. After integration, revert the merge commit
in the integrating branch. No data migration, shared file or runtime state is
involved.
