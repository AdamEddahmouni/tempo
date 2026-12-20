# SOP: Integrate

Covers SOP-22 prepare integration candidate · SOP-23 integrate multiple workstreams · SOP-24 resolve merge conflicts · SOP-25 revert a failed integration.

**Authority:** W8 owns integration on `wp/w8-release`. Other agents prepare candidates; they do not merge.

## SOP-22 - Preparing an integration candidate

1. Ensure the workstream branch is committed and its worktree clean.
2. Rebase or merge the current integration baseline **only with coordinator approval**; never rebase shared/published history.
3. Run the verification matrix for the change on the candidate itself.
4. Run `readiness --baseline <original> --checkpoint <accepted> --target <integration tip> --owns <globs>` and resolve every FAIL before handing off.
5. Write the handoff: base, head, changed paths, evidence, risks, unverified items.
6. Obtain an independent review verdict.
7. Mark the record `INTEGRATION_READY` with a stable head SHA and hand it to W8.

**Checklist:** owned paths only · no secrets · contracts regenerated · docs updated · tests recorded · review done · rollback described.

## SOP-23 - Integrating multiple workstreams (W8)

1. Inventory candidates: branch, head SHA, owner, dependencies, owned paths, review state.
2. Order by dependency, then by conflict risk (contracts and shared files first or last deliberately).
3. Detect overlaps before merging:
   ```powershell
   python tools/engineering/tempo_ops.py conflicts
   ```
4. Merge one candidate at a time. After each:
   - `git diff --stat <pre>..<post>` to confirm scope,
   - regenerate contracts if affected,
   - re-run the affected backend/frontend gates on the integrated result,
   - record the merge SHA.
5. If a gate fails, stop and fix or revert before continuing. Do not stack another merge on a broken integration.
6. Update `docs/PROJECT_STATE.md` only with owner-approved facts.

**Expected result:** `wp/w8-release` contains the candidates and passes the integrated gates.
**Stop:** overlapping ownership, contract drift, failing gate, unauthorized candidate.

## SOP-24 - Resolving merge conflicts

1. Understand both sides first: `git log --merge -p -- <file>`, read each owner's intent.
2. Prefer a correct combined result over "ours" or "theirs" blindly.
3. For generated files (contracts, lockfiles, arena output): do not hand-merge. Resolve the source and regenerate.
4. For frozen data: a conflict means someone edited frozen material - stop and investigate.
5. Run tests after resolution, including the other side's tests.
6. Record the resolution in the integration report.
7. If it cannot be resolved safely, abort (`git merge --abort`) and return the candidate to its owner with evidence.

**Never** resolve a conflict by deleting the other workstream's changes.

## SOP-25 - Reverting a failed integration

1. Stop integrating.
2. Identify the last good integration SHA.
3. Prefer `git revert -m 1 <merge-sha>` on the integration branch over rewriting history.
4. Re-run the gates to confirm the revert is clean.
5. Notify the candidate's owner with the failure evidence; return it to `REVIEW_READY`/`ACTIVE`.
6. Record the revert and the reason in the handoff and release report.
7. Never delete the candidate branch; its work may be fixed and re-integrated.

**Rollback verification:** the reverted branch must reproduce the last good gate results exactly (or the difference must be explained).
