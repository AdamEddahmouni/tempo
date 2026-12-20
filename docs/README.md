# Tempo Documentation

Start with the [project README](../README.md) for what Tempo does and how to run it. This page maps everything else.

## 1. Using and running Tempo

| Document | What it covers |
|---|---|
| [GETTING_STARTED.md](GETTING_STARTED.md) | Install, seed the demo, run the API and the app, run the tests |
| [../frontend/README.md](../frontend/README.md) | Frontend commands, data sources and source layout |
| [../arena/README.md](../arena/README.md) | Exporting and validating the Arena artefact |

## 2. Product and design

| Document | What it covers |
|---|---|
| [PROPOSAL.md](PROPOSAL.md) | Problem framing and the original product thesis |
| [PRODUCT_LANGUAGE.md](PRODUCT_LANGUAGE.md) | Terminology, tone and required disclosures |
| [NAMING_CONVENTIONS.md](NAMING_CONVENTIONS.md) | File, folder and identifier naming rules, and protected identifiers |
| [../frontend/design/](../frontend/design/README.md) | Design research, concepts, experience spec and HTML previews |

## 3. Evaluation

| Document | What it covers |
|---|---|
| [EVALUATION.md](EVALUATION.md) | Methodology and results: public benchmark and blind held-out qualification |
| [w4/](w4/) | Evaluation protocol, metric definitions, baselines and held-out reports |
| [../data/eval/](../data/eval/) | Synthetic seed scenarios, frozen protocols and public manifests |

## 4. Adaption Labs integration

| Document | What it covers |
|---|---|
| [ADAPTION.md](ADAPTION.md) | Summary of the live model qualification, the Adaptive Data pilot and the fine-tuning decision |
| [w7/](w7/) | Integration plan, qualification logs, risk register, cost accounting and sanitised ledgers |
| [../data/adaption/](../data/adaption/README.md) | Budget log, job records and machine-readable qualification results |

## 5. Submission and disclosures

| Document | What it covers |
|---|---|
| [SUBMISSION.md](SUBMISSION.md) | Release and submission checklist |
| [DISCLOSURES.md](DISCLOSURES.md) | AI assistance, synthetic data, dependencies and licensing status |
| [w9/](w9/) | Devpost draft, portal fields and spotlight requirements |

## 6. Engineering records

Tempo was built in parallel workstreams (W0–W25), each in its own git worktree. Their reports are kept for traceability; historical reports are not rewritten. You do not need them to use or evaluate Tempo. Current engineering guidance starts at [`../AGENTS.md`](../AGENTS.md) and [`engineering/`](engineering/README.md).

| Folder or file | Workstream |
|---|---|
| [W0_FOUNDATION.md](W0_FOUNDATION.md), [WORKTREE_PLAYBOOK.md](WORKTREE_PLAYBOOK.md), [workstreams.json](workstreams.json) | W0: shared contracts, foundation and worktree process |
| [w3/](w3/) | W3: domain research, blocker and intervention taxonomies, synthetic data generation |
| [w4/](w4/) | W4: evaluation harness and held-out qualification |
| [w5/](w5/) | W5: API, frontend integration notes, security notes, `openapi.json` |
| [w6/](w6/) | W6: frontend remediation and visual-design handoffs and audit |
| [w7/](w7/) | W7: Adaption integration and qualification |
| [w8/](w8/) | W8: integration, release reports and runbook |
| [w9/](w9/) | W9: compliance and submission copy |
| [w11/](w11/) | W11: safety reconciliation and generalization recovery |
| [w12/](w12/) | W12: remediation |
| [w13/](w13/) | W13: product language, repository organisation and presentation |
| [w15/](w15/) | W15: GitHub publication record, safety audit and verification |
| [w16/](w16/) | W16: commercial viability panel |
| [w19/](w19/) | W19: intervention planner |
| [w25/](w25/) | W25: engineering operations review |
| [engineering/](engineering/README.md) | Engineering authority, workflow, verification, SOPs and templates |
| [PROJECT_STATE.md](PROJECT_STATE.md) | Cross-workstream release and commit provenance |

Audit identifiers (`AUD-001` … `AUD-022`) and owner decisions (`D01` … `D13`) are tracked in the W8 release reports and [SUBMISSION.md](SUBMISSION.md).

## 7. Repository map

```text
.
├── README.md            Product overview, quickstart, results, limitations
├── backend/             Python service and engine (FastAPI, SQLite)
│   ├── app/
│   │   ├── api/         REST routes, request and response models, error envelopes
│   │   ├── context/     Rebuilds deal state from messages; evidence and source authority
│   │   ├── intelligence/  Blocker diagnosis
│   │   ├── actions/     Option generation, policy checks, ranking, feedback
│   │   ├── integration/ Engine wiring, decision diffs, evaluation driver
│   │   ├── persistence/ SQLite schema and repositories
│   │   ├── eval/        Evaluation CLI, metrics, baselines
│   │   ├── arena/       Arena exporter and validator
│   │   ├── llm/, providers/  Model abstraction and the Adaption client
│   │   └── inference.py The single switch between rules-based and model-assisted analysis
│   ├── scripts/         Demo seeding, OpenAPI and schema export, evaluation helpers
│   └── tests/
├── frontend/            React app: Operations, Deal, Decision, Intelligence Lab
│   ├── src/  tests/
│   ├── design/          Design research and previews
│   └── verification/    Screenshots captured against the live API
├── contracts/           JSON Schemas shared by backend and frontend, plus fixtures
├── data/
│   ├── eval/            Synthetic scenarios, protocols, manifests (frozen)
│   └── adaption/        Adaption qualification records (frozen)
├── arena/               Arena answers and schema (public submission path)
├── docs/                This documentation
└── scripts/             Worktree helper
```

Paths marked *frozen* hold evaluation evidence and provenance hashes. Do not edit or rename them. See [NAMING_CONVENTIONS.md §4](NAMING_CONVENTIONS.md#4-protected-identifiers-never-rename).
