# W5 - Backend API, Persistence & Application Integration

Status: implemented in the `wp/w5-api` worktree on top of W0 checkpoint `1503d4d`.
Owner: W5. Contract authority remains W0 (`backend/app/domain/**`, `backend/app/api/contracts.py`,
`backend/app/store/schema.sql`).

## What exists

| Area | Location |
|---|---|
| FastAPI app factory and entry point | `backend/app/main.py` |
| Runtime settings / env validation | `backend/app/settings.py` |
| Routes | `backend/app/api/routes/` |
| Dependency injection | `backend/app/api/deps.py` |
| Error envelope, middleware | `backend/app/api/errors.py`, `backend/app/api/middleware.py` |
| SQLite lifecycle, migrations | `backend/app/store/database.py`, `backend/app/store/migrations/` |
| Repository layer | `backend/app/store/repository.py` |
| Engine orchestration, workflow | `backend/app/services/workflow.py` |
| Rules-only engine double (clearly labelled) | `backend/app/services/double_engine.py` |
| Decision diff construction | `backend/app/services/diff.py` |
| Fixture / scenario seeding | `backend/app/services/seeding.py` |
| Seed and demo CLIs | `backend/scripts/seed_db.py`, `backend/scripts/demo.py` |
| OpenAPI export | `backend/scripts/export_openapi.py`, `docs/w5/openapi.json` |
| Tests | `backend/tests/api/` |

## Quick start (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"

# core W0 fixtures into backend/adi.db (idempotent)
python scripts\seed_db.py

# run the API + interactive docs
python -m uvicorn app.main:app --reload --port 8000
# http://127.0.0.1:8000/docs
```

No Docker, external database, model key or paid service is required. In this
build the engine is the deterministic W5 rules-only double and the model
provider is the deterministic mock; every decision says so
(`engine_mode=rules_only`, `degraded_reasons=[...]`).

## Demo workflow

```powershell
# a dedicated database that is safe to reset
python scripts\seed_db.py --db demo.db --demo
python scripts\demo.py --db demo.db analyze --deal-id deal_001
python scripts\demo.py --db demo.db replay --deal-id deal_001 `
  --occurred-at "2026-12-19T10:00:00-05:00" --kind email_inbound `
  --source email:jordan@solara.example --actor brand `
  --text "We can pay $6,500 total if exclusivity drops to 30 days."
python scripts\demo.py --db demo.db feedback --decision-id <id> `
  --verdict reject --reason too_aggressive --note "Prefer a softer ask."
python scripts\demo.py --db demo.db show --deal-id deal_001
python scripts\demo.py --db demo.db reset --yes   # only a marked demo DB
```

`reset` refuses any database that was not explicitly marked as demo data by the
demo tooling.

## API

15 OpenAPI paths, documented in `docs/w5/openapi.json` and served at `/docs`.
See `docs/w5/FRONTEND_INTEGRATION.md` for the endpoint inventory, examples,
headers, empty states and error codes.

## Persistence

W0's canonical schema (16 tables, `schema_version = 1`, foreign keys on) is
applied unchanged. W5 adds three additive tables in
`backend/app/store/migrations/001_w5_runtime.sql`:

- `state_revisions` - immutable `DealState` snapshots with revision numbers,
  hashes, trigger and linked event/decision.
- `decision_diffs` - persisted `DecisionDiff` provenance between two decisions.
- `idempotency_keys` - replay protection for event and feedback mutations.

The migration is checksum-tracked in `schema_meta` and is idempotent. A database
with an unsupported `schema_version` is refused, never destructively migrated.
All statements are parameterized, every connection enables foreign keys, and
multi-record mutations run inside `BEGIN IMMEDIATE` transactions with rollback.

## Verification

```powershell
cd backend
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\ruff check app\services app\store\repository.py app\store\database.py `
  app\settings.py app\canonical.py app\main.py app\api\deps.py app\api\errors.py `
  app\api\middleware.py app\api\routes scripts\seed_db.py scripts\demo.py `
  scripts\export_openapi.py tests\api
```

Results at the W5 checkpoint: 108 backend tests pass (39 W0 + 69 W5);
W5-owned paths pass Ruff. Pre-existing W0 lint findings are outside W5's
ownership and are reported for W0/W8.

## Known boundaries

- No authentication: the approved product is a local, single-user demonstration.
- No real outbound action: approvals are recorded as `approved_simulated`; nothing
  is emailed, messaged or signed.
- Intelligence and ranking come from W1/W2 once integrated; the current engine is
  a deterministic double, not adaptive intelligence.
- Adaption is unavailable in this checkout (W7-owned module lives in its own
  worktree); provider selection degrades to the mock with a disclosure.
- Evaluation results are internal only and can never be labelled OVO Arena scores.

Full details: `docs/w5/WORKSTREAM_INTEGRATION.md`,
`docs/w5/SECURITY_AND_LIMITATIONS.md`.

## Ownership note

`docs/workstreams.json` lists W5's core paths (`app/main.py`, `app/api/routes/**`,
`app/store/repository.py`, migrations, seed script, API tests). This assignment
also makes W5 responsible for application service orchestration and API
configuration, implemented in `backend/app/services/**`,
`backend/app/settings.py` and `backend/app/canonical.py`. No W0-owned file was
modified.

## AI assistance and reuse

Implemented by the OpenCode coding agent (SubQ Savant 1.4 Free) as the W5
implementation partner, coordinated by the founder. No external code snippets or
templates were imported; dependencies are generic open-source libraries already
declared in `backend/pyproject.toml`. All data is synthetic and fictional.

