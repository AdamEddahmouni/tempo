# Continuation: fresh-context resume

> Use when an agent is resumed without its earlier conversation. Paste this with the handoff path.

You are resuming workstream **W<N> (<slug>)** in `.worktrees/w<N>-<slug>` on branch `wp/w<N>-<slug>`.

## Do this first
1. Read `AGENTS.md`.
2. Read the latest handoff: `<path>`.
3. Inspect the real state - do not trust the handoff blindly:
   ```powershell
   git status --short --branch
   git log --oneline -10
   git diff --stat
   python tools/engineering/tempo_ops.py doctor
   ```
4. Re-run the owning check to establish the true baseline.
5. Continue from the handoff's "Next agent instructions".

## Rules
- Do not reset, clean, stash or switch branches.
- Do not touch files outside the original assignment's owned paths.
- Untracked work is fragile: back it up inside the worktree before continuing.
- If the handoff and the repository disagree, trust the repository and record the discrepancy in your new handoff.

## Your deliverable
A completed (or further advanced) task plus an updated handoff using `docs/engineering/templates/HANDOFF.md`.
