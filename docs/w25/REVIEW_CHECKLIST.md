# Independent Review Checklist

For a reviewer who did not produce the work. Mark each item `PASS`, `FAIL`, `WARN` or `N/A`, with evidence. This checklist applies to engineering-operations work; for code review use `docs/engineering/templates/REVIEW.md` as well.

## A. Scope and baseline

- [ ] The claimed baseline commit exists and is the actual merge base.
- [ ] `git log --oneline <base>..<head>` contains only commits that belong to this assignment.
- [ ] `git diff --name-only <base>` contains only owned paths.
- [ ] No existing file was deleted or renamed without explicit authority.
- [ ] No other worktree, branch or shared checkout was touched (`git worktree list`, reflog if suspicious).

## B. Claims versus evidence

- [ ] Every "done" claim has a command and a result, or is labeled `REPORTED`/`ESTIMATED`.
- [ ] At least three key commands were re-run independently by the reviewer.
- [ ] Test counts in the handoff match actual output.
- [ ] Negative controls exist for safety/policy changes and actually exercise the bad case.
- [ ] Failures, skips and limitations are disclosed, not buried.

## C. Engineering-operations specifics

- [ ] `AGENTS.md` is concise (target 100–200 lines), stable, and free of volatile state (branch tips, test counts, credit balances).
- [ ] Instructions do not contradict each other; precedence is explicit.
- [ ] Every new rule is enforceable or clearly advisory; no rule exists only to look thorough.
- [ ] Templates contain the fields they claim to require.
- [ ] The ownership model does not require a single shared mutable file.
- [ ] SOPs use real repository commands and paths, verified against the repository.
- [ ] The migration plan preserves concurrent development and has rollback.
- [ ] Tooling is read-only: no writes, deletes, network calls, subprocess shells, or paid operations.
- [ ] Tooling validates paths and refuses to escape the repository root.
- [ ] Tooling handles missing git/dependencies with `UNKNOWN`, not a crash.
- [ ] Tool tests cover success, failure, malformed input, spaces in paths and exit codes.

## D. Privacy, security, licensing

- [ ] No secrets, credentials, `.env` values or tokens in any changed file.
- [ ] No private/held-out material, hidden labels, generators or predictions.
- [ ] No machine-specific absolute paths or personal contact data in tracked docs.
- [ ] No new network calls, unbounded retries or paid operations.
- [ ] Licensing/ownership statements preserve proprietary ownership and judge evaluation permission; no open-source license adopted.
- [ ] Third-party dependency licenses untouched.

## E. Quality

- [ ] Markdown links resolve (`tempo_ops.py docs-check`).
- [ ] No duplicated authority: each fact has one home.
- [ ] Naming and structure match the surrounding repository.
- [ ] The work is independently useful without the author's other tools or machine.

## F. Verdict

- Findings (severity, file:line, evidence, suggested action):
- Unverified by this review:
- **APPROVE / APPROVE WITH FINDINGS / REJECT**
