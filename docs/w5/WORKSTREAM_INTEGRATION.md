# W5 Workstream Integration Guide

How W1, W2, W3, W4, W6 and W7 connect to the W5 backend. W5 owns orchestration and
persistence only; it never re-implements another workstream's intelligence.

## 0. Integration points at a glance

| Workstream | W5 connection point | Classification |
|---|---|---|
| W1 context/diagnosis | `DealIntelligenceEngine` protocol, `ADI_ENGINE_FACTORY`, `DatabaseReader` | Interface-ready, tested with doubles; real W1 not merged |
| W2 actions/ranking/adaptation | `rank`/`record_feedback` outputs, `PreferenceSnapshot`, `DecisionDiff` persistence | Interface-ready, tested with doubles; real W2 not merged |
| W3 synthetic data | `ScenarioSpec` JSON loader (`bundle_from_scenario`, `--scenario-dir`) | Interface-ready, tested with W0 scenario fixtures; W3 corpus not merged |
| W4 evaluation | `eval_runs` table, `GET /api/eval/summary` | Implemented endpoint; no W4 results available |
| W6 frontend | Documented HTTP contracts, `latest_decision_id`, headers, CORS | Implemented and verified against W6's documented calls |
| W7 Adaption | `LLMClient` protocol, provider selection | Interface-ready; blocked externally (credentials/401) |

W5 validates every engine output against the W0 contracts and evidence grounding
before persistence. Invalid output becomes `502 invalid_engine_output`, never a
stored decision.

## 1. W1 - context reconstruction and diagnosis

- **Contract:** `app.interfaces.engine.DealIntelligenceEngine`
  (`reconstruct_state`, `diagnose`, `propose_actions`, `validate_candidates`,
  `rank`, `decide`, `record_feedback`, `reevaluate`).
- **Data access:** W5's `app.services.reader.DatabaseReader` gives an engine
  read-only access to deals, events, preferences and the latest decision without
  owning SQL. It opens one short-lived connection per call.
- **Wiring:** either inject at app creation

  ```python
  from app.main import create_app
  from app.services.engine import EngineRuntime

  app = create_app(
      settings,
      engine_runtime=EngineRuntime(
          engine=my_w1_engine,
          name="w1-pipeline",
          available=True,
          mock_mode=False,
          degraded_reasons=[],
      ),
  )
  ```

  or configure `ADI_ENGINE=external` and
  `ADI_ENGINE_FACTORY=package.module:factory`. The factory may accept any of the
  keyword arguments `llm`, `reader` and `settings`; W5 inspects its signature.
- **Persistence W1 gets for free:** state revisions (`state_revisions`), the
  claim/dependency/commitment projection, decision history and diffs.
- **Contract gaps to coordinate with W0/W1:**
  - `reevaluate(deal_id, new_event)` returns only a `DecisionDiff`, so W5 cannot
    persist the new `Decision` it produced. W5 orchestration therefore persists
    decisions produced by `decide(...)` and builds diffs from contract-visible
    outputs. A future protocol revision could return `(Decision, DecisionDiff)`.
  - The engine protocol has no state input for `decide`; a preference-only
    re-rank has to reconstruct the state again. This is correct but does extra
    work.
- **Current state:** W1's own worktree has context code but no merged engine.
  W5 uses `RulesOnlyEngineDouble`, clearly labelled `rules_only` with a degraded
  reason. It is a test double, not W1 intelligence.

## 2. W2 - constraints, ranking and adaptation

- **Contracts consumed:** `ActionCandidate`, `ConstraintCheck`, `RankingResult`,
  `ObjectiveWeights`, `PreferenceSnapshot`, `DecisionDiff`, `DecisionFeedback`.
- **Invariants W5 preserves:** hard-blocked candidates are never recommended
  (asserted in `tests/api/test_integration_readiness.py`); weights must sum to 1;
  preference updates stay bounded; `relationship_risk` keeps higher-is-safer
  polarity and is never inverted by the API.
- **Persistence:** `record_feedback` returns a snapshot; W5 stores it in
  `preference_snapshots` plus the `preferences` projection, and the next decision
  in the same transaction as the feedback. Diffs record
  `state_hash_before/after`, `weights_version_before/after` and `change_kind`.
- **Attribution rule:** `change_kind` is `factual` when the state changed,
  `preference` only when the weights version changed and facts did not, `mixed`
  when both, `noop` otherwise. W5 never claims preference learning when no
  preference update happened.
- **Current state:** W2 is not merged into this worktree. W5's double implements
  a bounded, explained update for testing; it is not W2's final algorithm.

## 3. W3 - synthetic scenarios

- `python scripts/seed_db.py --scenario-dir <dir>` accepts files containing a
  W0 `ScenarioSpec`. `bundle_from_scenario` turns the *rendered* events into a
  `DealBundle`.
- Only human-visible fields are used: parties, event text/time/kind/actor.
  Hidden blockers, ground-truth facts and acceptable-action sets are discarded,
  so evaluation answers cannot leak into deal context.
- The loader imports no W3 code; the file format is the contract.
- Tested with `contracts/fixtures/scenario_spec_usage_rights.json`. W3's final
  corpus is not merged into this worktree.

## 4. W4 - evaluation

- `GET /api/eval/summary` returns `EvalSummaryResponse` from the newest
  `eval_runs.report_json`, or `{"report": null}` with
  `x-adi-eval-source: unavailable`.
- `EvalReport.is_internal` is always true by contract. The API never labels a
  report as OVO Arena performance and never reads W4's held-out corpus.
- `python scripts/seed_db.py --include-eval` loads only the explicitly
  illustrative W0 fixture (`eval_report_example.json`), whose metric notes say
  it is not a benchmark result.
- Current state: endpoint implemented; no W4 results exist yet.

## 5. W6 - frontend

- Full guide: `docs/w5/FRONTEND_INTEGRATION.md`.
- W6's `frontend/src/api/httpSource.ts` calls nine endpoints; all are present
  (asserted by `test_w6_endpoint_inventory`).
- `DealDetailResponse.latest_decision_id` removes the need for W6's
  `sessionStorage` decision cache. Decisions are read with
  `GET /api/decisions/{id}`; a read never creates a decision.
- `X-ADI-Decision-Stale` (`true`/`false`/`unknown`) tells the UI when new
  evidence exists without forcing a recompute.
- Types should be generated from `docs/w5/openapi.json`; W5 deliberately does
  not hand-maintain TypeScript types.

## 6. W7 - Adaption provider

- **Contract:** `app.interfaces.llm.LLMClient` (`available`, `provider`,
  `complete`).
- **Selection:** `ADI_LLM_PROVIDER=adaption` tries
  `app.providers.adaption:build_adaption_client`. If the module is missing, the
  client is unavailable, or initialization fails, W5 falls back to the
  deterministic mock and discloses it through `GET /api/meta` and decision
  `degraded_reasons`.
- **Secret handling:** W5 only checks whether `ADAPTION_API_KEY` is present. It
  never reads, stores, logs or returns the value. Configuration endpoints and
  error payloads contain no secrets.
- **Cost discipline:** W5 makes no live inference calls in tests or demos.
  `use_llm` is passed through to the engine; the mock provider ignores it.
- **Current state:** W7's `adaption.py` exists only in the W7 worktree; live
  authentication was blocked by HTTP 401. Integration is interface-ready but
  blocked externally.

## 7. Read-only cross-workstream inspection

During W5 implementation, W1/W3/W6/W7 worktree artifacts were inspected
read-only (context code, scenario generators, frontend `DataSource`, Adaption
provider) to align interfaces. No file outside `.worktrees/w5-api` was modified,
moved or staged.
