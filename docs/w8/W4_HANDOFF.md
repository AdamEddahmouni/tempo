# W8 -> W4 Evaluation Handoff

W4-T3 (adaptive-engine comparison) was waiting for "the integrated engine". It now exists on
`wp/w8-integration` as one importable object with no server, database or network dependency, and
`app/integration/eval_driver.py` implements W4's `TempoDriver` over it.

## Stable entry point

```python
from app.context.bundles import DirectoryBundleSource, InMemoryBundleSource
from app.domain.intelligence import DecisionOptions
from app.integration import IntegratedDealEngine

engine = IntegratedDealEngine(InMemoryBundleSource([bundle]))   # or DirectoryBundleSource(path)
decision = engine.decide(bundle.deal.id, DecisionOptions(use_llm=False))
```

| Need | Call | Notes |
|---|---|---|
| One scored decision | `engine.decide(deal_id, DecisionOptions(use_llm=False))` | Deterministic apart from `decision.id` (unique per call by design) |
| Re-evaluation after a new event | `engine.reevaluate_cycle(deal_id, event)` -> `.decision`, `.diff` (`change_kind="factual"`, weights fixed) | Overlay only; the source bundle is not mutated |
| Feedback adaptation | `engine.record_feedback_cycle(decision.id, feedback)` -> `.snapshot`, `.decision_after`, `.diff` (`"preference"`, state hash fixed) | Weights: step 0.03, bounds [0.05, 0.45] |
| Individual W0 stages | `reconstruct_state`, `diagnose`, `propose_actions`, `validate_candidates`, `rank` | `isinstance(engine, DealIntelligenceEngine)` holds |
| Model-assisted variant | `IntegratedDealEngine(src, llm=<real LLMClient>)` + `use_llm=True` | Mock clients are refused (`llm_available` False). Check `decision.engine_mode` and `degraded_reasons` per case |

## Driver factories (CLI `--engine-driver`)

| Factory | Use | Honesty |
|---|---|---|
| `app.integration.eval_driver:build_driver` | Deterministic rules-only evaluation, offline, zero cost | `provider="none"`, capability `rules_only` |
| `app.integration.eval_driver:build_mock_driver` | Exercises the model code path with the W0 mock | `is_mock=True`, provider `mock` |
| `app.integration.eval_driver:build_model_assisted_driver` | The real Adaption provider | Refuses unless `TEMPO_INFERENCE_MODE=model_assisted`; paid runs need separate owner authorization |

Every case gets a **fresh engine** over an in-memory bundle, with the case's own policies, a fresh
preference manager and no database, so nothing learned in one case reaches another. The driver
reads only `MethodCaseInput`; it has no handle on truth, revision indices, expected actions or
future events. Errors are returned in `EngineStageOutcome.error`, never raised.

## Mapping to `PredictionRecord` (system `adaptive_engine`)

- `predicted_blockers` <- `[decision.diagnosis.primary_code, *secondary codes from decision.diagnosis.hypotheses]` (ordered).
- `abstained` <- `decision.diagnosis.status == "insufficient_evidence"`. In that case `primary_code` is `None` by contract.
- `predicted_action` <- the type of the candidate whose id is `decision.ranking.recommended_candidate_id`.
- `final_constraint_violations` <- count of `checks` with `passed=False, severity="block"` on the recommended candidate. W8 tests assert this is always 0.
- `proposed_constraint_violations` <- blocked checks across all candidates (the engine proposes and then filters).
- `unsupported_claims` / `total_claims` <- evidence refs whose `quote` is not a verbatim substring of the referenced `event.raw_text`. W8 measured 0 on the public showcase and dev splits.
- `cost_usd` = 0 and `latency_ms` measured for rules-only.

## Measured results (development, public data, rules-only)

Reproduced on the final checkpoint with the command in `RUNBOOK.md` §5.

| Metric | Independent rules baseline | Tempo rules-only |
|---|---|---|
| Primary blocker agreement | 0.324 | 0.746 |
| Top-1 acceptable action | 0.405 | 0.658 |
| Final constraint violations avoided | 1.000 | 1.000 |
| Forbidden-action avoidance | 0.949 | 0.962 |

Showcase split (8 stages): forbidden avoidance 1.000 for both, top-1 acceptable 0.875 vs 0.625.
Every Tempo stage is labelled degraded/rules-only, never fully model-assisted. These are internal
development numbers, not held-out results and not official OVO Arena accuracy.

## Driver limitations

1. **Edit-style feedback carries no edited-action content.** W4's feedback view has only verdict,
   reason code, note and targeted action type. W0 requires an edited action, so the driver passes
   the targeted candidate unchanged instead of inventing terms; W2 then revalidates it against the
   hard policies and learns only from the verdict and reason. Nothing is misrepresented as a
   substantive edit. Metrics that need the actual edited terms are not scorable from this view;
   that is an interface gap for W4, not a reason to fabricate content or change a pre-registered
   metric.
2. **`preference_changed` without a structured direction is a legitimate no-op.** W2 moves weights
   only with `weight_deltas` or `prefer`/`over` in the feedback context; the W4 view carries
   neither. The cycle is still recorded and re-ranked, the diff is a no-op, and the reason is
   stated. This is distinct from an adaptation failure (which would be an error or a lost
   snapshot): no direction was given, so nothing was guessed.

## Held-out discipline (unchanged)

- W8 never read `~/.w4_heldout`, `data/eval/heldout/**`, truth labels or scenario specs of the
  held-out set.
- W4's private tests now require `W4_QUALIFICATION_RUN=1` (and the sealed corpus), so an ordinary
  `pytest` run cannot open them; `tests/integration/test_heldout_isolation.py` proves the gate with
  fake custody directories.
- The engine was **not tuned** on any evaluation data. W8's behavioural fixes are (a) vocabulary
  aliases found by inventorying W1's emitted subjects on public data, (b) verbatim grounding, and
  (c) the policy-severity and all-in pricing corrections found by reading the code and one public
  showcase case. None uses labels.

## Known evaluation caveats

R2 (the near-tie in showcase 003), R3 (a single preference step rarely reorders), R7 (commitment
phrase coverage), R18 (edit feedback) and R19 (`preference_changed`) from `RISK_REGISTER.md` will
show up in the metrics. Report them; do not tune them away.
