# Decisions

Engineering-process decision log. Product and release decisions stay in `docs/PROJECT_STATE.md` and the W-reports.

## Format

```text
## <ID> - <title>
Date: YYYY-MM-DD  State: PROPOSED | ACCEPTED | SUPERSEDED | EXPIRED | REJECTED
Context: why this came up
Decision: what was chosen
Consequences: benefits, costs, risks
Supersedes / superseded by: <ID>
Review: date or trigger
```

Never edit an accepted decision in place; add a new one that supersedes it.

## Owner decisions

Owner decisions (`D01`–`D13`, plus later updates) are recorded in `docs/PROJECT_STATE.md` and summarized in [`AUTHORITY.md`](AUTHORITY.md) §7 with evidence in [`registry/owner-updates.json`](registry/owner-updates.json).

## W25 engineering-operations decisions

### W25-DEC-001 - Consolidate engineering docs instead of mirroring the brief's full document list
Date: 2026-12-19  State: ACCEPTED
Context: The assignment suggested up to 18 core documents plus 36 SOPs. Documentation volume that agents ignore is worse than none.
Decision: Eight core documents and eight consolidated SOPs, each mapping many related SOP IDs.
Consequences: Less to maintain and read; individual SOP IDs are discoverable through the index in `WORKFLOW.md`.
Review: If a missing SOP causes a blocked task.

### W25-DEC-002 - `AGENTS.md` is canonical; harness files are thin adapters
Date: 2026-12-19  State: ACCEPTED
Context: Multiple harnesses (Claude Code, OpenCode, Gemini/Antigravity, Copilot, Cursor) each read different files; duplicating full instructions guarantees drift.
Decision: One canonical `AGENTS.md`; adapters only point at it or import it. No adapter may contain independent rules.
Consequences: One source of truth; harnesses without native discovery need a thin adapter or manual load.
Review: When a harness changes its discovery behavior.

### W25-DEC-003 - Per-workstream records, coordinator aggregation
Date: 2026-12-19  State: ACCEPTED
Context: Worktrees are separate checkouts; a single shared status file would conflict on every write and be invisible across worktrees.
Decision: Each workstream owns `docs/engineering/records/<id>.json`; `tempo_ops.py status` aggregates.
Consequences: No write contention; aggregation is a deliberate step and may be stale until merged.
Review: If aggregation becomes a manual burden.

### W25-DEC-004 - Read-only, stdlib-only engineering tooling
Date: 2026-12-19  State: ACCEPTED
Context: Tooling must run on Windows, offline, without installing anything, and must never change repository state.
Decision: `tempo_ops.py` uses only the Python standard library, never writes, never deletes, never calls paid services.
Consequences: Slightly less convenient than a mutating tool; safe to run anywhere, any time.
Review: Only if a genuinely necessary operation cannot be done read-only.

### W25-DEC-005 - No central mutable task registry
Date: 2026-12-19  State: ACCEPTED
Context: A registry all agents edit is a merge-conflict generator.
Decision: Task state lives in per-workstream records and handoffs; the lifecycle is documented, not enforced by one file.
Consequences: Requires discipline; avoids shared mutable state.
Review: If the coordinator needs a live view, aggregate generated views rather than a shared source.

### W25-DEC-006 - Baseline is not lane HEAD
Date: 2026-12-19  State: ACCEPTED
Context: The Phase 1 preflight required `HEAD == baseline`, which would block a legitimate continuation of already committed work.
Decision: Six checkpoints are distinguished (original baseline, lane HEAD, last accepted checkpoint, assigned continuation checkpoint, proposed integration target, final handoff checkpoint). A new worktree must equal the baseline; a continuation must have the baseline and checkpoint as ancestors. Unexpected divergence is a stop condition, never an automatic reset.
Consequences: Resumption is safe and explicit; the agent must reason about ancestry instead of blindly matching a SHA.
Review: If checkpoint semantics become ambiguous in assignments.

### W25-DEC-007 - Operational readiness is never release readiness
Date: 2026-12-19  State: ACCEPTED
Context: A tool could report PASS because ownership is clean, links resolve and the handoff exists - none of which says the product is correct or safe.
Decision: `readiness` always classifies product correctness, safety qualification, release acceptance, publication authority and submission completion as UNKNOWN (WARN summary) unless explicit release evidence exists; the overall result can never be an unconditional PASS.
Consequences: The tool stays honest; release classification remains a human/owner act with evidence.
Review: If release evidence becomes machine-verifiable.

### W25-DEC-008 - Structured evidence beats natural-language inference
Date: 2026-12-19  State: ACCEPTED
Context: Keyword-matching a prose handoff produces unreliable verdicts.
Decision: `handoff-check` validates an optional structured `handoff` JSON block (baseline, head, verification results, limitations, rollback, ownership, resources, review). Headings remain a structural fallback with a WARN, not a claim of content validation.
Consequences: Agents can provide machine-checkable claims; prose is not over-interpreted.
Review: If the block proves too heavy for small tasks (it is optional).

### W25-DEC-009 - Resource manifests are optional, read-only and metadata-only
Date: 2026-12-19  State: ACCEPTED
Context: The W19 browser incident showed shared-machine resources need explicit ownership, but invasive process monitoring would be worse.
Decision: Provide an optional per-workstream manifest schema and a read-only validator; never inspect private browser content, unrelated app content or secret-bearing command lines.
Consequences: Ownership is declarative and auditable; no monitoring daemon.
Review: If agents routinely hold undeclared resources.

### W25-DEC-010 - Canonical repository name
Date: 2026-12-19  State: ACCEPTED
Context: Docs referenced `adaptive-deal-intelligence` while the assignment named `tempo`.
Decision: The canonical name is Tempo, URL `https://github.com/AdamEddahmouni/tempo` (owner decision). Legacy references are reconciled by their owners, not by W25.
Consequences: One identity; no broken package names are renamed in this lane.
Review: At publication.
