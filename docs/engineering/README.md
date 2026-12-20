# Engineering Documentation

Start here for how engineering at Tempo works. For what Tempo is and how to run it, start with the [project README](../../README.md) and [Getting Started](../GETTING_STARTED.md).

This directory is owned by the engineering-operations lane. It describes stable process; it does not track volatile state such as branch tips, test counts, cloud jobs or credit balances.

## What to read

| If you are... | Read, in order |
|---|---|
| A new agent | [`../../AGENTS.md`](../../AGENTS.md) → your assignment → [`WORKFLOW.md`](WORKFLOW.md) → [`AGENT_PROTOCOL.md`](AGENT_PROTOCOL.md) |
| Working in parallel with others | [`PARALLEL_DEVELOPMENT.md`](PARALLEL_DEVELOPMENT.md) |
| About to verify or hand off | [`VERIFICATION.md`](VERIFICATION.md) → [`templates/HANDOFF.md`](templates/HANDOFF.md) |
| Integrating or releasing | [`RELEASE_AND_RECOVERY.md`](RELEASE_AND_RECOVERY.md) |
| Confused about who decides | [`AUTHORITY.md`](AUTHORITY.md) |
| Looking for prior decisions | [`DECISIONS.md`](DECISIONS.md) |
| Unsure how much to read | [`KNOWLEDGE.md`](KNOWLEDGE.md) or `python tools/engineering/tempo_ops.py context --role <role>` |

## The engineering system in one page

1. **One source of instruction.** `AGENTS.md` is canonical. Harness-specific files (`CLAUDE.md`, `GEMINI.md`, `.cursor/rules`, …) are thin adapters that point at it, never forks of it.
2. **One worktree per workstream.** Isolation is the default; the shared root checkout is read-only.
3. **One ownership record per workstream.** Agents do not edit a single shared status file. Each workstream keeps its own record and handoff; a coordinator aggregates.
4. **A lifecycle with explicit gates.** Proposed is not approved; implemented is not reviewed; reviewed is not integrated; integrated is not published.
5. **Risk-based verification.** The checks follow the change, not the other way round.
6. **Evidence over assertion.** Every claim is either verified with recorded output or labeled unverified.
7. **Progressive disclosure.** The root file stays short; detail lives in focused documents reached by links.

## Document map

| Document | Purpose |
|---|---|
| [`AUTHORITY.md`](AUTHORITY.md) | Instruction precedence, authority roles, owner gates, exception process |
| [`WORKFLOW.md`](WORKFLOW.md) | Task lifecycle, definitions of Ready and Done, SOP index |
| [`AGENT_PROTOCOL.md`](AGENT_PROTOCOL.md) | Roles, context packets, handoff protocol, blockers, untrusted input |
| [`PARALLEL_DEVELOPMENT.md`](PARALLEL_DEVELOPMENT.md) | Worktrees, ownership manifests, conflict detection, integration queue |
| [`VERIFICATION.md`](VERIFICATION.md) | Risk-based verification matrix, evidence standards, review independence |
| [`KNOWLEDGE.md`](KNOWLEDGE.md) | Knowledge categories, role context map, documentation policy |
| [`RELEASE_AND_RECOVERY.md`](RELEASE_AND_RECOVERY.md) | Integration, release, rollback, interrupted sessions, abandonment |
| [`DECISIONS.md`](DECISIONS.md) | Engineering decision log with status and expiration |
| [`sops/`](sops/) | Consolidated standard operating procedures |
| [`templates/`](templates/) | Copy-ready assignment, handoff, review, decision and status templates |
| [`registry/`](registry/) | Machine-readable governance: ownership map, schemas and owner-decision evidence |

## Status vocabulary

Use these words precisely, in docs and handoffs:

`VERIFIED` (measured in this session) · `REPORTED` (someone else measured it) · `ESTIMATED` (reasoned, not measured) · `UNKNOWN` (no evidence) · `BLOCKED` (cannot proceed without a decision or dependency).

## Principles

Keep the system worth using. A rule that agents ignore is worse than no rule. Prefer a small number of enforceable gates over a large number of aspirational ones. When a process stops paying for itself, propose its removal with evidence; see the change-discipline rules in `WORKFLOW.md`.

## Tooling

```powershell
python tools/engineering/tempo_ops.py doctor
python tools/engineering/tempo_ops.py worktrees
python tools/engineering/tempo_ops.py conflicts
python tools/engineering/tempo_ops.py status
python tools/engineering/tempo_ops.py resources --manifest docs/engineering/records/resources.json
python tools/engineering/tempo_ops.py context --role backend
python tools/engineering/tempo_ops.py verify-plan --base <sha>
python tools/engineering/tempo_ops.py handoff-check docs/w25/HANDOFF.md
python tools/engineering/tempo_ops.py docs-check
python tools/engineering/tempo_ops.py readiness --baseline <sha>
```

All commands are read-only, offline, standard-library only, and print `PASS`, `FAIL`, `WARN` or `UNKNOWN` with evidence.
