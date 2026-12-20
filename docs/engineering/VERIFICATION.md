# Verification

What to run for a given change, what counts as evidence, and where qualification begins.

## 1. Principles

- **Risk-based:** the checks follow the blast radius of the change.
- **Evidence-based:** a check counts only if it ran and its output is recorded.
- **Independent when it matters:** safety, policy, release and shared contracts get a reviewer who did not write them.
- **No green-washing:** a suite that passes but does not exercise the changed behavior is not verification.

## 2. Risk-based matrix

Commands use the repository layout verified on 2026-12-19. `tempo_ops.py verify-plan` derives this table from the changed files.

| Change type | Required checks | Additional evidence |
|---|---|---|
| Documentation only | Link check (`tempo_ops.py docs-check`), command accuracy, no secrets/private paths | Review by a second reader for claims |
| Engineering tooling (`tools/engineering/**`) | Tool tests (`python -m unittest discover -s tools/engineering/tests`), manual smoke run in a temp repo | Read-only proof; exit codes; Windows path with spaces |
| Isolated frontend component | `npm run typecheck`, `npm test`, focused component tests | Accessibility + responsive check; `npm run build` if shared |
| Frontend behavior/shell | `npm run typecheck`, `npm test`, `npm run build` | Console errors; visual check via `dev:live` |
| Backend domain logic | `cd backend; python -m pytest`, focused tests | Negative controls; related integration tests |
| Backend API/persistence | `pytest`, `ruff check .` | Live HTTP check; OpenAPI/contract diff |
| Policy, consent, approval, safety | `pytest`, focused policy suites | Negative controls (bad case still blocked), scope isolation, revocation, stale decision, unknown policy, independent review |
| Shared contracts | Regenerate schemas (`cd backend; python scripts/export_schemas.py`), contract tests | Backend + frontend validation; consumer notification |
| Generated artifacts | Regenerate and diff; no hand edits | Zero drift |
| AI provider / model-assisted | Mock tests, offline fallback tests, failure recovery, cost guard | Authorized live evaluation only; never unapproved spend |
| Evaluation code/data | Protocol conformance, leakage checks | W4 custody; never run private benchmarks in shared checkouts |
| Release candidate | Full applicable suite, frozen provenance, packaging, privacy review, browser + API verification | W8 release report; owner sign-off |

## 3. Verified commands

```powershell
# Backend (from backend/, with the venv installed)
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .

# Contracts (from backend/)
.\.venv\Scripts\python.exe scripts\export_schemas.py

# Frontend (from frontend/)
npm run typecheck
npm test
npm run build

# Engineering tooling
python -m unittest discover -s tools/engineering/tests -v
python tools/engineering/tempo_ops.py verify-plan --base <sha>

# Demo/API smoke (two terminals, from repo root)
cd backend
.\.venv\Scripts\python.exe scripts\w8_showcase.py seed --db demo.db
$env:ADI_DB_PATH = "backend/demo.db"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# then: http://127.0.0.1:8000/api/health
```

Do not claim a command passed unless executed in this session. Quote summary lines, not hopes.

## 4. Checkout-specific differences

- Backend pytest is configured in `backend/pyproject.toml` (`testpaths = ["tests"]`, `pythonpath = ["."]`): run it from `backend/`.
- Frontend scripts come from `frontend/package.json`: run from `frontend/`.
- A worktree has its own checkout: `.venv` and `node_modules` are per-worktree and git-ignored. Missing environments produce misleading failures; check before blaming the code.
- Test discovery outside these roots will differ. Record the command and working directory with every result.

## 5. Negative controls

Whenever a policy, consent, approval or safety check changes, prove **both** directions:

1. The legitimate case still passes.
2. The forbidden case is still blocked, with the same or a stricter reason.

If every test passes after you loosened a rule, suspect the tests.

## 6. Evidence standards

Record: command, working directory, result line, date, scope (focused/full), and what was not covered. Use `VERIFIED` / `REPORTED` / `ESTIMATED` / `UNKNOWN`. An absence of failures in a suite you did not run is `UNKNOWN`.

## 7. Qualification vs verification

- **Verification** asks: does this change work and not regress?
- **Qualification** asks: does the system meet a frozen protocol on an independent dataset, with custody controls?

A passing test suite can qualify nothing. Qualification requires a frozen protocol, an independent corpus, and reported metrics with limitations. Never present a qualification run as a fresh blind test if the corpus was previously seen.

## 8. Benchmark independence

Do not read held-out scenarios, answers, generators or hidden labels while optimizing. Do not run private benchmarks in shared checkouts. Only W4 custody runs held-out qualification. Public manifests and sanitized aggregates are the shareable evidence.

## 9. Independent review

Before `INTEGRATION_READY`, a reviewer who did not author the change checks:

- [ ] Diff matches the claimed objective; no unrelated edits.
- [ ] Baseline and head are the claimed commits.
- [ ] Test evidence is real, reproducible and covers the change.
- [ ] Negative controls exist for safety-relevant changes.
- [ ] Contracts/docs updated if behavior changed.
- [ ] No secrets, private data, personal paths or generated junk.
- [ ] Unverified claims are labeled.
- [ ] The full review checklist in [`../w25/REVIEW_CHECKLIST.md`](../w25/REVIEW_CHECKLIST.md) (when present).

## 10. Cost-aware verification

Paid model calls are never part of a normal check. Use mocks and the deterministic path. If a live call is genuinely required, get explicit authorization and a cost estimate first; record credits before and after. One authorized run, no retry loops.
