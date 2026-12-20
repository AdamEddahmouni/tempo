# SOP: Handoff

Covers SOP-18 preparing a handoff · SOP-19 resuming interrupted work · SOP-20 handling a blocker · SOP-21 resolving overlapping ownership.

## SOP-18 - Preparing an agent handoff

**When:** any stop - complete, blocked, interrupted, or timeboxed out.

Use [`../templates/HANDOFF.md`](../templates/HANDOFF.md). Minimum content:

1. Status (`COMPLETE`, `PARTIAL`, `BLOCKED`, `INTERRUPTED`) and one-line summary.
2. Workstream, role, branch, worktree, base SHA, head SHA.
3. Changed paths and what changed.
4. Verification receipts: command → result; negative controls.
5. Resources: declared identifiers (browser session, port, PID, DB, temp dir, job), what was released, what was left running and why.
6. Not verified / skipped, with reasons.
7. Remaining work and the next concrete step.
8. Blockers, owner decisions needed.
9. Warnings for the next agent (files not to touch, stale assumptions).

```powershell
git status --short --branch
git log --oneline <base>..HEAD
python tools/engineering/tempo_ops.py handoff-check docs/w<N>/HANDOFF.md
```

**Expected result:** a fresh agent can continue without your transcript.
**Verification:** `handoff-check` returns PASS.

## SOP-19 - Resuming interrupted work

1. Do not reset, clean, stash or switch branches.
2. Read the latest handoff.
3. Inspect the actual state:
   ```powershell
   git status --short --branch
   git log --oneline -10
   git diff --stat
   ```
4. Identify committed vs staged vs unstaged vs untracked work. Back up untracked work inside the worktree (git-ignored) before continuing.
5. Re-run the owning check to establish the real baseline.
6. Update the handoff if it is stale, then continue from its next step.
7. If two handoffs disagree, prefer the newer one with evidence, and record the conflict.

**Stop:** if the worktree contains work from another agent, stop and report.

## SOP-20 - Handling a blocker

1. Stop making speculative changes.
2. Record what you tried and the exact error.
3. Classify: dependency, missing decision, missing access, environment, conflicting ownership, external service.
4. Find the safest workaround that stays in your lane, or the smallest decision you need.
5. Escalate with: context, evidence, options (including "do nothing"), your recommendation.
6. Commit any partial, safe work and write the handoff.

**Never:** invent an approval, spend credits, read private data, or push to unblock yourself.

## SOP-21 - Resolving overlapping ownership

1. Stop writing to the contested path.
2. Gather evidence: assignments, `docs/workstreams.json`, `registry/ownership-map.json`, `tempo_ops.py conflicts`, commit timestamps.
3. Compare current worktrees: `git log --all --oneline -- <path>`.
4. Decide the least destructive option: one owner continues while the other pauses, split the path by file, or serialize.
5. The coordinator (or W8 for shared/integration files) decides; agents do not.
6. Record the resolution in both workstreams' records.

**Recovery:** if both already changed the same file, integrate one first, then rebase/reapply the other with the owner present. Never discard the other agent's work.
