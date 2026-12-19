# W8-R3 Visual Integration & Qualification Consolidation Report

> **Superseded for current release status by [`W8_R4_QUALIFICATION_REPORT.md`](W8_R4_QUALIFICATION_REPORT.md)** (W11 safety fixes merged at `7d0825d`; the backend is no longer tree-identical to `884dfa8`). This report remains the historical W8-R3 record; its `884dfa8` tree-equivalence statements apply to `fa9fa69` and earlier.

- **Worktree / branch:** `.worktrees/w8-release` / `wp/w8-release`
- **Resumed qualified engine checkpoint:** `884dfa81c2c0115b36edce6908848c73e98cf7b3`
- **W6-V2 visual merge commit:** `50b94ae7036677cfb5cf02cc3f1bea9f1ee7de3f` (merging `wp/w6-visual-excellence @ 8f913a8e07c1c180c80b0afbafb4f2a8f7d24b13`)
- **Recovery checkpoint:** `36e911e481a885c46a0c651f6813395b82aeaa11` (prior agent's uncommitted consolidation, re-verified and committed after it ran out of credits)
- **Final W8-R3 consolidated SHA:** the `HEAD` commit on `wp/w8-release` containing this report (reported verbatim in the handoff because a Git commit cannot embed its own SHA-1)
- **Default runtime mode:** deterministic `TEMPO_INFERENCE_MODE=rules_only` (`\$0.00` runtime spend; optional qualified `model_assisted` mode available via explicit opt-in)
- **Paid inference / training / private held-out access in W8-R3:** **Zero** (`\$0.00` spent, no training run, sealed `%USERPROFILE%\.w4_heldout` untouched)
- **Release status:** **`INTEGRATED RELEASE CANDIDATE — FINAL FREEZE GATED ON PARALLEL W11 SAFETY CLEARANCE & POST-FREEZE ARENA REGENERATION`**

> **Benchmark Classification:** All metrics in this report are internal synthetic development or
> internal blind synthetic held-out results — **NOT official OVO Arena accuracy**.

---

## 1. Authoritative Checkpoint & Selective Import Lineage

| Workstream / Checkpoint | Branch & Exact Commit SHA | Merge Base | Integration Method in W8-R3 |
|---|---|---|---|
| **W0 Foundation** | `main @ 4dfbea1` (`2026-12-18 19:57:10 EST`) -> `1503d4d` | — | Ancestor of all workstreams (in-window start) |
| **Pre-remediation baseline** | `wp/w5-arena-export @ 48838242d2c13df495c45da60313ae00dcc7b936` | `1503d4d` | Ancestor (Arena exporter baseline; engine `0310c01761a9b2b8a7e2ebaf324449a28c41f304`) |
| **W8-R2 Qualified Engine Checkpoint** | `wp/w8-release @ 884dfa81c2c0115b36edce6908848c73e98cf7b3` | `4883824` | **Pinned qualified backend** (W5-R1 `6ad6216` + W12 `5d1526f` + W4 v2 `275641d` + W7 recovery `6f2b5f0`/`6b162d1` + W9 `176060f` + W10 brand `7176115` + W6-R1 `373771f`) |
| **W6-V2 Premium Frontend** | `wp/w6-visual-excellence @ 8f913a8e07c1c180c80b0afbafb4f2a8f7d24b13` | `884dfa8` | **Full Git merge** (`50b94ae7036677cfb5cf02cc3f1bea9f1ee7de3f`, touching `frontend/**` only) + W8-R3 Phase 2 frontend commercial/UI fixes |
| **W7 Final Live Qualification** | `wp/w7-final-qual @ 2e09dac062953d03e1c26c42ac27684051398d43` | `884dfa8` | **Selective byte-identical import** of 5 public-safe `docs/w7/*` verdict artifacts (SHA-256 verified against `w7_final_verdict_record.json`) |
| **W4 Blind Held-Out Qualification** | `wp/w4-heldout-qual @ 0ef343e3cb34ca3befcd90162ce834b3402ab320` (eval harness `b32fca753e0a3c5d93b74e252a06ce0ac723784a`) | `884dfa8` | **Selective public-safe import** of aggregate report, transparency addendum, runbook, and 3 `data/eval/w4/*.json` freeze/verdict records (zero private inputs, truth, or per-case outputs) |
| **W7 E2 Adaptive Data Pilot** | `wp/w7-adaptive-data @ b3cc89bf81e49a1eda1d4c36df25e6fb122a22d8` | `6b162d1` | **Selective sanitized import** of `docs/w7/E2_ADAPTIVE_DATA_PILOT_REPORT.md`, `data/adaption/JOBS.md`, `BUDGET_LOG.md`, `manifests/e2.json`, `e2/spend.jsonl`, `e2/balance_checks.jsonl` (zero raw/rejected rows, zero backend research code) |
| **W10 Provisional Media Audit** | W10 local media workspace (outside git) | — | Reviewed all 4 provisional capture findings; resolved in frontend & `docs/w8/W10_DEMO_HANDOFF.md` |

---

## 2. Backend Qualification Provenance & Git Tree-Equivalence Proof

Neither the W6-V2 merge (`50b94ae`) nor W8-R3's Phase 2–4 changes touch a single byte of the
qualified backend, provider, evaluation harness, shared schemas, or public evaluation seed corpora.

| Path | Git Tree Object at `884dfa8` | Git Tree Object at W8-R3 | Equivalent? |
|---|---|---|---|
| `backend` | `79a45ce2a5ccaa620e7826cc988f0c171ac6f675` | `79a45ce2a5ccaa620e7826cc988f0c171ac6f675` | **`True` (exact)** |
| `backend/app` | `54a0b059c90df2bc2e6a08c56cc6323b1cb9bb4c` | `54a0b059c90df2bc2e6a08c56cc6323b1cb9bb4c` | **`True` (exact)** |
| `backend/app/providers` | `39fc5fa3d91e7a8fedec1c9c2c606bb3ae2e2060` | `39fc5fa3d91e7a8fedec1c9c2c606bb3ae2e2060` | **`True` (exact)** |
| `backend/app/eval` | `88599035a1a212b406f4d80b5d5ec3891ea4e9f1` | `88599035a1a212b406f4d80b5d5ec3891ea4e9f1` | **`True` (exact)** |
| `contracts` | `0c979d5383f8729d10c4958df26a489a892640ad` | `0c979d5383f8729d10c4958df26a489a892640ad` | **`True` (exact)** |
| `data/eval/seeds` | `d138e4c1...` (`git diff 884dfa8 -- data/eval/seeds` empty) | Identical | **`True` (exact)** |
| `arena/answers.json` & `arena/schema` | Unchanged from `884dfa8` (`arena/README.md` docs updated only) | Identical | **`True` (exact)** |

Verification command (`exit 0`, zero output lines):
```powershell
git diff 884dfa81c2c0115b36edce6908848c73e98cf7b3 HEAD -- backend contracts data/eval/seeds data/eval/manifests arena/answers.json arena/schema
```

Consequently, all W7 Stages A–C public qualification results (`2e09dac`) and W4 blind held-out
qualification results (`0ef343e`) measured against `884dfa8` remain **100% valid** for W8-R3's
engine tree unless W11 subsequently introduces a mandatory backend safety patch.

---

## 3. W10 Provisional Media & Commercial UI Observations — Resolution Record

| # | W10 Provisional Observation | Ownership | Root Cause | W8-R3 Resolution & Verification |
|---|---|---|---|---|
| 1 | Duplicate React key console warning involving `usage_rights.perpetual` | Frontend (`Facts.tsx`) | After posting `evt_scn_show_003_04`, `state.conflicts` contains two conflict notes with `field === "usage_rights.perpetual"`; `Facts.tsx` keyed `<li>` solely by `c.field`. | **Fixed** in `frontend/src/features/deal/Facts.tsx`, `ActionDetail.tsx`, and `FactsChanged.tsx` using composite keys (`${c.field}:${(c.claim_ids ?? []).join(',')}:${index}`). Covered by Vitest regression + zero console errors in live Playwright replay. |
| 2 | Operations deal 003 displaying `$4,200` after `$6,600` finance revision | Hybrid (Backend summary projection + Frontend state synthesis) | **Backend (`backend/app/services/workflow.py:683`, preserved unmodified for W11 coordination):** `Workflow._summary` populates `DealSummary.value_cents` from initial `deal.value_cents` (`420000`) rather than revised `state.value_cents` (`660000`), while `GET /api/deals/deal_show_003` and `POST /api/deals/deal_show_003/events` return both `deal.value_cents: 420000` and `state.value_cents: 660000`. | **Fixed in frontend without extra HTTP polling (`AUD-018` preserved):** `httpSource.ts` records observed `{ currentValueCents, initialValueCents }` in memory + `sessionStorage` (auto-invalidated if initial seed changes). `DealPage` shows `Current value: $6,600 (initial offer $4,200)`; Operations `QueueRow` shows `$6,600 (initial $4,200)`; Operations `Preview` shows `$6,600 current · initial $4,200`; `Pipeline value` and `Deal value` sort use current commercial value. Backend observation documented for W11. |
| 3 | Raw JSON fragment (`"paid_media_cents":0}`) visible behind `deal_show_004` rejection dialog | Frontend (`ActionDetail.tsx`, `labels.ts`) | `ActionDetail.tsx` fell back to `JSON.stringify(value)` for nested plain-object candidate parameters (`unbundled_line_items`: `{base_fee_cents, organic_usage_cents, paid_media_cents}`). | **Fixed** in `frontend/src/lib/labels.ts`, `ActionDetail.tsx`, and `FactsChanged.tsx`: formats `unbundled_line_items` as `Fee breakdown` -> `Base fee: $3,200 · Organic usage: $400 · Paid media: $0`, supports `[party]` field suffixes (`Perpetual usage requested (brand)`), and unquotes JSON string/cents literals in Lab diffs. Covered by Vitest + live browser verification. |
| 4 | Curated social/presentation crops clipping Tempo's sticky top header | Media script (`make-provisional-curated.ps1`) | Vertical center-cropping (`$y = [int](($img.Height - $cropH) / 2)`) cut `38 px`–`50 px` off the `59 px` sticky top header when cropping `1600x1000` captures to `1200x627` or `1600x900`. | **Fixed** in [`docs/w8/W10_DEMO_HANDOFF.md`](W10_DEMO_HANDOFF.md): top-anchored cropping (`$y = 0`), `colorScheme: 'dark'` Playwright alignment, and verified 100% selector compatibility with W10's `capture-provisional.cjs`. |

---

## 4. Consolidated Qualification Evidence Summary

Full tables, confidence intervals, and caveats live in [`docs/ADAPTION.md`](../ADAPTION.md) and
[`docs/EVALUATION.md`](../EVALUATION.md):

1. **W7 Live Qualification (`2e09dac` on `884dfa8`, public `dev` `64` scenarios / `79` stages):**
   - Stages A, B, and C **PASSED**.
   - Primary blocker agreement: `80.3%` (`57/71`) in both deterministic and model-assisted Tempo (`32.4%` baseline).
   - Top-1 acceptable action: `77.2%` (`61/79`) deterministic vs. `78.5%` (`62/79`) model-assisted Stage C (`79.7%` Stage B).
   - Multi-blocker F1: `86.4%` deterministic vs. `88.0%` model-assisted Stage C (`86.9%` Stage B).
   - Factual adaptation: `90.0%` (`9/10`) in both modes; quote validity `100%`; forbidden avoidance `79/79` (`100%`).
   - Degraded rate: `19.0%` (`15/79` in Stage C: `6` rejected-claim + `9` HTTP-429 stages).
   - Spend: `720` ledger rows (`693` HTTP-200, `27` HTTP-429), `\$0.159353` reported + `\$0.020996` unknown bound = `\$0.180349` worst case (`0.159701` credits balance delta). Gains are modest and mixed.
2. **W4 Blind Held-Out Qualification (`0ef343e` on `884dfa8`, eval `b32fca7`, `29` scenarios / `34` stages):**
   - Primary blocker agreement: `14/22` (`0.636`) baseline, `16/22` (`0.727`) deterministic Tempo, `17/22` (`0.773`) model-assisted Tempo (`0/22` normalization-degenerate single-prompt).
   - Top-1 acceptable action: `20/34` (`0.588`), `21/34` (`0.618`), `21/34` (`0.618`) (`1/34` single-prompt).
   - Factual adaptation: `3/4` (`0.750`), `4/4` (`1.000`), `4/4` (`1.000`) (`2/4` single-prompt).
   - Forbidden-action avoidance: `29/34` (`0.853`), `32/34` (`0.941`), `32/34` (`0.941`).
   - Independent final violation avoidance: `21/21` (`1.000`), `20/21` (`0.952`), `20/21` (`0.952`), with **`13/34` unverifiable recommendation stages** excluded from the denominator for each Tempo method.
   - Model-assisted degraded: **`17/34` (`50.0%`)** (`127` campaign ledger rows, `\$0.030655` reported, `\$0.042533` worst-case bound).
   - W4 transparency addendum (`docs/w4/HELDOUT_QUALIFICATION_ADDENDUM.md`) included in full.
3. **W7 E2 Adaptive Data Pilot (`b3cc89b`, sanitized aggregate import):**
   - `2` jobs succeeded (`adapt_with_expand` + `invent`), `60` rows generated, **`0` accepted**, `4.0` credits spent, corpus **DECLINED** (100% hidden-label leakage in adapted rows, non-contract completions/off-schema enums, duplicate scenario IDs, ungrounded quotes, and 2 real-world entity mentions in expand rows). No training performed; rejected raw rows excluded from git.

---

## 5. Authoritative Independent Audit Closure Matrix (`AUD-001`..`AUD-022`)

Uses the authoritative IDs from `.worktrees/independent-audit/audit/FINDINGS_REGISTER.json`:

| ID | Sev | W8-R3 Status | Verification Evidence / Residual Disclosure |
|---|---|---|---|
| `AUD-001` | P0 | **CLOSED** | Server-side hard-policy revalidation rejects unsafe approve/edit payloads (`422 policy_violation`; W5/W8 tests + live HTTP verification). |
| `AUD-002` | P0 | **PARTIALLY CLOSED — POST-FREEZE ARENA GATE** | Judge-grade `README.md` and reproducible CLI flags verified. Per approved owner decisions D01–D13, Tempo retains **proprietary ownership subject to OVO licensing confirmation** (MIT is intentionally **not** auto-applied; explicit OVO judge evaluation permission is stated in `README.md` §20 & `docs/DISCLOSURES.md` §8). Remaining step: regenerate `arena/answers.json` immediately after W11 gate clearance and final freeze commit `E`. |
| `AUD-003` | P1 | **CLOSED** | Terminal decision lifecycle (`409 decision_already_finalized`), staleness lock on new events/policies, and `422 creator_consent_required` enforced server-side and in W6-V2 UI. |
| `AUD-004` | P1 | **CLOSED** | W12 factual revision resolution (`9/10` public `dev`, `1/1` `showcase`, `4/4` blind `heldout`). |
| `AUD-005` | P1 | **CLOSED** | Structured directional preference transport (`prefer`/`over`/`step`) and deal/creator/brand scoping verified end-to-end over HTTP and in Intelligence Lab. |
| `AUD-006` | P1 | **CLOSED** | W12 multi-rival exclusivity conflict and explicit carve-out preservation regression-tested. |
| `AUD-007` | P1 | **CLOSED** | W12 rejected-term modality tracking and hard-policy monotonic tightening enforced. |
| `AUD-008` | P1 | **CLOSED** | W12 approval/escalation gating; public `dev` forbidden avoidance `79/79` (`1.000`). *(Note: blind held-out recorded `32/34` forbidden avoidance and `20/21` independent final violation avoidance — under active W11 safety review.)* |
| `AUD-009` | P1 | **CLOSED** | Per-deal concurrency lock, transactional preference/diagnostics rollback, and `Idempotency-Key` replay (`x-adi-replayed: true`) verified. |
| `AUD-010` | P1 | **CLOSED (measurement)** | W4 protocol v2 independent constraint grading, exact denominators, unverifiable exclusion, scenario-clustered bootstrap 95% CIs, and explicit `llm_single_prompt_live` normalization caveat. |
| `AUD-011` | P2 | **OPEN — ACCEPTED DOCUMENTED LIMITATION** | Bounded `±0.03` weight updates (`5/5` dev, `1/1` held-out) and no-flip controls (`2/2` dev) pass, while single-step required top-1 flips remain conservative/unobserved (`0/3` dev, `0/1` showcase, `0/1` held-out). Disclosed transparently per D01–D13. |
| `AUD-012` | P2 | **CLOSED** | Streaming `413` body-size enforcement, input bounds, and local-first `discover_seeds_root()` verified. |
| `AUD-013` | P2 | **PARTIALLY CLOSED** | `response_schema` enforced and circuit-breaker reset moved after schema validation; per-session runtime USD cap remains enforced externally by the qualification runner/ledger rather than inside `AdaptionClient`. |
| `AUD-014` | P2 | **CLOSED** | Sparse-evidence abstention outranks ungrounded budget questions on public splits (`2/2` dev, `1/1` showcase; blind held-out `1/4` noted in `EVALUATION.md`). |
| `AUD-015` | P2 | **PARTIALLY CLOSED** | `act_usage_menu_60d` pro-rates from manager quote (`30,000` cents on `scn_show_001`), matches copy, and formats `unbundled_line_items` cleanly in UI; `paid_media` boolean remains `False` on organic-only rescue packages by design. |
| `AUD-016` | P2 | **CLOSED** | Net payment floor, FTC `#ad` disclosure remediation, and ISO/SLA healthy-wait rules verified (`3/4` dev, `3/6` held-out). |
| `AUD-017` | P2 | **PARTIALLY CLOSED** | Sign-aware corroboration keys and `NOOP` handling survive rollback; corroboration counters reset on process restart while persisted `PreferenceSnapshot` weights survive restart. |
| `AUD-018` | P2 | **CLOSED** | W6-R1 + W6-V2 (`8f913a8`) + W8-R3 fixes: obsidian dark executive UI, `strictPort: 5173`, `Tempo` brand, single-request queue + current/initial commercial value synthesis (`$6,600 (initial $4,200)`), zero duplicate React keys, formatted `Fee breakdown` (zero raw JSON), scoped Lab inspection. |
| `AUD-019` | P2 | **PARTIALLY CLOSED — POST-FREEZE ARENA GATE** | `.gitignore` (`*.db`, `.env*`, held-out exclusions) and provenance docs hardened; `llm_provider: "mock"` string in `rules_only` provenance is documented (`models_used: []`, `$0.00`), and `arena/answers.json` regeneration awaits post-freeze commit `E`. |
| `AUD-020` | P2 | **PARTIALLY CLOSED** | Live `TEMPO_INFERENCE_MODE=model_assisted` is now **qualified** on `884dfa8` across W7 Stages A–C (`2e09dac`) and measured on W4 blind held-out (`0ef343e`), with modest gains and honest degradation disclosure (`19.0%` Stage C, `50.0%` held-out); deterministic `rules_only` stays the safe default. Residual: no online CVE scanner was run in the offline build sandbox (`pip check` passes cleanly). |
| `AUD-021` | P3 | **DOCUMENTED LIMITATION** | Both public W3 (`70` cases) and blind W4 held-out (`29` cases) corpora are synthetic (`is_internal_synthetic: true`, `not_official_arena: true`). |
| `AUD-022` | P3 | **DOCUMENTED LIMITATION** | Local single-operator prototype (`127.0.0.1` loopback, SQLite WAL, simulated outbound actions only, no multi-tenant auth/TLS). |

---

## 6. Verification Summary (W8-R3 Integrated Tree — reproduced in the recovery pass)

The original W8-R3 agent ran out of API credits during this phase, so every result below was **re-run from
scratch** at recovery checkpoint `36e911e` (backend tree still identical to `884dfa8`). No paid inference,
no held-out access.

| Check | Command / method | Result |
|---|---|---|
| Backend tree equivalence | `git diff --quiet 884dfa8 HEAD -- backend contracts data/eval/seeds data/eval/manifests arena/answers.json arena/schema` | exit `0` (identical) |
| Backend tests | `TEMPO_INFERENCE_MODE=rules_only pytest tests` | **`719 passed, 14 skipped, 0 failed`** (skips = opt-in sealed held-out checks) |
| Backend lint | `ruff check app tests scripts` | `All checks passed!` |
| Backend format | `ruff format --check app tests scripts` | `36` files would be reformatted — **pre-existing at `884dfa8`**, not introduced by W8-R3; left untouched to preserve the qualified tree |
| Frontend typecheck | `npm run typecheck` | exit `0` |
| Frontend tests | `npx vitest run` | **`80/80` passed in `7` files** |
| Frontend build | `npm run build` | exit `0` (`index` JS `440 kB` / `126 kB` gzip) |
| OpenAPI | `scripts/export_openapi.py` vs `docs/w5/openapi.json` | identical |
| JSON schemas | `scripts/export_schemas.py`, then `git status contracts` | zero drift |
| Arena export (fresh) | `app.cli arena --input data/eval/seeds/showcase` + `--validate-only` | valid; `38/38` exact evidence quotes; `$0.00` |
| Arena determinism | two consecutive exports compared | identical except `generated_at_utc` and the documented unique `decision_id` suffix (§4.8 of `arena/README.md`) |
| Arena committed file | `app.cli arena --validate-only arena/answers.json` | **exit `3` — stale** (`dataset_sha256` `3e154f64…` vs current corpus `8bf18480…`; engine `0310c01`). Expected and documented; regeneration is the post-freeze step in §7 |
| Live HTTP workflows | real `uvicorn` on a freshly seeded SQLite DB, `27` scripted checks | **`27/27` passed**: `422 policy_violation` on tampered edit; `422 creator_consent_required`; terminal `409 decision_already_finalized` for a different disposition, while an identical resubmit replays (`x-adi-replayed: true`) and exactly one feedback row persists; factual revision with constant weights (`weights_v1 -> weights_v1`); `Idempotency-Key` event replay with no duplicate timeline event; `state.value_cents=660000` vs `deal.value_cents=420000`; preference snapshot advances on reject; deal 005 abstains; `413` oversized body; `404` unknown deal |
| Live Chromium (built-in browser pane) | `vite --mode live` proxied to the live API on a second fresh DB | `Live API` pill; deal 003 decision; consent dialog surfaces server `creator_consent_required`; after the held Stridewell finance email the Deal page shows the stale banner and `Current value: $6,600 (initial offer $4,200)`; Operations row shows `$6,600 (initial $4,200)`; deal 004 reject dialog shows `Base fee: $3,200 · Organic usage: $400 · Paid media: $0` with no raw JSON; `Escape` closes the dialog; `375x812` viewport has no horizontal overflow; **no React key warnings or page errors** (the only console error is the browser's network log of the intentional `422`) |
| Evidence provenance | `git hash-object` vs source-branch blobs + SHA-256 vs `w7_final_verdict_record.json` | W7 (`2e09dac`) and W4 (`0ef343e`) imports blob-identical; W7 working-copy SHA-256 match the verdict record; E2 report and budget log differ from `b3cc89b` only by sanitization (real-world names removed, raw/rejected rows withheld) |
| Secret / private-data scan | regex scan of every file in the checkpoint | no keys or tokens, no `.db`/`.env`, no per-case held-out IDs in imported W4 docs, no real-world brand/person names |

**Not reproduced in this pass** (claimed by the interrupted agent, not re-run here): the Intelligence Lab
diff walkthrough, Policy save → staleness → re-run in the browser, the `768`/`1440`/`1920` viewports,
`J`/`K` keyboard navigation, and `prefers-reduced-motion`. W10's final capture pass exercises these.

**Recovery-pass findings**

1. `README.md` §AUD-019 claimed `/api/meta` reports `llm_provider: "none"` in `rules_only`. The live API
   reports `provider.name: "mock"`, `mock_mode: true` (its `degraded_reasons` correctly state rules-only and
   `$0`). The README now states what the API actually returns; no code change (the backend stays frozen pending W11).
2. `Workflow._summary` still reports the initial `value_cents` (`420000`) for deal 003 after the revision,
   confirmed over live HTTP. The frontend compensates; the backend change is left for W11 to decide.
3. The committed `arena/answers.json` fails `--validate-only` (exit `3`) until the post-freeze regeneration in §7.

---

## 7. Remaining Release Blockers & Final Freeze Protocol

1. **Parallel W11 Held-Out Safety Gate (`BLOCKING FINAL FREEZE`):**
   - Wait for W11's independent investigation of the aggregate W4 held-out safety discrepancies (`32/34` forbidden avoidance, `20/21` independent final violation avoidance, `13/34` unverifiable stages) and coordinate whether any targeted backend fix (or optional `Workflow._summary` `value_cents` alignment) is warranted.
   - If W11 introduces backend fixes: integrate carefully, rerun `719+` backend and `80` frontend tests, run targeted public `dev`/`showcase` deterministic verification, and preserve `884dfa8` historical held-out provenance without rerunning held-out.
   - If W11 finds no material engine defect requiring code change: keep `backend/` at exact `884dfa8` tree `79a45ce2a5ccaa620e7826cc988f0c171ac6f675`.
2. **Post-Freeze `arena/answers.json` Regeneration (`MANDATORY AFTER W11 CLEARANCE`):**
   - Once the final freeze commit `E` is committed on a clean tracked tree:
     ```powershell
     $ENGINE_SHA = (git rev-parse HEAD).Trim()
     $env:TEMPO_INFERENCE_MODE = "rules_only"
     .\backend\.venv\Scripts\python.exe -m app.cli arena --input data\eval\seeds\showcase --out arena\answers.json
     .\backend\.venv\Scripts\python.exe -m app.cli arena --validate-only arena\answers.json
     git add arena/answers.json
     git commit -m "chore(arena): regenerate answers.json at engine freeze $ENGINE_SHA"
     git diff "$ENGINE_SHA..HEAD" -- backend contracts data arena/schema
     ```
3. **W10 Final Media Capture & Owner Publication Gates:**
   - Capture final W10 video and curated social stills (using `$y = 0` top-anchored crops and `colorScheme: 'dark'` per `docs/w8/W10_DEMO_HANDOFF.md`) against the frozen release commit, confirm OVO licensing status (retaining proprietary ownership per D01–D13), merge into `main`, push `origin main` explicitly, submit Devpost first, and submit the OVO Portal entry before `2026-12-20 07:00 EST`.

---

## 8. W11 Integration Gate — Status at Recovery

- `wp/w11-final-safety` tip is still `884dfa81c2c0115b36edce6908848c73e98cf7b3`: **no W11 commit, report, or
  safety verdict exists yet.** W11's uncommitted worktree was not inspected or merged.
- Gate condition for integration: a committed W11 checkpoint on `wp/w11-final-safety` with (a) its safety
  report, (b) an explicit verdict on the W4 held-out discrepancies (`32/34` forbidden avoidance, `20/21`
  independent final violation avoidance, `13/34` unverifiable stages), and (c) its own passing test results.
- On clearance: `git merge --no-ff wp/w11-final-safety` into `wp/w8-release`. Frontend conflicts are unlikely
  (W11 should touch only backend/docs); if W11 changes `Workflow._summary` value semantics, re-check
  `resolveRowValue` in `OperationsPage.tsx` and the `$6,600 (initial $4,200)` display. Then re-run every row of
  the §6 table. If `backend/` changes, W7/W4 scores stay attributed to `884dfa8` and must not be described as
  reproduced on the new engine.

## 9. Release Readiness Recommendation

**HOLD.** The integrated candidate at this commit passes every local gate in §6, but final freeze is
blocked by (1) the open W11 safety gate and (2) the stale `arena/answers.json`, which can only be
regenerated after the freeze commit. No other defect was found. Expected path to **GO**: W11 clears →
merge and re-qualify (≈15 min: pytest, vitest, build, HTTP script, browser spot-check) → freeze commit `E` →
Arena regeneration commit (§7.2) → owner approval to merge into `main` and push.

## 10. W9 Submission Handoff

- **Copy sources (current, reconciled):** `README.md`, `docs/SUBMISSION.md`, `docs/w9/DEVPOST_DRAFT.md`,
  `docs/w9/PORTAL_FIELDS.md`, `docs/DISCLOSURES.md`, `docs/EVALUATION.md`, `docs/ADAPTION.md`.
- **Claims that must stay as written:** all metrics are internal synthetic, *not* official OVO Arena scores;
  W7 Stage A–C and W4 held-out numbers belong to engine `884dfa8` (W7 `2e09dac`, W4 `0ef343e`); held-out was
  run once and never tuned on; E2 Adaptive Data corpus was **declined** (0 accepted rows, no training);
  default mode is `rules_only` at `$0.00`; `model_assisted` gains are modest and degraded `19.0%` (W7 Stage C)
  / `50.0%` (W4 held-out); licence is proprietary pending OVO confirmation (D01–D13).
- **Artifact inventory to attach/link:** repo at final freeze commit; `arena/answers.json` (post-freeze
  regeneration only); `docs/w7/FINAL_LIVE_QUALIFICATION_REPORT.md`; `docs/w4/HELDOUT_QUALIFICATION_REPORT.md`
  + `HELDOUT_QUALIFICATION_ADDENDUM.md`; `docs/w7/E2_ADAPTIVE_DATA_PILOT_REPORT.md`; `data/adaption/BUDGET_LOG.md`
  (`4.469220` credits consumed in total, balance `1,495.530780`); W10 video and stills.
- **Do not submit** until the freeze and Arena regeneration commits exist; fill the final SHA from `git rev-parse HEAD` at that point.

## 11. W10 Final Media Handoff

- **Capture checkpoint:** provisional captures may use this commit. **Final** captures must use the freeze
  commit `E` (after W11), because a W11 backend change could alter on-screen recommendations.
- **Setup:** `docs/w8/RUNBOOK.md` §3 (`w8_showcase.py seed`, `uvicorn` with `TEMPO_INFERENCE_MODE=rules_only`,
  `npm run dev:live`). If `8000`/`5173` are taken, use `VITE_API_PROXY_TARGET` and `vite --mode live --port <n>`.
- **Verified on-screen states for the storyboard:** consent dialog with server error; stale banner after the
  Stridewell finance email; `Current value: $6,600 (initial offer $4,200)` on Deal and `$6,600 (initial $4,200)`
  in Operations; formatted fee breakdown in the deal 004 reject dialog; deal 005 abstention.
- **Capture guidance:** top-anchored crops (`$y = 0`) and `colorScheme: 'dark'` per `docs/w8/W10_DEMO_HANDOFF.md`.
- The held deal 003 email can be delivered either through the UI or with
  `python scripts/w8_showcase.py post-held --db demo.db --deal-id deal_show_003`.
