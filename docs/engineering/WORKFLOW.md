# Workflow

How a unit of work moves from idea to released evidence, and what "ready" and "done" mean.

## 1. Principles

- **Small, independently reviewable units.** A change one reviewer can understand in one sitting.
- **Explicit state.** No step is assumed because the previous step happened.
- **Parallel by default, sequential only for a real dependency.**
- **Evidence travels with the work.** A handoff without verification is a status update, not a handoff.
- **Optimize for the owner's attention.** The coordinator should read one page per workstream, not a transcript.

## 2. Task lifecycle

The full lifecycle is available, but most tasks use the bold path.

`PROPOSED` → `APPROVED` → `ASSIGNED` → `ACTIVE` → `IMPLEMENTED` → `SELF_VERIFIED` → `REVIEW_READY` → `INDEPENDENTLY_REVIEWED` → `INTEGRATION_READY` → `INTEGRATED` → `RELEASE_VERIFIED` → `PUBLISHED`

Off-path states: `BLOCKED`, `DEFERRED`, `REJECTED`, `SUPERSEDED`.

### Transition gates

| Transition | Requires |
|---|---|
| PROPOSED → APPROVED | Owner or coordinator accepts scope and priority |
| APPROVED → ASSIGNED | Owner, branch, worktree, baseline, owned/excluded paths written down |
| ASSIGNED → ACTIVE | Preflight passes in the assigned worktree |
| ACTIVE → IMPLEMENTED | Change exists, is scoped, and is committed or recorded |
| IMPLEMENTED → SELF_VERIFIED | Verification matrix checks run, with recorded output |
| SELF_VERIFIED → REVIEW_READY | Handoff complete; reviewer named |
| REVIEW_READY → INDEPENDENTLY_REVIEWED | A reviewer who did not write the change returns a verdict |
| INDEPENDENTLY_REVIEWED → INTEGRATION_READY | Conflicts resolved, baseline current, integration owner accepts |
| INTEGRATION_READY → INTEGRATED | W8 merges on the integration branch and re-runs the gates |
| INTEGRATED → RELEASE_VERIFIED | Release checks on the frozen candidate pass |
| RELEASE_VERIFIED → PUBLISHED | W15 publishes with owner authorization |

### Non-implications (enforce these)

- Proposed is not approved. Approved is not active. Active is not finished.
- Implemented is not reviewed. A passing suite is not qualification. Qualification is not release.
- A local commit is not public. A public repository is not a submitted project.
- A clean worktree does not prove completion; a worktree's existence does not prove activity.

## 3. Definition of Ready

An assignment is ready to start only when it states:

- [ ] Objective and observable acceptance criteria.
- [ ] Role and expected deliverables.
- [ ] Baseline commit SHA, branch and worktree.
- [ ] Owned paths and excluded paths.
- [ ] Dependencies and known blockers.
- [ ] Required reading (or a role the context tool understands).
- [ ] Verification expectations and timebox/budget.
- [ ] Approval boundaries and handoff requirements.

If any are missing, an agent may proceed only by stating the assumption it chose and recording it in the handoff.

## 4. Definition of Done

- [ ] Objective met inside owned paths; no unrelated edits.
- [ ] Verification matrix checks for the change type ran; commands and results recorded.
- [ ] Negative controls ran for safety, policy or consent changes.
- [ ] Contracts or docs updated when behavior or interfaces changed.
- [ ] No secrets, private data, generated junk or other agents' work included.
- [ ] Declared local resources released, or their ownership recorded; no global cleanup was run.
- [ ] Commits are small, conventional and scoped.
- [ ] Worktree clean and committed.
- [ ] Handoff written from [`templates/HANDOFF.md`](templates/HANDOFF.md), including unverified items.
- [ ] No unauthorized push, merge or publication.

## 5. SOP index

The 36 workflows in the operating brief are consolidated into eight SOPs. Each related workflow is listed under its SOP.

| SOP | Covers |
|---|---|
| [`sops/ONBOARDING.md`](sops/ONBOARDING.md) | SOP-01 fresh onboarding · SOP-02 understand task · SOP-03 preflight · SOP-04 create worktree · SOP-05 ownership/exclusions |
| [`sops/BUILD.md`](sops/BUILD.md) | SOP-06 investigate existing · SOP-07 research · SOP-08 plan · SOP-09 feature · SOP-10 defect · SOP-11 refactor · SOP-12 shared contracts · SOP-13 frontend · SOP-14 backend |
| [`sops/VERIFY.md`](sops/VERIFY.md) | SOP-15 tests · SOP-16 code review · SOP-17 behavioral evaluation |
| [`sops/HANDOFF.md`](sops/HANDOFF.md) | SOP-18 handoff · SOP-19 resume · SOP-20 blocker · SOP-21 overlapping ownership |
| [`sops/INTEGRATE.md`](sops/INTEGRATE.md) | SOP-22 candidate · SOP-23 integrate · SOP-24 conflicts · SOP-25 revert |
| [`sops/RELEASE.md`](sops/RELEASE.md) | SOP-26 RC verification · SOP-27 historical docs · SOP-28 current state |
| [`sops/RESOURCES.md`](sops/RESOURCES.md) | SOP-29 model experiments · SOP-30 external costs · SOP-31 async jobs · SOP-32 benchmark independence · SOP-33 safety failures |
| [`sops/SUBMIT.md`](sops/SUBMIT.md) | SOP-34 demo evidence · SOP-35 public-safe publication · SOP-36 final submission readiness |

## 6. Status reporting

Each workstream keeps **its own** record (see [`registry/workstream-record.schema.json`](registry/workstream-record.schema.json)) and writes handoffs in its own worktree. There is deliberately no shared file that every agent must edit: worktrees have separate checkouts, so a shared registry would conflict constantly and be invisible across worktrees anyway.

The coordinator aggregates them:

```powershell
python tools/engineering/tempo_ops.py status --records <dir>
python tools/engineering/tempo_ops.py conflicts
```

Status updates are evidence summaries, not narratives: state, branch, base, head, checks, blockers, next step, timestamp.

## 7. Change discipline (for process changes)

When proposing a change to an existing practice, include: current approach, observed limitation, proposed improvement, expected benefit, tradeoffs, migration, validation and rollback. Preserve a practice when the evidence supports it. Do not change something only because it is new.

## 8. Hackathon mode

Under time pressure: prioritize a verified foundational checkpoint over an unverified broad one. If time runs out, deliver and verify the highest-value subset and document the rest as deferred. Never trade safety or evidence for speed. Do not wait for unrelated workstreams.
