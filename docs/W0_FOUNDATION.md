# W0 Foundation

**Status:** Complete - foundation contracts, ownership map and public repository established; refinement 1 (W3/W6 P0 findings) applied.
**Repository:** https://github.com/AdamEddahmouni/adaptive-deal-intelligence (public)
**Branch:** `main` | **Remote:** `origin`
**Prepared:** 2026-12-18 ~20:15 ET
**Authority:** `docs/PROJECT_STATE.md` (decisions), `docs/workstreams.json` (machine-readable workstreams).

---

## 1. Shared contracts and locations

| Contract area | Source of truth | Generated / examples |
|---|---|---|
| Shared primitives | `backend/app/domain/base.py` | - |
| Living context (creator, brand, deal, event, claim, dependency, commitment, state) | `backend/app/domain/context.py` | `contracts/schemas/`, `contracts/fixtures/deal_*.json` |
| Decision layer (diagnosis, candidate, constraint, score, ranking, decision, feedback, preference, diff, policy) | `backend/app/domain/intelligence.py` | `contracts/schemas/`, `contracts/fixtures/decision_*.json` |
| Evaluation (scenario, manifest, prediction, metric, report) | `backend/app/domain/eval.py` | `contracts/schemas/`, `contracts/fixtures/scenario_*.json` |
| HTTP payloads | `backend/app/api/contracts.py` | `contracts/schemas/*_request/response.json` |
| Engine interface | `backend/app/interfaces/engine.py` | - |
| Model-provider interface | `backend/app/interfaces/llm.py` | `backend/app/providers/mock.py` |
| Persistence | `backend/app/store/schema.sql` | - |

Regenerate JSON Schemas from `backend/`:

```powershell
python scripts/export_schemas.py
```

Full registry and versioning rules: `contracts/README.md`.

## 2. Core architectural decisions

1. **Stack:** Python 3.10 + FastAPI + Pydantic v2 + SQLite; React + Vite + TypeScript + Tailwind. Approved by the founder.
2. **Engine-first, API-first:** the engine imports without the API; the API is the documented contract; the UI is one consumer.
3. **Pydantic is the single source of truth.** JSON Schemas are generated, never hand-edited. Unknown fields are rejected so unannounced changes fail loudly.
4. **Relational + JSON, no graph database.** SQLite rows with JSON payloads cover flexible terms without infrastructure.
5. **Claim status is first-class:** verified, inferred, conflicting, unknown. Conflicts are preserved, not deleted.
6. **Fact-specific authority:** no universal source precedence. Contract governs obligations, creator governs their preferences, brand governs its own budget proposal. Authority is recorded per claim.
7. **Hybrid intelligence:** LLMs understand text and propose hypotheses inside a fixed taxonomy; deterministic code resolves, validates, scores and verifies evidence. Every model call can degrade to a deterministic path.
8. **Provider abstraction:** `LLMClient` supports Adaption, alternative providers and a deterministic mock. No hard dependency on a live model.
9. **Transparent adaptation:** bounded, scoped, explained weight updates from explicit feedback. Hard constraints are never overridden by learned preferences.
10. **Evaluation is independent and honest:** frozen held-out sets, template-family separation, ground truth by construction, internal-only labeling.
11. **Held-out custody is separate from development data:** W3 owns development data; W4 exclusively authors, freezes and guards the held-out corpus outside shared checkouts. Implementation agents never see held-out answers while optimizing.

## 3. File ownership boundaries

| Workstream | Owned paths (summary) |
|---|---|
| W0 | `contracts/**`, `backend/app/domain/**`, `backend/app/interfaces/**`, `backend/app/providers/mock.py`, `backend/app/config.py`, `backend/app/store/schema.sql`, foundation tests and docs |
| W1 | `backend/app/context/**`, `backend/app/diagnosis/**`, `backend/app/pipeline.py`, `backend/tests/engine/**` |
| W2 | `backend/app/actions/**`, `backend/tests/actions/**` |
| W3 | `backend/app/eval/generate.py`, `backend/app/eval/scenarios/**`, `data/eval/seeds/**` (development corpus only) |
| W4 | `backend/app/eval/runners.py`, `metrics.py`, `report.py`, `backend/tests/eval/**`, `docs/EVALUATION.md`, exclusive held-out corpus custody (private location) |
| W5 | `backend/app/main.py`, `backend/app/api/routes/**`, `backend/app/store/repository.py`, migrations, seed script, API tests |
| W6 | `frontend/**` |
| W7 | `backend/app/providers/adaption.py`, provider tests, `docs/ADAPTION.md`, `data/adaption/**` |
| W8 | `backend/tests/security/**`, `docs/QA.md` |
| W9 | `README.md`, `arena/**`, `docs/SUBMISSION.md`, `docs/DISCLOSURES.md`, `LICENSE` |
| W10 | `docs/BRANDING.md`, `docs/DEMO.md`, `docs/spotlight/**`, `frontend/public/brand/**` |

No workstream edits another's owned files without coordination. Contract changes go through W0-owned paths and are announced before dependents change.

## 4. Dependency graph

Task-level dependencies are in `docs/workstreams.json`. At a glance:

```mermaid
graph LR
  W0[W0 Contracts] --> W1[W1 Engine/State]
  W0 --> W2[W2 Constraints/Ranking]
  W0 --> W3[W3 Synthetic Data]
  W0 --> W5[W5 API/Persistence]
  W0 --> W6[W6 Frontend]
  W0 --> W7[W7 Adaption]
  W0 --> W8[W8 QA/Security]
  W0 --> W9[W9 Submission]
  W0 --> W10[W10 Demo/Brand]
  W2 -. "ranking interface" .-> W1
  W3 --> W4[W4 Evaluation]
  W1 --> W5
  W4 --> W6
  W1 --> W10
  W6 --> W10
  W5 --> W9
  W10 --> W9
```

Solid arrows are start dependencies; dotted arrows are interface-level dependencies that do not require the other workstream to finish.

## 5. Work packages ready for immediate assignment

| Workstream | First assignable tasks | Can start now because |
|---|---|---|
| W1 | W1-T1 ingestion/extraction, W1-T2 state reconstruction | Contracts and fixtures exist |
| W2 | W2-T1 policy engine, W2-T2 ranking | `ConstraintCheck`/`RankingResult` contracts exist; needs only `DealState` interface from W1 |
| W3 | W3-T1 generator skeleton | `ScenarioSpec`/`DatasetManifest` contracts exist |
| W4 | W4-T1 split custody and leakage policy | Independent of engine implementation |
| W5 | W5-T1 repositories, W5-T2 routes | DDL and API contracts exist; engine can be mocked |
| W6 | W6-T1 app shell and typed client | Schemas and fixtures exist; no backend required |
| W7 | W7-T1 Adaption adapter, W7-T2 MCP | `LLMClient` interface exists; key configured separately |
| W8 | W8-T1 threat model and scans | Repository is public and contracts exist |
| W9 | W9-T2 disclosure ledger | `docs/DISCLOSURES.md` exists |
| W10 | W10-T1 branding config, W10-T4 Spotlight plan | Independent of engine progress |

## 6. Branch and worktree strategy

- `main` is the integration branch; the W0 foundation is its first commit.
- One branch per package: `wp/<workstream>-<slug>` (example: `wp/w1-state-reconstruction`).
- Parallel agents use isolated worktrees under `.worktrees/` (git-ignored) so no two agents edit the same checkout:
  `git worktree add .worktrees/w1 -b wp/w1-state-reconstruction`
- Commits are atomic and honest: real timestamps, no history rewriting, no cherry-picked pre-event code.
- AI assistance is recorded in `docs/DISCLOSURES.md` and commit trailers where applicable.
- Merge protocol: rebase on `main`, run `python -m pytest` in `backend/`, request review for contract changes, then fast-forward or PR merge.
- Contract changes require: bumped `schema_version` if breaking, regenerated schemas, updated fixtures, and a note to dependent workstreams.
- Migration of existing untracked work and integration steps are documented in `docs/WORKTREE_PLAYBOOK.md`. Never move files while their owning agent may still be writing.

## 7. Commands

Current (verified):

```powershell
cd backend
python -m pytest
python scripts/export_schemas.py
```

Planned (owned by later workstreams, do not treat as available yet):

```powershell
# W5
uvicorn app.main:app --reload
# W6
cd frontend; npm install; npm run dev
```

## 8. Verification results

| Check | Result |
|---|---|
| Contract test suite | 51 passed (`python -m pytest`, backend) |
| JSON Schemas exported | 41 contracts + `index.json` |
| SQLite schema | Applies cleanly; 16 expected tables; foreign keys enabled; version 1 |
| Fixture validation | All 14 fixtures validate and round-trip |
| Evidence grounding | Every fixture evidence quote exists in its referenced event |
| Mock provider | Deterministic for all four LLM roles |
| Toolchain | Python 3.10.11, Pydantic 2.14.1, pytest 9.1.1, Node 22.23.5, npm 11.12.1, git 2.55.0 |
| Secret / PII scan | Clean at publication (no credentials; example emails use `.example` domains) |
| Repository contents | Only foundation sources, contracts, fixtures, schemas and docs; caches and local tool state ignored |

## 9. Remaining blockers

| Blocker | Impact | Owner / path forward |
|---|---|---|
| Starter kit and Arena inputs not available; schema unknown | Arena adapter cannot target the official format yet | W5 builds adapters behind one interface; W9 monitors the portal/Discord; do not invent outputs |
| `ADAPTION_API_KEY` not configured in this session | Live Adaption inference unavailable | W7; founder configures the key separately; mock keeps development unblocked |
| FastAPI not installed locally | API cannot run yet | W5 installs project dependencies |
| Frontend not scaffolded | UI cannot run yet | W6 |
| Final product name/branding deferred | UI copy may change | W10 centralizes branding; do not hardcode names |
| Rules page still marked draft | Eligibility/prize details may change | W9 re-checks before submission |

## 10. Recommended specialization criteria for available models

| Workstream | Best-suited capabilities |
|---|---|
| W1 | Strong multi-step reasoning, long-context reading, strict evidence discipline, Python |
| W2 | Numerical reasoning, optimization, skepticism about opaque scoring, Python |
| W3 | Creative data design plus adversarial thinking; must understand leakage |
| W4 | Statistical rigor and independence from the engine's implementer; prefers an agent that did not tune the engine |
| W5 | Backend engineering: FastAPI, SQLite, API contract fidelity |
| W6 | Frontend design taste plus React/TypeScript/Tailwind execution; can work from fixtures |
| W7 | Adaption documentation fluency, API integration, experimental cost discipline |
| W8 | Security review and adversarial testing mindset |
| W9 | Detail-oriented compliance, technical writing, submission logistics |
| W10 | Brand/visual design and short-form video storytelling |

Cross-cutting: assign held-out evaluation ground truth to an agent that is not optimizing the engine; use independent reviewers for security and for any claim that goes into the submission.

## 11. Handoff protocol

1. Read `docs/PROJECT_STATE.md`, this file and the relevant entry in `docs/workstreams.json`.
2. Create a branch/worktree with the documented pattern.
3. Touch only owned paths; raise a contract request for anything shared.
4. Run the backend tests before committing; add tests for new behavior.
5. Record real progress in the commit message; disclose AI assistance.
6. Report: branch, commit SHA, files changed, tests run, blockers, integration notes.

W0 foundation is the current baseline. W1-W10 work is allocated by the founder. Refinement 1 applied the W3/W6 P0 contract findings; compatibility notes are in `contracts/README.md` and decisions in `docs/PROJECT_STATE.md`.
