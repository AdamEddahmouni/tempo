# SOP: Onboarding and Setup

Covers SOP-01 fresh onboarding · SOP-02 understanding a task · SOP-03 preflight · SOP-04 creating an isolated worktree · SOP-05 ownership and exclusions.

**Role:** any incoming agent. **Timebox:** 10–15 minutes.

## SOP-01 - Fresh agent onboarding

**Purpose:** become productive with the minimum sufficient context.
**Trigger:** a new agent session in the Tempo repository.

**Inputs:** assignment brief; repository access; harness.

**Steps:**
1. Read the assignment completely. Identify objective, deliverables, baseline, owned/excluded paths, timebox.
2. Read `AGENTS.md`.
3. Read `docs/engineering/README.md` and only the documents it routes for your role.
4. Load role context:
   ```powershell
   python tools/engineering/tempo_ops.py context --role <role>
   ```
5. Read the owning workstream's latest handoff, if any.
6. State your plan in one short paragraph before changing files.

**Expected result:** you can name your baseline, your paths, your checks and your deliverables.
**Verification:** `doctor` exits 0 (or you understand every WARN).
**Stop conditions:** the assignment contradicts `AGENTS.md`, or the baseline is missing → escalate.
**Handoff:** none yet.

## SOP-02 - Understanding an assigned task

**Purpose:** convert a brief into an executable plan without inventing scope.

**Steps:**
1. Extract: objective, acceptance criteria, deliverables, constraints, exclusions, budget.
2. Restate the task in your own words (one paragraph) and list unknowns.
3. Find existing implementation before planning new work (SOP-06).
4. Choose the smallest plan that satisfies the acceptance criteria.
5. Write down what you will NOT do (scope fence).
6. If ambiguity remains, choose the safest interpretation, record the assumption, and continue.

**Stop conditions:** objective is unclear after one careful read, or acceptance criteria cannot be verified → ask the coordinator with your recommended interpretation.

## SOP-03 - Repository and worktree preflight

**Purpose:** prove you are in the right place before writing.

```powershell
git rev-parse --show-toplevel
git rev-parse HEAD
git status --short --branch
git worktree list
python tools/engineering/tempo_ops.py doctor
```

**Checks:**
- The top level is YOUR assigned worktree, not the shared root checkout.
- HEAD is at the approved original baseline for a **new** worktree, or is a legitimate **continuation** (baseline and assigned checkpoint are ancestors; extra commits stay inside owned paths).
- Dirty files belong to you; anything else → stop and report.
- Your branch/worktree does not collide with an existing workstream.
- A detached checkout is acceptable for verification only - do not commit.

**Expected result:** PASS on path and branch; baseline relationship understood (fresh vs continuation); known dirty state.
**Stop conditions:** shared worktree, wrong branch, foreign uncommitted work, diverged ancestry, baseline missing.

## SOP-04 - Creating an isolated development worktree

**Purpose:** isolate your work from every other agent.

```powershell
# From the shared checkout, read-only inspection first
git worktree list
git branch -a --list "*<workstream>*"

# Create only if the branch/worktree is unused and the coordinator authorized it
git worktree add .worktrees/<workstream>-<slug> -b wp/<workstream>-<slug> <baseline-sha>
```

**Preconditions:** baseline SHA exists (`git cat-file -t <sha>`), no existing branch/worktree for the ID, coordinator assignment.
**Expected result:** new worktree at the exact baseline.
**Verification:** `git -C .worktrees/<name> rev-parse HEAD` equals the baseline.
**Do not:** create a worktree in the shared checkout's working tree, reuse another workstream's, or rebase it onto a moving branch without approval.
**Recovery:** if the branch exists, investigate ownership before proceeding; if the worktree path exists, do not delete it.

## SOP-05 - Establishing ownership and exclusions

**Purpose:** make your write boundary explicit.

1. List owned paths (from assignment, `docs/workstreams.json`, `registry/ownership-map.json`).
2. List excluded paths, especially shared files, other workstreams, frozen data, credentials.
3. Run `python tools/engineering/tempo_ops.py conflicts` and check your ID appears only where expected.
4. If you need a change outside your paths, write the exact patch/instructions to `docs/w<N>/` for the owner; do not apply it.
5. Record both lists at the top of your handoff.

**Verification:** `git diff --name-only <baseline>` at the end contains only owned paths.
