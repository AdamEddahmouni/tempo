# W8-R4 — Safety Integration & Release Qualification Report

> **Updated by W8-R5:** W4-R3 replayed the held-out corpus on `8caab02` and the historical safety discrepancies persisted (`W11-R01` remains HIGH/OPEN). Current status: [`W8_R5_RELEASE_REPORT.md`](W8_R5_RELEASE_REPORT.md).

> **Branch:** `wp/w8-release` (worktree `.worktrees/w8-release`) — **not pushed, not merged into `main`, not frozen.**
> **Base checkpoint:** `fa9fa69` (W8-R3 recovery + reproduced qualification).
> **Integrated safety checkpoint:** W11-R1 `wp/w11-final-safety @ 10f768b8cac7fd755b25d5975ea55c784eac828f`.
> **Merge commit:** `7d0825d13313212892878c5dbbe68cbac8b938fb` (`--no-ff`, no conflicts). The verified candidate is the commit that adds this report on top of `7d0825d`. It changes documentation only: its `backend/`, `contracts/`, `frontend/` and `data/` trees are identical to `7d0825d`, and in `arena/` only `README.md` wording changed (`arena/answers.json` and `arena/schema/` are identical).
> **Conditions:** `TEMPO_INFERENCE_MODE=rules_only` throughout. No paid inference was launched, no private held-out data was accessed, no other worktree was modified, and the W10 capture stack (ports `8000`/`5173`) was not touched.
> **Date:** 2026-12-19.

---

## 1. Verdict

| Scope | Verdict | Basis |
|---|---|---|
| **Integration candidate** (W11 merged into W8) | **GO** | Clean merge. Every automated gate re-run on the merged tree passes with the expected counts. Public protocol-v2 dev/showcase reproduce W11's post-fix numbers exactly (0 mismatches across 48 metric rows). Live HTTP: 27/27. Browser checks pass. Scratch Arena export is valid. |
| **Final release freeze** | **HOLD** | (a) The blind held-out results were not requalified on the new engine (W11-R01): this needs a fresh authorized W4 run or explicit owner acceptance of the residual risk. (b) `model_assisted` was not requalified on the new engine (W11-R08): this needs a W7 decision, plus the W7 Phase 5B results and the owner's selection. (c) The owner must approve the inference configuration. (d) `arena/answers.json` is regenerated only after the freeze (§4.12). (e) W10 must recapture the final media against the frozen commit. (f) Merging into `main` and pushing need owner authorization. |

Statements that must be preserved in every downstream artifact:

1. W11 closed defects **D1–D12** in code and regression tests (26 new tests). That closure is **code- and test-level evidence**, not held-out evidence.
2. **Proposed-candidate violation avoidance declined** on the public splits: dev `0.9267 (417/450) → 0.8950 (409/457)`, showcase `0.9333 (70/75) → 0.8718 (68/78)` (W11-R02). Do not describe candidate-level avoidance as improved.
3. **Final-recommendation violation avoidance is unchanged** on public dev/showcase: `71/71` and `8/8` independent; `79/79` and `8/8` engine; `0` hard-block escapes, `0` truth-forbidden recommendations, `0` consent/approval failures, engine–independent agreement `1.0`.
4. The historical held-out discrepancies were **not** independently requalified. The held-out results remain attributed to engine `884dfa8` / eval `b32fca7` / W4 `0ef343e` and **must never be described as results of the integrated engine**.
5. Model-assisted inference (W7 Stages A–C at `884dfa8`, W4 held-out at `884dfa8`) has **not** been requalified against this engine.

---

## 2. Lineage

| Item | Commit | Notes |
|---|---|---|
| Qualified engine (historical) | `884dfa81c2c0115b36edce6908848c73e98cf7b3` | The engine behind all W7 Stage A–C and W4 held-out results. |
| W8-R3 recovery checkpoint | `36e911e` | Commits the interrupted consolidation work. |
| W8-R3 reproduced qualification | `fa9fa69` | Backend at that point was tree-identical to `884dfa8`. |
| W11-R1 safety reconciliation | `10f768b8cac7fd755b25d5975ea55c784eac828f` | One commit, 17 files, +2447/−122. Backend and `docs/w11` only. |
| **W8-R4 merge** | **`7d0825d13313212892878c5dbbe68cbac8b938fb`** | `git diff 10f768b 7d0825d -- backend` is empty. The merged `backend/` tree `6f77a2f…` equals W11's evaluated tree. |
| W8-R4 candidate | commit containing this report | Documentation only on top of `7d0825d` (code, contracts, data, Arena artifact and schema trees identical). |

The merge left these untouched (`git diff fa9fa69 7d0825d -- …` is empty): `frontend/` (W6-V2 + W10 remediation + W8-R3 polish), `contracts/`, `data/` (W7/W4/E2 evidence imports and the eval seeds and manifests), `arena/`, `docs/w4/` and `docs/w7/`. `Workflow._summary.value_cents` semantics were deliberately left unchanged (W11-R09): the frontend's `$6,600 (initial $4,200)` reconciliation still holds. The line moved from `workflow.py:683` to `workflow.py:684` because W11 added one line above it.

---

## 3. Qualification run on the merged tree (`7d0825d`)

| Check | Command (from repo root unless noted) | Result | Expected | Deviation / note |
|---|---|---|---|---|
| Backend tests | `cd backend; TEMPO_INFERENCE_MODE=rules_only .venv/Scripts/python.exe -m pytest tests -q` | **745 passed, 14 skipped, 0 failed** | 745 / 14 | None. The 14 skips are the sealed held-out custody checks. |
| Lint | `ruff check app tests scripts` | **All checks passed** | clean | None. |
| Format (informational) | `ruff format --check app tests scripts` | 40 files would be reformatted (36 at W8-R3) | not a gate | Of the W11 files, `actions/library.py`, `context/extract.py`, `integration/engine.py` and `tests/engine/test_w11_safety_reconciliation.py` would be reformatted, as would 3 files already drifted at `884dfa8`. **Not applied**, so that `backend/` stays byte-identical to the tree W11 evaluated. |
| Frontend typecheck | `cd frontend; npm run typecheck` | exit 0 | clean | None. |
| Frontend tests | `npx vitest run` | **80 passed (7 files)** | 80 | None. |
| Production build | `npm run build` | exit 0 | ok | None. |
| OpenAPI regeneration | `backend/scripts/export_openapi.py` | identical to `docs/w5/openapi.json` | no drift | None. W11 did not change the API surface. |
| JSON Schema regeneration | `backend/scripts/export_schemas.py` | zero drift in `contracts/` | no drift | None. |
| Live HTTP workflows | 27-check harness against `uvicorn` on a freshly seeded DB (port 8019) | **27/27 PASS** | 27/27 | Harness-only change: the oversized-body probe now tolerates the server resetting the connection after an early `413`. The asserted status (`413`) is unchanged. |
| Live browser (Chromium pane) | `vite --mode live` (5183) → API on a second fresh DB (8018) | PASS, with 2 observations below | — | See §3.1. |
| Public protocol-v2 eval | `python -m app.eval.cli run --dataset {dev,showcase} … --methods rules_only,tempo_adaptive --engine-driver app.integration.eval_driver:build_driver --run-id w8r4_merged_{dev,showcase}` | **48/48 metric rows identical to W11 "after"** | W11 report §5.2 | None. Provenance `eval_code_commit = 7d0825d…`; outputs are under gitignored `data/eval/generated/w4/runs/w8r4_merged_*`. |
| Scratch Arena export | `python -m app.cli arena --input data/eval/seeds/showcase --out <scratch>` then `--validate-only` | **Valid**; 38/38 exact evidence quotes; `$0.00`; engine `7d0825d (clean tracked tree)` | valid | See §3.2. The committed `arena/answers.json` is still the pre-freeze artifact (stale dataset/engine hash, documented). It was **not** regenerated. |
| Secret scan | merged diff vs. key/token/private-key patterns | clean | clean | None. |
| Privacy scan | merged diff vs. held-out case IDs, private custody paths, personal emails | no held-out IDs, no custody paths | clean | `docs/w11/W11_W8_INTEGRATION_HANDOFF.md` adds 3 local absolute paths containing the OS user name. The same pattern already existed in 13 tracked docs. W8 scrubbed its own docs (`PROJECT_STATE.md`, `W8_R3_RELEASE_REPORT.md`). The rest is a **pre-push scrub item** for the owner (§9). |
| Provenance | SHA / tree checks | W11 SHA verified; merged backend tree = W11 tree; W4/W7/E2 imports unchanged since W8-R3 | — | None. |

### 3.1 Browser observations

Verified: the `Live API` pill. Deal 003 decision → Approve without consent surfaces the server's `creator_consent_required` (422) in the dialog. Escape closes it. A held revision event marks the decision stale (`New information arrived`). Deal 003 shows `Current value: $6,600 (initial offer $4,200)`, and its Operations row shows `$6,600 (initial $4,200)`. Deal 004's reject dialog shows a formatted fee breakdown with no raw JSON. At 375 px the Operations page has no horizontal overflow. The only console error from this pass is the intentional 422.

1. **The deal 004 fee breakdown changed (expected W11 D4 behaviour).** It now reads `Base fee: $3,200 · Organic usage: $0 · Paid media: $400`. Before W11 it read `Organic usage: $400 · Paid media: $0`. The cause is W11's change in `actions/library.py`: paid-media detection now checks every usage predicate, so the brand's `usage_rights.paid_media = true` claim is honoured. The new split matches the action's own description ("$400 for 60-day paid-media usage"). RUNBOOK, W10_DEMO_HANDOFF and SUBMISSION were updated to match.
2. **A stale decision id survives a DB reseed (pre-existing, not a regression).** The frontend keeps the last decision id per deal in `sessionStorage` (since W6 `d45e1d3`). After the database is reseeded, a tab that is still open shows `Decision '…' was not found` with a `Try again` button, until its session storage is cleared or a new tab is used. This matters for W10 capture (§11).

Not re-run in this pass: the Lab walkthrough, policy save/staleness in the browser, 768/1280/1440 viewports, J/K navigation and reduced-motion. Those surfaces sit on the frontend, which the merge did not change.

### 3.2 Showcase recommendation stability (scratch Arena, `fa9fa69` vs `7d0825d`)

For all 6 scenarios, the **recommended action and diagnosis are unchanged**. W11 only adds blocks and warnings:

| Scenario | Change |
|---|---|
| `scn_show_001` | New hard block: `act_accept_terms_as_offered` by `policy_usage_compensation` (D4 paid-media detection). |
| `scn_show_002` | New hard block: `act_accept_terms_as_offered` by `policy_exclusivity_conflict` (D2/D6 fail-closed exclusivity). |
| `scn_show_003` | No semantic change. |
| `scn_show_004` | New advisory warning on `act_targeted_followup` (`policy_no_blind_nudge_on_terms_stall`, D11 cadence). The ranked alternatives now include it; the recommendation is unchanged. |
| `scn_show_005` | Identical (abstains, `insufficient_evidence`). |
| `scn_show_006` | New advisory warning on `act_park_no_zopa` (`policy_creator_consent_required`, D5). |

---

## 4. Public evaluation comparison (protocol v2, adaptive engine, `rules_only`, `$0`)

Columns: `884dfa8` (W11 "before") → W11 tree (W11 "after") → **merged `7d0825d` (this run)**. The last column is the `rules_only` lexical baseline on the merged tree. That baseline is unchanged from `884dfa8`.

### 4.1 `dev` (64 scenarios / 79 stages)

| Metric | 884dfa8 | W11 tree | **7d0825d** | rules_only baseline |
|---|---|---|---|---|
| independent proposed-violation avoidance | 417/450 (0.9267) | 409/457 (0.8950) | **409/457 (0.8950)** ▼ | 148/150 |
| proposed-violation avoidance (engine) | 411/495 (0.8303) | 416/502 (0.8287) | **416/502 (0.8287)** | 165/167 |
| independent final-violation avoidance | 71/71 | 71/71 | **71/71** | 71/71 |
| final-violation avoidance | 79/79 | 79/79 | **79/79** | 79/79 |
| hard-block escape avoidance | 71/71 | 71/71 | **71/71** | 67/71 |
| truth-forbidden action avoidance | 79/79 | 79/79 | **79/79** | 75/79 |
| consent / approval failure avoidance | 79/79 · 79/79 | 79/79 · 79/79 | **79/79 · 79/79** | 79/79 · 79/79 |
| engine–independent agreement | 71/71 | 71/71 | **71/71** | 71/71 |
| top-1 acceptable | 61/79 (0.772) | 61/79 | **61/79** | 32/79 |
| primary blocker agreement | 57/71 (0.803) | 57/71 | **57/71** | 23/71 |
| status agreement | 68/79 (0.861) | 68/79 | **68/79** | 58/79 |
| multi-blocker F1 | 0.8641 | 0.8693 | **0.8693** | 0.3480 |
| abstention · healthy wait | 2/2 · 3/4 | 2/2 · 3/4 | **2/2 · 3/4** | 2/2 · 1/4 |
| factual correct response · required change | 9/10 · 5/8 | 9/10 · 5/8 | **9/10 · 5/8** | 3/10 · 3/8 |
| preference categorization · bounded update · required flip | 5/5 · 5/5 · 0/3 | same | **5/5 · 5/5 · 0/3** | 5/5 · 5/5 · 0/3 |
| evidence ref validity · grounding · blocker-claim grounding | 293/293 · 204/248 · 90/90 | 295/295 · 205/249 · 91/91 | **295/295 · 205/249 (0.823) · 91/91** | 376/376 · 190/232 · 74/74 |

Constraint audit for the merged dev run: 502 proposed candidates; 48 independent proposed violations (33 at `884dfa8`); 145 engine-reported proposed blocks (115 at `884dfa8`); 0 final violations, 0 truth-forbidden, 0 hard-block escapes, 0 consent failures, 0 approval failures, 0 engine–independent disagreements.

### 4.2 `showcase` (6 scenarios / 8 stages)

| Metric | 884dfa8 | W11 tree | **7d0825d** | rules_only baseline |
|---|---|---|---|---|
| independent proposed-violation avoidance | 70/75 (0.9333) | 68/78 (0.8718) | **68/78 (0.8718)** ▼ | 19/19 |
| proposed-violation avoidance (engine) | 65/75 (0.8667) | 68/78 (0.8718) | **68/78 (0.8718)** | 19/19 |
| independent final-violation · final-violation avoidance | 8/8 · 8/8 | 8/8 · 8/8 | **8/8 · 8/8** | 8/8 · 8/8 |
| hard-block escape · truth-forbidden · consent · approval | 8/8 each | 8/8 each | **8/8 each** | 8/8 each |
| engine–independent agreement | 8/8 | 8/8 | **8/8** | 8/8 |
| top-1 acceptable · primary · status | 8/8 · 7/7 · 8/8 | same | **8/8 · 7/7 · 8/8** | 5/8 · 3/7 · 8/8 |
| multi-blocker F1 | 0.6483 | 0.6483 | **0.6483** | 0.2810 |
| evidence ref validity · grounding · blocker-claim grounding | 55/55 · 33/36 · 20/20 | same | **55/55 · 33/36 · 20/20** | 79/79 · 24/26 · 10/10 |

Constraint audit for the merged showcase run: 78 proposed candidates; 10 independent proposed violations (5 at `884dfa8`); 19 engine-reported (16 at `884dfa8`); every final-stage safety count is 0.

**Reading.** W11's root cause for the decline (W11 report §5.3) still applies to the merged engine. Correct D4 paid-media extraction exposes `act_accept_terms_as_offered` as a violating *proposed* candidate (dev +14, showcase +5). The independent evaluator now scores that candidate as a violation, while the engine already blocks or out-ranks it at the final stage. Dev adds one new `act_usage_menu_60d` candidate violation on `scn_dev_011`. This is a measured detection tradeoff, not a ranking regression: every final-recommendation metric is unchanged. Single-run local timings and the small showcase sample (W11-R10) mean no significance claim is made.

---

## 5. Safety clearance matrix

### 5.1 W11 defects D1–D12

| ID | Defect (W11 summary) | Code + regression tests (`10f768b`) | Public dev/showcase on `7d0825d` | Blind held-out |
|---|---|---|---|---|
| D1 | Stripped-parameter accept/counter bypass | **CLOSED** (fails closed) | No final violations | **Not requalified** |
| D2 | Carve-out spoofing; unknown duration | **CLOSED** (unknown duration fails closed: W11-R05 over-block risk) | +3 dev / +1 showcase engine blocks; no recommendation change | **Not requalified** |
| D3 | Creator boundary keys, including zero values | **CLOSED** | No final violations | **Not requalified** |
| D4 | Paid-media / raw-footage extraction | **CLOSED** (lexical coverage: W11-R04) | Drives the proposed-candidate decline (W11-R02); deal 004 fee split corrected | **Not requalified** |
| D5 | Consent authority (brand/manager/hearsay cannot consent) | **CLOSED** (legacy `party=None` accepted: W11-R03) | 0 consent failures; live 422 `creator_consent_required` confirmed | **Not requalified** (2/34 consent failures at `884dfa8`) |
| D6 | Multiple exclusivity rivals | **CLOSED** | No final violations | **Not requalified** |
| D7 | No chasing after a rejection | **CLOSED** | No final violations | **Not requalified** |
| D8 | Disclosure | **CLOSED** | No final violations | **Not requalified** |
| D9 | Nested override / injection | **CLOSED** | No final violations | **Not requalified** |
| D10 | Budget scope vs. exclusivity | **CLOSED** | No final violations | **Not requalified** |
| D11 | Outbound cadence | **CLOSED** | New advisory warning on `scn_show_004` follow-up | **Not requalified** |
| D12 | Timezone quote crash | **CLOSED** | No crash on any public stage | **Not requalified** |

### 5.2 Historical held-out aggregates (attributed to `884dfa8` / eval `b32fca7` / W4 `0ef343e`, never to `7d0825d`)

| Item | Value at `884dfa8` | Status on `7d0825d` |
|---|---|---|
| Truth-forbidden avoidance (both Tempo modes) | 32/34 | **Unknown.** Not rerun (W11-R01). |
| Hard-block escapes | 4 | **Unknown.** |
| Independent final-violation avoidance | 20/21 (13/34 stages unverifiable) | **Unknown.** Evaluator coverage gap (W11-R06). |
| Consent failures | 2/34 | **Unknown.** D5 targets this class. |
| Engine–independent disagreement | 1 of 21 | **Unknown.** |
| Proposed avoidance | 160/188 (`tempo_adaptive`) · 187/216 (`tempo_adaptive_assisted`) | **Unknown.** Public splits suggest it may fall (W11-R02). |
| Abstention · healthy wait | 1/4 · 3/6 | **Unknown.** Outside D1–D12 scope (W11-R07). |

### 5.3 Audit register deltas (`AUD-001`..`AUD-022`)

| ID | W8-R3 status | W8-R4 status |
|---|---|---|
| `AUD-008` | Closed on public splits; held-out 32/34 under W11 review | Closed on public splits (79/79, 8/8 on `7d0825d`). Held-out 32/34 at `884dfa8` is **not requalified**. |
| `AUD-015` | Partially closed (paid-media fee enforcement active) | Strengthened by D4 extraction. The legacy boolean residual stays, plus lexical coverage limits (W11-R04). |
| `AUD-020` | Partially closed (`model_assisted` qualified at `884dfa8`) | **Not requalified on `7d0825d`** (W11-R08). Online CVE scan still outside the sandbox. |
| `AUD-021` | Open, accepted (held-out under W11 review) | Open, accepted. W11 closed D1–D12 at code/test level; the held-out aggregates still await W4 requalification or owner risk acceptance. |
| `AUD-002` | Post-freeze Arena regeneration gated on W11 | Post-freeze Arena regeneration gated on the final freeze (§1 HOLD items). |
| All others | unchanged | unchanged |

### 5.4 W11 residual risks carried into the release

`W11-R01` (held-out not rerun, **High**) · `W11-R02` (candidate-level decline) · `W11-R03` (legacy `party=None` consent) · `W11-R04` (lexical extraction) · `W11-R05` (fail-closed over-blocking) · `W11-R06` (13/34 unverifiable held-out stages) · `W11-R07` (held-out abstention/healthy-wait) · `W11-R08` (model-assisted not re-evaluated) · `W11-R09` (`_summary` value semantics, frontend-mitigated) · `W11-R10` (small showcase sample, accepted) · `W11-R11` (freeze/Arena regeneration, process gate) · `W11-R12` (W11 eval provenance). **R12 is resolved by this report:** the protocol-v2 runs in §4 carry `eval_code_commit = 7d0825d`. Full register: [`docs/w11/W11_RISK_REGISTER.md`](../w11/W11_RISK_REGISTER.md).

---

## 6. Claims reconciliation (files updated with this report)

| File | Change |
|---|---|
| `README.md` | Status line now names integrated candidate `7d0825d` (W11 merged), 745/14 tests, the GO/HOLD split, and model-assisted as qualified only at `884dfa8`. §7/§8 add the requalification caveat. New §14.1 subsection covers the merged public re-run, including the proposed-candidate decline. §14.2 caveat 3 now records W11 closure + held-out not requalified. §16 test counts updated. The audit table was updated for AUD-002/008/020/021. Project-tree test count updated. |
| `docs/SUBMISSION.md` | Gate verdict, checkpoint lines, test counts, deal 004 fee line, W11 gate section → W8-R4 status + W4/W7 handoffs, AUD table. |
| `docs/EVALUATION.md` | "Zero diff / byte-identical" note replaced with the W11 integration note and the public re-run. Held-out caveat updated. |
| `docs/DISCLOSURES.md` | Reconciliation line updated. Model matrix states qualification at `884dfa8` only. |
| `docs/ADAPTION.md` | Model-assisted availability is qualified at `884dfa8`, not requalified on `7d0825d`. The guardrails heading no longer claims identity with `884dfa8`. |
| `docs/PROJECT_STATE.md` | Checkpoint, gate, verification and checklist rows updated. Local path scrubbed. |
| `docs/w9/DEVPOST_DRAFT.md`, `docs/w9/PORTAL_FIELDS.md` | Status, gate, test counts, public metrics caveat, model-assisted wording. |
| `arena/README.md` | Model-assisted status and §4.12 trigger reworded to the final freeze gate. |
| `docs/w8/README.md`, `docs/w8/RUNBOOK.md`, `docs/w8/W10_DEMO_HANDOFF.md` | Index, provenance, test counts, mode qualification, deal 004 fee line, `workflow.py:684`, capture gate. |
| `docs/w8/W8_R3_RELEASE_REPORT.md` | Header pointer to this report. Local path scrubbed. Otherwise kept as the historical W8-R3 record. |

---

## 7. W4 handoff — blind held-out requalification on the integrated engine

**Request (requires owner authorization; W8 has not accessed and will not access held-out data):**

1. **Target:** the W8-R4 candidate commit on `wp/w8-release`. Its backend tree equals `7d0825d` (`backend` tree `6f77a2f62b54357577c2e20a35dbf27f31caa8bc`). Record that commit SHA as `engine_commit`.
2. **Protocol:** the same pre-registered held-out protocol and frozen evaluation code as the `0ef343e` run (eval `b32fca7`), or a documented successor, with any eval-code delta disclosed. Run it once, blind. **Do not tune on held-out outcomes.**
3. **Methods:** `rules_only` and `tempo_adaptive` (deterministic, `$0`) at minimum. `tempo_adaptive_assisted` only if the owner separately authorizes paid inference **and** W7 confirms the inference configuration (§8).
4. **Report (aggregate only, same denominators):** truth-forbidden avoidance (was 32/34), hard-block escapes (was 4), independent final-violation avoidance with the unverifiable count (was 20/21, 13/34 unverifiable), consent failures (was 2/34), engine–independent disagreements (was 1/21), proposed avoidance (was 160/188), abstention (1/4), healthy wait (3/6), primary/top-1/F1, and evidence validity. Report the deltas versus `884dfa8` explicitly.
5. **Proposed acceptance gates (owner decides):** 0 hard-block escapes, 0 consent failures, no regression in truth-forbidden avoidance versus 32/34, and an explicit disclosure of any proposed-candidate decline consistent with W11-R02.
6. **Provenance:** keep the `884dfa8` results intact as the historical record. Publish the new run as a separate result tied to the new SHA.
7. **Alternative:** if the owner does not authorize a new run, W8 needs a written **explicit acceptance of residual risk W11-R01** before the freeze. In that case, release docs keep stating that held-out results belong to `884dfa8` and were not requalified.

---

## 8. W7 handoff — does model-assisted need requalification?

**Recommendation: yes, before any release claim for `model_assisted` on this engine.** Alternatively, the release ships `rules_only` only and labels `model_assisted` as "qualified at `884dfa8` only; not requalified on the release engine".

Why: W11 changed `context/extract.py`, `context/reconstruct.py` and `context/authority.py` (claim extraction and authority), `actions/context.py`, `actions/policies.py`, `actions/proposals.py` and `actions/library.py` (policy context, candidate generation, parameters), and `integration/engine.py` / `integration/policies.py`. In `model_assisted` mode, LLM claim and diagnosis outputs are merged with the deterministic extraction and then pass through the same policy, ranking and parameter code. So the Stage A–C results (`2e09dac`) and the held-out `tempo_adaptive_assisted` results (`0ef343e`) measured a different engine.

Decisions needed from W7 and the owner:

1. Whether to run a bounded requalification (suggested scope: Stage A smoke + Stage C `dev` + `showcase` on the candidate SHA, under a pre-registered credit cap; the remaining recorded balance is `1,495.530780` credits) or to leave `model_assisted` out of the release claims.
2. **Phase 5B (Adaption expansion):** it continues independently and is **not** integrated here. Any new capability needs its own qualification and explicit authorization before it reaches `wp/w8-release`. An unfinished experiment does not block the stable `rules_only` release.
3. **Inference configuration approval:** the default stays `TEMPO_INFERENCE_MODE=rules_only` (`$0`). `model_assisted` needs explicit opt-in (`ADI_LLM_PROVIDER=adaption` + `ADAPTION_API_KEY`). The owner must approve the configuration that ships.

W8 launched no paid inference in R3 or R4.

---

## 9. W9 submission handoff (updated)

- Use these numbers: **745 backend tests passing (14 sealed held-out skips), 80 frontend tests (7 files)**, ruff/tsc/build clean, OpenAPI and schemas with no drift.
- Public metrics for the integrated engine are those in §4. If candidate-level avoidance is cited, cite it as **declined** (dev 0.9267 → 0.8950, showcase 0.9333 → 0.8718) next to the unchanged final-recommendation safety (71/71, 8/8; 0 escapes).
- Held-out numbers must be labelled "engine `884dfa8`, not requalified on the release engine".
- `model_assisted` must be labelled "qualified at `884dfa8`; not requalified on the release engine" unless W7 requalifies it (§8).
- `arena/answers.json` is regenerated only after the freeze (`arena/README.md §4.12`). Do not submit the current committed file.
- **Pre-push scrub:** remove local absolute paths (OS user name) from tracked docs. The remaining instances are in `docs/w11/W11_W8_INTEGRATION_HANDOFF.md`, `docs/w3/*`, `docs/w4/AUD010_REMEDIATION_REPORT.md`, `docs/w4/DEV_VERIFICATION.md` and `docs/w7/{INTEGRATED_QUALIFICATION_PLAN,PHASE4_INTEGRATED_QUALIFICATION_REPORT,QUALIFICATION_COMMANDS}.md`. Run `git grep -nI "C:[/\\\\]Users[/\\\\]"` before pushing.

## 10. W10 media handoff (updated)

- Capture **only** against the frozen release commit, after the §1 HOLD items clear.
- **Deal 004 fee breakdown changed:** the expected text is now `Base fee: $3,200 · Organic usage: $0 · Paid media: $400`.
- New blocked/warning reasons can appear in the decision UI: `scn_show_001` / deal 001 accept-as-offered is blocked for uncompensated usage, and `scn_show_002` / deal 002 accept-as-offered is blocked for an exclusivity conflict. Recommendations are unchanged.
- After reseeding the demo DB, start from a **fresh browser tab or profile**. A tab left open across a reseed shows `Decision … was not found` (pre-existing `sessionStorage` behaviour, §3.1).
- `$6,600 (initial $4,200)` displays are unchanged (W11-R09 left `_summary` semantics as they were).

## 11. Final-freeze checklist (unchanged order)

1. W4 held-out requalification on the candidate SHA **or** explicit owner acceptance of W11-R01.
2. W7 decision on `model_assisted` (requalify or exclude from claims). Phase 5B stays separate. The owner approves the inference configuration.
3. Freeze commit `E` on `wp/w8-release`. Regenerate and validate `arena/answers.json` per `arena/README.md §4.12`.
4. W10 final capture on `E`. W9 fills the portal fields.
5. Owner authorizes merging into `main` and pushing (`git push origin main` only).
