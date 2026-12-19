# W5 Frontend Integration Guide (for W6)

Backend: W5 FastAPI application in `backend/`. Contract source of truth:
`backend/app/api/contracts.py`; live schema at `/openapi.json`. Generate TypeScript
types from the OpenAPI document (`docs/w5/openapi.json`) - do not hand-maintain a
divergent type file.

## 1. Base URL and development setup

| Item | Value |
|---|---|
| Default API base | `http://127.0.0.1:8000/api` |
| Vite dev origin | `http://localhost:5173` (also `127.0.0.1:5173`) |
| CORS | loopback origins by default, credentials disabled |
| OpenAPI / docs | `/openapi.json`, `/docs` |

```powershell
cd backend
. .\.venv\Scripts\Activate.ps1
python scripts\seed_db.py            # backend/adi.db
python -m uvicorn app.main:app --reload --port 8000
```

If the frontend runs on another origin, set
`$env:ADI_CORS_ORIGINS="http://localhost:5173,http://localhost:5174"` before
starting the API. Wildcard CORS is refused in production mode.

## 2. Endpoint inventory

| Method | Path | Success | Purpose |
|---|---|---|---|
| GET | `/api/health` | 200 | Liveness; does not touch the database |
| GET | `/api/ready` | 200 / 503 | Readiness; database reachable, schema v1, FKs on |
| GET | `/api/meta` | 200 | Capabilities, engine/provider mode, mock disclosure |
| GET | `/api/deals` | 200 | Operations queue; `view=attention\|all`, `stage`, `status`, `limit` (1-200), `offset` |
| GET | `/api/deals/{deal_id}` | 200 | Deal + creator + brand + current state + `latest_decision_id` |
| GET | `/api/deals/{deal_id}/timeline` | 200 | Event history + current claim projection |
| GET | `/api/deals/{deal_id}/state` | 200 | Latest reconstructed `DealState` (read-only) |
| GET | `/api/deals/{deal_id}/decisions` | 200 | Decision history, newest first |
| POST | `/api/deals/{deal_id}/decisions` | 200 | Run the decision cycle; body `{"use_llm": false, "weights_override": null}` |
| POST | `/api/deals/{deal_id}/events` | 201 new, 200 replay | Ingest a simulated event and re-analyze; optional `Idempotency-Key` |
| GET | `/api/decisions/{decision_id}` | 200 | Full decision card |
| GET | `/api/decisions/{decision_id}/diff` | 200 | Persisted diff against the predecessor |
| GET | `/api/decisions/{decision_id}/feedback` | 200 | Feedback recorded for that decision |
| POST | `/api/decisions/{decision_id}/feedback` | 200 | Manager verdict + reason + note; optional `Idempotency-Key` |
| GET | `/api/preferences` | 200 | Latest learned weights and updates |
| GET | `/api/policies` | 200 | Configured constraints |
| PUT | `/api/policies` | 200 | Upsert one `Policy` by id |
| GET | `/api/eval/summary` | 200 | Internal evaluation report or `null` |

All payloads are the W0 contracts; nothing here is a new domain model.

## 3. Response headers

| Header | Where | Meaning |
|---|---|---|
| `x-request-id` | every response | Correlation id; sent back if supplied |
| `x-total-count` | `GET /api/deals` | Total matches before `limit`/`offset` |
| `x-adi-latest-decision` | `GET /api/deals/{id}` | Decision id or `none` |
| `x-adi-decision-stale` | `GET /api/deals/{id}` | `true`, `false`, or `unknown` when a hash is missing |
| `x-adi-replayed` | event/feedback/decision POST | `true` when an idempotent replay returned the stored response |
| `x-adi-reanalysis` | event POST | `complete` or `disabled` |
| `x-adi-engine-mode` | decision/feedback POST | `full`, `rules_only` or `partial` |
| `x-adi-change-kind` | feedback POST | `factual`, `preference`, `mixed` or `noop` |
| `x-adi-eval-source` | eval summary | `internal` or `unavailable` |

## 4. Examples

Abbreviated but contract-valid examples use the fictional `deal_001` /
Solara Athletics / Maya Chen record.

### Queue

```http
GET /api/deals?view=attention
200 OK
x-total-count: 1
```

```json
{
  "deals": [
    {
      "id": "deal_001",
      "creator_name": "Maya Chen",
      "brand_name": "Solara Athletics",
      "stage": "negotiation",
      "status": "stalled",
      "value_cents": 400000,
      "attention_reason": "Terms usage rights",
      "primary_blocker": "terms_usage_rights",
      "next_action": "propose_usage_terms",
      "next_due_at": "2026-12-19T12:00:00-05:00",
      "changed_since_review": false,
      "urgency": 0.65,
      "confidence": 0.74
    }
  ],
  "generated_at": "2026-12-19T01:50:17Z"
}
```

`urgency` and `confidence` are heuristics, not calibrated probabilities.

### Deal detail (abbreviated)

```json
{
  "deal": {"id": "deal_001", "creator_id": "creator_maya", "brand_id": "brand_solara", "stage": "negotiation", "status": "stalled", "...": "..."},
  "creator": {"id": "creator_maya", "name": "Maya Chen", "...": "..."},
  "brand": {"id": "brand_solara", "name": "Solara Athletics", "...": "..."},
  "state": {"deal_id": "deal_001", "claims": ["..."], "conflicts": ["..."], "...": "..."},
  "latest_decision_id": "dec_demo_001"
}
```

Read `latest_decision_id`, then `GET /api/decisions/{id}`. Never POST just to read
the current decision.

### New event (re-analysis on)

```http
POST /api/deals/deal_001/events
Content-Type: application/json
Idempotency-Key: optional-stable-key
```

```json
{
  "occurred_at": "2026-12-19T09:00:00-05:00",
  "kind": "email_inbound",
  "source": "email:jordan@solara.example",
  "actor": "brand",
  "raw_text": "We can pay $6,500 total if exclusivity drops to 30 days.",
  "metadata": {}
}
```

```json
{
  "event": {"id": "evt_...", "deal_id": "deal_001", "...": "..."},
  "state": {"deal_id": "deal_001", "state_hash": "state_...", "...": "..."},
  "diff": {
    "deal_id": "deal_001",
    "previous_decision_id": "dec_...",
    "new_decision_id": "dec_...",
    "fact_changes": [{"field": "compensation.cents", "change_type": "value_changed", "before": "420000", "after": "650000", "evidence_ids": ["evt_003", "evt_..."]}],
    "blocker_changes": [],
    "ranking_changes": [],
    "summary": "Factual re-evaluation: 1 fact change(s) and 0 blocker change(s) after new deal evidence. Recommendation unchanged.",
    "state_hash_before": "state_...",
    "state_hash_after": "state_...",
    "weights_version_before": "weights_v2",
    "weights_version_after": "weights_v2",
    "change_kind": "factual"
  }
}
```

`diff` is `null` when no earlier decision exists. If re-analysis fails after the
event was stored, the API returns 503 with
`details.event_id` and `details.event_persisted = true`; the event is not lost.
Retry `POST /api/deals/{id}/decisions` or resubmit the same event (idempotent).

### Feedback

```json
{"verdict": "reject", "reason_code": "too_aggressive", "note": "Prefer a softer ask.", "edited_action": null}
```

```json
{
  "feedback": {"id": "fb_...", "decision_id": "dec_...", "verdict": "reject", "reason_code": "too_aggressive", "created_at": "...", "context": {"candidate_id": "act_counter_offer"}},
  "preferences": {"version": "weights_v3", "weights": {"...": "..."}, "updates": [{"key": "revenue_impact", "before": 0.23, "after": 0.26, "bounded": true, "explanation": "..."}], "updated_at": "..."},
  "next_decision": {"id": "dec_...", "...": "..."},
  "diff": {"change_kind": "preference", "state_hash_before": "state_x", "state_hash_after": "state_x", "weights_version_before": "weights_v2", "weights_version_after": "weights_v3", "...": "..."}
}
```

If new evidence arrived since the fed-back decision, the diff is honestly
`mixed` or `factual`, not forced to `preference`.

### Preferences / evaluation

```http
GET /api/preferences      -> 200 PreferenceResponse, or 404 preferences_not_found
GET /api/eval/summary     -> 200 {"report": null} with x-adi-eval-source: unavailable
```

## 5. Error payloads

Every error uses the W0 `ErrorResponse` envelope:

```json
{"code": "deal_not_found", "message": "Deal 'deal_missing' was not found.", "details": {"deal_id": "deal_missing"}}
```

| Code | HTTP | When |
|---|---|---|
| `validation_error` | 422 | Body/query violates the contract |
| `not_found` | 404 | Unknown route |
| `deal_not_found` | 404 | Unknown deal |
| `decision_not_found` | 404 | Unknown decision |
| `diff_not_found` | 404 | No stored diff for that decision |
| `preferences_not_found` | 404 | No learned preference snapshot yet |
| `idempotency_conflict` | 409 | Same key, different payload |
| `unsupported_state` | 409 | Conflicting stored state |
| `database_constraint` | 409 | Duplicate id / invalid reference |
| `invalid_engine_output` | 502 | Engine returned invalid or ungrounded output |
| `engine_unavailable` | 503 | Engine missing or crashed |
| `provider_unavailable` | 503 | Model provider timeout/unavailability |
| `payload_too_large` | 413 | Body exceeds `ADI_MAX_REQUEST_BYTES` |
| `database_error` | 500 | Operational DB failure (never a diagnosis) |

## 6. Loading, empty and error states

| Screen | Empty state | Notes |
|---|---|---|
| Operations | `deals: []` | "Nothing needs attention" + link to `view=all` |
| Deal | `latest_decision_id: null` | Show "Not analyzed yet" with a Run analysis button |
| Decision | no latest decision | Same as above; never auto-POST on page load |
| Diff | 404 `diff_not_found` | "No comparison available for this decision" |
| Feedback | `[]` | "No feedback recorded" |
| Preferences | 404 `preferences_not_found` | "Default weights; no learned preferences yet" |
| Evaluation | `report: null` | "Internal benchmark not available yet" - not an Arena score |
| Timeline claims | `claims: []` | Before the first analysis only events exist |

Use the `code` field for branching, not the message text. Show `x-request-id` in
an error detail view to help correlate logs.

## 7. Decision refresh behavior

1. `GET /api/deals/{id}` -> `latest_decision_id` is the newest persisted decision
   for the deal (null if none). It is read-only.
2. `GET /api/decisions/{latest_decision_id}` -> snapshot of that decision. Decisions
   are immutable; a newer one never overwrites an older one.
3. Staleness: `x-adi-decision-stale: true` (or comparing `state.state_hash` with
   `decision.state_hash`) means newer evidence exists. `unknown` means a hash is
   missing and staleness cannot be proven.
4. After `POST /decisions`, `POST /events` or `POST /feedback`, use the returned id
   (`decision.id`, `diff.new_decision_id`, `next_decision.id`) and refetch. No
   client-side decision cache is needed; W6's current `sessionStorage` workaround
   can be removed once it uses `latest_decision_id`.
5. Polling after a mutation is enough; there is no SSE/WebSocket stream.

## 8. Mock / degraded mode

- `GET /api/meta` reports `engine.mock_mode`, `provider.mock_mode` and
  `degraded_reasons`.
- In this build decisions are `engine_mode: "rules_only"` with non-empty
  `degraded_reasons`: label them "Rules-only (W1/W2 not integrated)", never
  "Adaptive engine".
- The provider is the deterministic mock: no external inference, no API key.
- If Adaption is requested but unavailable, the API still starts and discloses
  the fallback; it never pretends the hosted model ran.

## 9. Available capabilities

`GET /api/meta` -> `capabilities`: deal history, decision history, decision diff,
state revisions, feedback adaptation, evaluation summary, approval simulation.
`real_outbound_actions` and `authentication` are `false`: this is a local
single-user demonstration. Approvals are recorded as `approved_simulated`; no
message, email or contract is sent.

## 10. Remaining dependencies / gaps

| Gap | Owner | Frontend behavior |
|---|---|---|
| Real W1 diagnosis/state engine | W1 | Rules-only badge; do not claim adaptive intelligence |
| Real W2 ranking/adaptation | W2 | Preference updates currently come from the W5 double |
| W3 final scenario corpus | W3 | Loader accepts `ScenarioSpec` JSON already |
| W4 evaluation results | W4 | Render `report: null` honestly |
| W7 Adaption provider | W7 | Mock fallback until credentials/401 are resolved |
| No auth / multi-user | product decision | Local single-user only |
| No action-execution endpoint | W5 scope | Approval is feedback; no send |
| Pagination is header-only | W5 | Use `x-total-count` with `limit`/`offset` |
| No preference reset/undo | W2 | Do not offer it in the UI yet |
