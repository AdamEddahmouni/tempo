# W8-R8 - Commercial Intelligence and Intervention Integration

> **Internal engineering record, published as evidence.** The engine is unchanged from the R7 recovery. The historical W4 fresh-blind verdict on the R6 engine remains **NOT QUALIFIED**. This is not an OVO Arena score and not a safety clearance.

## 1. What R8 delivered

| Item | Result |
|---|---|
| W16 commercial viability | Derived from the deal record, mounted on the Deal workspace after Lenses |
| W19 intervention planner | Mounted on the Decision workspace through `RecommendationPlan`, bound to the recommended action |
| Staleness | One shared computation for the Deal page, Decision page, viability panel and plan; the server-reported flag is honoured on both pages |
| Test discovery | The standard `npm test` run discovers both `tests/**` and `src/**` feature-module tests exactly once |
| Corrections from the live run | Viability renders before any decision exists; options are named by list number; a shared async test ceiling removes a parallel-run flake |
| Engine, contracts and data | Unchanged. No backend, generated-schema, policy, ranking, navigation, global-style or dependency change |

## 2. Review findings and corrections

Sixteen findings were recorded before correction; all are in [W8_R8_REVIEW_FINDINGS.md](W8_R8_REVIEW_FINDINGS.md). Corrected: F1-F8, F10, F11 and F14-F16. Documented but not changed: F9 (event-time staleness misses back-dated events; server supersession and the stale flag catch them) and F13 (W19 can briefly show "Reassess" until the deal detail refetch catches up).

## 3. Compatibility

- The engine is untouched, so the R7 runtime and its Arena artefact remain the baseline. The Arena was **not regenerated** for R8 because only the presentation layer changed.
- Backend at the R8 checkpoint: 786 passed, 15 skipped; `ruff check` clean.
- The participant Arena artefact validates against the participant schema and the six-scenario public corpus.

## 4. Real API commercial outputs (`rules_only`, mock provider)

| Deal | Brand offer | Base | Rights | Package minimum | Target | Gap | Exclusivity | Consent |
|---|---|---|---|---|---|---|---|---|
| 003 initial | $4,200 | $4,000 | $2,100 | $6,100 (computed) | $6,300 manager target (not a creator minimum) | $1,900 short | 90 asked / 30 cap / 60 over; Ridgeway outstanding | not established |
| 003 after the $6,600 finance message | $6,600 | $4,000 | $2,100 | $6,100 | - | $500 above, labelled "not creator consent or commercial permission" | 30 / 30 within | not established |
| 001 | $3,200 | $3,200 ask-as-base | $900 (180-day) | $4,100 computed | - | $900 short | 90-day option unpriced | not established |
| 005 | unknown | $2,400 profile | not summed | unknown | - | not established ("No live brand offer amount is on record") | - | - |

Deal 001's $450 90-day price appears only in prose. The extractor emits the duration but no price, so the panel keeps the option unpriced. This is a backend extraction gap; no frontend text parser was added.

## 5. Real intervention outputs (mounted, live API)

| Case | Plan mode and headline |
|---|---|
| Deal 003 recommendation | act: "Next move: Propose new usage terms" |
| 003 after the finance message, old decision pinned | reassess: "Reassess before acting" (old decision `superseded`, Approve disabled) |
| 003 reassessed | act: "Next move: Ask for an internal decision" |
| `deal_dev_038` (public dev bundle) | blocked: "No admissible action" (Approve disabled) |
| `deal_dev_021` | wait: "Hold and watch" |
| Deal 005 | inquire: "Ask before acting" |
| Deal 006 + independently authored fictional rejection message | stop: "Stop pursuing" (diagnosis `explicit_rejection`, `act_decline_after_rejection`, no outreach plan) |
| Deal 004 after a policy-only change (exclusivity cap tightened, severity kept `block`) | header `X-ADI-Decision-Stale: true`, same decision id; reassess on both pages |
| Deal 002 after rejection feedback (`preference_changed`) | new proposed decision; act |

## 6. Tests

| Command | Before R8 | After R8 |
|---|---|---|
| `npm test` (standard) | 9 files / 85 tests | **13 files / 197 tests**, 6 of 6 consecutive runs green |
| W16 focused runner | 55 | 55, included once in the standard run |
| W19 focused runner | 41 | 41, included once in the standard run |
| `vitest list` duplicates | - | none |
| `npm run typecheck` | clean | clean |
| `npm run build` | 441.40 kB / gzip 126.64 kB | **504.25 kB / gzip 143.88 kB**; Vite's >500 kB chunk advisory prints (a warning, not an error) |

## 7. Mounted live verification

Setup: a disposable SQLite database seeded with the six showcase deals and public dev bundles, local API and Vite servers on loopback, `rules_only`/mock, Playwright Chromium with a private browser context.

24 checks passed: setup, flows 01-20, keyboard navigation, console errors and the three-viewport layout pass. Results are in [evidence/r8/flow_results.json](evidence/r8/flow_results.json). Flow 03 initially failed on the driver's consent-wording regex; it was re-scored after reading the screenshot, which shows every figure. Layout at 1920x1080, 1366x768 and 375x812 across six pages: horizontal overflow 0, no clipped money values, no console errors, page loads of 131-893 ms. Keyboard navigation reaches the option list, Approve, Reject and every disclosure in order. With the API down the page shows "Could not load this deal ... Nothing was sent or changed" with Try again. After an API restart the same latest decision is served.

Curated screenshots: [evidence/r8/](evidence/r8/) (11 JPEGs, 2.1 MB, 50% scale for desktop). They show fictional showcase data only and contain no machine paths.

## 8. Limitations

- The frontend bundle passed 500 kB. Code splitting is a candidate follow-up and was not done here.
- R8-F9 back-dated events; R8-F13 W19 detail lag.
- No terminal-rejection case exists in the public dev corpus, so flow 17 uses an independently authored fictional message on Deal 006.
- The exclusivity price has no creator-side claim predicate, so it is reported as missing.

## 9. Rollback

Revert the R8 publication commits; the engine is untouched, so no runtime rollback is needed.

## 10. W10 capture guidance

Capture only from a disposable database seeded with `scripts/w8_showcase.py seed`, in `rules_only`/mock mode, with the visible labels "Simulated", "Rules-based" and "not a probability". Do not crop the "not creator consent or commercial permission" line out of the Viability panel. Do not crop "Tempo plans only the recommended action" out of the alternative view. Keep the HOLD labels from [W10_CAPTURE_READINESS.md](W10_CAPTURE_READINESS.md).

## 11. Coordination

- **W17/W17B:** a counterfactual workspace belongs on the Decision page after `RecommendationPlan` and before "What would change this". It should be collapsed by default, visually separated from the live decision, and have no Approve or Send controls. The simulator is published separately on the `feature/rescue-simulator` branch and is not mounted in this checkpoint.
- **W18:** the behavioral challenge suite retains deliberately failing expectations and is published separately as opt-in evaluation infrastructure on `evaluation/behavioral-resilience`.
- **W25:** engineering operations are published under `docs/engineering/` and `tools/engineering/`.
