# Tempo W6-R1 -> W8 Integration & Compatibility Handoff

- **Worktree:** `.worktrees/w6-remediation`
- **Branch:** `wp/w6-remediation`
- **Base:** `wp/w5-remediation` @ `6ad6216901cfe91c85dcd4786b6114f488629f21`
- **Branding source:** `wp/w10-capture` @ `7176115` (`Tempo` — *"The right move, at the right time."*)
- **Owned paths:** `frontend/**` and generated `docs/w5/openapi.json` only (zero modifications to `backend/**`, `contracts/**`, `arena/**`, or other `docs/**`).

---

## 1. Compatibility Contract Summary (W6-R1 <-> W5-R1)

### Regenerated OpenAPI & TypeScript Contracts
- Exported `docs/w5/openapi.json` directly from W5-R1 (`python backend/scripts/export_openapi.py --out docs/w5/openapi.json`).
- Updated `frontend/scripts/gen-types.mjs` (`npm run gen:types`) to generate `frontend/src/api/contracts.gen.ts` from `docs/w5/openapi.json` (`components.schemas`) layered over `contracts/schemas/` for offline W0 bundle types (`DealBundle`, `ScenarioSpec`), leaving `contracts/schemas/**` untouched.
- Contract types and schema assertions (`frontend/tests/support/schema.ts`) now include:
  - `FeedbackRequest.creator_consent_confirmed?: boolean`
  - `FeedbackRequest.preference_direction?: PreferenceDirection | null` (`prefer`, `over`, `weight_deltas`, `step`)
  - `FeedbackRequest.scope?: PreferenceScope | null` and `scope_id?: string | null`
  - `FeedbackRequest.valid_to?: string | null`
  - `Decision.status?: 'proposed' | 'approved' | 'edited' | 'rejected' | 'superseded'`
  - `FeedbackResponse.next_decision?: Decision | null` and `diff?: DecisionDiff | null`

### Endpoint & Header Usage in `httpSource`
- **`GET /api/meta`**: Cached per client instance to inspect `provider.available` and `provider.mock_mode`. When running under `TEMPO_INFERENCE_MODE=rules_only` (`mock_mode === true` or `available === false`), `POST /api/deals/{dealId}/decisions` automatically sends `{ "use_llm": false }` so rules-only demonstrations do not trigger spurious LLM fallback warnings.
- **`GET /api/deals?view=attention`**: Renders the Operations queue in **1 HTTP request** from `DealSummary` rows; only the currently selected deal's preview detail (`GET /api/deals/{dealId}` + `GET /api/deals/{dealId}/timeline`) is hydrated and cached per revision, eliminating the prior `1 + 3N` request fan-out (`AUD-018`).
- **`GET /api/deals/{dealId}`**: Coalesces concurrent callers (`useDeal` + `useDecision`) into one in-flight fetch and reads `X-ADI-Decision-Stale: true` to surface policy-change and state-change staleness in `StaleNotice` before disposition submission.
- **`POST /api/decisions/{decisionId}/feedback`**:
  - Transmits `creator_consent_confirmed: boolean` on `approve` and `edit` verdicts (`AUD-003`).
  - Frames `edit` and alternative-option `choose` submissions as **proposals pending authoritative server-side validation**, allowing commercial term proposals (`base_fee_cents`, `usage_compensation_cents`, `exclusivity_days`, `perpetual`) to be validated against hard policies by the W5-R1 server (`AUD-003`).
  - Transmits explicit `preference_direction` (`{ prefer, over, step }`) for `preference_changed` and explicit `scope` + `scope_id` (`deal` default, `creator`, `brand`, `manager`) for weight-moving rejections (`AUD-005`).
  - Handles terminal dispositions returning `next_decision: null` and `diff: null` without generating duplicate decisions or triggering automatic reanalysis.
- **`GET /api/preferences?deal_id=...&creator_id=...&brand_id=...`**: Scoped preference snapshot resolution in Intelligence Lab (`LabPage`) so deal/creator/brand-scoped preference updates do not bleed across unrelated deals.

### Structured Error Codes Handled
`ApprovalBar` and `httpSource` parse W5-R1's `{ error: { code, message, details } }` envelope and render dedicated recovery UI for:
- `422 creator_consent_required` — Highlights the creator consent checkbox and explains why explicit confirmation is required.
- `422 policy_violation` — Lists each violated hard policy from `details.violations` using humanized W2 policy titles (`src/lib/labels.ts`) and server reasons.
- `409 decision_stale` — Distinguishes `policy_changed`, `state_changed`, and `superseded_by_newer_decision`, providing a one-click **Refresh recommendation** action.
- `409 decision_already_finalized` — Reports the authoritative terminal status (`approved`, `edited`, `rejected`, `superseded`) with a **View finalized state** action.
- `422 invalid_preference_scope` — Displays scope mismatch guidance.
- `unreachable` / `5xx` — Preserves navigation and header context with a non-destructive **Try again** recovery card.

---

## 2. Live API Demonstration & Port / CORS Requirements for W8

1. **Predictable Port (`5173`)**:
   - `frontend/vite.config.ts` sets `strictPort: true` on both `server` and `preview` (`port: 5173`). Vite will fail fast rather than silently drifting to `5174+` (which would violate backend CORS when calling `VITE_API_BASE` directly).
2. **Recommended Launch Command**:
   - Backend (from `backend/`):
     ```powershell
     $env:TEMPO_INFERENCE_MODE = "rules_only"
     $env:ADI_DB_PATH = "$PWD\demo.db"
     python scripts/w8_showcase.py seed --db demo.db
     python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
     ```
   - Frontend (from `frontend/`):
     ```powershell
     npm run dev:live
     ```
   - Custom backend port override (if port `8000` is occupied on a demo machine):
     ```powershell
     $env:VITE_API_PROXY_TARGET = "http://127.0.0.1:8765"
     npm run dev:live
     ```
3. **CORS Requirements**:
   - Using Vite's `/api` proxy (`VITE_API_BASE=/api`, the default) avoids cross-origin browser preflights altogether.
   - If `VITE_API_BASE` is pointed directly at `http://127.0.0.1:8000/api`, ensure `ADI_CORS_ORIGINS` includes `http://localhost:5173` and `http://127.0.0.1:5173` (W5's default) and ensure `X-ADI-Decision-Stale` is listed in `expose_headers` if cross-origin header inspection is needed (under the default `/api` proxy, `X-ADI-Decision-Stale` is forwarded directly on same-origin responses).

---

## 3. Merge Notes for W8

- `wp/w6-remediation` is branched directly from `wp/w5-remediation` (`6ad6216901cfe91c85dcd4786b6114f488629f21`) and modifies **only** `frontend/**` and `docs/w5/openapi.json`.
- Incorporated `Tempo` branding and tagline (`"The right move, at the right time."`) from `wp/w10-capture` @ `7176115` via `frontend/src/brand.ts` and `frontend/src/app/Header.tsx` without touching non-frontend files.
- Verified with `TEMPO_INFERENCE_MODE=rules_only` (`$0.00` paid inference) and public W3 showcase data only (`w8_showcase.py seed`).

---

## 4. Remaining Non-Frontend Observations

- **Engine prose identifiers (`backend`-owned):** `decision.explanation.summary` generated by `IntegratedDealEngine` in `rules_only` mode embeds raw category tokens in narrative sentences (for example `"Diagnosis: terms exclusivity..."`). All frontend-owned badges, headings, policy checks, claim predicates, diff codes, and rules-only banners are humanized in `frontend/src/lib/labels.ts`; polishing the backend summary sentence template itself belongs to W1/W2/W5 if desired.
- **Cross-origin `expose_headers` (optional W5 polish):** When running through Vite's `/api` proxy (`npm run dev:live`), `X-ADI-Decision-Stale` is readable by `httpSource` out of the box. If a future deployment serves the static `dist/` bundle on a separate origin without a reverse proxy, W5's `CORSMiddleware` would need `expose_headers=["X-ADI-Decision-Stale"]` for proactive header-based staleness banners (authoritative `409 decision_stale` handling on `POST /feedback` works regardless of CORS header exposure).
