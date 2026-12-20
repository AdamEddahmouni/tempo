# Assignment: <WORKSTREAM> - <title>

> Copy this template into `docs/w<N>/` or paste it as the agent prompt. Fill every field; write `n/a` deliberately. A fresh agent should be able to start from this page plus the repository.

## Identity
- **Agent role:** <implementer | planner | researcher | reviewer | integrator | release | docs | evaluation>
- **Workstream:** W<N> (<slug>)
- **Date assigned:** YYYY-MM-DD
- **Assigned by:** <Adam | W8 | coordinator>

## Objective
<One paragraph: the outcome, why it matters, and how success is observed.>

## Scope
- **In scope:** <what this task changes or produces>
- **Out of scope:** <explicit non-goals>

## Workspace
- **Baseline commit:** `<sha>` (verify with `git cat-file -t <sha>`)
- **Branch:** `wp/w<N>-<slug>`
- **Worktree:** `.worktrees/w<N>-<slug>`
- **Create from baseline only if unused:** `git worktree add .worktrees/w<N>-<slug> -b wp/w<N>-<slug> <sha>`

## Ownership
- **Owned paths:** <globs>
- **Excluded paths:** <globs, shared files, other worktrees, frozen data, credentials>

## Dependencies
- **Depends on:** <workstreams/tasks/decisions>
- **Blocks:** <who needs this>
- **Known conflicts:** <run `tempo_ops.py conflicts`>

## Required reading
- `AGENTS.md`
- <role context: `python tools/engineering/tempo_ops.py context --role <role>`>
- <specific documents for this task>

## Deliverables
1. <artifact / code / doc / report>
2. A handoff per `docs/engineering/templates/HANDOFF.md`.

## Acceptance criteria
- [ ] <observable criterion>
- [ ] <observable criterion>
- [ ] Verification evidence recorded.

## Verification commands
```powershell
<exact commands expected to prove the work>
```

## Constraints and budget
- **Resource budget:** <no paid calls | N credits with approval | n/a>
- **Timebox:** <duration>
- **Approval boundaries:** <owner gates that apply>

## Resource ownership
- **Browser sessions:** <unique session id, e.g. w<N>-chrome-01; never `--all`>
- **Ports:** <unique localhost port(s)>
- **Servers/processes:** <start command(s); record the PID>
- **Database:** <disposable SQLite file, never a shared one>
- **Temp directory:** <worktree-local temp dir>
- **Cloud/media jobs:** <none, or job id + authorization>
- **Release procedure:** <exact per-resource shutdown commands, by ID/PID/port>
- **Manifest (optional):** `docs/engineering/records/resources.json`

## Handoff requirements
Status, branch, base/head, changed paths, verification receipts, unverified items, remaining work, blockers, owner decisions needed, next-agent instructions.

## Escalation
Stop and report when: baseline mismatch, ownership conflict, owner gate, irrecoverable environment failure, or evidence that contradicts the assignment.
