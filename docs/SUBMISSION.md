# Tempo — Judge-Facing Release & Submission Readiness Checklist (W8-R3)

> **Release Gate Verdict (W8-R4 on `wp/w8-release`):** **`W11 SAFETY FIXES INTEGRATED & RE-QUALIFIED (GO FOR CANDIDATE) — FINAL FREEZE ON HOLD: W4-R3 HELD-OUT REPLAY ON `8caab02` DID NOT CLEAR THE HISTORICAL SAFETY DISCREPANCIES (SAFETY HOLD) — PENDING OWNER PATH A/B DECISION, W7 MODEL-ASSISTED DECISION & POST-FREEZE ARENA REGENERATION`** ([`docs/w8/W8_R4_QUALIFICATION_REPORT.md`](w8/W8_R4_QUALIFICATION_REPORT.md))
>
> - **Product:** **Tempo** — *"The right move, at the right time."*
> - **Competition:** OVO Hack 48 · **Track 3:** *Rescue the Stalled Deal* (`Rescue`, sponsored by Adaption Labs)
> - **Public Repository:** `https://github.com/AdamEddahmouni/tempo`
> - **Integrated Release Candidate:** merge `7d0825d13313212892878c5dbbe68cbac8b938fb` (W11 `10f768b8cac7fd755b25d5975ea55c784eac828f` into W8-R3 `fa9fa69`; `contracts/` unchanged)
> - **Historical Qualified Engine:** `884dfa81c2c0115b36edce6908848c73e98cf7b3` (all W7 live results and the original W4 held-out run; deterministic held-out columns **replayed identically on `8caab02` by W4-R3** — safety HOLD; model-assisted **not requalified**)
> - **Integrated Frontend:** `wp/w6-visual-excellence @ 8f913a8` (merged at `50b94ae`) + W8-R3 commercial/UI fixes + W13 product language + W8-R5 presentation fixes (`85/85` Vitest tests passing)

> **Dated supersession (2026-12-19, W15 publication):** the W8-R4 gate above is historical. The current published checkpoint is W8-R8 (W11-R3 recovery, W8-R7 signoff/refusal safety, W16 viability and W19 intervention). The final freeze remains on **HOLD** because held-out safety is not cleared and model-assisted mode is not requalified. `arena/answers.json` has been regenerated from the published engine. See [`docs/w8/W8_R7_RELEASE_REPORT.md`](w8/W8_R7_RELEASE_REPORT.md) and [`docs/w15/PUBLICATION.md`](w15/PUBLICATION.md). The checklist items below are preserved as the historical record.

This checklist tracks all 11 submission pillars alongside the authoritative independent audit register (`AUD-001` through `AUD-022`) and approved owner decisions (`D01`–`D13`). Full release proofs and Git tree-equivalence checks: [`docs/w8/W8_R3_RELEASE_REPORT.md`](w8/W8_R3_RELEASE_REPORT.md).

---

## 1. Eleven-Pillar Judge & Release Checklist

### 1.1 Public Repository, Hygiene & Ownership (`D01`–`D13`)
- [x] Public GitHub repository exists (`https://github.com/AdamEddahmouni/tempo`) with in-window initial commit `4dfbea1` (`2026-12-18 19:57:10 EST`, after `19:00 EST` build start).
- [x] [`.gitignore`](../.gitignore) hardened (`AUD-019`): excludes `*.db*`, `*.sqlite*`, `.env*` (except `!.env.example`), `*.pem`, `*.key`, `.handoff/`, `.worktrees/`, `data/eval/generated/`, `data/eval/heldout/`, and runtime Adaption logs.
- [x] Zero API keys, personal credentials, runtime `.db` files, private W4 held-out data (`inputs.jsonl`, `truth.jsonl`, per-case predictions), or rejected raw Adaptive Data rows tracked in git.
- [x] **Licensing Policy Set (`D01`–`D13`):** Tempo retains **proprietary ownership**; the OVO Hack 48 organizers confirmed on 2026-12-19 that there is **no specific licensing requirement** ([evidence](DISCLOSURES.md#81-organizer-licensing-confirmation-evidence)); **MIT is intentionally not applied**, and explicit OVO judge evaluation permission is included in [`README.md` credits & licence](../README.md#credits-ai-assistance-and-licence) and [`docs/DISCLOSURES.md §8`](DISCLOSURES.md#8-repository-ownership--licensing-status-approved-owner-decisions-d01d13).
- [ ] **`PENDING (W8 + ADAM, AFTER FINAL FREEZE)`** Once the W8-R4 HOLD items clear and `arena/answers.json` is regenerated post-freeze, merge `wp/w8-release` into `main` and push explicitly (`git push origin main` — never `git push --all` or `refs/t3/*`).

### 1.2 Verified Root `README.md` & Visual Documentation
- [x] Product-first judge-facing [`README.md`](../README.md) (rewritten in W13 with setup moved to [`GETTING_STARTED.md`](GETTING_STARTED.md); W8-R3/R4/R5 release facts reconciled) (`AUD-002`), featuring authentic live-API W6-V2 obsidian dark Tempo screenshots (`frontend/verification/w6-v2/after/` and `frontend/verification/w8-r3/`).
- [x] Every documented CLI command (`w8_showcase.py`, `seed_db.py`, `uvicorn`, `npm run dev:live`, `app.eval.cli`, `app.cli arena`) verified on Windows PowerShell 5.1.
- [x] Public synthetic development (`64` cases / `79` stages), independent blind held-out (`29` cases / `34` stages), and participant-defined Arena (`arena/answers.json`, not an official score) surfaces clearly separated with exact denominators, CIs, and caveats.

### 1.3 Clean-Checkout Installation & Test Suites
- [x] Backend virtual-environment install (`pip install -e ".[dev]"`, `pip check`), `ruff check app tests scripts` (`0` errors), and `pytest` (**`745 passed, 14 skipped, 0 failed`** in `TEMPO_INFERENCE_MODE=rules_only`, W8-R4 integrated candidate `7d0825d`) verified.
- [x] Frontend `npm ci`, `npm run typecheck`, `npm test` (**`80 passed` across `7` files**, including `77` W6-V2 tests + `3` W8-R3 commercial/UI regressions), and `npm run build` verified.
- [ ] **`PENDING (W8)`** Run final `git clone` smoke test on `origin/main` immediately after push.

### 1.4 Real API-Connected Demonstration & W10 Observation Closure
- [x] Verified live two-process startup (`w8_showcase.py seed --db demo.db` -> FastAPI `127.0.0.1:8000` + Vite `npm run dev:live` on port `5173` with `Live API` badge).
- [x] Resolved all 4 W10 provisional capture observations ([`docs/w8/W10_DEMO_HANDOFF.md`](w8/W10_DEMO_HANDOFF.md)):
  1. Eliminated duplicate `usage_rights.perpetual` React key warning.
  2. Distinguished current commercial value vs. initial offer on Deal 003 and Operations (`$6,600 (initial $4,200)` / `$6,600 current · initial $4,200`) without changing backend `Workflow._summary` `value_cents` semantics (recorded as `W11-R09`; W11 deliberately left them unchanged).
  3. Formatted `unbundled_line_items` (`Fee breakdown: Base fee: $3,200 · Organic usage: $0 · Paid media: $400` after W11's D4 paid-media extraction fix) so zero raw JSON appears behind the `deal_show_004` rejection dialog.
  4. Specified top-anchored crop formula (`$y = 0`) and `colorScheme: 'dark'` Playwright settings so Tempo's `59 px` sticky header is never clipped.

### 1.5 W11 Safety Integration & Final Engine Freeze
- [x] **`DONE (W8-R4)`** Merged W11-R1 (`10f768b`, defects `D1`–`D12` closed with `26` regression tests) at `7d0825d` with no conflicts; re-ran the full qualification (`745`/`14` backend, `80` frontend, OpenAPI/schemas no drift, live HTTP `27/27`, browser, protocol-v2 `dev`/`showcase` reproducing W11's results exactly, scratch Arena valid). Final-recommendation safety unchanged on public splits; **proposed-candidate violation avoidance declined** (`dev` `0.927` → `0.895`, `showcase` `0.933` → `0.872`, `W11-R02`).
- [ ] **`HOLD (W4 / ADAM)`** W4-R3 replayed the held-out corpus on `8caab02` (`rules_only`, `\$0.00`; [`docs/w4/W4_R3_SAFETY_REQUALIFICATION_REPORT.md`](w4/W4_R3_SAFETY_REQUALIFICATION_REPORT.md)): the historical safety discrepancies **persisted** (`4` hard-block escapes, `2` consent failures, `32/34` forbidden avoidance, `20/21` independent final avoidance with `13/34` unverifiable, abstention `1/4`, healthy-wait `3/6`; proposed avoidance `160/188` → `163/193`). `W11-R01` stays HIGH/OPEN. Owner decision required: Path A (generalized remediation, then a fresh blind corpus `w4_v2`) or Path B (written acceptance of the quantified residual risks). Never claim W11 resolved these failures.
- [ ] **`HOLD (W7 / ADAM)`** Decide whether `model_assisted` is requalified on the integrated engine or excluded from release claims (W7 handoff, report §8); W7 Phase 5B stays separate unless separately qualified and authorized; owner approves the shipped inference configuration.
- [ ] **`PENDING (W8)`** Freeze commit `E` only after the two HOLD items above clear.

### 1.6 Arena Artifact Validation (`arena/answers.json`)
- [x] Participant-defined JSON Schema (`arena/schema/participant_arena_answers.schema.json`, `schema_kind: "participant_defined_not_official_ovo_schema"`) and deterministic exporter/validator (`python -m app.cli arena`) verified (`38/38` exact quotes on scratch export).
- [ ] **`PENDING POST-FREEZE (W8)`** Do **not** regenerate `arena/answers.json` until the W8-R4 HOLD items clear and final engine commit `E` is frozen. Immediately after commit `E`, run [`arena/README.md §4.12`](../arena/README.md#412-post-freeze-regeneration--validation-protocol-mandatory-before-final-release), validate with `--validate-only`, commit dedicated artifact commit `A`, and verify `git diff E..A -- backend contracts data arena/schema` is empty.

### 1.7 Independent Evaluation (W4)
- [x] Public `dev` (`64` cases / `79` stages) and `showcase` (`6` cases / `8` stages) protocol v2 benchmarks documented in [`docs/EVALUATION.md`](EVALUATION.md).
- [x] Single authorized blind W4 held-out qualification (`0ef343e` on `884dfa8`, eval `b32fca7`, `29` scenarios / `34` stages, all 4 registered methods) executed and consolidated with exact denominators, scenario-clustered 95% CIs, single-prompt normalization caveat, and [`docs/w4/HELDOUT_QUALIFICATION_ADDENDUM.md`](w4/HELDOUT_QUALIFICATION_ADDENDUM.md) — with zero private inputs, labels, or per-case outputs imported.

### 1.8 Adaption Evidence & Honest Disclosures (W7)
- [x] W7 final integrated live qualification (`2e09dac` on `884dfa8`: Stages A, B, C **PASS**, `720` sanitized ledger rows, `\$0.159353` reported / `\$0.180349` worst case, `19.0%` Stage C degraded rate, modest gains over deterministic default) consolidated in [`docs/ADAPTION.md`](ADAPTION.md) and [`docs/w7/FINAL_LIVE_QUALIFICATION_REPORT.md`](w7/FINAL_LIVE_QUALIFICATION_REPORT.md).
- [x] W7 E2 Adaptive Data pilot (`b3cc89b`: `2` jobs succeeded, `60` rows generated, `0` accepted, `4.0` credits spent, declined due to ground-truth leakage, schema/enum failures, duplicates, grounding errors, and 2 real-world entity mentions; zero training) consolidated in [`docs/w7/E2_ADAPTIVE_DATA_PILOT_REPORT.md`](w7/E2_ADAPTIVE_DATA_PILOT_REPORT.md) with rejected raw rows excluded.
- [x] Full credit ledger reconciled to **`1,495.530780` remaining credits** (`500`-credit reserve intact) in [`data/adaption/BUDGET_LOG.md`](../data/adaption/BUDGET_LOG.md) and [`docs/DISCLOSURES.md`](DISCLOSURES.md).

### 1.9 Devpost Project Details
- [x] Judge-facing Devpost text updated for W8-R3 at [`docs/w9/DEVPOST_DRAFT.md`](w9/DEVPOST_DRAFT.md) with differentiated public vs. held-out metrics, W7 live qualification & declined E2 pilot summary, W6-V2 dark UI screenshots, and proprietary licensing note.
- [ ] **`PENDING (ADAM + W10)`** Fill `[PENDING: W10 public YouTube URL]` after final W10 shoot and submit Devpost **first** (`https://devpost.com/submit-to/32132-ovo-hack-48/manage/submissions`).

### 1.10 Demonstration Video & Curated Stills (W10)
- [ ] **`PENDING (W10 + ADAM, AFTER FINAL FREEZE)`** Shoot final 2–3 minute **Public** YouTube demo video and curated top-anchored (`$y = 0`) dark-theme stills against the frozen release commit following [`docs/w8/W10_DEMO_HANDOFF.md`](w8/W10_DEMO_HANDOFF.md).

### 1.11 OVO Portal Completion & Spotlight
- [x] Ready-to-paste OVO Portal fields (`track = Rescue`, `tools ≤ 1,200` chars, `reuse ≤ 1,200` chars, `sample ≤ 8,000` chars) updated and character-verified in [`docs/w9/PORTAL_FIELDS.md`](w9/PORTAL_FIELDS.md).
- [ ] **`PENDING (ADAM)`** After Devpost submission and `origin/main` push (with fresh `arena/answers.json`), submit `https://crm.ovotalent.com/hackathon/#project` before **Sun `07:00 EST`** (target `05:00 EST`) and verify `repoCheck = clean`.

---

## 2. Authoritative Independent Audit Register Summary (`AUD-001`..`AUD-022`)

Uses the authoritative IDs from `FINDINGS_REGISTER.json`. Full line-by-line closure matrix: [`docs/w8/W8_R3_RELEASE_REPORT.md §5`](w8/W8_R3_RELEASE_REPORT.md#5-authoritative-independent-audit-closure-matrix-aud-001aud-022).

| Status | Audit IDs |
|---|---|
| **Closed** (remediated & regression-tested) | `AUD-001`, `AUD-003`, `AUD-004`, `AUD-005`, `AUD-006`, `AUD-007`, `AUD-008` *(public splits 100% on `7d0825d`; held-out 32/34 at `884dfa8` not requalified)*, `AUD-009`, `AUD-010` (measurement), `AUD-012`, `AUD-014`, `AUD-016`, `AUD-018` *(elevated in W6-V2 + W8-R3)* |
| **Partially closed** (named residual / post-freeze gate) | `AUD-002` (proprietary licensing per D01–D13 — licensing question **resolved** by organizer confirmation 2026-12-19; post-freeze `arena/answers.json` regen pending), `AUD-013` (campaign cap enforced via ledger/runner rather than per-session inside `AdaptionClient`), `AUD-015` (`paid_media` boolean stays `False` on organic rescue options), `AUD-017` (corroboration counts reset on process restart; snapshots persist), `AUD-019` (`llm_provider: "mock"` string in `rules_only` provenance documented; post-freeze regen pending), `AUD-020` (live `model_assisted` qualified via W7 Stages A–C + W4 held-out on `884dfa8`, not requalified on `7d0825d`; offline sandbox skips online CVE scan) |
| **Accepted documented limitation** | `AUD-011` (single-step preference top-1 flips unobserved `0/3` dev, `0/1` held-out; bounded updates pass), `AUD-021` (synthetic corpora), `AUD-022` (local single-operator prototype) |
