# Tempo app

**Tempo**: *The right move, at the right time.*

The Tempo web app has four workspaces: Operations, Deal, Decision and Intelligence Lab. It is built with React 19, TypeScript, Vite 8 and Tailwind CSS 4. The product name and tagline live in `src/brand.ts`, and user-facing labels for API values live in `src/lib/labels.ts`.

Nothing is ever sent to a brand or a creator. Approving, editing and rejecting record a simulated decision, and the server checks every approval and edit against the hard policies and creator-consent rules.

## Run it

Requires Node `^22.22.2`, `^24.15.0` or `>=26`.

**Against the real engine.** Start the API first (see [Getting Started](../docs/GETTING_STARTED.md#3-run-the-demo)), then:

```powershell
cd frontend
npm ci
npm run dev:live
```

Open `http://localhost:5173/`. The header shows **Live API**. Vite uses a strict port (5173) so the origin always matches the API's default CORS settings. If the API is not on port 8000, set `$env:VITE_API_PROXY_TARGET = "http://127.0.0.1:<port>"` first.

**On built-in sample data.** No backend needed:

```powershell
cd frontend
npm run dev
```

The header shows **Demo data**. Use **Switch to Live API**, or add `?source=http` to the URL, to connect to a running API.

## Commands

| Command | Does |
|---|---|
| `npm run dev` | Dev server on port 5173, sample data |
| `npm run dev:live` | Dev server on port 5173, connected to the API through the `/api` proxy |
| `npm test` | Unit, contract and regression tests (Vitest) |
| `npm run typecheck` | TypeScript check |
| `npm run build` | Typecheck, then production bundle in `dist/` |
| `npm run preview` | Serve the production bundle on port 5173 |
| `npm run gen:types` | Regenerate `src/api/contracts.gen.ts` from `../docs/w5/openapi.json` and `../contracts/schemas` |

## Configuration

| Setting | Effect |
|---|---|
| `VITE_DATA_SOURCE=http` | Use the live API. `dev:live` sets this. |
| `?source=http` in the URL | Use the live API for this session |
| `VITE_API_PROXY_TARGET` | Where the dev proxy sends `/api` (default `http://127.0.0.1:8000`) |
| `VITE_API_BASE` | Call the API directly instead of through the proxy (default `/api`). Add the app's origin to `ADI_CORS_ORIGINS`. |
| `?demoState=error`, `empty` or `slow` | Simulate loading, empty and error states (sample data only) |

## Source layout

| Path | Contents |
|---|---|
| `src/api/` | `DataSource` interface, HTTP and sample-data adapters, generated contract types |
| `src/app/` | App shell, header, hash router, session store |
| `src/features/` | The four workspaces: `operations/`, `deal/`, `decision/`, `lab/` |
| `src/components/` | Shared UI: evidence quotes, status tags, dialog, loading, error and notice components |
| `src/lib/` | Labels, formatting, term comparison and ranking helpers |
| `src/fixtures/` | Sample data and its notes |
| `tests/` | Vitest suites |
| `design/` | Design research, concepts, experience spec and HTML previews |
| `verification/` | Screenshots captured against the live API |

Engineering handoffs for this app (W6-R1 remediation and W6-V2 visual design) are in [`docs/w6/`](../docs/w6/).
