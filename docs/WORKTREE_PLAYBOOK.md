# Worktree and Branch Playbook

Parallel workstreams must never edit one shared checkout. This playbook defines isolation, migration of already-existing untracked work, and integration.

## 1. Current inventory (2026-12-18, before refinement 1 commit)

| Path in main checkout | Owner | State | Handling |
|---|---|---|---|
| `docs/w3/**` | W3 | Untracked research deliverables | Preserve; migrate when W3 is idle |
| `docs/w7/**`, `docs/ADAPTION.md`, `backend/app/providers/adaption.py`, `backend/tests/providers/**`, `data/**` | W7 | Untracked work | Preserve; migrate when W7 is idle |
| `frontend/**` (design docs, previews, future app) | W6 | Untracked work | Preserve; migrate when W6 is idle |
| Everything else | W0 | Committed baseline | Safe |

No branch was switched, no untracked file was staged, moved or overwritten during refinement 1.

## 2. Non-negotiable rules

1. Never `git checkout` or switch branches in the shared main checkout while other agents work there.
2. Never run `git add .` or `git add -A` in the shared checkout: it would capture another workstream's work.
3. Never run `git clean -fd`, `git reset --hard` or `git stash` in the shared checkout.
4. One agent per worktree, one branch per worktree.
5. Contract changes go through `main` and the W0-owned paths in `docs/workstreams.json`.
6. Do not move files while the owning agent may still be writing to them.

## 3. Naming and locations

- Worktree: `.worktrees/<workstream>-<slug>` (git-ignored)
- Branch: `wp/<workstream>-<slug>`
- Examples: `.worktrees/w1-engine` on `wp/w1-engine`, `.worktrees/w6-frontend` on `wp/w6-frontend`
- List current worktrees: `git worktree list`

Create one with the helper:

```powershell
./scripts/new_worktree.ps1 -Workstream w1 -Slug engine
```

The `.worktrees/` directory is ignored by git, so worktrees never leak into a commit.

## 4. Safe migration of existing untracked work

Run only after the owning agent confirms it is idle. Adam coordinates this.

```powershell
# 0. Coordinate: stop writes from the owning agent.
# 1. Inventory and back up (inside the project, git-ignored).
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$backup = ".worktrees\_backups\$stamp"
New-Item -ItemType Directory -Force $backup | Out-Null
Compress-Archive -Path docs\w3 -DestinationPath "$backup\w3.zip"
Get-ChildItem docs\w3 -Recurse -File | Get-FileHash -Algorithm SHA256 |
    ForEach-Object { "$($_.Hash)  $($_.Path)" } | Set-Content "$backup\w3.sha256"

# 2. Ensure the target worktree exists.
./scripts/new_worktree.ps1 -Workstream w3 -Slug eval

# 3. Move (not copy) the owned path into its worktree.
Move-Item docs\w3 .worktrees\w3-eval\docs\w3

# 4. Verify the move and that main no longer contains the path.
Test-Path .worktrees\w3-eval\docs\w3
Test-Path docs\w3   # must be False
```

Then, in the target worktree:

```powershell
cd .worktrees\w3-eval
git status --short
python -m pytest -q -c backend\pyproject.toml   # or from backend/
git add docs/w3                                # only the owned paths
git commit -m "docs(w3): add domain research deliverables"
```

Never stage paths owned by another workstream. Verify with `git diff --cached --name-only` before committing.

## 5. Integration

1. Rebase on the current `main`: `git fetch origin; git rebase origin/main`.
2. Run the backend tests (`cd backend; python -m pytest`).
3. Contract changes: regenerate schemas, update fixtures, notify dependents, then merge.
4. Fast-forward merge locally or open a PR. Push the branch; never force-push shared history.
5. After merge, keep the worktree until the owner confirms; then `git worktree remove <path>`.

## 6. Rollback

- Before the migration commit: move the path back from the worktree to the main checkout.
- After a mistaken commit: `git revert <sha>` in the worktree; re-apply the work in the correct worktree. Never rewrite pushed history.
- Backup archives remain under `.worktrees/_backups/` until the founder deletes them.

## 7. Held-out data

The W4 held-out corpus is never migrated into a shared worktree. It lives in a private custody location outside shared checkouts; only its `DatasetManifest` may be shared. See `docs/workstreams.json` -> `heldout_custody`.
