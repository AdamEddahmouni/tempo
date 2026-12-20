# Knowledge and Context

How project knowledge is organized, where each kind lives, and the minimum an agent should read for a given role.

## 1. Knowledge categories

| # | Category | Examples | Home | Stability |
|---|---|---|---|---|
| 1 | Stable engineering principles | Invariants, authority, protocol | `AGENTS.md`, `docs/engineering/**` | Durable |
| 2 | Current project status | Release candidate, open holds, gates | `docs/PROJECT_STATE.md` | Volatile |
| 3 | Architecture and contracts | Domain models, API shapes, schemas | `contracts/README.md`, `docs/W0_FOUNDATION.md`, code | Slow |
| 4 | Active workstreams | Branch, owner, state, base/head | `docs/workstreams.json`, per-workstream records | Volatile |
| 5 | Historical decisions | Why a design changed | `docs/engineering/DECISIONS.md`, workstream reports | Frozen |
| 6 | Experimental results | Live qualification, held-out runs, Adaption pilot | `docs/EVALUATION.md`, `docs/w4/`, `docs/w7/` | Frozen evidence |
| 7 | Release evidence | Candidate, provenance, verification | `docs/w8/**`, `docs/PROJECT_STATE.md` | Frozen per release |
| 8 | Private/restricted | Held-out corpus, hidden labels, credentials | W4 custody / owner only | Never shared |

Rule: one fact, one home. If a fact appears in two documents, one is a copy that will go stale; link instead of copying.

## 2. Current versus historical

- **Current** documents say so explicitly, with a date and an owner.
- **Historical** reports are evidence of what happened; they are never updated to look current.
- **Superseded** documents stay in place, but are marked through the documentation map in [`../README.md`](../README.md) or their workstream's index. Do not delete or rename history.
- **Experimental** results are labeled as such and never presented as release facts.

When in doubt: `docs/PROJECT_STATE.md` is the current release state; a W-report is history; the integration worktree's records are the freshest workstream state.

## 3. Role context map

`python tools/engineering/tempo_ops.py context --role <role>` prints this for a role, including file existence checks. The short version:

| Role | Always read | Then, only if relevant | Avoid |
|---|---|---|---|
| General engineer | `AGENTS.md`, assignment, `docs/engineering/README.md` | `PROJECT_STATE.md` for current gates | Full W0–W15 history |
| Frontend | Above + `frontend/README.md`, `VERIFICATION.md` frontend row | `docs/NAMING_CONVENTIONS.md`, design docs | Evaluation/training records |
| Backend | Above + `backend/pyproject.toml`, `contracts/README.md` | `docs/W0_FOUNDATION.md`, API notes in `docs/w5/` | Frontend design docs |
| Domain intelligence | Above + `contracts/README.md`, `docs/PRODUCT_LANGUAGE.md` | `docs/w3/` taxonomies, `docs/EVALUATION.md` methodology | Held-out material |
| AI provider | Above + `docs/ADAPTION.md`, `backend/app/inference.py` | `docs/w7/` qualification, cost records | Held-out corpus |
| Evaluation | Above + `docs/EVALUATION.md`, `docs/w4/` protocol docs | `PROJECT_STATE.md` gates | Any attempt to read held-out answers |
| Reviewer | Above + `VERIFICATION.md` §9, review checklist | The author's handoff and diff | Editing the reviewed work |
| Integration | Above + `PARALLEL_DEVELOPMENT.md`, `RELEASE_AND_RECOVERY.md` | W8 reports, workstream records | Other worktrees' unmerged edits |
| Release | Above + `docs/w8/` latest report, `PROJECT_STATE.md` | Submission docs | Experimental branches |
| Documentation | Above + `docs/README.md`, `NAMING_CONVENTIONS.md` | The specific workstream being reconciled | Unrelated evaluation data |
| Product researcher | `README.md`, `PROPOSAL.md`, `PRODUCT_LANGUAGE.md` | Customer/competition research | Private benchmarks |
| Media/demo | `README.md`, `docs/w8/W10_DEMO_HANDOFF.md` | Frontend verification captures | Held-out data |
| Compliance | `docs/SUBMISSION.md`, `docs/DISCLOSURES.md`, `PROJECT_STATE.md` | `docs/w9/` | Credentials |

## 4. Progressive disclosure

1. Root `AGENTS.md`: stable principles and routing (short).
2. `docs/engineering/`: one document per concern.
3. SOPs and templates: loaded when doing that workflow.
4. Workstream records: loaded when working that stream.
5. Code and tests: the ground truth for behavior.

Keep the root file lean. Every line in it costs every agent tokens on every task.

## 5. Preserving decisions and lessons

Record in [`DECISIONS.md`](DECISIONS.md) (or the owning workstream's records):

- Important owner decisions, with date and evidence.
- Rejected alternatives and why.
- Reasons for technical choices.
- Known defects and architectural limitations.
- Experiment outcomes (including failures).
- Deferred work and unresolved questions.
- Integration requirements.

A decision entry has: ID, title, date, state, context, decision, consequences, supersedes/superseded-by, expiry or review trigger. Never rewrite an accepted decision; supersede it.

## 6. Documentation policy

- **Ownership:** every document has an owning workstream or role; unowned docs drift.
- **Freshness:** current-state docs carry a date and are updated by their owner, not by every agent.
- **Lifecycle:** draft → current → superseded → historical. Nothing is deleted.
- **Naming:** follow `docs/NAMING_CONVENTIONS.md`; workstream records use `docs/w<N>/`.
- **Size budget:** if a document needs more than one screen to answer one question, split it.
- **Validation:** links are checked by `tempo_ops.py docs-check`; stale metadata is flagged by `tempo_ops.py doctor`/`status`.
- **Public safety:** no secrets, personal contact data, private paths or held-out excerpts in tracked docs.
- **No diaries:** stable guidance must not accumulate volatile state. Put status in status documents.

## 7. Context budget heuristics

- Assignment + `AGENTS.md` + one role doc should be enough to start.
- Read a workstream report only when it is the evidence for your task.
- Prefer `grep`/targeted reads over whole large files.
- Stop reading when the next document cannot change your next action.
- If you had to read more than five documents to start, the routing is broken: propose a routing fix in your handoff.

## 8. Measuring context reduction

Estimated vs measured must be labeled. Practical measurements: number of documents required to start a role, lines/tokens of required reading, number of manual commands replaced by a verified utility. Record real counts when you measure them; never present an estimate as a measurement.
