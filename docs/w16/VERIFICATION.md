# W16 - Verification

> **Tested commit:** `0b11da7e312d2bfd56855c9604a0c5c5f4caf7f3`
> **Branch:** `wp/w16-viability`
> **Parent:** `05cc088facf6217af5ddd6283c1c1919dfdc3032`
> **Worktree:** `C:\Users\adame\Desktop\ovohackathon48\.worktrees\w16-viability`
>
> This is W16's own verification, not an independent review. The reviewer
> checklist in §8 is for W8.

## 1. Environment

| Item | Value |
|---|---|
| Platform | Windows (`win32`) |
| Python | 3.10.11 (isolated `.venv` in this worktree only) |
| Node / npm | v22.23.5 / 11.12.1 |
| Frontend test runner | Vitest 5.1.2 |
| Inference mode | `TEMPO_INFERENCE_MODE=rules_only` |
| Provider | `ADI_LLM_PROVIDER=mock` |
| Shared environments | None used or modified; every install is inside this worktree |

## 2. Commands and results

Run from `frontend/` on the tested commit:

```powershell
npm ci
npm run typecheck
npx vitest run --config src/features/viability/vitest.config.ts
npm test
npm run build
```

| Command | Result |
|---|---|
| `npm run typecheck` (`tsc --noEmit`) | **Pass**, no output |
| Focused W16 suite | **Pass - 3 files, 55 tests** (`commercialMath` 12, `deriveViability` 36, `ViabilityPanel` 7) |
| Existing frontend suite (`npm test`) | **Pass - 7 files, 85 tests** |
| Production build (`npm run build`) | **Pass** - 2283 modules; JS 441.40 kB (126.64 kB gzip); CSS 64.80 kB (11.52 kB gzip) |

Failures: none. Skips in the focused suite: none. The backend was not changed;
its suite was therefore not rerun in this lane.

Why a private Vitest config: the shared `frontend/vite.config.ts` includes only
`tests/**`. W16 owns `frontend/src/features/viability/**` and may not edit the
shared config, so `vitest.config.ts` inside the owned directory sets the root
to `frontend/` and includes only the W16 tests.

## 3. Public showcase verification (real rules-only context)

Method: seeded the public showcase into a disposable DB (`w16_verify.db`),
ran the API on localhost `:8019` with `rules_only` / `mock`, fetched
`GET /api/deals/{id}` and `/timeline` for `deal_show_001` and `deal_show_003`,
and passed the JSON through `deriveViability`. The server was stopped and the
DB and temporary script were deleted afterwards. No result was hardcoded.

| Figure | Deal 003 | Deal 001 |
|---|---|---|
| Brand offer | **$4,200** | **$3,200** |
| Brand rights valuation | $0 | $0 |
| Creator base rate | **$4,000** (profile fallback at this base) | **$3,200** (manager-stated ask) |
| Creator floor | $4,000 | **$2,800** (profile) |
| Applicable rights | **$2,100** | **$900** (180-day option) |
| Package minimum | **$6,100 - computed**, not a separate stated claim | **$4,100 - computed** |
| Manager target | **$6,300** (target, not floor) | none |
| Shortfall | **$1,900** | **$900** |
| Exclusivity | **90 asked vs 30 cap, 60 over; Ridgeway Running not carved out** | none recorded |
| Missing / assumptions | `exclusivity-price-missing`, `carveout-outstanding`; `ask-above-requirement`, `base-plus-rights` | `ask-as-base`, `base-plus-rights` |

What this confirms and what it does not:

- The expected **$1,900** shortfall for deal 003 is reproduced from the
  evidenced $4,000 base and $2,100 rights price against the $4,200 offer. The
  $6,100 all-in figure is in the source message but is **not a separate
  structured claim** at this base, so the panel labels it **computed**. It is
  never presented as a stated total.
- Deal 001 keeps the **$900 six-month** option and the **90-day** option
  separate. The 90-day option is shown **unpriced**: the source message says
  "$450 for 90 days", but $450 is not a structured claim at this base, and the
  library does not parse prose or pro-rate $900. It never sums the options.

## 4. Test coverage (what the 55 tests exercise)

Positive:

- Stated all-in total (`$6,100`) with base and rights components counted once.
- Computed minimum when no all-in claim exists.
- Meeting and exceeding the minimum, with "not consent" wording.
- Non-USD currency (`EUR`) preserved in facts and headline.
- Carve-out granted and named for a rival.
- Host-provided manager target.

Negative / contradictory / boundary:

- Active brand offers that disagree -> `unknown`, no pick.
- One agreed offer among conflicting proposals -> agreed wins and is caveated.
- Superseded offer ignored; reason recorded in the source audit.
- Creator-quoted brand figure is not the brand offer (attribution).
- Null and boolean budget values ignored.
- Live offer above the brand hard ceiling -> no gap conclusion.
- Contradictory creator floors -> base `null`, conflict reported.
- Negative amount ignored with a stated reason.
- Contradictory brand exclusivity durations -> unknown.
- Missing creator cap -> unknown with missing information.
- Missing brand offer -> unknown, no invented figure.
- Missing rights price while rights are requested -> unknown, never assumed zero.
- Multiple usage alternatives -> never summed; no minimum until one is applicable.
- Unpriced 90-day alternative -> shown without borrowing the 180-day price.
- Brand's `$0` rights valuation is shown as the brand's, not the creator's.
- Stale decision state hash and newer event -> visible stale banner and
  "Out of date" headline.
- `consent.established` is `false` in every case; no test can produce a green
  "viable" verdict.

## 5. Negative controls

- No production code contains a showcase deal id, creator/brand name, event id
  or expected dollar figure; tests use independently authored fictional names
  and amounts (`Rae Solano`, `Northwind Athletics`, `$4,000/$2,100/...`).
- No test was weakened to pass. Two initial expectations were corrected because
  the code was right: an unpriced duration adds another *alternative* row, and
  a floor claim already establishes the base so the ask-above-requirement
  assumption does not apply.
- The panel test asserts that the word "viable" never appears as a verdict.

## 6. Unresolved limitations

1. Rights coverage is not itemised by the backend. One price is treated as
   covering the request; several prices remain unresolved rather than summed.
2. The all-in total is only "stated" when the claims contain a total that
   provably splits into base + rights. A prose-only total is recomposed and
   labelled `computed`.
3. The `$450` 90-day price is not in the structured claims, so it is shown as
   an unpriced alternative.
4. Exclusivity has no creator-side price predicate; a `$0` brand proposal is
   reported as missing creator price, not as free rights.
5. No real browser screenshot was captured in this lane. Layout was written for
   a 375 px single column with `min-w-0`, wrapping and an overflow-x table, but
   W8 should check it visually.
6. The panel is not mounted in the app (by assignment), so no end-to-end route
   test exists.

## 7. Spend and data access

- **Spend: $0.** `TEMPO_INFERENCE_MODE=rules_only`, `ADI_LLM_PROVIDER=mock`.
  No API key was read, no model provider was called, no paid inference ran.
- **No private data.** Only the public showcase bundles/specs and
  independently authored fictional fixtures were used. No W4 held-out corpus,
  W14 material, hidden labels, predictions or benchmark generator was opened.
- The disposable DB and localhost port were created for this lane only and
  removed afterwards. No existing service was stopped or modified.
- No push, merge, submission or outbound message was made.

## 8. Independent reviewer checklist (for W8)

- [ ] `git diff --name-only 05cc088..wp/w16-viability` contains only
      `frontend/src/features/viability/**` and `docs/w16/**`.
- [ ] No shared contract, navigation, global style, migration or dependency
      file changed.
- [ ] Grep production code for `deal_show`, `Tessa`, `Nadia`, `Stridewell`,
      `Luma`, `Ridgeway` and bare dollar literals: no match.
- [ ] Every displayed money fact has a claim id plus evidence, or is explicitly
      `Unknown` / `Not summed`.
- [ ] Alternatives are never added (review `rights` and `requirementOptions`).
- [ ] A manager target never becomes `creatorFloor` or `creatorBaseRate`.
- [ ] A profile value is used only when no deal-specific talent claim exists.
- [ ] A brand statement never overrides a creator-owned fact.
- [ ] `consent.established` is always `false` and the wording never implies
      permission.
- [ ] Stale input is visible and no conclusion reads as current.
- [ ] Non-USD currency is preserved.
- [ ] Keyboard: `summary` disclosures and links are reachable and operable.
- [ ] 375 px: no horizontal overflow; the claim table scrolls inside its box.
- [ ] Run `npm run typecheck`, the focused suite, `npm test` and
      `npm run build` in a clean checkout of the tested commit.
