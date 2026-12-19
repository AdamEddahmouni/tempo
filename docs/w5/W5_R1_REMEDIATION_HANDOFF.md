# W5-R1 Backend Remediation Handoff

- **Workstream:** W5-R1 (Critical Backend Safety & Reliability Remediation)
- **Branch:** `wp/w5-remediation`
- **Worktree:** `.worktrees/w5-remediation`
- **Integrated Baseline SHA:** `48838242d2c13df495c45da60313ae00dcc7b936`
- **Mode / Cost:** Deterministic `TEMPO_INFERENCE_MODE=rules_only` ($0.00 paid API calls; zero private W4 held-out data; all external actions remain simulated; W0 `schema_version = 1` preserved)

---

## 1. Findings Fixed

### P0 — `AUD-001`: Hard-policy bypass on approval and edited actions
- **Root cause:** `Workflow.submit_feedback` never revalidated `APPROVE` or `EDIT` candidates against authoritative current state/diagnosis/active policies, and persisted `edited_simulated` actions even when `ConstraintSeverity.BLOCK` checks failed (including the `$950` acceptance vs `$3,800` rate floor on `deal_show_006`).
- **Fix:**
  - `Workflow.submit_feedback` now reconstructs current state, recomputes authoritative diagnosis, and runs server-side `validate_candidates(...)` on every `APPROVE` and `EDIT` target candidate before any preference update or DB write.
  - Client-supplied `approval_tier`, `requires_creator_consent`, `checks`, and override flags (`send_now`, `skip_approval`, `bypass_policy`, `override_policy`, `force_approve`, `status=executed`) are stripped/ignored and recomputed server-side.
  - Any `ConstraintSeverity.BLOCK` failure raises `ActionPolicyViolationError` (`HTTP 422`, `code="policy_violation"`) with structured failing check details, leaving preferences, decisions, actions, feedback, and state revisions untouched.
  - `RulesOnlyEngineDouble._checks_for_candidate` was tightened so `policy_no_external_send_unapproved` and `policy_rate_floor` also guard edited `ACCEPT_TERMS`, `COUNTER_OFFER`, and `PROPOSE_USAGE_TERMS` candidates under the test double.
  - All dispositions remain strictly simulated (`approved_simulated` / `edited_simulated` / `rejected`).

### P1 — `AUD-003`: Approval lifecycle, staleness, and creator-consent enforcement
- **Root cause:** `APPROVE` left the original decision in `status="proposed"` and generated a duplicate `proposed` `next_decision`, causing infinite approval loops; stale decisions and unconsented `requires_creator_consent=True` actions were accepted with `200 OK`.
- **Fix:**
  - `decisions.decision_json` remains byte-for-byte immutable after insert; only the `decisions.status` column transitions (`proposed` -> `approved` / `edited` / `rejected` / `superseded`). `Repository._decision_from_row` projects the authoritative `status` onto returned `Decision` models without altering `decision_json`.
  - Terminal `APPROVE` sets `status="approved"`, persists `approved_simulated`, and returns `next_decision=None`, `diff=None` (no duplicate proposed decision).
  - Creating a new decision supersedes prior `proposed` decisions on that deal (`status="superseded"`).
  - Re-submitting feedback against a finalized (`approved`/`edited`/`rejected`/`superseded`) decision returns `HTTP 409` (`code="decision_already_finalized"`), while preserving idempotent replay (`HTTP 200`, `X-ADI-Replayed: true`) for identical retries with the same `Idempotency-Key`.
  - Submitting `APPROVE` or `EDIT` on a decision whose `state_hash`, active policies, or latest decision changed returns `HTTP 409` (`code="decision_stale"`).
  - Server-side creator-consent gate: if the recomputed `requires_creator_consent` is `True`, `APPROVE` and `EDIT` require additive `creator_consent_confirmed: true`, otherwise failing atomically with `HTTP 422` (`code="creator_consent_required"`).

### P1 — `AUD-005`: Feedback transport for `preference_changed` and scoped preferences
- **Root cause:** `FeedbackRequest` (`extra="forbid"`) lacked directional context and scope fields, making `FeedbackReason.PREFERENCE_CHANGED` a 100% no-op over HTTP, while all applied UI feedback silently mutated global `manager_default`.
- **Fix:**
  - Added additive, backwards-compatible fields to `FeedbackRequest`: `scope`, `scope_id`, `preference_direction` (`prefer`/`over` or `weight_deltas` + optional `step`), and `valid_to`.
  - Authoritative scope resolution: `creator`, `brand`, and `deal` scopes resolve `scope_id` from the deal record and reject mismatched `scope_id` or `scope_id` without `scope` (`HTTP 422`, `code="invalid_preference_scope"`). Creator/brand/deal feedback never mutates `manager_default`.
  - Added `Repository.list_preference_snapshots()`, `DatabaseReader.list_preference_snapshots()`, and `ReaderDecisionStore.list_preference_snapshots()` so `IntegratedDealEngine._sync_preferences()` replays all scoped snapshots into their exact `(scope, scope_id)` on startup/restart without bleeding scoped overrides into `manager_default`.
  - Added optional query params `deal_id`, `creator_id`, `brand_id` to `GET /api/preferences` for reading effective scoped preferences.
  - **Workstream boundary:** W5 owns HTTP transport, scope validation, persistence, and restart rehydration; W1/W2 remediation owns preference-learning math and ranking semantics (`AUD-011`, `AUD-017`).

### P1 — `AUD-009`: Transaction atomicity, concurrency safety, and idempotency completion
- **Root cause:** Singleton `PreferenceManager` was mutated in memory before opening SQLite transactions (diverging permanently on rollback), lacked thread synchronization, and `Workflow.create_event` omitted `complete_idempotency()` when `reanalyze_on_event=False`.
- **Fix:**
  - Added `threading.RLock` to `PreferenceManager`, `IntegratedDealEngine`, and `EngineRuntime.mutation_lock` to serialize concurrent mutations.
  - Added `PreferenceManager.capture_state()` / `restore_state()` and `IntegratedDealEngine.capture_preference_state()` / `restore_preference_state()`. Any SQLite rollback or mid-cycle engine failure restores in-memory preference/cache state atomically so DB and memory never diverge.
  - Fixed `Workflow.create_event` to call `complete_idempotency()` on both `reanalyze_on_event=True` and `reanalyze_on_event=False` branches.
  - Verified `begin_idempotency()` claim status and serialized concurrent retries across events, decisions, and feedback to eliminate duplicate mutations.

### P2 — `AUD-012`: Request size limits for `Content-Length` and chunked/streamed bodies
- **Root cause:** `RequestContextMiddleware` only checked the `Content-Length` header, allowing chunked/streamed bodies to bypass `max_request_bytes`, and string fields lacked `max_length` constraints.
- **Fix:**
  - Rewrote `RequestContextMiddleware` as pure ASGI middleware that validates `Content-Length` (rejecting malformed, negative, or conflicting values with `HTTP 400`, `code="bad_request"`) and wraps the ASGI `receive` stream to count cumulative body bytes for chunked/streamed requests.
  - Oversized payloads short-circuit with `HTTP 413` (`code="payload_too_large"`) and `x-request-id` before invoking downstream routes or persisting anything.
  - Added `max_length` bounds to `CreateEventRequest.source` (512), `CreateEventRequest.raw_text` (65,536), and `FeedbackRequest.note` (4,000).

---

## 2. Proposed Additive Contract Changes (for W0 / W6 / W8)

All changes are strictly additive and backwards-compatible with W0 `schema_version = 1` and existing clients:

1. **`POST /api/decisions/{decision_id}/feedback` (`FeedbackRequest`)**
   - `creator_consent_confirmed: bool = False` — Explicit manager attestation required when the server-recomputed action has `requires_creator_consent == True`.
   - `scope: PreferenceScope | None = None` — Target preference scope (`manager`, `creator`, `brand`, `deal`, `agency`).
   - `scope_id: str | None = None` — Optional scope entity id; must match the deal's authoritative `creator_id` / `brand_id` / `deal_id` when supplied.
   - `preference_direction: PreferenceDirection | None = None` — Typed directional payload supporting either `{prefer: ObjectiveWeightKey, over: ObjectiveWeightKey, step?: float}` or `{weight_deltas: dict[ObjectiveWeightKey, float]}` (bounds validated by Pydantic).
   - `valid_to: datetime | None = None` — Optional timezone-aware expiration timestamp for scoped preferences.
2. **`GET /api/preferences`**
   - Optional query parameters: `deal_id`, `creator_id`, `brand_id` (returns effective preferences for that scope; default unchanged).
3. **Structured Error Codes (existing `ErrorEnvelope` shape `{code, message, details, request_id}`)**
   - `422 policy_violation` — Hard-blocked (`ConstraintSeverity.BLOCK`) action rejected on `approve` or `edit`.
   - `422 creator_consent_required` — Action requires creator consent and `creator_consent_confirmed` was not `true`.
   - `422 invalid_preference_scope` — Invalid/mismatched `scope` / `scope_id`.
   - `409 decision_stale` — Target decision is stale due to state, policy, or newer-decision change.
   - `409 decision_already_finalized` — Decision already reached a terminal status (`approved`, `edited`, `rejected`, `superseded`).
   - `400 bad_request` — Malformed, negative, or conflicting `Content-Length` header.
   - `413 payload_too_large` — Declared or streamed/chunked body exceeded `ADI_MAX_REQUEST_BYTES`.
4. **OpenAPI Refresh (W8 integration step)**
   - Regenerate `docs/w5/openapi.json` and `frontend/src/api/contracts.gen.ts` after integrating `wp/w5-remediation` with sibling remediation branches.

---

## 3. Required W6 Frontend Adjustments (Not Modified by W5)

W6-owned files under `frontend/` were intentionally left untouched. For W6/W8 integration:

1. **`frontend/src/features/decision/ApprovalBar.tsx` (lines 177–182):**
   - `ApprovalBar.tsx` already renders the required creator-consent acknowledgement checkbox (`consented` state at line 152, rendered at lines 272–283) and already disables re-approval when `decision.status !== 'proposed'` (lines 30–32, 54–59).
   - Include `creator_consent_confirmed: consented` in the `FeedbackRequest` payload constructed at lines 177–182 (after regenerating `contracts.gen.ts`).
2. **Scoped / Directional `preference_changed` UI (optional enhancement in `ApprovalBar.tsx`):**
   - When `reason === 'preference_changed'`, render controls for `preference_direction` (`prefer` / `over` objective keys) and optional `scope` (`deal` / `creator` / `brand` / `manager`) so managers can adjust preferences without altering global `manager_default` when creator-specific scope is desired.
3. **Verify `frontend/src/app/store.tsx`:**
   - Already handles `response.next_decision === null` on terminal approval by retaining the finalized decision and refreshing its `status="approved"` state.

---

## 4. Remaining Audit Findings Outside W5 Scope & Integration Dependencies

- **W1 / W2 Remediation:** `AUD-004`, `AUD-006`, `AUD-007`, `AUD-008`, `AUD-011`, `AUD-014`, `AUD-015`, `AUD-016`, `AUD-017` (state reconstruction, term resolution, multi-rival exclusivity, scoring/preference-learning math, corroboration sign/persistence).
- **W4 / W9 / W8 Docs & Eval:** `AUD-002`, `AUD-010`, `AUD-019`, `AUD-020`, `AUD-021`.
- **W6 Frontend Polish:** `AUD-018` plus the `ApprovalBar.tsx` `creator_consent_confirmed` wiring above.
- **W7 Provider:** `AUD-013` (not touched per W5-R1 scope).
- **Integration note for W8:** `wp/w5-remediation` touches `backend/app/actions/preferences.py` strictly to add `threading.RLock` (`_lock`) and `PreferenceManagerState` (`capture_state` / `restore_state`), and touches `backend/app/integration/engine.py` for locking, rollback capture/restore, scoped snapshot rehydration, and authoritative status lookup. Merge carefully with W2 preference-learning changes in `preferences.py` so `_lock` and `capture_state`/`restore_state` include any newly added internal fields (e.g., corroboration maps from `AUD-017`).

---

## 5. Verification Summary

- **Lint:** `ruff check backend/app backend/tests/api/test_w5_remediation.py backend/tests/api/test_workflow.py` — **0 errors** (`All checks passed!`).
- **New regression suite:** `pytest backend/tests/api/test_w5_remediation.py -v` — **18 passed** in 7.49s.
- **Full backend test suite:** `pytest backend/tests -q` (`TEMPO_INFERENCE_MODE=rules_only`) — **598 passed, 14 skipped, 0 failed** (50s).
- **Independent audit adversarial tests re-run against remediated code:**
  - `test_http_workflow_historical_immutability_and_confirmed_workflow_defects` -> defect assertions fail because finalized decision re-approval is rejected (`409`), hard-blocked `$950` edit is rejected (`422`), stale approve is rejected (`409`), and consent is enforced (`422`).
  - `test_request_size_limit_enforced_for_content_length_but_bypassed_by_chunked_transfer` -> defect assertion fails because chunked body returns `413 payload_too_large`.
  - `test_idempotency_replay_and_conflict_409` -> defect assertion fails because `reanalyze_on_event=False` replay returns `200 OK` with `X-ADI-Replayed: true`.
  - `test_out_of_transaction_preference_mutation_diverges_on_db_rollback` -> defect assertion fails because `PreferenceManager` is lock-protected (`threading.RLock`) and rollback restores in-memory state cleanly.
