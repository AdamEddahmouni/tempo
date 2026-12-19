# W7 Adaption Integration Plan

> **Phase 3 update:** integrated model-assisted qualification against the real W8 engine is planned in [INTEGRATED_QUALIFICATION_PLAN.md](INTEGRATED_QUALIFICATION_PLAN.md) (prepared, not executed). Section 3 below was updated to the measured Gemma defaults from Phase B.
>
> **Phase 4 update (2026-12-19):** Stage A live model-assisted qualification was executed and **failed** the mandatory degraded-rate gate (`1.000`, then `0.875` after fixing W8 eval-driver wiring at `2b847c0`, vs max `0.50`); 35 live calls cost $0.010448. Offline deterministic `tempo_rules` passed. Live calls stopped; B/C/D and Stage E not run. Recommended frozen configuration: deterministic `tempo_rules` (`rules_only`); model-assisted not qualified. Full results, disclosure, ledger and handoff instructions: [PHASE4_INTEGRATED_QUALIFICATION_REPORT.md](PHASE4_INTEGRATED_QUALIFICATION_REPORT.md).

**Workstream:** W7 | **Owns:** `backend/app/providers/adaption.py`, `backend/tests/providers/**`, `docs/ADAPTION.md`, `data/adaption/**`
**Status:** Proposed - no shared contract changes required
**Depends on:** W0 `LLMClient` interface (`backend/app/interfaces/llm.py`), `app/config.py`

---

## 1. Design principles

1. **Adaption is a provider, never a dependency.** The engine runs with `MockLLMClient` and deterministic fallbacks; Adaption adds model quality when configured and available.
2. **One interface.** `AdaptionClient` implements the existing `LLMClient` protocol (`available`, `provider`, `complete(LLMRequest) -> LLMResponse`). No engine, API, or UI code imports Adaption-specific types.
3. **Structured output is a client responsibility.** Adaption documents no JSON-schema response mode, so the adapter instructs, parses, validates against `LLMRequest.response_schema`, retries once with the validation error, then raises `LLMError` so the pipeline degrades to rules-only - exactly the guardrail already specified in the proposal.
4. **Every call is observable.** Token usage, reported USD cost, latency, model, role, and outcome are appended to a local usage ledger (`data/adaption/usage.jsonl`, git-ignored). No prompt text or credentials in the ledger.
5. **Synthetic data only.** No real creator/brand communications, personal data, or secrets are ever sent to Adaption. Fixtures use `.example` domains; evaluation content is generated.

---

## 2. Provider architecture

```
                 +----------------------------+
   engine  --->  |  LLMClient (protocol)      |
   (W1)          +-------------+--------------+
                               |  resolved by app.providers.factory
          +--------------------+--------------------+
          |                    |                    |
  MockLLMClient      AdaptionClient        OpenAICompatClient
  (offline, tests)   (sponsor API)         (any Responses-compatible host)
                           |
                    Responses API
                    POST /api/v1/responses
                    + optional hosted tools
```

Selection is configuration only (`LLM_PROVIDER=mock|adaption|openai_compat`), default `mock`. The factory never raises: an unconfigured or unhealthy provider returns a client whose `available` is `False` and whose `complete` raises `LLMError`, so callers take the deterministic path.

No `LLMClient` contract change is needed. The existing `LLMRequest` fields map as follows:

| Our contract | Adaption Responses API |
|---|---|
| `messages` (system/user/assistant) | `instructions` (system message folded in) + `input` list |
| `max_tokens` | `max_output_tokens` |
| `temperature` | `temperature` |
| `response_schema` | Not sent as a server parameter; embedded as a JSON-shape instruction and enforced client-side |
| `metadata` | `metadata` (string map) |
| `LLMResponse.usage` | `usage.input_tokens`, `usage.output_tokens`, `usage.cost` |
| `LLMResponse.parsed` | JSON extracted from `output_text` and validated |

---

## 3. Role-to-model mapping

All four roles go through the same adapter; the model per role is configuration.

| Role | Default model (measured 2026-12-18) | Rationale |
|---|---|---|
| `EXTRACT_CLAIMS` | `gemma-4-31b-it` | Valid output, and all evidence event IDs and quotes verified against the source events. |
| `DIAGNOSE` | `gemma-4-31b-it` | Only tested model whose top hypothesis matched the fixture blocker. |
| `PROPOSE_ACTIONS` | `gemma-4-31b-it` | Valid output with 3/3 library-valid action types. |
| `EXPLAIN` | `gemma-4-26b-a4b-it` | Cheapest model with valid explanation output. |

Rationale for a strong default: quality dominates the small price difference among the budget models; the integrated qualification cost per decision is estimated in `UPDATED_COST_ESTIMATE.md` and measured from the ledger. A cheaper matrix is an experiment (see `EXPERIMENT_PROPOSALS.md` E1b), not the default.

> **Measured defaults (Phase B/B2).** The table above is the final measured non-Qwen default: `gemma-4-31b-it` for extract/diagnose/propose and `gemma-4-26b-a4b-it` for explain. Qwen models are excluded from W7 work. `deepseek-v4.1-flash-1017` is a conditional Stage D diagnosis model only (valid at a 3,000-token output budget; see `INTEGRATED_MODEL_MATRIX.md`).

Config keys for the integrated qualification checkout (environment, never committed):

```
ADI_LLM_PROVIDER=adaption
TEMPO_INFERENCE_MODE=model_assisted   # explicit opt-in; rules_only is the default
ADAPTION_API_KEY=...                   # secret, read by name only
ADAPTION_BASE_URL=https://api.prod.adaptionlabs.ai/api/v1   # default already in config.py
ADAPTION_MODEL_EXTRACT=gemma-4-31b-it
ADAPTION_MODEL_DIAGNOSE=gemma-4-31b-it
ADAPTION_MODEL_PROPOSE=gemma-4-31b-it
ADAPTION_MODEL_EXPLAIN=gemma-4-26b-a4b-it
ADAPTION_TIMEOUT_S=45                  # qualification bound; preflight allows (0, 45]
ADAPTION_MAX_RETRIES=1                 # qualification bound; preflight allows [0, 2]
ADAPTION_USAGE_LEDGER=data/adaption/usage_integrated_qual.jsonl   # explicit absolute path; runtime artifact
```

---

## 4. Request handling

Implemented in `backend/app/providers/adaption.py` (W7-owned):

1. **Availability**: `available` is true only when the key env var is non-empty and a circuit breaker has not tripped.
2. **Transport**: `urllib.request` (stdlib) by default so no new runtime dependency is required; a callable transport may be injected for tests. `httpx` remains a dev-only dependency.
3. **Payload**: `model`, `instructions`, `input`, `max_output_tokens`, `temperature`, `metadata`. `stream=false`, `store=false` (privacy default).
4. **Timeout** per attempt (default 60s), bounded by our own deadline.
5. **Retries**: only on timeout, connection error, 429, 502, 503 - max 2 retries with exponential backoff plus jitter (0.5s, 1.5s base; jitter 0-0.3s). Never retry 400/401/422.
6. **Error mapping**: every failure becomes `LLMError` with a short code (`adaption_timeout`, `adaption_auth`, `adaption_rate_limited`, `adaption_upstream`, `adaption_invalid_json`, `adaption_schema_mismatch`). Messages never include the key or full prompt.
7. **Parsing**: extract the JSON object from `output_text` (tolerate a fenced block), validate with the role's schema check, one repair attempt appending the validator error to the conversation, then fail closed.
8. **Usage**: record `prompt_tokens`, `completion_tokens`, `cost_usd`, `latency_ms`, `model`, `provider="adaption"`, role, and outcome in the returned `LLMResponse` and the ledger.
9. **Circuit breaker**: after 3 consecutive transport failures, `available` becomes false for 60 seconds so the pipeline stops paying latency for a down provider.

---

## 5. Data policy (hard rules)

| Rule | Enforcement |
|---|---|
| No real brand/creator emails, names, contacts, contracts, or personal data | Only `data/eval/**` synthetic scenarios and `contracts/fixtures/**` (already PII-scanned) may be sent |
| No secrets or `.env` content in prompts | Ledger and logs exclude prompt text; secret scan in W8 |
| No storing responses server-side | `store=false` always |
| Record provenance of every dataset sent/received | `data/adaption/manifests/` per job (`dataset_id`, row counts, split, hash) |
| Downloaded datasets/models stay inside the repo-ignored data dir until vetted | `data/adaption/**` is git-ignored except manifests and notes |

---

## 6. Integration points by workstream

| Workstream | Integration | When |
|---|---|---|
| W1 engine | Calls only `LLMClient`; receives `LLMError` and degrades to rules-only. No change. | Already compatible |
| W3 data | Produces `ScenarioSpec` JSONL. W7 consumes it for Adaption dataset experiments; W3 keeps ownership of generation. | Phase C |
| W4 eval | Adds `ADAPTION_VARIANT` system runs through the same runner; captures cost/latency from `PredictionRecord`. | Phase E |
| W5 API | Exposes provider status (`/api/...` read-only) and selects provider from config; never surfaces the key. | Phase B |
| W6 UI | Intelligence lab displays Adaption variant results with an "internal evaluation" label and a cost column. | Phase E |
| W9 submission | Discloses Adaption use, models, and that Adaption evaluation scores are not OVO Arena scores. | Always |
| W10 demo | Shows the provider swap without changing the engine, and the fallback when the provider is unavailable. | Phase F |

---

## 7. Failure and fallback matrix

| Failure | Detection | Behavior |
|---|---|---|
| No API key | `available == False` | Mock/rules path; UI shows "Adaption not configured" |
| Auth rejected (401) | Error code | Trip circuit, mark unavailable, log once; no retry loop |
| Rate limited (429) | Error code | Bounded retries, then degrade |
| Upstream 502/503 | Error code | Bounded retries, then degrade |
| Timeout | Deadline | Abort request, degrade; job unaffected (jobs are separate) |
| Malformed JSON / schema mismatch | Validator | One repair retry, then degrade and mark the decision "rules-only" |
| Credit exhaustion | 400 plan/credit error | Mark unavailable, log, require Adam to authorize more credits (none will be purchased) |
| Provider outage mid-run | Consecutive failures | Circuit breaker; evaluation continues on other systems |

Degradation is visible: `Decision` output keeps its existing provenance and the evaluation records `error` on the `PredictionRecord` rather than silently substituting.

---

## 8. Asynchronous jobs

Dataset generation/adaptation and AutoScientist runs are poll-based jobs, not request/response calls. They are handled by the job registry described in `ASYNC_JOB_PLAN.md`, with: recorded job ID, experiment ID, status, start time, estimated duration and credits, expected outputs, cancellation command, and recovery poll. No agent session waits on a job; polling is a bounded step or a scheduled task.

---

## 9. Phased rollout

| Phase | Deliverable | Credits | Gate |
|---|---|---|---|
| A | Provider adapter + unit tests with injected transport; 1 live smoke response | ~1 | Key present |
| B | Baseline inference across the 4 roles on a handful of scenarios; cost/latency measured | 25-50 | Adapter validates JSON reliably |
| C | Dataset quality experiments on dev-side synthetic data | 100-250 | W3 dev corpus + W4 split custody |
| D | Conditional AutoScientist experiment | 0-300 | Baseline evidence + estimate + Adam approval |
| E | Independent qualification of variants | 25-100 | Frozen held-out set |
| F | Reserve for final eval/demo/variance | >= 400 held | - |

Details and formulas: `CREDIT_BUDGET.md`.

---

## 10. Acceptance criteria

1. `pytest backend/tests/providers` passes offline with no network and no key.
2. With no key, the full engine and API still work (mock path).
3. With a key, one decision cycle completes through Adaption and records usage in the ledger.
4. Every Adaption failure mode in section 7 is covered by a test.
5. No secret, real contact data, or prompt text appears in logs or the ledger.
6. No credits are spent without an estimate (where possible) and explicit authorization.
