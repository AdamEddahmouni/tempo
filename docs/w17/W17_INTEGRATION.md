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
surface, it can conform to them and W8 can integrate both branches:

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

---

# Phase 2 addendum - W16 interoperability contract

W16 (`frontend/src/features/viability/**`, branch `wp/w16-viability`) was read
read-only. It owns a *viability assessment* over the evidenced record; W17 owns
a *hypothetical counterfactual* over a frozen snapshot. Neither owns the other.

## Shared commercial concepts (names must stay distinct)

| Concept | Origin | W17 field |
|---|---|---|
| Creator profile base rate | W16 derives from the record; W17 reads the same `ActionContext.creator_rate_floor_cents` | `creator_base_rate_cents` |
| Additional usage compensation | W16 rights options; W17 from claims or an explicit assumption | `additional_usage_compensation_cents` |
| Explicit creator package minimum | W16 `packageMinimum` (stated or derived) | `creator_package_minimum_cents` + `_basis` |
| Negotiated manager target | W16 context input | `manager_target_cents` |
| Current brand offer | W16 `brandOffer`; W17 `ActionContext.current_offer_cents` or the offer assumption | `brand_offer_cents` / `current_offer_cents` |
| Available brand budget | W16 `brandCeiling`; W17 the budget assumption or context ceiling | `brand_budget_ceiling_cents` |

W17 never re-derives W16's viability status and W16 never sees W17's
hypothetical numbers as facts. A package minimum that W17 derives is labelled
`derived_base_plus_usage`; it is not a stated creator minimum.

## Who is authoritative for what

- **Server authority:** the engine's policy verdicts, consent verification,
  terminal rejection and the effective policy set. W17 only reports them; it
  cannot create consent, remove a rejection or change a policy.
- **W16 authority:** evidenced commercial viability, the package-minimum
  decomposition and rights-option grouping on the actual record.
- **W17 authority:** hypothetical overlays, the bounded agreement search,
  sensitivity and the policy/candidate/ranking replay under those overlays.

## Preventing contradictory outputs

1. Both features read the same generated contracts (`DealDetailResponse`,
   `Decision`, `Event`) and the same integer-cent inputs.
2. W17's result always states its snapshot fingerprint, policy parity, tier and
   limitations; W16's assessment states its provenance and stale reasons.
3. When both are displayed, the host labels W16 as the actual-record assessment
   and W17 as hypothetical. A W17 package that W16 would call a shortfall must
   not be rendered as "viable".
4. Missing inputs are `null` plus a named missing item in both modules - never a
   silent zero.
5. W8 resolves any disagreement; neither feature imports the other's source.

## Compatibility tests W8 can run after combining

- Feed the same `DealDetailResponse` to both modules: W16's `brandOffer` equals
  W17's recorded `brand_offer_cents` when no assumption is applied.
- W16's `creatorFloor` equals W17's `creator_base_rate_cents`.
- With no changes, W17's package minimum basis is `derived_base_plus_usage` only
  when W16 also derives it; a stated minimum on both sides must carry the same
  value.
- Apply a W17 carve-out: W16's assessment is unchanged (it is the actual
  record), while W17's exclusivity overlap condition resolves.
- Apply a W17 offer increase above W16's package minimum: W16 is unchanged,
  W17's rate-floor condition may resolve, and W17 must still show consent as
  unresolved.

---

# Phase 2 addendum - proposed request/response contract

## Request

```
POST /api/deals/{deal_id}/simulations
```

```json
{
  "changes": {
    "brand_budget_cents": 2400000,
    "brand_offer_cents": 2100000,
    "usage_compensation_cents": 250000,
    "usage_duration_days": 90,
    "paid_usage": "included",
    "exclusivity_duration_days": 20,
    "existing_partner_carveout": "Adidas"
  },
  "decision_id": "dec_optional_defaults_to_latest",
  "manager_target_cents": 2200000,
  "enable_ranked_replay": true,
  "include": ["agreement", "sensitivity"]
}
```

`changes` is the closed allowlist: any other field is a 422. `include` is
optional and only runs the bounded analyses when asked.

## Response (abbreviated)

```json
{
  "mode": "isolated_policy_replay",
  "simulation_tier": "isolated_ranked_replay",
  "capabilities": ["isolated_policy_replay", "isolated_candidate_replay", "isolated_ranked_replay"],
  "delivery_tier": "B",
  "stage_scope": "W2 stages 3-5: candidate generation, policy validation and ranking on a frozen snapshot; reconstruction and diagnosis are not recomputed",
  "original_state_id": "state_abc",
  "original_state_hash": "state_abc",
  "snapshot_fingerprint": "sha256...",
  "evaluated_at": "2026-12-19T20:00:00Z",
  "stale": false,
  "stale_reasons": [],
  "changes_requested": ["brand_budget_cents", "brand_offer_cents"],
  "changes_applied": [
    { "field": "brand_budget_cents", "label": "Brand budget ceiling",
      "before": 2000000, "after": 2400000, "unit": "USD cents",
      "hypothetical": true, "affects": ["brand_budget"] }
  ],
  "policy_parity": {
    "status": "exact", "policy_version": "policies_v7", "configured_policies": 3,
    "active_obligations": [], "unverifiable_rule_keys": [],
    "state_policy_constraints": [], "restricted": false,
    "detail": "The sandbox runs the supplied effective policy set."
  },
  "compensation": {
    "currency": "USD", "creator_base_rate_cents": 1800000,
    "additional_usage_compensation_cents": 250000,
    "creator_package_minimum_cents": 2050000,
    "creator_package_minimum_basis": "derived_base_plus_usage",
    "manager_target_cents": 2200000, "brand_offer_cents": 2100000,
    "brand_budget_ceiling_cents": 2400000,
    "brand_rights_compensation_cents": 200000,
    "current_offer_cents": 2100000, "missing": [], "notes": []
  },
  "conditions_affected": [
    { "condition": "brand_budget", "label": "Brand budget",
      "before": "blocked", "after": "satisfied", "direction": "resolved" }
  ],
  "conditions_unresolved": [
    { "id": "creator_consent", "label": "Creator consent", "status": "blocked",
      "detail": "Creator consent is not verified...", "hypothetical": false,
      "affects": [], "evidence": [] }
  ],
  "ranked_replay": {
    "recommended_candidate_id": "cand_...",
    "weights_version": "weights_v4", "weights_source": "snapshot",
    "candidate_set_matches_original": true,
    "recommended_matches_original": true,
    "unchanged_inputs": false
  },
  "recommendation_comparison": {
    "recommendation_changed": false,
    "newly_admissible": [], "newly_blocked": [],
    "unchanged_hard_constraints": ["policy_creator_consent_required"],
    "reasons": ["Acceptance is no longer blocked by policy_brand_budget_limit."]
  },
  "engine_result": { "engine_name": "tempo-w2-policy-sandbox",
                     "policy_version": "policies_v7", "rule_ids": ["..."] },
  "agreement": { "examined": 96, "generated": 96, "bounded_by": 192,
                 "recommendation": "pursue_with_creator_signoff",
                 "alternatives": [], "notes": [] },
  "sensitivity": { "one_at_a_time": [], "interactions": [], "notes": [] },
  "guards": {
    "original_state_hash": "state_abc",
    "canonical_state_hash_before": "…",
    "canonical_state_hash_after": "…",
    "state_preserved": true, "snapshot_context_preserved": true,
    "preference_state_unchanged": true, "llm_attached": false,
    "database_attached": false, "decision_recorded": false,
    "external_action_taken": false, "paid_calls": 0
  },
  "warnings": [], "limitations": ["Policy-stage replay only..."]
}
```

## Error and stale-state handling

| Case | Status | Contract |
|---|---|---|
| Unknown deal or decision | 404 | existing API envelope |
| Unsupported change field / bad value | 422 | Pydantic error from `SimulationChanges` |
| Decision older than the reconstructed state | 409 | `{ "code": "decision_stale", "decision_id": ..., "state_hash": ... }` |
| Client echoes an outdated snapshot fingerprint | 409 | `{ "code": "stale_preview", "expected": ..., "received": ... }` (`StalePreviewError`) |
| Sandbox unavailable | 503 | `{ "code": "simulation_unavailable" }` |
| Invariant violation | 500 | `SimulationInvariantError` - a bug, never a silent pass |

On the frontend, a preview is invalidated whenever the decision id, state hash,
reconstructed-at, policy version or weights version changes, whenever the
scenario is reset, and whenever a late response belongs to a superseded
request. The component keeps at most three in-memory scenario summaries and
writes nothing to storage.
