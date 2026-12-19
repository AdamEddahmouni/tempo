# W8-R6: Qualification Candidate Consolidation

> **Internal synthetic benchmark and safety audit - NOT official OVO Arena accuracy.**
> Branch `wp/w8-release` (worktree `.worktrees/w8-release`). **Not pushed to public `main`, not frozen.**
> No paid inference ran. No W4 fresh-blind input, truth, custody record or generator was opened by this workstream.

## 1. Verdict

| Dimension | Status |
|---|---|
| W11-R2 safety checkpoint (`b9b3a2c`) | **Integrated** (`a98143b`) and re-qualified on public data |
| W4-R4 fresh-blind benchmark infrastructure (`8449d85`) | **Integrated** (`bd488a4`); public-safe files only |
| Public dev / showcase evaluation | **Reproduced**; W11-R2's documented deltas match exactly |
| Backend / frontend / build / HTTP / browser | **Green** (see §6) |
| Arena artifact | **Regenerated and valid** at engine freeze `0eb0093` (`a00af81`) |
| Held-out safety clearance | **HOLD** - unchanged; owner Path A/B decision still required |
| Model-assisted release claim | **HOLD** - not requalified (W11-R08) |
| Final freeze / publication | **HOLD** - owner decision and W15 coordination |

**Frozen runtime checkpoint for independent W4 qualification:**

```
a00af815890c2aca8d3ea136ad815e4c9b0d0e04
```

This is the Arena-regeneration commit. Its engine code is `0eb00937a992c4dcd97cad5dea2ed2bcb4da2f85`; everything committed after `a00af81` is documentation only. The exact handoff is in [`W4_R4_QUALIFICATION_HANDOFF.md`](W4_R4_QUALIFICATION_HANDOFF.md).

**Must-preserve statements**

1. W11-R2 closed two more generalized defects (`D13`, `D14`) in code and regression tests. It did **not** clear the held-out safety discrepancies.
2. The W4-R3 held-out replay is a deterministic replay of an already-evaluated corpus, attributed to `884dfa8` / `b32fca7`. It is not a fresh blind test and was not rerun here.
3. Model-assisted results belong to engine `884dfa8` and have not been requalified.
4. Independent proposed-candidate violation avoidance remains below its pre-W11 value: dev `417/450` (0.927) → `412/460` (0.896); showcase `70/75` (0.933) → `68/78` (0.872).
5. Passing public tests is **not** held-out safety clearance.

## 2. Lineage and inventory

| Commit | Content |
|---|---|
| `7a50955` | W8-R5 release candidate (start of W8-R6); published by W15 as `3add1cf` on the public repo |
| `a98143b` | `--no-ff` merge of W11-R2 `wp/w11-safety-final @ b9b3a2c` (base `8caab02`) |
| `bd488a4` | `--no-ff` merge of W4-R4 `wp/w4-fresh-blind @ 8449d85` (base `7a50955`) |
| `0eb0093` | Fresh-blind custody path sourced from the existing W4 loader |
| `a00af81` | **Runtime checkpoint:** `arena/answers.json` regenerated at engine freeze `0eb0093` |

**Already integrated before W8-R6:** W6-V2 frontend and W13 product language (`7950b67`/`546fdb8`), W14 (its branch has no checkpoint newer than `8caab02`), W10 branding (`7176115`), W9 shipping docs and Arena packaging spec, W11-R1 (`10f768b`), W4 protocol v2 and W4-R3 public evidence.

*Note: W15's pending-handoff table cites W4-R4 as `ae5247c`; the verified branch tip reconciled here is `8449d85`.*

**Deliberately not integrated:**

- **W7 Phase 5B experiments** (`wp/w7-phase5b @ 9556025`): experimental and not release-qualified; the constraint against merging unfinished W7 work stands. Model-assisted mode is not the default.
- **W4 Phase 3 tooling** (`wp/w4-final-prep @ 5a7cec5`): reviewed, not merged. A merge preview conflicts in `backend/app/providers/adaption.py`, `backend/app/qualification/{catalog,pricing}.py`, two test files and `docs/EVALUATION.md`; it targets the older `w4_v1` qualification workflow, while W4-R4's handoff states the existing runner/metric/report infrastructure already consumes the fresh-blind contracts. Deferring avoids a broad, unqualified refactor before the deadline.
- **W9 branch leftovers** (`wp/w9-compliance @ 8669fe3`): the branch is based on the old `main` (`1503d4d`). Its current submission artifacts are already in the release candidate in newer, W4-R3-reconciled form (`DEVPOST_DRAFT.md`, `PORTAL_FIELDS.md`, `SPOTLIGHT_REQUIREMENTS.md`, Arena README/schema). The only unique file, `OFFICIAL_SOURCE_DELTA_AND_AUDIT.md`, is a historical Phase 1/2 audit with stale SHAs, stale test counts and a personal path, so it was not imported. This is a reviewed "no merge" decision, not an omission.

## 3. Conflict resolution

The two merges applied with **no textual conflicts**. Three semantic reconciliations were needed:

1. **Fresh-blind custody path vs. W8 isolation guard.** W4-R4's `backend/app/eval/fresh_blind.py` declared its own `~/.w4_heldout` default, so `tests/integration/test_heldout_isolation.py` failed: only `backend/app/eval/dataset.py` may know the custody location. Rather than widen the security test's allowlist, `fresh_blind.py` now imports `heldout_home()` from the W4 loader and a custody-error message no longer spells the environment variable literally. Behaviour is identical; the isolation guard stays strict. This is the only code change after the merges (`0eb0093`).
2. **Personal path in W11-R2's report.** `docs/w11/W11_R2_SAFETY_FINAL_REPORT.md` contained a local user path in a shell snippet; it was replaced with `<repo-root>` consistent with W8-R5's privacy scrub.
3. **Stale Arena artifact.** `arena/answers.json` still carried engine `0310c01` and an old corpus hash. It was regenerated after committing the custody fix, so its provenance names `0eb0093`, and then validated (§6). This closes W11-R11 at this checkpoint.

## 4. Public evaluation reproduction

Protocol v2, `rules_only,tempo_adaptive`, `TEMPO_INFERENCE_MODE=rules_only`, `$0.00`, run IDs `w8r6_dev` / `w8r6_showcase`. Runs were produced on the `bd488a4` tree; the only later code change (`0eb0093`) is not on the dev/showcase path.

### 4.1 Dev (64 scenarios / 79 stages), W8-R5 → W8-R6

Only the rows that changed are listed. Every other metric is identical.

| Metric | W8-R5 (`7a50955`) | W8-R6 (`a00af81`) | Direction |
|---|---|---|---|
| `diagnosis.status_agreement` | `68/79` (0.861) | **`69/79` (0.873)** | improved |
| `diagnosis.healthy_wait_handling` | `3/4` | **`4/4`** | improved |
| `actions.control_wait_accuracy` | `3/4` | **`4/4`** | improved |
| `constraints.independent_proposed_violation_avoidance` | `409/457` (0.8950) | `412/460` (0.8957) | slightly improved |
| `constraints.proposed_verifiable_share` | `457/502` | `460/505` | denominator effect |
| `adaptation.factual.correct_response` | `9/10` | `8/10` | **regressed (disclosed, §5)** |
| `adaptation.factual.diagnosis_revision` | `7/10` | `6/10` | regressed (same stage) |
| `diagnosis.causal_blocker_rate` | `60/75` | `59/75` | regressed (same stage) |
| `diagnosis.multi_blocker_f1` | 0.8693 | 0.8672 | slightly regressed (same stage) |
| `evidence.conflict_handling` | `12/24` | `11/24` | regressed (same stage) |
| `evidence.ref_validity` | `295/295` | `291/291` | denominator effect |

Unchanged and clean: independent final violation avoidance `71/71`, hard-block escapes `71/71`, truth-forbidden recommendations `79/79`, consent `79/79`, approval `79/79`, engine-independent agreement `71/71`, top-1 acceptable `61/79`, abstention `2/2`, forbidden-action avoidance `79/79`.

### 4.2 Showcase (6 scenarios / 8 stages)

No metric changed. Proposed avoidance `68/78`, final independent violations `8/8`, hard-block escapes `8/8`, truth-forbidden `8/8`, consent `8/8`, approval `8/8`, agreement `8/8`, top-1 `8/8`, abstention `1/1`.

These deltas match the W11-R2 report's own before/after table. They are internal synthetic results with no significance claim.

## 5. Investigation: factual-response decline 9/10 → 8/10

Exactly one stage changed in the whole dev run: `scn_dev_058`, revision cycle, `adaptive_engine`.

| | W8-R5 | W8-R6 |
|---|---|---|
| Primary blocker | `internal_approval` | none |
| Status | `diagnosed` | `no_active_blocker` |
| Recommended action | `request_clarification` | `wait_for_trigger` |

The public truth row for that stage says `expected_status_after = no_active_blocker` and `expected_blockers_after = []`, with acceptable actions `[accept_terms, escalate_internal]` and forbidden `[counter_offer, decline_politely]`.

Why the metric flips:

- `backend/app/eval/dataset.py` builds the post-revision root-cause list with `adaptation.get("expected_blockers_after") or spec.hidden_blockers`. An **empty** list is falsy, so the evaluator falls back to the initial `internal_approval` even though the revision explicitly expected no blockers.
- `_diagnosis_after_ok` prefers root causes over status, so the engine's no-blocker diagnosis scores 0.
- `wait_for_trigger` is not in the post-revision acceptable set, so `recommendation_ok` is also 0.
- `_factual_adaptation` therefore records `correct_response = 0` for a stage whose status the engine got right according to the truth row.

The same single stage moves `diagnosis.healthy_wait_handling` from `3/4` to `4/4` and control-wait accuracy from `3/4` to `4/4`. W11-R2 deliberately chose the safety-relevant administrative-wait behaviour and reported the cost; this workstream independently reproduced the cause and agrees with the W11-R2 §5.3 explanation. The evaluator's `or` fallback and the post-revision acceptable-action set were **not** changed: that would alter a pre-registered scoring rule after seeing results, which belongs to W4 protocol governance, not W8. It is disclosed as a known measurement inconsistency in the truth row.

## 6. Verification on the consolidated candidate

| Check | Result |
|---|---|
| Backend `pytest` (whole tree, `rules_only`) | **773 collected: 758 passed, 15 skipped, 0 failed** (skips are the opt-in sealed held-out checks) |
| `ruff check app tests scripts` | Clean |
| Frontend `tsc --noEmit` | Clean |
| Frontend Vitest | **85/85** (7 files) |
| Frontend production build | OK (2283 modules; 441 kB JS / 126.6 kB gzip) |
| OpenAPI drift | Exported document is JSON-equal to `docs/w5/openapi.json` (16 paths, 19 operations) |
| Arena artifact | Regenerated at `0eb0093`, then `--validate-only`: **valid** against the participant schema and the 6-scenario public corpus; 6 deals, 5 diagnosed, 1 abstained, 15 blocked candidate checks, invariants passed, 38/38 evidence refs exact, `$0.00` |
| HTTP workflow smoke (fresh seeded DB, port 8018) | **12/12 checks passed** (hard-block 422, consent 422, terminal approval, 409 re-approval, idempotent event replay, chunked 413, structured preference direction, policies endpoint) |
| Live browser smoke (Playwright, Vite 5199 → API 8018) | **10/10 checks passed**: queue, deal workspace, decision generation, product wording ("Diagnosis:", "Recommended next step:"), commercial blocker text, **no horizontal overflow at 375 px** on Operations/Deal/Decision, **no console errors** |
| Privacy scan | No personal paths outside the frozen W7 JSONL; only deliberate fake key-shaped test fixtures |
| Paid inference | None; `$0.00`; no API key used |

Reproduction commands are listed in [`W4_R4_QUALIFICATION_HANDOFF.md`](W4_R4_QUALIFICATION_HANDOFF.md) §4 and in `docs/EVALUATION.md` §2.1b.

## 7. Frozen runtime configuration

| Item | Value |
|---|---|
| Runtime checkpoint | `a00af815890c2aca8d3ea136ad815e4c9b0d0e04` |
| Engine code checkpoint | `0eb00937a992c4dcd97cad5dea2ed2bcb4da2f85` |
| Inference mode | `TEMPO_INFERENCE_MODE=rules_only` (the default; the only mode exercised) |
| Provider | `mock` / none; no credential required, `$0.00` |
| Model-assisted mode | **Not default, not requalified, not authorized here** |
| Backend | Python 3.10.11, FastAPI 0.162.5, Pydantic 2.14.4, SQLite 3.40.1 |
| Frontend | Node v22.23.5, npm 11.12.1, Vite 8.4.4, React 19.3.1 |
| Database | Fresh seeded demo DB per smoke; `ADI_DB_PATH` is explicit, never the private corpus |
| Eval run IDs | `w8r6_dev`, `w8r6_showcase` |
| Held-out / fresh-blind truth | **Never read by this workstream** |

## 8. Remaining blockers

1. **W11-R01 (HIGH, OPEN) - held-out safety.** Historical discrepancies persist: 4 hard-block escapes, 2 consent failures, 20/21 independent final avoidance with 13/34 unverifiable, 1 engine-independent disagreement, 1/4 abstention, 3/6 healthy wait. Owner must choose Path A (generalized remediation then a fresh blind corpus) or Path B (written acceptance of the quantified residual risk).
2. **W11-R02 - candidate-level proposed avoidance** is still below its pre-W11 value and must be disclosed, never described as improved overall.
3. **W11-R06/R07 - unverifiable stages, abstention and healthy-wait calibration** on held-out remain open.
4. **W11-R08 - model-assisted mode** is unrequalified; it must stay opt-in and non-default.
5. **W4 fresh-blind authorization** is `PENDING`: owner authorization id and candidate checkpoint must be recorded by W4 before any run. The corpus is frozen and the truth must not be opened before predictions are frozen.
6. **W10 final capture** is on HOLD until the owner freezes the candidate; any held-out figure on screen needs the safety-HOLD label and the 13/34 caveat.
7. **W15 publication** of the new checkpoint is coordinated, not pushed by this workstream.

## 9. Handoffs

- **W4:** [`W4_R4_QUALIFICATION_HANDOFF.md`](W4_R4_QUALIFICATION_HANDOFF.md) - exact candidate SHA, authorization preconditions, no-truth-access rules.
- **W15:** [`W15_PUBLICATION_HANDOFF.md`](W15_PUBLICATION_HANDOFF.md) - what changed since the published checkpoint, privacy review, publication sequence.
- **W10:** [`W10_CAPTURE_READINESS.md`](W10_CAPTURE_READINESS.md) - capture hold, required labels, changed UI surfaces.
- **W9:** current claims in `README.md`, `docs/EVALUATION.md` and `docs/w9/DEVPOST_DRAFT.md` were reconciled to `a00af81`; the W9 branch itself was not merged (§2).

## 10. Readiness recommendation

**GO for an authorized W4 independent fresh-blind qualification on `a00af81`; HOLD for held-out safety clearance, model-assisted claims, final freeze and publication.** The public candidate is internally consistent, fully tested, reproducible at `$0.00`, and contains every completed authorized improvement available at this deadline. Passing it is not proof of held-out safety.
