# Release and Recovery

Integration, release provenance, rollback, and how to recover work that was interrupted.

## 1. Release facts versus release authority

- **Facts** (candidate SHA, gate results, holds) live in `docs/PROJECT_STATE.md` and the latest `docs/w8/` report.
- **Authority** to integrate: W8. To publish: W15. To declare release or change scope: Adam.
- Never infer current status from this document; read the current-state sources.

## 2. Candidate identification and freeze

1. Identify the engine freeze commit `E` and the integrated candidate SHA.
2. Confirm every included workstream is merged into `wp/w8-release` and its handoff is present.
3. Regenerate generated artifacts once at the frozen commit (contracts, arena answers) and confirm zero drift.
4. Freeze: no new feature merges. Only release-blocking fixes with owner approval.
5. Record provenance: base, candidate, engine freeze, generated artifact hashes, environment versions.

A candidate is a commit, not a branch tip that might move. Write the SHA down.

## 3. Qualification and release gates

- Held-out qualification is W4 custody; do not run it in shared checkouts.
- Public evaluation claims must match the frozen protocol and the release engine.
- Model-assisted claims must be qualified on the shipped engine or be explicitly labeled as not requalified.
- Known safety holds block release until Adam accepts residual risk in writing or remediation lands.
- Release candidate verification re-runs the full applicable suite **on the integrated candidate**, not on the component branches.

## 4. Publication authority

Publication (push to the public remote, merge to `main`, package the arena artefact, Devpost/OVO submission) happens only after the owner's release decision, by W15 or the owner. Integrators do not publish. Agents never push.

## 5. Documentation reconciliation at release

- Update current-state documents (`PROJECT_STATE.md`, release report, README claims) to the frozen facts.
- Do not rewrite historical reports; add a reconciliation note if a figure changed.
- Re-check every public claim against evidence; label the ones that are stale or unverifiable.
- Confirm licensing/ownership statements match the owner's decision (proprietary retained; judge evaluation permission; organizer confirmed no additional repository licensing requirement on 2026-12-19).

## 6. Rollback

Rollback is a planned operation, not a panic move.

| Situation | Safe rollback |
|---|---|
| Bad integration on `wp/w8-release` | `git revert <merge-or-sha>` on the integration branch; re-run gates |
| Bad local commit on your branch | `git revert` (preferred) or reset **only your own unshared branch** |
| Failed release candidate | Keep the candidate; declare it failed; return to the previous verified checkpoint |
| Interrupted migration | Restore from the worktree's own backup; never reset the shared checkout |
| Mistaken file move | Move it back; verify hashes |

Rules: never rewrite published history; never reset a shared checkout; never delete another agent's worktree; record the rollback in the handoff and the decision log.

## 7. Recovery: interrupted session

1. Stop. Do not run `reset`, `clean`, `stash` or branch switches.
2. Read the latest handoff for the workstream.
3. Inspect: `git status --short --branch`, `git log --oneline -10`, `git diff --stat`.
4. Identify what is committed, staged, unstaged and untracked. Untracked work is the most vulnerable: back it up inside the worktree (git-ignored) before doing anything else.
5. Re-run the owning test to establish the real baseline.
6. Continue from the handoff's next step, or write a new handoff if it is stale.

## 8. Recovery: abandoned or stale worktree

- Check branch age, last commit, handoff, and whether the branch is merged.
- Do not reuse or delete it. Mark the record `ABANDONED` or `STALE`, and let the coordinator decide.
- If its work is needed, integrate the branch; if not, leave it until the owner retires it.

## 9. Recovery: dirty shared checkout

The root checkout may be intentionally dirty. Do not "fix" it: no checkout, reset, clean or stash. Work around it by using your own worktree. If the dirt blocks read-only inspection, report it.

## 10. Recovery: lost or conflicting state

- Use Git objects: `git fsck --lost-found`, reflog of **your own** branch, `git show <sha>:path`.
- Prefer recovering content into a new commit over rewriting history.
- Record what was recovered and what remains lost.

## 12. Recovery: unintended interference with another agent's resources

If you closed another agent's browser session, killed its server, deleted its temp files or cleared shared state:

1. **Stop.** Do not repeat the command or "fix" it with a broader one.
2. **Record the facts:** the exact command, timestamp, resources affected, whose they were (if known), and the observable impact.
3. **Disclose immediately** in your handoff and to the coordinator - even if nothing seems broken. Silent interference corrupts someone else's evidence.
4. **Restore only what you own:** restart your own services; do not restart or reconfigure another agent's.
5. The affected agent re-establishes its own environment; offer information, not changes to its worktree.
6. **Prevent recurrence:** replace the global command with an exact-ID command, and note the lesson in the SOP/roadmap if it is general.

Never hide an incident because the other agent has not noticed yet.

## 13. Post-incident

For a failed release or a lost-work incident, write a short blameless postmortem in the owning workstream's records: timeline, impact, root cause, what worked, what to change, owner actions. Link it from the handoff. No blame, no guesses presented as facts.
