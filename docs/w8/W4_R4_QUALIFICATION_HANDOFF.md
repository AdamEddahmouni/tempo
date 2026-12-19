# W4-R4 Fresh-Blind Qualification Handoff

> **Internal synthetic benchmark - NOT official OVO Arena accuracy.**
> This document authorizes nothing. It records the exact candidate and the preconditions for an owner-authorized W4 run.
> W8 never opened the fresh-blind custody directory, never set `W4_QUALIFICATION_RUN`, and never read inputs or truth.

## 1. Candidate under qualification

| Item | Value |
|---|---|
| **Runtime candidate SHA** | `a00af815890c2aca8d3ea136ad815e4c9b0d0e04` |
| Engine code SHA | `0eb00937a992c4dcd97cad5dea2ed2bcb4da2f85` |
| Branch | `wp/w8-release` |
| W4-R4 source checkpoint | `wp/w4-fresh-blind @ 8449d85eb09be70191cf6f691b1479ca0d7eaaa8` |
| W11-R2 source checkpoint | `wp/w11-safety-final @ b9b3a2c99b16947165fed275955ecad77207ac97` |
| Inference mode | `rules_only`, `$0.00`, no provider credential |

Everything committed after `a00af81` is documentation. Before running, W4 must verify that no runtime file changed:

```powershell
git diff --stat a00af81..HEAD -- backend frontend contracts data/eval/seeds arena
# expected: no output
```

## 2. Corpus and protocol (public facts only)

| Item | Value |
|---|---|
| Dataset id | `adi_heldout_w4_fresh_blind_v1` |
| Size | 20 cases, test split, seeds 620001-620020 |
| Public manifest | `data/eval/fresh_blind/heldout_w4_fresh_blind.manifest.json` |
| Pre-registered protocol | `data/eval/w4/fresh_blind_protocol_v1.json` |
| Freeze record | `data/eval/w4/fresh_blind_freeze.json` |
| Design notes | `docs/w4/FRESH_BLIND_BENCHMARK.md` |
| Custody | Private W4 custody outside the checkout; raw inputs, truth and generators are never committed |

Eight qualification gates (`G0`-`G7`), denominators, bootstrap settings (2000 samples, seed 7) and the aggregate-only reporting rules are fixed in the protocol. They may not be changed after results are seen.

## 3. Authorization status: PENDING

Both the protocol and the freeze record currently have `authorization.status = PENDING`, `authorization_id = null`, `authorized_by = null` and `candidate_checkpoint = null`. The freeze record also has `w11_r2_checkpoint = "PENDING"` and `owner_authorization = "PENDING"`.

W11-R2 has now delivered its verified checkpoint (`b9b3a2c`, integrated here), so the first prerequisite is satisfied. The remaining step is the **owner's explicit authorization**. W4 should then, in its own workstream:

1. Record the authorization id, authorizer and candidate checkpoint `a00af81...` in the protocol/freeze records (W4 owns those files).
2. Set `W4_QUALIFICATION_RUN=1` only for that authorized run.
3. Load inputs through `app.eval.fresh_blind.load_inputs(authorize=True)`.
4. Freeze and hash every prediction artifact **before** loading truth.
5. Load truth only with `load_truth(authorize=True, predictions_frozen=True)` and a recorded prediction hash.
6. Publish aggregate results only - no case ids, family ids, per-case predictions or raw outputs.

W8 must not be a recipient of case-level material, and this handoff intentionally contains none.

## 4. Reproduction commands for the candidate

From `<repo-root>/.worktrees/w8-release`:

```powershell
# Backend qualification
cd backend
$env:TEMPO_INFERENCE_MODE = "rules_only"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests scripts

# Fresh-blind public checks (sealed checks stay skipped without W4_QUALIFICATION_RUN)
.\.venv\Scripts\python.exe -m pytest -q tests/eval/test_fresh_blind_benchmark.py tests/integration/test_heldout_isolation.py

# Public protocol-v2 reproduction
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe -m app.eval.cli run --dataset dev --data-root ../data/eval/seeds --methods rules_only,tempo_adaptive --engine-driver app.integration.eval_driver:build_driver --out-root ../data/eval/generated/w4/runs --run-id w8r6_dev
.\.venv\Scripts\python.exe -m app.eval.cli run --dataset showcase --data-root ../data/eval/seeds --methods rules_only,tempo_adaptive --engine-driver app.integration.eval_driver:build_driver --out-root ../data/eval/generated/w4/runs --run-id w8r6_showcase

# Frontend
cd ../frontend
npm run typecheck
npx vitest run
npm run build
```

Expected: backend green with sealed skips, Ruff clean, dev/showcase runs complete at `$0.00`, frontend 85/85 and a clean build.

## 5. What this candidate does not claim

- It does not claim held-out safety clearance. The historical W4-R3 discrepancies remain open (W11-R01).
- It does not claim model-assisted quality; that mode was not run.
- It does not claim that public dev/showcase success predicts fresh-blind success.
