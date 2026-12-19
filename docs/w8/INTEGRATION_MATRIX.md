# W8 Integration Matrix

Branch `wp/w8-integration`, based on W0 `1503d4d`. Every reported checkpoint was checked against its branch tip before merging. All matched.

| WS | Reported | Verified tip | Merged as | How | Runtime role in the integrated product |
|---|---|---|---|---|---|
| W0 | 1503d4d | 1503d4d | base | — | Contracts (schema v1), protocol `DealIntelligenceEngine`, `LLMClient`, fixtures |
| W3 | 1c803b0 | 1c803b0 | 8607057 | full merge | Public dev + showcase corpora (`data/eval/seeds/**`), generator, validators |
| W7 | 4b6030a | 4b6030a | 2869c50 | full merge | `AdaptionClient` behind `LLMClient`; gemma-4 defaults; ledger, circuit breaker |
| W1 | e34bb0f | e34bb0f | ae11f80 | full merge | Stages 0–2: verified state reconstruction, diagnosis or abstention |
| W2 | 597e459 | 597e459 | fff3592 | full merge | Stages 3–7: actions, policies, ranking, preference learning, diffs |
| W5 | ab70d12 | ab70d12 | 6a401a1 | full merge | FastAPI, SQLite, workflow, idempotency, staleness, seeding |
| W6 | fb9fd8a | fb9fd8a | fc89b9b | full merge | React desk: queue, deal, decision, lab; fixture and live sources |
| W4 | 4b0b3f8 | 4b0b3f8 | ab8f605, then bab950e | path-limited first, then full merge | Evaluation framework: records, datasets, stage planner, baselines, 57-entry metric suite, reports, CLI, `protocol_v1`; W8's `TempoDriver` connects it to the real engine |
| W9 | 476643c | 476643c | not merged | — | Not a runtime dependency |
| W8 | — | — | e9f554a… | W8 commits | Integrated engine, cross-workstream fixes, qualification suite, policy enforcement, evaluation driver, inference modes |

Merge order (justified): W0 → **W3** (data only, no code dependencies) → **W7** (provider; depends only on the W0 `LLMClient`) → **W1** (engine stages 0–2) → **W2** (needs W1's `DiagnosisResult` and state) → **W5** (orchestrates whatever engine is wired) → **W6** (consumes W5's API) → **W4** (evaluation code) → **W8 fixes**. No two branches touched the same file, so every merge was conflict-free. Each merge commit names its source SHA.

W4 first landed path-limited (manifest and docs only) because `backend/tests/eval/conftest.py` loaded the sealed corpus from `~/.w4_heldout/w4_v1` whenever that directory existed, so a routine `pytest` run could read held-out truth on the owner's machine. W8's isolation commit (`78ae1a0`) makes `require_sealed()` demand `W4_QUALIFICATION_RUN=1` as well, matching the runtime loader, and `tests/integration/test_heldout_isolation.py` proves the gate with fake custody directories. W4's full evaluation code was merged afterwards (`f30e58e`).

## Interface edges

| Edge | Contract | Status after W8 | Evidence |
|---|---|---|---|
| W1 → W2 | `DealState`, `DiagnosisResult` | **Reconciled.** Diagnosis is passed into validation, and the W1 fact vocabulary is now visible to W2 rules | `tests/integration/test_scenarios.py::test_d_*`, `af9f136` |
| W1+W2 → W0 protocol | `DealIntelligenceEngine` | **Conforms** (runtime-checkable `isinstance`, all stages) | `test_engine_contract.py::test_engine_satisfies_the_w0_protocol` |
| Engine → W5 | factory `ADI_ENGINE=integrated` (default) | **Wired.** W5's double remains as `ADI_ENGINE=double`, an explicit test/fallback engine | `app/services/engine.py`, `/api/meta` engine name |
| W5 ↔ persistence | 3 additive W5 tables | **Retained** (`state_revisions`, `decision_diffs`, `idempotency_keys`); integrity OK | `seed_db.py --info`: integrity_ok True |
| W7 → W1/W2 | `LLMClient` | **Gated.** The mock never counts as a real model; real-provider failure degrades the mode | `test_engine_contract.py::test_a_failing_real_provider_*` |
| W5 ↔ W6 | REST routes and payloads in `contracts/schemas` | **Verified live in the browser.** Three interop bugs fixed (threading, preferences 404, parameter display) | `VERIFICATION_REPORT.md` §H |
| W3 → everyone | showcase/dev bundles | **All quotes in all decisions verbatim** (showcase and dev) | `test_every_quote_in_every_*_decision_is_verbatim` |
| W4 ← engine | callable engine for runners | **Handed off.** `app/integration/eval_driver.py` implements W4's `TempoDriver` over the real engine | `docs/w8/W4_HANDOFF.md` |
| W8 → inference | `TEMPO_INFERENCE_MODE` | **One authoritative mode.** Rules-only default constructs no provider; model-assisted is explicit and requires the Adaption provider | `app/inference.py`, `tests/integration/test_inference_modes.py` |
| W2 ↔ persisted policies | W0 `Policy` rows | **Enforced.** `app/integration/policies.py` resolves rows into W2's context; hard rules can only tighten | `tests/integration/test_policy_enforcement.py`, `POLICY_COVERAGE.md` |
| W4 ← W8 driver | `TempoDriver` protocol | **Conforms.** One fresh engine per case, no database, errors returned not raised | `app/integration/eval_driver.py` |

Contract status: **schema version stays 1, and no contract was changed.** OpenAPI is semantically identical to `docs/w5/openapi.json`. The regenerated `contracts/schemas/*` and `frontend/src/api/contracts.gen.ts` have no content drift. W8 added only internal, additive hooks; they are listed in `INTERFACE_RECONCILIATION.md`.
