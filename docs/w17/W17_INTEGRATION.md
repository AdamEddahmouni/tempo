# W17 - Integration Plan (W8) and Structural Coordination (W16)

No shared file is modified by this lane. Everything below is a proposal for W8,
which owns routes, shared contracts and integration.

## 1. Backend: proposed route

```
POST /api/deals/{deal_id}/simulations
```

Request (new W8-owned contract; fields mirror `SimulationChanges`):

```json
{
  "changes": {
    "brand_budget_cents": 1300000,
    "usage_duration_days": 90,
    "paid_usage": "removed",
    "exclusivity_duration_days": 20,
    "existing_partner_carveout": "Nike"
  },
  "decision_id": "dec_optional_defaults_to_latest"
}
```

Handler outline (W8 code, using this lane's public API):

1. Load the deal detail and reconstructed state through the existing reader.
2. Load the decision by id, or the latest one.
3. Build the exact `ActionContext` the live engine would use, including
   persisted policies and thresholds (today this logic lives in
   `IntegratedDealEngine._policy_context`; W8 would need a public builder or
   should pass the resolved context explicitly).
4. `snapshot = build_snapshot(state=state, diagnosis=decision.diagnosis,
   captured_at=now, context=context, candidates=decision.candidates,
   submitted_checks=decision.checks, source_decision_id=decision.id)`.
5. `result = simulate(snapshot, request.changes, evaluation_time=now)`.
6. Return `result` as JSON. Nothing is persisted.

Error mapping:

| Case | Status | Body/source |
|---|---|---|
| Unknown deal or decision | 404 | existing API envelope |
| Unsupported change field, negative value, bad enum | 422 | Pydantic validation from `SimulationChanges` |
| Preview made for another snapshot | 409 | `StalePreviewError` (only if a client echoes a fingerprint) |
| Engine/sandbox unavailable | 503 | explicit, never a silent "no result" |
| Deal state changed during simulation | 500 | `SimulationInvariantError` is a bug, not a user error |

Safety notes for the handler: never call `decide`, `record_feedback`,
`reevaluate` or any repository write; never attach the request's LLM settings
(the sandbox has no LLM); always run in `rules_only`.

## 2. Frontend: source adapter

Add one optional method to `DataSource` (optional so existing sources keep
compiling):

```ts
simulateDeal?(dealId: string, request: SimulationRequest): Promise<SimulationResultView>;
```

- `httpSource`: POSTs to the route above; maps the error envelope to
  `SourceError('simulation_failed', ...)`.
- `fixtureSource`: returns a recorded `SimulationResultView` and marks its
  provenance `contract-fixture`.
- Nothing else in the app changes until W8 registers a route and renders the
  component.

Wiring sketch (W8-owned page):

```tsx
<RescueSimulator
  detail={detail}
  decision={shown}
  events={events}
  stale={stale}
  provenance={source.notesFor(shown).provenance}
  simulate={(request) => source.simulateDeal!(detail.deal.id, request)}
/>
```

The component is intentionally not in `app/router.tsx`, not in the navigation,
and imports no global store. It renders at 375 px in one column and uses the
existing Tempo theme classes (`sheet`, `btn`, `tag`, `field`, `table`, `text-*`).

## 3. W16 structural coordination

No W16 file is imported here, and no W16 type is assumed beyond these
structural shapes. If W16 owns a scenario/snapshot producer or a what-if
surface, it can conform to them and the integration owner can wire both modules:

```ts
// What the simulator needs (all fields are already existing contracts or local types).
interface SimulationSnapshotInput {
  state: DealState;                       // contracts.gen
  diagnosis: DiagnosisResult;             // contracts.gen
  captured_at: string;                    // ISO-8601, timezone-aware
  candidates?: ActionCandidate[];         // contracts.gen
  submitted_checks?: ConstraintCheck[];    // contracts.gen
  source_decision_id?: string | null;
}

// What the simulator produces (local type, see frontend/src/features/rescue-simulator/types.ts).
interface SimulationResultView {
  mode: 'isolated_policy_replay' | 'commercial_preview';
  original_state_id: string;
  snapshot_fingerprint: string;
  conditions_affected: ConditionDelta[];
  conditions_unresolved: SimulationCondition[];
  engine_result: PolicyReplayView | null;
  guards: SimulationGuardsView;
  // ...
}
```

Backend equivalent: `app.rescue_simulation.SimulationSnapshot`,
`SimulationChanges` and `SimulationResult` are importable Pydantic/dataclass
types. Consumers should not import them until the integration is agreed; the
shapes are documented so the lanes do not invent conflicting field names.

## 4. Rollback

This lane changes nothing shared, so rollback is local: revert its publication
commits, or after integration revert the commit(s) that registered the
route/component. The lane's files have no runtime effect on their own. No
database migration, environment variable, global style or navigation entry
needs undoing.
