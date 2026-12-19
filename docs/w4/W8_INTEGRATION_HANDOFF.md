# W8 Integration Handoff - Tempo Adaptive Engine in W4 Evaluation

Status: **interface ready, engine pending**. W4 does not implement a second Tempo engine.
This document is the exact contract W8 must satisfy so the integrated engine can be
scored under the same conditions as the baselines.

Code references:

- Driver protocol and adapter: `backend/app/eval/engine_adapter.py`
- Shared records: `backend/app/eval/records.py`
- Runner orchestration: `backend/app/eval/runners.py`
- Stage planning: `backend/app/eval/stages.py`
- CLI registration: `backend/app/eval/cli.py` (`--engine-driver module:factory`)

## 1. Callable interface

```python
class TempoDriver(Protocol):
    def descriptor(self) -> MethodDescriptor: ...
    def decide_case(self, case: MethodCaseInput) -> EngineCaseOutcome: ...
```

`MethodDescriptor` (W4 record):

```python
MethodDescriptor(
    name="tempo_adaptive",
    system="adaptive_engine",
    provider="<provider id>",
    model="<model id or None>",
    prompt_version="<engine prompt version>",
    is_mock=False,
    capabilities=["..."],
)
```

The factory named on the CLI (`module:factory`) must return a `TempoDriver`. Example:

```powershell
cd backend
python -m app.eval.cli run --dataset dev --methods tempo_adaptive `
  --engine-driver my_package.eval_driver:build_driver
```

## 2. Input requirements

`MethodCaseInput` is one case with an ordered stage list:

```python
MethodCaseInput(case_id="scn_...", stages=[StageInput, ...])
```

Each `StageInput` contains exactly what every other method receives:

- `case_id`, `split`, `stage` (`initial`, `revision`, `feedback`);
- `deal_bundle`: the W0 `DealBundle` with events **already sliced** for the stage
  (cycle 1 of a revision case contains only pre-revision events);
- `policies`: the W0 `Policy` list;
- `preference_state`: current weights and version, or `None`;
- `feedback`: the W0 `ScenarioFeedbackEvent` view at the feedback stage only.

The driver must not expect ground truth, expected actions, the revision index, template
family, seed or any post-revision event in cycle 1. None is present.

## 3. Output requirements

Return one `EngineStageOutcome` per requested stage, in the same order:

```python
EngineCaseOutcome(
    case_id=case.case_id,
    outcomes=[
        EngineStageOutcome(
            stage="initial",
            decision=Decision(...),
            diff=None,
            preference_snapshot=None,
            error=None,
            latency_ms=42,
            cost_usd=0.0,          # None if unreported
            retries=0,
            timed_out=False,
        ),
        ...
    ],
)
```

The adapter maps `Decision` into the shared prediction record:

- `diagnosis.status`, `diagnosis.primary_code`, hypothesis codes in ranked order;
- candidates and `ranking.ranked` order -> ranked action types;
- `ranking.recommended_candidate_id` -> recommended action;
- `decision.checks` -> proposed checks;
- checks for the recommended candidate -> final checks;
- hypothesis evidence + recommended candidate evidence + explanation highlights -> claims;
- `engine_mode` / `degraded_reasons` -> degraded flag.

These checks are *engine-reported*. Since protocol v2, the constraint metrics are
computed independently by W4 from the proposed candidates and the case policies, and the
engine-reported values are kept as legacy metrics. See
[`PROTOCOL_V2.md`](PROTOCOL_V2.md).

`DecisionDiff` fills factual adaptation: `change_kind`, fact changes, blocker changes,
state hashes. `PreferenceSnapshot` fills post-feedback weights/version.

## 4. Error handling

- Ordinary provider/engine failures must be returned as `EngineStageOutcome(error=...)`,
  not raised. The adapter turns a missing decision into an error prediction.
- A missing stage outcome becomes `engine_missing_stage_output` and stays in the
  denominator.
- A timeout is recorded by the runner (`--timeout`, default 30 s per case) as a
  timed-out abstention; the run continues.
- Unknown or malformed engine output must degrade to an error prediction, never crash
  the run.

## 5. Engine mode representation

Use the W0 `EngineMode` enum:

- `full`: all intelligence stages ran;
- `partial`: some stage degraded;
- `rules_only`: deterministic path only.

When the mode is not `full`, `Decision.degraded_reasons` must be non-empty (W0
validator enforces it). The report exposes `reliability.no_degraded_mode`.

## 6. Provider injection and model configuration

- The driver owns provider construction. W4 never builds a live provider.
- Inject the W0 `LLMClient` implementation (W7's Adaption adapter, a mock, or any
  provider) into the engine; do not import a provider inside W4.
- Record the provider, model and prompt version in `descriptor()`; they become report
  provenance.
- Offline development must work with the deterministic mock and no API key.
- Do not use Qwen models in this project.

## 7. Adaptation sequence handling

The driver receives all stages of a case in one call, so it is responsible for the
sequence:

1. **Factual revision**: run cycle 1 on `stages[0]`, then cycle 2 with all events
   (`stages[1]`). Keep preference weights fixed. Return a `DecisionDiff` with
   `change_kind=factual` (or `noop` for an immaterial event).
2. **Preference feedback**: run cycle 1, then apply the delivered feedback and re-rank
   the same facts. Return a `PreferenceSnapshot` with a new version and keep the state
   hash unchanged. `change_kind` should be `preference` (or `noop` for diagnostic
   feedback that must not move weights).
3. **No-op**: do not flip blocker or action stance. Return `change_kind=noop`.

W4 grades the sequence with `adaptation.factual.*` and `adaptation.preference.*`
(see `docs/w4/METRICS.md`). Arbitrary ranking changes do not count.

## 8. Decision, evidence and diff access

The adapter reads only W0 contract fields:

- `Decision.diagnosis`, `.candidates`, `.checks`, `.ranking`, `.explanation`,
  `.engine_mode`, `.degraded_reasons`, `.state_hash`, `.weights_version`;
- `DecisionDiff.fact_changes`, `.blocker_changes`, `.ranking_changes`, `.change_kind`,
  `.state_hash_before/after`, `.weights_version_before/after`;
- `PreferenceSnapshot.weights`, `.version`, `.updates`.

Every `EvidenceRef` quote must be an exact substring of the referenced event text.
Exact-quote integrity is a primary evidence metric; the engine is responsible for
verifying quotes before emitting them.

## 9. Required reproducibility metadata

`descriptor()` must report:

- provider id, model id (or `None` for a pure rules path), prompt/engine version;
- `is_mock=True` if any model call is a mock;
- capabilities that distinguish LLM-backed from deterministic stages.

The report records the dataset hash, engine commit (supplied to the report), evaluation
code commit, seed, bootstrap samples, timeout, repeats and method configuration.

## 10. Known integration gaps to resolve in W8

These are reported, not fixed by W4 (other workstreams own the code):

1. **Policies do not reach W2 through W1's pipeline.**
   `backend/app/pipeline.py:176-178` (on `wp/w1-core-intelligence`) calls
   `stages.propose_actions(state, diagnosis)`, `validate_candidates(state, candidates)`
   and `rank(state, diagnosis, candidates, checks, ...)` without an
   `ActionContext`. W2's `ActionEngine` accepts an optional context and puts W0
   policies in `ActionContext.policies`
   (`backend/app/actions/context.py:287`, `.from_state(..., policies=...)`), but the
   pipeline never passes the per-case `Policy` list. A driver that only calls
   `DealIntelligencePipeline.decide()` therefore cannot enforce the case policies.
   Resolution options: call W1 reconstruct/diagnose and W2 `ActionEngine` directly with
   `ActionContext.from_state(state, policies=..., creator_boundaries=..., ...)`, or
   extend the pipeline (W1/W8-owned) to accept a context. Reproduction: construct a
   pipeline with an `ActionEngine` and a case whose policies block a candidate; the
   policy is absent from `decision.checks`.
2. **`docs/workstreams.json` describes W8 differently.** In this checkout W8 is
   "Independent security, quality and reliability verification"
   (`docs/workstreams.json`), while the Phase 2 assignment says W8 is doing system
   integration concurrently. W4 follows the assignment for this handoff but does not
   edit the W0-owned manifest. The coordinator should reconcile the manifest.
3. **W2's `ActionEngine` is not itself a `DealIntelligenceEngine`.** It exposes
   component methods (`build_cycle`, `record_feedback`, `reevaluate`) rather than the
   W0 protocol's `decide/reevaluate(deal_id, new_event)` shape. W8's driver should
   compose W1's pipeline with W2's engine, or call the components, and must not assume
   `ActionEngine` can be dropped in as the protocol implementation.

## 11. Acceptance for the integration checkpoint

The engine is ready for the W4 adapter when:

- `TempoDriver` is importable and returns `EngineCaseOutcome` for every stage;
- decisions validate as W0 `Decision`;
- every stage respects the sliced input (no future events in cycle 1);
- errors are returned, not raised;
- provider/model/prompt metadata is populated;
- the W4 tests pass with the real driver substituted for the fake one (same inputs,
  same metric code).
