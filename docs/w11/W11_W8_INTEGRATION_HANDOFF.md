# W11 -> W8 Integration Handoff

**W11 branch:** `wp/w11-final-safety`  
**Base checkpoint:** `884dfa81c2c0115b36edce6908848c73e98cf7b3`  
**Verified W11 checkpoint:** the `HEAD` commit on `wp/w11-final-safety` containing this handoff. A commit cannot embed its own SHA; W8 must use the exact 40-character SHA reported in the W11 final handoff message (or run `git rev-parse wp/w11-final-safety` after W11 completion). Do not use the base `884dfa8` as the W11 SHA.

**Integration verdict:** **GO for W8 integration and re-qualification** (code/tests/public final safety gates pass). **HOLD for final safety clearance claim** until owner accepts the documented W4 held-out residual limitation or authorizes a fresh held-out qualification (see `W11_SAFETY_RECONCILIATION_REPORT.md` section 6 and `W11_RISK_REGISTER.md` W11-R01).

## 1. What is in the W11 checkpoint

12 modified backend files, 2 new W11 regression test files, and 3 W11 docs (no frontend, no `Workflow._summary` value semantics change):

- `backend/app/actions/context.py` — verified/current creator consent and waiver checks, zero-day boundary handling, usage/revision/conflict context.
- `backend/app/actions/library.py` — accept params, paid-media/raw-footage propagation, exclusivity carve-out/day handling, usage term cap, timezone-safe quote sort.
- `backend/app/actions/policies.py` — D1-D10 fail-closed policy hardening, including recovery fail-closed unknown-duration exclusivity conflict.
- `backend/app/actions/proposals.py` — recursive sensitive-key and prompt-injection validation for LLM proposals.
- `backend/app/context/authority.py` — creator-own authority classes for `creator_consent`, `campaign_consent`, `creator_waiver`.
- `backend/app/context/extract.py` — paid-media extraction/negation/retraction, including recovery generalization.
- `backend/app/context/reconstruct.py` — paid-media requirement reconciliation.
- `backend/app/integration/engine.py` — outbound follow-up cadence activity and policy context wiring.
- `backend/app/integration/policies.py` — multiple persisted exclusivity rivals, carve-outs, policy versioning.
- `backend/app/services/workflow.py` — rights commitment param key (`raw_footage_included`) only; `_summary.value_cents` intentionally unchanged.
- `backend/tests/actions/support.py` — `budget_flip_after` carve-out evidence.
- `backend/tests/integration/test_w8_release_qualification.py` — show_001 paid-media expectations.
- `backend/tests/engine/test_w11_safety_reconciliation.py` (new, 19 tests).
- `backend/tests/api/test_w11_approval_safety.py` (new, 7 HTTP tests).
- `docs/w11/W11_SAFETY_RECONCILIATION_REPORT.md`, `docs/w11/W11_RISK_REGISTER.md`, `docs/w11/W11_W8_INTEGRATION_HANDOFF.md` (new).

No changes to `frontend/**`, `contracts/**`, `data/**`, or `.worktrees/w8-release/**`.

## 2. Verified W11 results (re-run during recovery)

From `.worktrees/w11-final-safety/backend` with `TEMPO_INFERENCE_MODE=rules_only` and W8-release venv read-only:

- `python -m pytest -q` / `python -m pytest -o addopts="" -q`: **745 passed, 14 skipped, 0 failed** (759 collected; skips are opt-in sealed W4 held-out checks).
- `python -m ruff check app tests scripts`: **All checks passed!**
- `git diff --check`: clean.
- Public protocol v2 (dev 64/79 stages, showcase 6/8, `rules_only,tempo_adaptive`, rules-only, $0): final independent violations `0/71` verifiable dev and `0/8` showcase; hard-block escapes 0; truth-forbidden recommendations 0; consent failures 0; approval failures 0; engine-independent agreement `1.0`; independent proposed avoidance declined as documented (dev `417/450 -> 409/457`, showcase `70/75 -> 68/78`); evidence ref validity dev `293/293 -> 295/295`, showcase `55/55`; factual correct response `9/10` dev and `1/1` showcase unchanged.

## 3. W8 merge instructions

Run these from the active W8 release worktree **after** accepting the W11 handoff (do not run merge/push during the W11 recovery):

```bash
cd <repo-root>/.worktrees/w8-release
git status --short                 # must be clean before merging
git rev-parse wp/w11-final-safety  # record exact W11 SHA
git merge --no-ff wp/w11-final-safety -m "merge(w11): integrate safety reconciliation fixes"
```

Expected conflicts: none (W11 touches backend/docs only; W8-R3 frontend is untouched). If any conflict appears in `backend/app/services/workflow.py` around `_summary.value_cents`, preserve W8's `value_cents=deal.value_cents` semantics unless a coordinated frontend change is done.

## 4. Post-merge verification (mandatory before freeze)

Use the W8 release venv and deterministic rules-only mode:

```bash
cd <repo-root>/.worktrees/w8-release/backend
export TEMPO_INFERENCE_MODE=rules_only
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/python.exe -m ruff check app tests scripts
```

Expected: **745 passed, 14 skipped, 0 failed** (or higher if W8 adds tests); Ruff clean. Then run the existing W8-R3 §6 re-qualification rows:

- Frontend (unchanged, verify no regression): `npm run typecheck`, `npx vitest run` (expect 80/80), `npm run build`.
- OpenAPI/schema drift checks and existing HTTP/browser smoke checks per W8-R3 §6.
- Re-run public protocol v2 on the merged checkpoint (do not rely on temp W11 output paths):
  ```bash
  cd <repo-root>/.worktrees/w8-release/backend
  export TEMPO_INFERENCE_MODE=rules_only PYTHONPATH=.
  ./.venv/Scripts/python.exe -m app.eval.cli run --dataset dev \
    --data-root ../data/eval/seeds --methods rules_only,tempo_adaptive \
    --engine-driver app.integration.eval_driver:build_driver \
    --out-root ../data/eval/generated/w4/runs --run-id w11_merged_dev
  ./.venv/Scripts/python.exe -m app.eval.cli run --dataset showcase \
    --data-root ../data/eval/seeds --methods rules_only,tempo_adaptive \
    --engine-driver app.integration.eval_driver:build_driver \
    --out-root ../data/eval/generated/w4/runs --run-id w11_merged_showcase
  ```
  Confirm final recommendation safety metrics match the W11 report (expected final violations 0, hard-block escapes 0, consent/approval failures 0, agreement 1.0; candidate-level independent proposed avoidance remains `409/457` dev / `68/78` showcase).
- Do **not** modify `Workflow._summary` or frontend value synthesis as part of this merge; W8-R3 frontend depends on summary remaining the initial seed value. If a future alignment is desired, coordinate backend `_summary` + `OperationsPage.resolveRowValue`/`httpSource` together.

## 5. Held-out and release constraints

- **Preserve `884dfa8` historical held-out provenance.** The W4 held-out aggregate report (`docs/w4/HELDOUT_QUALIFICATION_REPORT.md`, engine `884dfa8`, eval `b32fca7`, present on the W8-R3 branch and public aggregate-only) must remain attributed to `884dfa8`. W11 did not access private held-out custody and did not rerun held-out. Do not describe W4 held-out scores as reproduced on the W11-merged engine.
- **No held-out safety clearance claim.** Held-out discrepancies (`32/34` forbidden avoidance, `20/21` independent final violation avoidance, `13/34` final stages unverifiable, 4 hard-block escapes, 2 consent failures, 1 engine-independent disagreement, `1/4` abstention, `3/6` healthy wait) remain unverified on the new engine. Fresh authorized held-out qualification or explicit owner acceptance is required before claiming held-out safety clearance.
- **Post-freeze Arena regeneration:** only after W8 accepts/merges W11, reruns all checks, and creates final freeze commit `E`, follow W8-R3 §7.2 to regenerate `arena/answers.json` at that commit and validate it. W11's checkpoint commit does not touch arena outputs.
- **Do not merge into `main` or push from the W11 recovery.** W8/owner controls final freeze, main merge, and push.
- **Model-assisted path:** not re-evaluated by W11 (`rules_only` only, $0). Rerun W7/W4 qualification before any model-assisted claim.

## 6. Final W11 status

- Defect closure: **D1-D12 closed in code and 26 generalized regression tests**.
- Public metrics: **final recommendation safety clean; candidate-level independent proposed avoidance declined and fully diagnosed** (see report section 5.3).
- Held-out discrepancies: **not certified closed / HOLD** (no private access; fresh authorized verification required).
- W8 action: **GO to integrate W11 commit and re-qualify; HOLD final safety clearance claim until held-out residual is owner-accepted or freshly verified.**
