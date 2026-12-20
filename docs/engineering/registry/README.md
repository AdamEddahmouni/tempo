# Governance Registry

Machine-readable governance. Plain JSON, validated by the engineering tooling. No secrets, no private paths, no personal data.

| File | Purpose |
|---|---|
| [`ownership-map.json`](ownership-map.json) | Current operational authorities and path ownership. Supplements (does not replace) `docs/workstreams.json`. |
| [`owner-updates.json`](owner-updates.json) | Verbatim owner-relevant external confirmations, preserved as evidence. Append-only. |
| [`workstream-record.schema.json`](workstream-record.schema.json) | Shape of a per-workstream status record. |
| [`workstream-record.example.json`](workstream-record.example.json) | Filled example. |
| [`resource-manifest.schema.json`](resource-manifest.schema.json) | Optional declaration of local resources held by a workstream. |
| [`resource-manifest.example.json`](resource-manifest.example.json) | Illustrative resource manifest. |
| [`handoff-evidence.schema.json`](handoff-evidence.schema.json) | Structured evidence block accepted in a handoff (` ```handoff ` JSON). |
| [`handoff-evidence.example.json`](handoff-evidence.example.json) | Illustrative block - never paste unchanged into a real handoff. |
| [`owner-update.schema.json`](owner-update.schema.json) | Shape of an owner-update evidence entry. |

## Per-workstream records

Each workstream that wants machine-readable reporting owns exactly one file:

```text
docs/engineering/records/<workstream-id>.json
```

Rules:

- One file, one owner. Nobody else edits it.
- It is committed on the workstream's branch and becomes visible to the coordinator only when integrated. That is expected: worktrees are separate checkouts.
- The coordinator aggregates with:
  ```powershell
  python tools/engineering/tempo_ops.py status --records docs/engineering/records
  ```
- A record is a summary, not evidence. Evidence lives in the handoff and the test output.

## Ownership map

`ownership-map.json` lists current operational authorities (owner, integration, publication, evaluation custody, AI experiments, training corpus, engineering operations) with their repo-relative `owns` globs and `excludes`. `tempo_ops.py conflicts` reports overlaps between records marked `active`.

Historical workstream ownership (W0–W10 and later assignments) stays in `docs/workstreams.json`, which is owned outside this lane.

## Owner updates

External confirmations that affect owner decisions are quoted verbatim with source, speaker, timestamp and an interpretation. They are evidence, not a new decision: the owner's decision record (for example `D01` in `docs/PROJECT_STATE.md`) remains the authority. Never edit an entry - append a correction or a superseding entry.
