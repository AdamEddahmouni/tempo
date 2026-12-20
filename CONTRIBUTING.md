# Contributing

Tempo is a hackathon project with a small, mostly AI-agent engineering force. This file is for humans; agents start at [AGENTS.md](AGENTS.md).

## Setup

Follow the quickstart in [README.md](README.md) or the full [Getting Started](docs/GETTING_STARTED.md) guide. You need Python 3.10+, Node.js `^22.22.2 || ^24.15.0 || >=26` and Git. No API key is required: the default `rules_only` mode is offline and free.

## Before you change anything

1. Work in your own Git worktree, never in a shared checkout that another agent may be using. See [the Worktree Playbook](docs/WORKTREE_PLAYBOOK.md) and [Parallel Development](docs/engineering/PARALLEL_DEVELOPMENT.md).
2. Know what you own. An assignment states the paths you may change and the paths you must avoid.
3. Read [AGENTS.md](AGENTS.md) for the product invariants and the prohibited operations. They apply to humans too.

## Making a change

- Keep it small, inside your scope, and reversible.
- Match the surrounding code and docs.
- Do not hand-edit generated contracts (`contracts/schemas/`); regenerate them from the backend.
- Do not edit frozen evaluation data, the private held-out corpus, or another workstream's records.

## Checks

Run the checks that match the risk of your change. The risk-based matrix is in [docs/engineering/VERIFICATION.md](docs/engineering/VERIFICATION.md). The common ones:

```powershell
# Backend
cd backend
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .

# Frontend
cd frontend
npm run typecheck
npm test
npm run build
```

Never claim a check passed without running it. Report what you skipped.

## Commits

Use conventional commits (`fix(safety): ...`, `docs(w13): ...`). Stage your own files explicitly. Do not commit secrets, databases, `node_modules`, or another agent's work.

## Documentation

- Durable workstream records go in `docs/w<N>/`.
- Engineering-process guidance goes in `docs/engineering/`.
- Update the owning document instead of creating a near-duplicate.
- Mark superseded documents as superseded through the documentation map; never delete history.

## Handoff

If you stop mid-task, leave a handoff using [the handoff template](docs/engineering/templates/HANDOFF.md): branch, baseline, head, changed paths, verification evidence, unverified items, remaining work and blockers.

## Licensing and disclosure

Tempo is proprietary: all rights are reserved by the author, subject to OVO Hack 48 terms, with an explicit evaluation permission for organizers, Adaption Labs and judges. On 2026-12-19 the OVO Hack 48 organizer confirmed that the repository has no additional licensing requirement; that does not change the ownership decision. Do not adopt an open-source license, change repository visibility or alter ownership without Adam's explicit authorization. Third-party dependency licenses and the judge evaluation permission must be preserved. Details: [docs/DISCLOSURES.md](docs/DISCLOSURES.md).
