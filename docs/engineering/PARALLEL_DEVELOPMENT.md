# Parallel Development

How many agents work at once without overwriting each other, duplicating work or integrating into chaos.

## 1. Reality to design around

- Each worktree is a **separate checkout**: a file written in one is invisible in another until committed and merged.
- Harnesses cannot talk to each other. There is no shared memory, chat or lock service.
- The coordinator is human. Coordination must cost one page per workstream, not a transcript.
- Integration is a bottleneck by nature; the goal is to keep it flowing, not to pretend it is free.

## 2. Identity

Every workstream has an ID (`W<N>`), a slug, a branch (`wp/<workstream>-<slug>`) and a worktree (`.worktrees/<workstream>-<slug>`). The ID appears in commit scopes, handoffs and record filenames. Never reuse an ID for a different effort.

Workstreams W0–W15 are historical/current as recorded in `docs/workstreams.json`. W16–W25 were proposed; **a proposal is not an active workstream**. Check the integration worktree's records for what is actually active.

## 3. Ownership

Ownership is a set of path patterns plus a scope statement. It is declared in:

1. The assignment brief (authoritative for the task).
2. `docs/workstreams.json` (historical workstream ownership).
3. [`registry/ownership-map.json`](registry/ownership-map.json) (current operational authorities; supplementary).

Rules:

- One path has one writer at a time. Read access is unrestricted (subject to privacy boundaries).
- If two records claim a path, the task stops until the coordinator resolves it.
- A workstream may **propose** changes outside its paths by writing an exact patch or instructions to its own `docs/w<N>/` records; it may not apply them.
- Shared files (root README, `PROJECT_STATE.md`, `workstreams.json`, contracts) are integration-owner territory.

## 4. Per-workstream records, not one shared registry

Do not design a system where every agent edits the same status file: it would conflict on every commit and still be invisible across worktrees.

Instead:

```text
docs/engineering/records/<workstream-id>.json   # one file, one owner
```

Each record follows [`registry/workstream-record.schema.json`](registry/workstream-record.schema.json). A coordinator aggregates them with `tempo_ops.py status`. Records are merged into the integration worktree when the workstream is integrated; until then they are only visible on that workstream's branch, which is expected.

Handoffs are committed artifacts too (for example `docs/w25/HANDOFF.md`), not ephemeral chat.

## 5. Conflict classes

| Class | Example | Detection | Handling |
|---|---|---|---|
| Path overlap | Two agents own `backend/app/actions/**` | `tempo_ops.py conflicts` | Stop; coordinator reassigns or serializes |
| Contract drift | Two workstreams change a Pydantic model | Contract tests + diff review | W8 mediates; one owner regenerates |
| Shared generated artefact | `contracts/schemas/` regenerated in two branches | Integration diff | Regenerate once at integration |
| Dependency | W2 needs W1's protocol | Assignment `depends_on` | Real order; everything else parallel |
| Semantic/architectural | Two incompatible designs | Review + ADR | Owner decides before merge |
| Resource | Same port, DB file, cloud job, credits | Runtime evidence | Isolate ports/DBs; owner for credits |

## 6. Parallel eligibility

Two tasks may run in parallel when: no path overlap, no unresolved dependency, no shared mutable resource, and each can be verified independently. When unsure, prefer parallel read-only research and serialize writes.

Do not create artificial sequencing ("wait for the whole workstream") when only one file is shared. Do not parallelize two writers into one file because it is "probably fine".

## 7. Worktree lifecycle

1. Coordinator creates or authorizes the worktree from an exact baseline.
2. Agent preflights, works, commits, writes a handoff.
3. Reviewer inspects read-only.
4. W8 integrates the branch into `wp/w8-release`.
5. After integration and owner confirmation, the worktree may be retired. **No agent may delete worktrees.**

Stale worktree signs: branch far behind, clean tree with no recent commits, handoff says complete but nothing merged. Investigate ownership before touching it. Never reuse another workstream's worktree.

## 8. Interrupted, blocked and abandoned work

- **Interrupted:** the handoff is the recovery point. Resume by reading handoff → `git status` → `git log` → the owning test. Never reset the shared checkout to recover.
- **Blocked:** keep the branch, write a blocker handoff, release the path if possible so others can proceed.
- **Abandoned:** mark the record `ABANDONED` with a reason; the coordinator decides whether to integrate, defer or discard. Do not silently delete work.

## 9. Integration queue and review independence

- Candidates enter the queue as `INTEGRATION_READY` with a handoff and review verdict.
- W8 integrates in dependency order; after each merge, re-run the affected gates on the integration branch.
- The reviewer of a change must be independent of its author. Integration re-verification is not a substitute for independent review.
- Release authority belongs to Adam, with W15 for publication. An integrator may assemble; only the owner may declare release and only W15 may publish.

## 10. Migration that preserves concurrent development

Introducing this system must not stop running agents:

1. Add new files only (`AGENTS.md`, `docs/engineering/**`, `tools/**`); no existing workflow is changed in the first step.
2. Publish the migration map: old document → new authority → status.
3. Keep every old document in place until its owner confirms the replacement.
4. Let active workstreams finish on their current rules; apply new rules to new assignments first.
5. W8 installs nested guidance during integration, one directory at a time, with rollback.
6. Never rewrite another workstream's branch to adopt the system.

## 11. Local resource ownership

Multiple agents share one machine, so local resources (ports, browser sessions, servers, databases, temp directories, background tests, cloud jobs) belong to whoever declared them - not to whoever is running.

**Confirmed incident (W19):** an agent ran `agent-browser close --all`, which closed unrelated browser sessions belonging to Lumen development. This is a coordination incident, not a minor cleanup.

Rules:

1. **Declare before use.** Unique browser-session ID, port, server/PID, SQLite file, temp directory, job ID. Record them in the assignment and the handoff; optionally in `docs/engineering/records/resources.json`.
2. **Never run indiscriminate cleanup.** No `close --all`, no killing by executable name, no stopping another agent's service, no clearing shared application state, no dropping shared databases, no force-removing worktrees.
3. **Release only your own resources**, by exact ID/PID/port/path, from your own worktree.
4. **Disclose interference.** If you close, stop or delete something you did not declare, say so in the handoff with what, whose, when and impact. Hiding it is worse than the mistake.
5. **No invasive monitoring** and no reading private browser content, unrelated app content or secret-bearing command lines. Declared metadata only.

| Surface | Declare | Release |
|---|---|---|
| Browser automation / Playwright | Session/profile ID, user-data dir | Close that session/profile only |
| Git worktrees | Worktree path + branch | Coordinator retires; never `remove --force` |
| SQLite | Disposable DB file path | Delete your file only |
| Vite / Uvicorn | Port + PID | Stop that PID/port |
| Local model providers | Endpoint + port + model | Stop your process only |
| Cloud / media jobs | Job ID, owner, cost | Never stop someone else's job |
| Background tests / builds | PID, working dir | Terminate that PID |

Validate an optional manifest (read-only):

```powershell
python tools/engineering/tempo_ops.py resources --manifest docs/engineering/records/resources.json
```

## 12. Anti-patterns

- One agent, many branches; one branch, many agents.
- A central status file edited by everyone.
- Merging a branch because its worktree is clean.
- Treating a proposal document as an active workstream.
- Integrating without re-running gates on the integrated result.
- Reviewing your own work and calling it independent.
- Keeping integration a single-person bottleneck by refusing to document the queue.
