# OVO Hack 48 — Project State

> Current-state record of competition requirements, approved owner decisions, qualification checkpoints and release gates for **Tempo**. The historical W8-R3 decision ledger is preserved below; the current release status is in the [W8-R7 release report](w8/W8_R7_RELEASE_REPORT.md) and the [W15 publication record](w15/PUBLICATION.md).
>
> **Last updated:** 2026-12-19 (W15 publication of the W8-R7/W8-R8 checkpoint)
> **Evidence labels:** `VERIFIED` = measured directly in code, tests, ledgers, or official pages. `REPORTED` = founder/Discord research. `OPEN` = awaiting external/parallel gate.

---

## 1. Current Release Candidate Snapshot

| Item | Value |
|---|---|
| Event & Track | **OVO Hack 48** (online, hosted by OVO Talent) · **Track 3 — Rescue the Stalled Deal** (`Rescue`, sponsored by Adaption Labs) |
| Build window | `2026-12-18 19:00 EST` to `2026-12-20 07:00 EST` (initial commit `4dfbea1` at `2026-12-18 19:57:10 EST`, `VERIFIED`) |
| Product | **Tempo** — *"The right move, at the right time."* |
| Entrant | **Adam Eddahmouni** (solo human entrant) |
| Publication | Public `main` in `https://github.com/AdamEddahmouni/tempo`; W8 remains the integration owner. Internal branches and worktrees are not mirrored. |
| Published engine checkpoint | `26db821` - W11-R3 recovery, W8-R7 signoff/refusal safety, W16 viability and W19 intervention; the participant Arena artefact is regenerated at this checkpoint |
| Integrated release candidate | W8-R8 (on top of the W8-R7 runtime freeze). Historical W8-R4 integration `7d0825d` is preserved in the reports. |
| Historical qualified engine | `884dfa81c2c0115b36edce6908848c73e98cf7b3` (all W7 live results and the original W4 held-out run; deterministic held-out results **replayed identically on `8caab02` by W4-R3** — safety HOLD; model-assisted **not requalified**) |
| Integrated visual frontend | `wp/w6-visual-excellence @ 8f913a8e07c1c180c80b0afbafb4f2a8f7d24b13` (merged at `50b94ae`) + W8-R3 commercial/UI fixes + W13 product language + W8-R5 presentation fixes (`85/85` frontend tests passing) |
| Live qualification checkpoints | W7 Stages A–C PASS (`wp/w7-final-qual @ 2e09dac`), W4 single blind held-out (`wp/w4-heldout-qual @ 0ef343e`, eval `b32fca7`), W7 E2 Adaptive Data pilot (`wp/w7-adaptive-data @ b3cc89b`, `60` rows generated, `0` accepted, declined, no training) |
| Adaption spend | Paid inference was optional and bounded. The account balance and raw provider ledgers are intentionally not republished here; the product-level spend disclosure is in [README.md](../README.md) and [ADAPTION.md](ADAPTION.md). |
| Ownership & licensing | **Proprietary ownership retained**; OVO organizers confirmed no specific licensing requirement on 2026-12-19 ([evidence](DISCLOSURES.md#81-organizer-licensing-confirmation-evidence)); no MIT or other open-source licence; explicit OVO judge evaluation grant included |
| Active release gate | **HOLD for final freeze**: held-out safety is not cleared (the historical fresh-blind verdict remains NOT QUALIFIED), model-assisted mode is not requalified on the current engine, and owner decisions remain. The participant Arena artefact is regenerated from the published engine; final media capture and submission are still pending. See [`docs/w8/W8_R7_RELEASE_REPORT.md`](w8/W8_R7_RELEASE_REPORT.md) and [`docs/w15/PUBLICATION.md`](w15/PUBLICATION.md). |

---

## 2. Approved Release Owner Decisions (`D01`–`D13`, W8-R3 Binding Constraints)

All release decisions `D01`–`D13` are approved and enforced across the repository:

1. **Proprietary Ownership Retained:** Tempo retains proprietary ownership; the OVO Hack 48 licensing question is resolved (organizer confirmed no specific requirement, 2026-12-19, [evidence](DISCLOSURES.md#81-organizer-licensing-confirmation-evidence)); **MIT is NOT applied**.
2. **Deterministic Default (`TEMPO_INFERENCE_MODE=rules_only`):** Zero network calls, `\$0.00` runtime spend, and zero credential requirements remain the default runtime behavior.
3. **Optional Qualified Model-Assisted Mode (`TEMPO_INFERENCE_MODE=model_assisted`):** Available via explicit opt-in (`ADI_LLM_PROVIDER=adaption` + `ADAPTION_API_KEY`) following W7 Stages A–C qualification (`2e09dac`), with automatic deterministic fallback and honest disclosure of modest gains and rate-limit degradation. *(W8-R4: qualified on `884dfa8` only; not requalified on the integrated W11 engine `7d0825d`.)*
4. **Safety & Quality Bar:** No unresolved critical safety defects may ship; minor documented limitations (such as conservative single-step preference flips `AUD-011`) are accepted with transparent disclosure.
5. **Parallel W11 Safety Gate:** Independent agent W11 audits aggregate held-out safety discrepancies (`32/34` forbidden avoidance, `20/21` independent final violation avoidance, `13/34` unverifiable stages) on pinned backend `884dfa8`. W8-R3 does not modify overlapping engine files or declare final freeze before W11 returns. *(W8-R4: W11 returned with `D1`–`D12` closed in code/tests and was merged at `7d0825d`; held-out aggregates remain attributed to `884dfa8` and unrequalified.)*
6. **Pre-Freeze Visual & Evidence Consolidation:** W6-V2 obsidian dark UI (`8f913a8`), W10 provisional observation fixes, and public-safe W7/W4/E2 evidence consolidation precede the final freeze.
7. **Zero Additional Spend / Training / Private Custody Access:** No additional paid inference, no model training, and no private held-out access occur during W8-R3 consolidation.
8. **Conditional Publication Gate:** Final `arena/answers.json` regeneration, `main` merge, `git push origin main`, W10 final capture, Devpost submission, and OVO Portal submission proceed only after mandatory release gates pass.

*(Foundational architectural decisions from W0/W1–W10 — Track 3 focus, dual-loop factual vs. preference adaptation, fact-specific evidence authority, simulated-only outbound actions, and sealed W4 held-out custody — remain in full force.)*

---

## 3. Authoritative Qualification & Verification Ledger

| Workstream / Gate | Authoritative Commit / Path | Measured Outcome |
|---|---|---|
| **Backend & Contracts (W8-R4 `7d0825d`)** | `wp/w8-release @ 7d0825d` (W11 `10f768b` merged) | `745 passed, 14 skipped, 0 failed` (`pytest`); `ruff check` clean; OpenAPI + 42 JSON Schemas regenerated with zero drift; live HTTP `27/27`; protocol-v2 `dev`/`showcase` reproduce W11's post-fix metrics exactly (proposed-candidate avoidance declined `0.927` → `0.895` dev, `0.933` → `0.872` showcase; final-recommendation safety unchanged). |
| **Frontend (`W6-V2` + `W8-R3`)** | `8f913a8` -> `50b94ae` + W8-R3 Phase 2 fixes | `80 passed` (`7` test files), `tsc --noEmit` clean, Vite production build clean, zero console errors in live Playwright workflow. |
| **W7 Live Hosted Inference** | `wp/w7-final-qual @ 2e09dac` (`docs/w7/FINAL_LIVE_QUALIFICATION_REPORT.md`) | Stages A, B, C **PASS** on `884dfa8` (`gemma-4-31b-it`). Public `dev` (`64` cases / `79` stages): primary `80.3%` (`57/71`) both modes; top-1 `77.2%` (`61/79`) rules vs `78.5%` (`62/79`) model-assisted Stage C; multi-blocker F1 `86.4%` vs `88.0%`; factual `90.0%` (`9/10`) both; Stage C degraded `19.0%` (`15/79`); `720` ledger rows, `\$0.159353` reported / `\$0.180349` worst case. |
| **W4 Blind Held-Out** | `wp/w4-heldout-qual @ 0ef343e` (`docs/w4/HELDOUT_QUALIFICATION_REPORT.md` + `HELDOUT_QUALIFICATION_ADDENDUM.md`) | Single blind run on `884dfa8` (`29` scenarios / `34` stages, eval `b32fca7`): primary `14/22` baseline, `16/22` Tempo rules, `17/22` Tempo model-assisted (`0/22` degenerate single-prompt); top-1 `20/34`, `21/34`, `21/34`; factual `3/4`, `4/4`, `4/4`; forbidden avoidance `29/34`, `32/34`, `32/34`; independent final violation avoidance `21/21`, `20/21`, `20/21` (`13` unverifiable stages each); model-assisted degraded `17/34` (`50.0%`); `127` ledger rows, `\$0.030655` reported / `\$0.042533` worst case. |
| **W7 E2 Adaptive Data Pilot** | `wp/w7-adaptive-data @ b3cc89b` (`docs/w7/E2_ADAPTIVE_DATA_PILOT_REPORT.md`) | `2` jobs succeeded (`60` rows generated, `0` accepted, `4.0` credits spent); **DECLINED** (hidden-label leakage, invalid schema, questionable identities, duplicates, grounding errors). Sanitized aggregates only; zero training. |
| **W10 Media & UI Polish** | W10 local media workspace (outside git) + `docs/w8/W10_DEMO_HANDOFF.md` | All 4 provisional observations resolved (`usage_rights.perpetual` duplicate key, `$6,600` current vs `$4,200` initial commercial value on Deal & Operations, formatted `Fee breakdown` without raw JSON, top-anchored `$y = 0` crop rule). Ready for final W10 shoot after the final freeze (deal 004 fee breakdown now `Paid media: $400` after W11 D4). |

---

## 4. Official Competition & Submission Reference

- **Devpost:** `https://ovo-hack-48.devpost.com/` (submit **first** before OVO Portal)
- **OVO Competition Portal:** `https://crm.ovotalent.com/hackathon/#project` (`track = Rescue`, hard lock `Sun 2026-12-20 07:00 EST`, internal target `05:00 EST`)
- **Public Repository:** `https://github.com/AdamEddahmouni/tempo`
- **Rubric (`70` pts project + `30` pts Spotlight):** Solves real problem (`25`), Works end to end (`15`), Code & AI use (`15`), Demo video 2–3 min (`10`), Speed & ownership (`5`).

---

## 5. Remaining Release Checklist Before Final Freeze & Submission

- [x] Integrate W6-V2 obsidian dark frontend (`8f913a8`) while keeping `backend/` and `contracts/` identical to `884dfa8`.
- [x] Resolve all 4 W10 provisional UI/media findings and record backend `Workflow._summary` `value_cents` behavior (`workflow.py:684` after W11) for W11 coordination (left unchanged by W11, `W11-R09`).
- [x] Consolidate public-safe W7 live qualification, W4 blind held-out qualification (+ transparency addendum), and sanitized W7 E2 Adaptive Data evidence.
- [x] Reconcile root `README.md`, `PROJECT_STATE.md`, `SUBMISSION.md`, `DISCLOSURES.md`, `ADAPTION.md`, `EVALUATION.md`, `W8_R3_RELEASE_REPORT.md`, `DEVPOST_DRAFT.md`, and `PORTAL_FIELDS.md`.
- [x] **`DONE (W8-R4)`** Reviewed W11's report; merged W11-R1 (`10f768b`) at `7d0825d` and re-ran full qualification with public split verification while preserving `884dfa8` held-out provenance.
- [ ] **`HOLD (W4 / ADAM)`** W4-R3 replay on `8caab02` did not clear the held-out safety discrepancies; owner chooses Path A (remediation + fresh blind corpus) or Path B (written residual-risk acceptance). `W11-R01` remains open.
- [ ] **`HOLD (W7 / ADAM)`** Decide `model_assisted` requalification or exclusion from claims; approve the shipped inference configuration.
- [ ] **`PENDING POST-FREEZE (W8)`** Regenerate and validate `arena/answers.json` once at the frozen engine commit `E` (`arena/README.md` §4.12).
- [ ] **`PENDING (W10 + ADAM)`** Shoot final locked demo video & top-anchored dark-theme social stills against the frozen release commit, merge to `main`, push `origin main`, and submit Devpost -> OVO Portal.
