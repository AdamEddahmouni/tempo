# SOP: Verify

Covers SOP-15 running tests · SOP-16 independent code review · SOP-17 independent behavioral evaluation.

## SOP-15 - Running tests

**Purpose:** produce trustworthy evidence, not a green number.

1. Establish the environment: correct worktree, venv/node_modules present, working directory (`backend/` or `frontend/`).
2. Run the focused test first, then the broader suite if the change is shared.
3. **Check discovery before trusting a green run.** A default command may not see feature-specific configurations (for example a Vitest config outside the main `tests/**` project, or pytest files outside `backend/tests/`). Use `tempo_ops.py verify-plan --base <sha>` and confirm every new test file is actually collected (`pytest --collect-only`, `vitest --list` or the project's own script).
4. Capture the summary line and any failures verbatim.
4. If something fails, determine: pre-existing, environment, or caused by your change. Prove which.
5. Run the negative control for policy/safety changes.
6. Record: command, directory, result, date, scope, skipped tests and why.

```powershell
cd backend; .\.venv\Scripts\python.exe -m pytest
cd backend; .\.venv\Scripts\python.exe -m ruff check .
cd frontend; npm run typecheck; npm test
```

**Expected result:** a receipt in the handoff. **Stop:** never "fix" a failing test by deleting or weakening it.

## SOP-16 - Independent code review

**Precondition:** the reviewer did not write the change.

1. Read the assignment and the author's handoff.
2. Establish the diff: `git diff <base>..<head> --stat` and the changed paths.
3. Check scope: does every file serve the objective?
4. Read the code for correctness, invariants, error handling, security, edge cases.
5. Verify the evidence: re-run at least one key check yourself.
6. Check docs/contracts were updated if behavior changed.
7. Search for secrets, private data, personal paths, debug leftovers.
8. List what remains unverified.
9. Verdict: `APPROVE`, `APPROVE WITH FINDINGS`, or `REJECT`, with severity and file:line evidence.

Use [`../templates/REVIEW.md`](../templates/REVIEW.md). Never edit the reviewed branch.

## SOP-17 - Independent behavioral evaluation

**Purpose:** test what the system does, not just what the unit tests say.

1. Define the behavior and the oracle before running: expected outcome, acceptable variation, failure criteria.
2. Use public-safe synthetic scenarios. Never held-out material.
3. Exercise the real path (API + UI or CLI), not just mocks.
4. Include at least one adversarial or negative case.
5. Record environment, inputs, outputs, screenshots/artifacts, and limitations.
6. Report honest numbers with sample size and confidence caveats.

**Stop:** if the evaluation requires private data or paid inference, it is not yours to run; hand it to W4/W7 with an owner approval.

**Expected result:** an evaluation note in `docs/w<N>/` with reproducible commands.
