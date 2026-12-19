# W8-R3 -> W10 Final Demo & Media Handoff

Commands are in `RUNBOOK.md` §3. Everything below reflects the integrated **W8-R4** release candidate
(`wp/w6-visual-excellence @ 8f913a8` + W8-R3 commercial/UI polish + W11 safety fixes merged at `7d0825d`;
see `W8_R4_QUALIFICATION_REPORT.md` §10 for what changed on screen):
real engine, real HTTP API, real browser, deterministic `TEMPO_INFERENCE_MODE=rules_only` default.
Nothing is staged, mocked, or faked.

## W10 provisional observation resolutions (all 4 verified)

1. **Duplicate `usage_rights.perpetual` React key warning (`FIXED`, frontend):**
   `Facts.tsx` previously keyed conflict items solely by `conflict.field`; after recording
   `evt_scn_show_003_04`, two conflict notes share `field === "usage_rights.perpetual"`.
   `Facts.tsx`, `ActionDetail.tsx`, and `FactsChanged.tsx` now use composite unique keys
   (`${c.field}:${(c.claim_ids ?? []).join(',')}:${index}`). Zero React duplicate-key console errors
   occur during the full S1–S11 capture sequence.
2. **Operations deal 003 showing `$4,200` after `$6,600` revision (`FIXED` in UI + backend behavior documented):**
   - **Exact backend behavior (`backend/app/services/workflow.py:684`, semantics deliberately left unchanged by W11, `W11-R09`):**
     `GET /api/deals` populates `DealSummary.value_cents` from `deals.value_cents` (`420000`, the initial
     seed offer), whereas `GET /api/deals/deal_show_003` and `POST /api/deals/deal_show_003/events`
     return both `deal.value_cents: 420000` and `state.value_cents: 660000`.
   - **Frontend commercial distinction (`httpSource.ts`, `DealPage.tsx`, `OperationsPage.tsx`):**
     Without adding extra HTTP polling (preserving `AUD-018`), `httpSource` records observed
     `{ currentValueCents, initialValueCents }` from single-deal and event responses. After the
     `$6,600` Stridewell finance message is recorded, `DealPage` displays
     `Current value: $6,600 (initial offer $4,200)`, Operations `QueueRow` displays
     `$6,600 (initial $4,200)`, Operations `Preview` displays `$6,600 current · initial $4,200`, and
     `Pipeline value` / `Deal value` sorting reflect the current `$6,600` commercial state.
3. **Raw JSON fragment (`"paid_media_cents":0}`) behind deal-004 rejection dialog (`FIXED`, frontend):**
   `ActionDetail.tsx` and `labels.ts` now format nested plain-object action parameters such as
   `unbundled_line_items` into readable commercial copy
   (`Fee breakdown` -> `Base fee: $3,200 · Organic usage: $0 · Paid media: $400`, after W11's D4 paid-media fix) and format
   party-qualified fact fields (`usage_rights.perpetual[brand]`, `budget.cents[brand]`) and quoted
   JSON literals cleanly in `DealPage` and `LabPage`.
4. **Cropped presentation assets clipping the sticky header (`FIXED` via top-anchored crop rule below):**
   `make-provisional-curated.ps1` previously centered crops vertically
   (`$y = [int](($img.Height - $cropH) / 2)`), trimming `38 px`–`50 px` off Tempo's `59 px` sticky top
   header when converting `1600x1000` stills to `1200x627` (`1.91:1`) or `1600x900` (`16:9`).
   For final social/deck crops, anchor crops at the top (`$y = 0`):
   ```powershell
   $x = [int](($img.Width - $cropW) / 2)
   $y = 0
   ```
   This preserves 100% of the Tempo brand bar, workspace tabs, and route header across LinkedIn
   (`1200x627`), X (`1600x900`), and `1920x1080` hero exports.

## Playwright capture compatibility notes for W6-V2 obsidian dark UI

- **Theme:** W6-V2 uses an obsidian dark executive palette (`#0B0E14` canvas, `#111620` sheets,
  `#6E7BFF` brand accent). Set `colorScheme: 'dark'` in Playwright context options so native form
  controls and scrollbars match the dark theme tokens.
- **Selector compatibility:** Every selector in `scripts/capture-provisional.cjs` (`ol li button[data-row]`,
  `What was said`, `Settled and unsettled`, `Policies`, `Run a decision`, `/next$/`,
  `/^Accept the terms/`, `This option fails a hard policy`, `/^1\. Propose new usage terms/`,
  `Approve`, `dialog[open]`, `What is blocking it`, `#message-text`, `#record-message-title`,
  `Record message`, `Recorded. The timeline and decision state were updated.`,
  `/New information arrived/`, `/Show the updated recommendation/`, `Facts changed`,
  `Preferences changed`, `Reject`, `Reason`, `Record the rejection`,
  `/Recorded: you rejected an option/`, `fieldset` `Revision rounds cap`,
  `/Save Revision rounds cap/`, `/Decisions made before this change are stale/`,
  `Re-run the decision`, `/Re-ran the decision under the current policies/`) remains intact.

## What the live product truthfully shows

| Beat | Where | What appears (measured in W8-R3) | Say | Do not say |
|---|---|---|---|---|
| 1. Attention queue | Operations | Six showcase deals; at-risk and stalled tags; scoped urgency filters; "No decision yet — analyze this deal" | "Deals that need attention, ranked from their own message history" | - |
| 2. Evidence-backed deal | Deal 003 | Timeline quotes; usage "No overlap"; fee "Below floor"; readable conflict sentences; `Value: $4,200` pre-revision | "Every position points at the verbatim quote it came from" | - |
| 3. Diagnosis + action | Decision -> Run a decision | "Propose new usage terms next"; "heuristic confidence 0.90, not a probability"; consent-blocked accept under "Blocked by policy"; "Simulated: nothing is sent" | "It found the blocker, ranked legal options, and isolated policy-blocked ones" | "90% likely", "accuracy", "it sent/negotiated" |
| 4. Honest mode | Same page | Info badge `"Rules only"` — `"Deterministic rules-only evaluation — external model assistance is turned off for this run."` (amber `"Not a full analysis."` appears only on unplanned model degradation) | "Deterministic inference is the default, and optional model-assisted mode degrades safely to rules" | "AI-powered decision" when running in `rules_only` |
| 5. New facts | Deal page form -> post the held-back email | "Recorded. The timeline and decision state were updated." plus factual diff (4 fact changes, 1 blocker change, 15 ranking changes); `"New information arrived"`; updated recommendation; `Current value: $6,600 (initial offer $4,200)` on Deal 003 and `$6,600 (initial $4,200)` on Operations | "New facts update commercial state while weights stay fixed, and approval locks until you inspect the update" | "It flipped to the right answer" (it is a near-tie between two usage proposals) |
| 6. Learning | Deal 004 -> Reject -> Too passive | Clean `Fee breakdown` (`Base fee: $3,200 · Organic usage: $0 · Paid media: $400`); `"Weights moved from weights_v1 to weights_v2. The order of options did not change. Hard policies are unaffected."` | "Scoped feedback moves weights by one bounded step and never mutates facts or hard safeguards" | "It learned your style" / "the recommendation changed" on 004 |
| 7. Policy management | Deal page Policies panel | Hard safeguards vs agency preferences filter pills; effective version; ignored/contradictory rows; save revision cap -> `"Decisions made before this change are stale"`; re-run -> decision under `policies_v1+<fingerprint>` | "What you save is what the server enforces, and hard safety rules can only be tightened" | "You can turn creator consent off" |
| 8. Lab | Intelligence lab | Cleanly formatted factual diff (`$4,200` -> `$6,600`, `Ridgeway Running`); `weights_v1 -> weights_v2` (`0.30 -> 0.33`, `0.15 -> 0.12`); `"Internal synthetic evaluation — NOT official OVO Arena accuracy"` | "Factual state updates and preference updates are audited separately" | Any official OVO Arena score |
| 9. Resilience (optional) | Stop the API | `"Could not load the queue"` with explicit status and `"Nothing was sent or changed."` | "Failures are explicit, never a fabricated recommendation" | - |

**Abstention beat (recommended):** deal 005 (Aiden Morales x Harbor Goods). It produces
`"Diagnosis withheld: insufficient evidence"` / `"No blocker is invented"` and recommends asking a
clarifying question (`request_clarification`).

## Verified adaptation demonstrations

All values below come from the real engine on public data (`data/eval/seeds`). Weight values are
in `PreferenceSnapshot` units; scores are W2's heuristic totals, not probabilities.

### A. Material new information changes the candidate, weights preserved

| Field | Value |
|---|---|
| Scenario | `scn_show_003` (showcase deal 003, Tessa Morales x Stridewell Apparel) |
| Initial state | primary `terms_usage_rights`; state `sha256:91a17e53...`; initial offer `$4,200`; recommendation `act_usage_renewal_instead_of_perpetual` (`propose_usage_terms`) |
| New event | Brand finance email (`evt_scn_show_003_04`): `"$6,600 total for evergreen paid usage, 30 days apparel-only, Ridgeway Running carved out"` |
| Updated state | `sha256:4529d00d...`; current value `$6,600` (initial offer `$4,200` preserved); 4 fact changes, 1 blocker change |
| Updated recommendation | `act_usage_menu_60d` (`propose_usage_terms`) |
| Evidence | Event 4 quote is verbatim in the decision; brand budget `660000` supersedes `420000` |
| Score margin | Near-tie: the two usage proposals were within `~0.005` before the event; the new facts reorder them |
| Policy checks | `accept_terms` still blocked by creator consent; rate floor passes at `$6,600`; exclusivity cap 30 passes with the carve-out |
| Diff kind | `factual` (`weights_v1 -> weights_v1`, all six weights unchanged) |
| Limitation | Both before and after are usage proposals; W3's post-revision expectation is `accept_terms`/`escalate_internal` (remaining blocker is creator sign-off). Present as "new facts update state and reorder close options", never as a solved deal |

### B. Preference feedback moves weights, facts untouched

| Field | Value |
|---|---|
| Scenario | `scn_show_004` (`deal_show_004`) |
| Initial state | recommendation `act_usage_menu_60d`; `weights_v1`; state `sha256:578cb328...` |
| Feedback | Reject, reason `too_passive` |
| Updated state | Same state hash; 0 fact changes, 0 blocker changes |
| Updated recommendation | `act_usage_menu_60d` (unchanged; margin `~0.065`) |
| Weight change | `weights_v2`: expected progress `0.30 -> 0.33`, relationship safety `0.15 -> 0.12` |
| Diff kind | `preference`; hard policies unaffected; no blocked candidate became recommended |

### C. Preference-driven reorder (near-tie, shown honestly)

| Field | Value |
|---|---|
| Scenario | `deal_show_002` (showcase) |
| Initial state | recommendation `act_usage_renewal_instead_of_perpetual` |
| Feedback | Reject, reason `too_aggressive` |
| Updated recommendation | `act_usage_menu_60d` (margin `+0.0016` after the step — a near-tie, not a wide shift) |
| Weight change | relationship safety `0.15 -> 0.18`, revenue impact `0.20 -> 0.17` |

## Verified qualification facts for slides / voiceover (do not overclaim)

- **Default vs optional mode:** Deterministic `rules_only` is the default runtime mode. Qualified
  `model_assisted` inference via Adaption (`gemma-4-31b-it` across `extract_claims`, `diagnose`,
  `propose_actions` with deterministic policy/ranking enforcement) passed W7 Stages A, B, and C at
  engine SHA `884dfa8` and is optionally available when `ADAPTION_API_KEY` and
  `TEMPO_INFERENCE_MODE=model_assisted` are set. It has **not** been requalified on the integrated
  W11 engine (`7d0825d`); do not show it in the final video unless W7 requalifies it.
- **Public development benchmark (`64` scenarios, `79` stages, W7 Stage C):** Primary blocker
  agreement `80.3%` (`57/71`) in both Tempo modes; top-1 acceptable action `77.2%` (`61/79`)
  deterministic vs `78.5%` (`62/79`) model-assisted; multi-blocker F1 `86.4%` deterministic vs
  `88.0%` model-assisted; factual adaptation `90.0%` (`9/10`) in both modes; Stage C degraded rate
  `19.0%` (`15/79`). Gains from model assistance are modest and mixed.
- **Independent blind held-out qualification (`29` scenarios, `34` stages, W4 `0ef343e` on engine `884dfa8`):**
  Primary blocker agreement `14/22` deterministic baseline, `16/22` Tempo deterministic, `17/22`
  Tempo model-assisted; top-1 acceptable `20/34`, `21/34`, `21/34`; factual adaptation `3/4`, `4/4`,
  `4/4`; forbidden-action avoidance `29/34`, `32/34`, `32/34`; independent final violation avoidance
  `21/21`, `20/21`, `20/21` (with `13` Tempo stages recommending action types whose parameter
  compatibility is unverifiable by the independent simulator); model-assisted degraded on `17/34`
  (`50.0%`) stages under live rate limits. Never present held-out or internal dev metrics as official
  OVO Arena scores, and never cite the normalization-degenerate single-prompt LLM baseline (`0/22`
  primary, `1/34` top-1 due to snake_case taxonomy mismatch) to claim dramatic superiority.
- **W4-R3 held-out replay on the release engine (`8caab02`, `rules_only`, `\$0.00`):** deterministic
  results identical to `884dfa8`; the W11 fixes did **not** resolve the held-out safety discrepancies
  (`4` hard-block escapes, `2` consent failures, `32/34` forbidden avoidance, `20/21` independent final
  avoidance, `13/34` unverifiable). Any slide or video beat showing held-out safety numbers must label
  them **Safety HOLD** and follow [`docs/w4/W4_R3_W10_EVIDENCE.md`](../w4/W4_R3_W10_EVIDENCE.md) §3.
- **Adaptive Data pilot (W7 E2):** 2 Adaption Adaptive Data jobs succeeded (`60` rows generated,
  `4.0` credits spent), `0` rows accepted after quality/leakage/identity/grounding screening; no
  training was performed.
- **Final capture gate:** Wait for the final freeze (HOLD items: owner Path A/B decision on the W4-R3
  held-out safety HOLD, W7 model-assisted decision) before shooting the locked final video/stills so
  media provenance matches the final release SHA. Since W8-R5, a tab kept open across a demo-DB
  reseed no longer shows `Decision … was not found`: the remembered decision id is dropped and the
  deal shows no recommendation yet. A fresh tab/profile is still the cleanest way to start a capture.
