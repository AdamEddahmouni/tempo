# Independent Review: <WORKSTREAM> - <change>

Reviewer: <name/model> · Author: <name/model> · Date: YYYY-MM-DD
Base: `<sha>` · Head: `<sha>` · Branch: `wp/w<N>-<slug>`
Verdict: **<APPROVE | APPROVE WITH FINDINGS | REJECT>**

## 1. Scope
- [ ] Diff matches the assignment objective.
- [ ] No unrelated edits, no other workstream's files.
- [ ] Base/head are the claimed commits.

## 2. Correctness
- [ ] Logic handles the stated cases and edge cases.
- [ ] Error paths are handled; no silent failure.
- [ ] Product invariants preserved (policy in code, consent, no outbound, idempotency, stale-decision protection).
- [ ] No weakened tests or policy checks.

## 3. Evidence
- [ ] Commands in the handoff are reproducible.
- [ ] At least one key check re-run independently: `<command>` → `<result>`.
- [ ] Negative controls present for safety/policy changes.
- [ ] Unverified items are labeled, not hidden.

## 4. Contracts and docs
- [ ] Generated contracts regenerated (not hand-edited) if models changed.
- [ ] Docs updated for behavior/interface changes.
- [ ] Fixtures validate.

## 5. Security and privacy
- [ ] No secrets, credentials, `.env` values.
- [ ] No held-out/private data, no personal contact data, no machine-specific absolute paths.
- [ ] No unsafe network calls, unbounded retries, or paid operations.
- [ ] No indiscriminate cleanup: browser sessions, processes, ports and databases are released by exact ID/PID/port only.
- [ ] Declared resources are released or recorded, with unique session IDs and PIDs.

## 6. Findings
| # | Severity | Location | Finding | Evidence | Suggested action |
|---|---|---|---|---|---|
| 1 | critical/high/medium/low | `file:line` | <what is wrong> | <proof> | <fix> |

## 7. Unverified by this review
- <item>

## 8. Notes
<Context, praise, or questions for the author.>

*The reviewer never edits the reviewed branch. Findings return to the workstream owner.*
