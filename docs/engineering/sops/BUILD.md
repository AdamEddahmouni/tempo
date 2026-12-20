# SOP: Build

Covers SOP-06 investigate existing · SOP-07 research · SOP-08 plan · SOP-09 feature · SOP-10 defect · SOP-11 refactor · SOP-12 contracts · SOP-13 frontend · SOP-14 backend.

**Role:** implementer (with planner/researcher as needed).

## SOP-06 - Investigating existing implementation

1. Search before writing: `grep`/glob for the symbol, route, component or phrase.
2. Check the contracts and fixtures that describe the expected shape.
3. Check prior workstream reports for the same area (`docs/w*/`).
4. Read the tests that already cover it.
5. Summarize: what exists, what is missing, what is stale, what you can reuse.

**Expected result:** a one-paragraph "existing state" note in your plan or handoff.
**Stop:** if a duplicate implementation is active in another workstream, do not build a second one; escalate.

## SOP-07 - Conducting external technical research

1. Prefer primary sources: official docs, source repositories, standards.
2. Record source URL, access date, the claim it supports, and its evidence quality.
3. Distinguish established behavior from marketing or unverified claims.
4. Do not import a framework wholesale; extract the practice, evaluate it against Tempo's needs.
5. Cite sources in the deliverable.

**Stop:** research that only confirms your prior is not research; look for the strongest counter-evidence.

## SOP-08 - Planning a feature

Write a plan that includes: objective, acceptance criteria, affected paths, contracts, risks, verification commands, rollback, and out-of-scope items. Decompose into independently verifiable increments. Prefer a small first increment that can be reviewed within the timebox.

**Verification:** the plan names a command that will prove each acceptance criterion.

## SOP-09 - Implementing a feature

1. Re-read the plan.
2. Write the smallest complete change in owned paths.
3. Add or update tests with the change.
4. Run focused checks continuously:
   ```powershell
   cd backend; .\.venv\Scripts\python.exe -m pytest tests -q
   cd frontend; npm run typecheck
   ```
5. Review your own diff (`git diff`) for scope creep, leftovers, secrets.
6. Commit in logical units with a conventional message.
7. Record evidence.

**Stop:** if the change requires touching excluded paths, write the patch to your handoff and stop.

## SOP-10 - Fixing a defect

1. Reproduce with the smallest command; save the exact output.
2. Find the root cause, not the symptom.
3. Write a failing regression test first.
4. Fix.
5. Show the test now passes, plus the surrounding suite.
6. Check whether the same defect class exists elsewhere; report, do not opportunistically refactor.

**Stop:** a fix that only makes the test pass by weakening it is not a fix.

## SOP-11 - Refactoring safely

Refactor only with a behavior-preserving objective. Establish the baseline suite first; refactor in small steps; keep tests green at each step; do not mix behavior changes with structure. If the suite is already red, record the pre-existing failures and do not attribute them to your change.

## SOP-12 - Adding or changing shared contracts

Contracts are generated from the Pydantic models in `backend/` and consumed by backend and frontend.

1. Declare the change: additive vs breaking. Breaking = bump `schema_version`, notify dependents.
2. Edit the Pydantic model, never `contracts/schemas/` by hand.
3. Regenerate:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe scripts\export_schemas.py
   ```
4. Run backend contract tests and frontend type/test checks.
5. Update fixtures when needed and confirm they validate.
6. Record the change in the handoff with consumers named.

**Stop:** if another active workstream owns the same model, coordinate through W8 first.

## SOP-13 - Frontend implementation and verification

1. Read `frontend/README.md` and the design docs for the area.
2. Reuse existing components and tokens; no new dependency without justification.
3. Keep types strict; no `any` escape hatches to silence errors.
4. Verify: `npm run typecheck && npm test`, then `npm run build` for shared changes.
5. Check accessibility (semantics, labels, focus, keyboard), responsive behavior and empty/error states.
6. Run `npm run dev:live` against the API for a visual/console check when behavior changed.

## SOP-14 - Backend implementation and verification

1. Read `backend/pyproject.toml`, the contracts and the relevant tests.
2. Respect module boundaries: `api/`, `context/`, `intelligence/`, `actions/`, `integration/`, `persistence/`, `eval/`, `providers/`.
3. Preserve invariants: hard policy in code, server-side revalidation, idempotency, transaction integrity, no model authority over policy.
4. Verify:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m pytest
   .\.venv\Scripts\python.exe -m ruff check .
   ```
5. For API changes, check OpenAPI generation and live endpoints.
6. For policy changes, run the negative controls.

**Stop:** never modify frozen evaluation data or held-out material.
