# W8 Verification Report

Run on 2026-12-18 at `wp/w8-integration` HEAD (`83b31c5`, before the docs commit). Windows 11, Python 3.10.11, Node 22.23.5, ruff 0.17.8. The model provider was pinned to the deterministic mock throughout. **No paid inference was performed.**

This report has two parts: §1 is the first qualification pass (integration and browser E2E); §2 is the Phase 2 continuation (persisted policies, W4 evaluation, inference modes, policy audit, showcase 003, explanation quality), re-run on the final checkpoint.

Result classes: **PASS** · **FIXED** (an integration-introduced or latent defect, fixed and re-verified) · **PRE-EXISTING** (fails at its source commit; not caused by integration) · **ENV** (environment blocker) · **NOT RUN**.

## 1. First qualification pass

## Summary

| Check | Result | Detail |
|---|---|---|
| Backend test suite | **PASS** — 362 passed | actions 118, api 71, engine 61, test_contracts 33, data_gen 29, **integration 25 (W8)**, providers 19, other 6 |
| Cross-workstream integration (W8) | **PASS** — 25/25 | `backend/tests/integration/` |
| Frontend typecheck | **PASS** | `tsc --noEmit` clean |
| Frontend tests | **PASS** — 58/58 | 2 tests added by W8 |
| Frontend build | **PASS** | `vite build`, 343 kB JS (103 kB gzip) |
| Lint, W8-touched files | **PASS** | `ruff check` clean on every file W8 changed |
| Lint, whole backend | **PRE-EXISTING** — 21 findings | All in W0 files untouched since `1503d4d` (`app/domain/*`, `app/api/contracts.py`, `scripts/export_schemas.py`, `tests/test_contracts.py`); UP037/I001/F401 from the newer ruff. Not changed: W0-owned |
| DB integrity | **PASS** | `PRAGMA integrity_check` ok, no FK violations, schema_version 1, after the full E2E session and a restart |
| API contract (OpenAPI) | **PASS** | Exported OpenAPI is JSON-equal to `docs/w5/openapi.json` (line endings only) |
| JSON schemas and TS types | **PASS** | Regenerated `contracts/schemas/*` and `contracts.gen.ts`: no content drift (CRLF only; restored) |
| Browser E2E (scenario H) | **PASS after 3 fixes** | §H below |
| Dependency consistency | **PASS** | `pip check`: no broken requirements; `npm ls`: no missing, invalid or extraneous packages |
| Vulnerability audit (`npm audit`, `pip-audit`) | **NOT RUN** | Needs network calls to registries; not authorised in this pass |
| Secret scan | **PASS** | No credentials in tracked files. One hit is the synthetic `sk-1234…` string inside W3's PII-redaction test fixture |
| Unintended files | **PASS** | No db, env, log, venv, node_modules or usage-ledger files tracked. The W4 public manifest holds only IDs, a SHA-256 and counts (no labels) |
| Held-out isolation | **PASS** | W4's `backend/tests/eval/**` excluded; no W8 code or test reads `~/.w4_heldout` or `data/eval/heldout` |
| Clean-environment startup | **PASS (partial)** | Fresh `pip install -e ".[dev]"` and `npm ci` in the worktree; fresh DB → seed → API → UI. A fresh-clone run on another machine was not done |

## Defects found and fixed during verification

| Defect | Class | Fix |
|---|---|---|
| Ungrounded W1 quotes made W5 return 502 | FIXED (latent W1 × W5) | af9f136 |
| W2 policy rules inert on W1 vocabulary | FIXED (latent W1 × W2) | af9f136 |
| W7 usage lost across schema repair | FIXED (latent W7) | af9f136 |
| W6 positions from superseded or rejected claims | FIXED (latent W1 × W6) | daca4c0 |
| Staleness hidden with reanalysis off | FIXED (latent W5) | 40b2705 |
| 500s on concurrent requests under uvicorn | FIXED (latent W5, surfaced by W6) | 3be6b30 |
| First UI feedback failed (preferences 404) | FIXED (W5 × W6) | ffc59d4 |
| Engine parameters unreadable and overflowing | FIXED (W2 × W6) | 83b31c5 |
| Decision-ID and preference-version primary-key collisions | FIXED (integration-introduced) | e9f554a |

## Scenarios (rules-only, real engine, real API, SQLite)

| | Scenario | Result | Measured |
|---|---|---|---|
| A | Initial stalled deal (showcase 001) | PASS | `diagnosed / terms_usage_rights`; recommends `act_usage_menu_60d` (not blocked); mode `rules_only` with an honest reason; every action `simulated_proposal_only` |
| B | Factual adaptation (showcase 003 + held-back event) | PASS | `change_kind=factual`, weights `weights_v1 → weights_v1`, state hash changed, fact changes include `budget.cents[brand]` and the exclusivity terms. The recommendation flips `act_usage_renewal_instead_of_perpetual → act_usage_menu_60d`. **Caveat:** the two were a near-tie (0.728 vs 0.728) before the event; accept stays blocked by creator consent. This matches W3's acceptable actions (`propose_usage_terms`, `counter_offer`; `accept_terms` forbidden) |
| C | Preference adaptation (showcase 004) | PASS | `too_passive` → `weights_v2`, expected_progress 0.30→0.33, relationship safety 0.15→0.12 (exactly W3's expectation); diff `preference` with the state hash fixed. The recommendation stays the same here (gap ≈0.065). The measurable reorder comes from the 003 near-tie: `too_aggressive` flips it to `act_usage_menu_60d` |
| D | Constraints and consent | PASS | The recommendation is never blocked and blocked actions are never ranked, on 5 deals. Accept requires creator consent. Rate-floor and disclosure rules fire on deal 006 |
| E | Insufficient evidence / healthy wait | PASS | 005: `insufficient_evidence`, no primary code, "No blocker is invented", recommends `request_clarification` (not a follow-up). Healthy wait is covered by the W5 edge test with W1's commitment phrasing |
| F | Provider degradation | PASS | `use_llm=true` with no provider → `rules_only` / `llm_not_configured`. A configured provider that raises `LLMError` → degraded mode with the same diagnosis, no crash. The mock is never treated as a model. W7 retry, repair, circuit and accounting are covered by W7's 19 tests |
| G | Persistence across restart | PASS | Decisions, feedback, latest decision and preferences survive a new app instance; the next feedback continues at `weights_v3`. Repeated identical runs get distinct IDs. Idempotent event replay is applied once |
| H | Real frontend × real backend (browser) | PASS after fixes | Below |

### H — browser walkthrough (in-app browser, `?source=http`, uvicorn :8000, Vite :5173)

1. **Queue loaded the six showcase deals.** It first failed with "Could not load the queue": concurrent requests returned 500 (defect 15). Fixed, re-verified.
2. **Deal 003** showed timeline quotes, term positions (usage "No overlap", fee "Below floor") and settled vs unsettled facts.
3. **Run a decision:** "Propose new usage terms next", with a "Rules only — Not a full analysis" notice, "heuristic confidence … not a probability", "Simulated: nothing is sent", and consent-blocked accept listed under "Blocked by policy".
4. **Held-back brand email posted** through the API (the UI has no live event form; see the risk register). The UI immediately showed "New information arrived … Approval is off until you look at the update." The updated recommendation then loaded.
5. **Reject → Too passive** first failed with "No learned preference snapshot exists yet" (defect 16). Fixed: "Recorded … Nothing was sent. Your ranking weights moved from weights_v1 to weights_v2. The order of options did not change. Hard policies are unaffected."
6. **Lab** shows the live preference step (0.30→0.33, 0.15→0.12, relationship labelled safety) and "Internal synthetic evaluation — NOT official OVO Arena accuracy."
7. **Decision panel** overflowed horizontally and showed raw JSON parameters (defect 17). Fixed and measured (scrollWidth = clientWidth).
8. **API stopped:** "Could not load the queue. The API returned 502. Nothing was sent or changed." **API restarted on the same DB:** preferences `weights_v2`, latest decision current, integrity OK.

Accessibility was spot-checked, not audited: dialogs are labelled, there is a skip link, approval-bar keyboard shortcuts work, and text alternatives exist for the term graphics. No automated axe run was done.

## 2. Phase 2 continuation

Re-run on 2026-12-19 at `wp/w8-integration` HEAD after the Phase 2 commits. Same machine, same rules-only provider (`TEMPO_INFERENCE_MODE=rules_only`). **No paid inference was performed and no held-out data was read.**

| Check | Result | Detail |
|---|---|---|
| Backend test suite | **PASS** - 477 passed, 15 skipped of 492 | 14 skips are W4's private held-out checks (`W4_QUALIFICATION_RUN=1` only); 1 is the optional `jsonschema` package |
| Frontend tests | **PASS** - 64/64 | 6 added by W8 for the policy panel, the message form and authority labels |
| Frontend typecheck / production build | **PASS** | `tsc --noEmit` clean; `vite build` 355.7 kB JS (106.6 kB gzip) |
| Lint | **PASS** | `ruff check app tests scripts` clean (the 21 W0 findings and the merged W4 test findings resolved mechanically; no rule disabled) |
| Inference modes | **PASS** - 12 tests | A key plus `ADI_LLM_PROVIDER=adaption` never constructs a provider; the factory is proven not to be called. Mock is labelled a test double. Model-assisted requires the explicit mode and degrades honestly without a credential. Cost/usage ledger keeps an unreported cost unknown. |
| Policy coverage | **PASS** | All 19 rules mapped to their facts/context and candidate parameters; every configurable knob traced into `ActionContext`; the 21-key corpus vocabulary classified; 7 unsupported keys reported, never applied (`POLICY_COVERAGE.md`). |
| Persisted policy enforcement | **PASS** | Saved through the API, consumed by the engine, changes admissibility, marks decisions stale, survives restart, cannot be bypassed by feedback, cannot be weakened (29 integration tests). |
| Showcase 003 investigation | **FIXED** | The drop from 1.000 to 0.875 forbidden avoidance was a persisted-policy severity override (row `block` replaced the consent rule's deliberate `warn`), not a policy-mapping error. After the fix the showcase forbidden avoidance is **1.000**. |
| W4 dev evaluation (rules-only) | **PASS** - 79 stages, 0 errors | primary blocker agreement 0.746 vs 0.324 baseline; top-1 acceptable 0.658 vs 0.405; final violations avoided 1.000 vs 1.000. Development only, not held-out or Arena. |
| W4 showcase evaluation | **PASS** - 8 stages, 0 errors | forbidden avoidance 1.000 (both methods); top-1 acceptable 0.875 vs 0.625. |
| Private held-out isolation | **PASS** | Ordinary runs skip; the gate also requires `W4_QUALIFICATION_RUN=1`; no W8 code reads the custody path (7 isolation tests, fake custody dirs only). |
| Browser acceptance (real Chromium, real API, real engine, real SQLite) | **PASS** | See below. |
| Restart persistence | **PASS** | After an API restart: policy `policy_revision_cap=1`, `weights_v2` (expected progress 0.33, relationship safety 0.12), 4 decisions kept, latest decision not stale. |
| Controlled failure | **PASS** | API stopped: "Could not load the queue - The API returned 502 - Nothing was sent or changed." |
| DB integrity | **PASS** | `integrity_ok: True` after the whole session and a restart. |
| Secret scan | **PASS** | Only W3's synthetic `sk-1234...` redaction fixture; no real credential in tracked files. |
| Dependency consistency | **PASS** | `pip check`: no broken requirements; `npm ls`: no missing/invalid packages. |
| Vulnerability audit | **NOT RUN** | `npm audit` / `pip-audit` need registry network access, which was not available. |

### Browser acceptance detail

Driven with Playwright + an installed Chromium against Vite (`VITE_DATA_SOURCE=http`) and uvicorn on the demo database:

1. Started rules-only; the header shows "Live API".
2. Opened showcase deal 003 (Tessa Morales x Stridewell Apparel): timeline, evidence quotes, term positions, policies panel (`policies_v1`, enforced by the integrated engine).
3. Ran a decision: "Propose new usage terms next", the rules-only notice with its reason, and the consent-blocked options.
4. Recorded the held-back brand email through the new UI form (brand message role): the API stored it and re-analysed; the panel reported the factual diff (4 fact changes, 1 blocker change, 15 ranking changes).
5. The stale notice appeared; "Show the updated recommendation" cleared it.
6. Rejected with reason "Too passive": weights moved `weights_v1 -> weights_v2`; the order did not change; hard policies unaffected.
7. Set the persisted revision cap to 1 and saved: the UI reported staleness and a new policy version `policies_v1+da8802dbae`; "Re-run the decision" produced a decision under it.
8. Restarted the API; the UI still showed the policy version, the cap and `weights_v2`.
9. Stopped the API; the desk showed the honest 502 message, no fake data.

No console errors were recorded during the successful walkthrough.
