# Nested agent instructions template

> Intended for installation by the integration owner only, in actively shared directories. Replace placeholders and delete what does not apply. Keep it under ~60 lines: it adds local detail, it does not restate `AGENTS.md`.

```markdown
# AGENTS.md - <directory>

Scope: everything under `<directory>/`. The root `AGENTS.md` still applies; this file adds local rules and may never weaken it.

## What lives here
<Short map of the directory and the contracts it owns.>

## Local invariants
- <e.g. hard policy checks stay in code; no model may override them>
- <e.g. never hand-edit generated files: regenerate with `<command>`>

## Commands
```powershell
# focused tests
<command>
# full area checks
<command>
```

## Boundaries
- Owned by: <workstream>
- Do not modify: <paths>
- Private data nearby: <path> - never read.

## Done here
- [ ] <area-specific check>
- [ ] Handoff written.
```

## Installation checklist (W8)
- [ ] Directory owner confirmed idle.
- [ ] No conflicting nested instructions in the same subtree.
- [ ] Content reviewed against the root `AGENTS.md`.
- [ ] Commit is reversible (single file add).
