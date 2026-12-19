# Getting Started

This guide sets up Tempo from a clean checkout, runs the demo against the real engine, and runs the test suites. No API key is needed. By default Tempo runs its rules-based analysis entirely offline at no cost.

Commands are shown for Windows PowerShell, where they were verified. The POSIX equivalents in §6 are direct translations that have not been run on Linux or macOS.

## 1. Prerequisites

- Python 3.10 or newer
- Node.js `^22.22.2`, `^24.15.0` or `>=26`, with npm 10 or newer
- Git

## 2. Install

```powershell
git clone https://github.com/AdamEddahmouni/tempo.git
cd tempo

# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
cd ..

# Frontend
cd frontend
npm ci
cd ..
```

`.[dev]` adds pytest, ruff, httpx and jsonschema to the runtime dependencies.

## 3. Run the demo

Use two terminals, both starting at the repository root.

**Terminal 1: seed the demo deals and start the API on port 8000**

```powershell
cd backend
$env:TEMPO_INFERENCE_MODE = "rules_only"
.\.venv\Scripts\python.exe scripts\w8_showcase.py seed --db demo.db
$env:ADI_DB_PATH = "backend/demo.db"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The seed script resolves `--db` from the current folder (`backend\demo.db`), while the API resolves `ADI_DB_PATH` from the repository root. That is why the two paths differ.

Check that it is up:

- `http://127.0.0.1:8000/api/health` returns `{"status":"ok"}`
- `http://127.0.0.1:8000/api/ready` confirms the database schema
- `http://127.0.0.1:8000/api/meta` reports the analysis mode and other runtime details

**Terminal 2: start the app on port 5173**

```powershell
cd frontend
npm run dev:live
```

Open `http://localhost:5173/`. The header shows **Live API** when the app is talking to the engine. **Demo data** means it is running on built-in sample data instead.

`dev:live` proxies `/api` to `http://127.0.0.1:8000`. If the API runs on another port, set `$env:VITE_API_PROXY_TARGET = "http://127.0.0.1:<port>"` first.

### Demo script helpers

Run these from `backend\`.

| Task | Command |
|---|---|
| Seed the six showcase deals | `.\.venv\Scripts\python.exe scripts\w8_showcase.py seed --db demo.db` |
| Show the held-back brand email | `.\.venv\Scripts\python.exe scripts\w8_showcase.py held` (takes no `--db`) |
| Post the held-back email and re-analyse | `.\.venv\Scripts\python.exe scripts\w8_showcase.py post-held --db demo.db --deal-id deal_show_003` |
| Inspect the database | `.\.venv\Scripts\python.exe scripts\seed_db.py --db demo.db --info` |
| Reset the demo database | `.\.venv\Scripts\python.exe scripts\seed_db.py --db demo.db --reset-demo --yes`, then seed again |

Seeding holds back one finance email on `deal_show_003` (Tessa Morales × Stridewell Apparel). Posting it later, from the script or from **Record message** in the Deal workspace, shows Tempo updating its recommendation based on new information.

## 4. Run the app without the backend

```powershell
cd frontend
npm run dev
```

This opens the app on built-in sample data. Nothing touches the engine. Use **Switch to Live API** in the header, or add `?source=http` to the URL, once the API is running.

## 5. Tests and checks

```powershell
# Backend: lint and tests
cd backend
$env:TEMPO_INFERENCE_MODE = "rules_only"
.\.venv\Scripts\ruff.exe check app tests scripts
.\.venv\Scripts\python.exe -m pytest -q
cd ..

# Frontend: typecheck, tests, production build
cd frontend
npm run typecheck
npm test
npm run build
cd ..
```

A small number of backend tests are skipped by design. They verify the sealed held-out dataset, which is not in the repository.

For evaluation commands, see [EVALUATION.md](EVALUATION.md). To export and validate the Arena artefact, see [../arena/README.md](../arena/README.md).

## 6. Linux and macOS (not separately verified)

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
TEMPO_INFERENCE_MODE=rules_only .venv/bin/python scripts/w8_showcase.py seed --db demo.db
TEMPO_INFERENCE_MODE=rules_only ADI_DB_PATH=backend/demo.db \
  .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
cd frontend
npm ci
npm run dev:live
```

## 7. Analysis modes

`TEMPO_INFERENCE_MODE` is the only switch that can enable a model provider. Setting an API key on its own never turns on paid inference.

| Value | What runs | Network and cost |
|---|---|---|
| `rules_only` (default) | Rules-based analysis: diagnosis, option generation, policy checks and ranking are all deterministic | None, $0 |
| `mock` | Exercises the model code paths with a deterministic mock, for tests | None, $0 |
| `model_assisted` | Adds model suggestions through the Adaption API (`ADI_LLM_PROVIDER=adaption`, `ADAPTION_API_KEY`). Unanchored claims are rejected. Timeouts, rate limits and schema errors fall back to the rules and are reported on the recommendation. | Live API calls, billed to the key holder |

`ADI_ENGINE` selects the engine behind the API. Leave it at the default, `integrated`.
