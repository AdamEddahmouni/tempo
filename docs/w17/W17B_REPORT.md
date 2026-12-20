# W17 Phase 2 - Advanced Counterfactual Negotiation Engine

> **Internal engineering record.** Hypothetical previews only. Nothing is sent,
> signed, approved, paid or persisted. No model inference, no cloud operation.

## 1. Publication status

Phase 2 of the rescue simulator, published on the same public
`feature/rescue-simulator` branch as Phase 1. No shared route, schema, existing
commercial engine code or W16 file is modified. The proposed wiring remains in
[W17_INTEGRATION.md](W17_INTEGRATION.md).

## 2. Verified simulation tier

Labels are only claimed when the complete behaviour is verified by tests:

| Label | Status in this lane |
|---|---|
| `isolated_policy_replay` | Verified (Phase 1, preserved) |
| `isolated_candidate_replay` | Verified: real `CandidateLibrary` generation in the sandbox |
| `isolated_ranked_replay` | Verified: real `Ranker` scoring and recommendation |
| `isolated_full_replay` | **Not claimed**: reconstruction and diagnosis are not re-run |

The result carries `simulation_tier`, `capabilities`, `mode` and `stage_scope`.
A caller that disables engine replay still gets `commercial_preview` with
`engine_result=null` and `ranked_replay=null`.

## 3. Isolation mechanism

Per call, a disposable sandbox is constructed:

```
ActionEngine(
  llm=None,                      # no provider, no mock, no network
  policies=PolicySet(),          # deterministic built-in rules
  preferences=PreferenceManager( # fresh, in-memory, discarded
      manager_id="w17_simulation_sandbox", now=evaluation_time),
  library=CandidateLibrary(),
  ranker=Ranker(),
  now=lambda: evaluation_time,   # frozen clock
  context_provider=lambda state, now: hypothetical_context,
)
```

Reused real components: `ActionEngine`, `PolicySet`, `CandidateLibrary`,
`Ranker`, `Scoring`, `ActionContext`, `StateFacts`. Not reused: any live engine
instance, `DecisionStore`, database, `Settings`, provider, persisted
preferences or files.

Preference weights are passed to `rank()` explicitly from a read-only
`PreferenceSnapshot` when the caller supplies one, otherwise the documented
`DEFAULT_WEIGHTS` with `weights_version="sandbox_default_weights"` and an
explicit warning. The sandbox `PreferenceManager` is never consulted for
weights and never updated; its captured state is compared before and after and
a difference raises `SimulationInvariantError`.

Guards returned on every result: canonical state hash before/after, context
preservation, preference-state equality, no LLM, no store, no decision, no
external action, zero paid calls. The deal state, context and diagnosis are
deep-compared in tests.

## 4. Commercial model corrections

- **Budget and offer are independent.** `brand_budget_cents` moves the ceiling;
  `brand_offer_cents` moves the offer. A budget change never raises the offer,
  and an offer above the budget stays blocked.
- **Compensation is never collapsed.** The result keeps the creator base rate,
  additional usage compensation, the stated or derived package minimum, the
  manager target, the brand offer, the budget ceiling and the recorded rights
  compensation separate (`CompensationPosition`, mirroring W16's concepts).
  Mutually exclusive rights alternatives are not summed.
- **Price composition defect fixed.** Phase 1 set `base_fee_cents` and
  `total_value_cents` to the same offer while also supplying a usage fee. Now
  the total is the base plus usage *only when the manager explicitly states
  additional usage compensation*; a recorded usage figure is not added because
  it may already be inside the offer. Acceptance never injects a hypothetical
  extra payment - that would be a counter-offer, not an acceptance.
- **Unknown currency is preserved**, never converted; integer cents throughout.

## 5. Policy parity and R7 compatibility

`PolicySnapshot` is an immutable structural view of the effective policy set:
policies, version, active obligations, unverifiable rule keys and state-policy
constraints. It can be built from any `EffectivePolicies`-shaped object without
importing W8 code. `PolicyParity` reports:

- `exact` - an explicit effective snapshot was supplied;
- `context_only` - context policies but no authoritative version/parity proof;
- `defaults_only` - only built-in rules; the result is **restricted**;
- `mismatch` - the snapshot and context policy sets disagree; restricted.

R7 fields are read defensively through `getattr`/`dataclasses.fields`, so the
module runs on both the Phase 1 tree and R7 without modification. R7's consent
revocation, creator refusal, unverifiable-policy admission and state-policy
constraints are enforced by the R7 `ActionContext`/`PolicySet` when the module
runs there; this lane does not re-implement or weaken them.

Compatibility run: the module and tests were run against the unmodified
published engine, and **all W17 tests passed**. The engine's context fields
were preserved through `dataclasses.replace`; no safeguard was bypassed or
restored to older behavior.

## 6. Recommendation comparison and parity

`RecommendationComparison` compares the sandbox baseline with the hypothetical
replay: recommended option before/after, newly admissible, newly blocked,
unchanged hard constraints and deterministic reasons. The primary blocker is
explicitly **not recomputed** (`blocker_basis` says so): hypothetical commercial
controls never rewrite recorded evidence, so the diagnosis stays the recorded
one. `CandidateRankingReplay` reports whether the candidate set and the top
option match the submitted decision; an unchanged-input run that does not match
is warned as partial parity, never claimed as exact.

## 7. Minimum viable agreement and sensitivity

`find_minimum_agreements` enumerates a bounded grid (max 192) built only from
evidenced values: offer candidates (recorded, creator floor, manager target,
budget), exclusivity (recorded, creator maximum, zero), usage (recorded,
creator maximum), paid usage (recorded/removed) and carve-outs (none, each rival,
all rivals). Each package is classified as commercially feasible, requiring
human approval, incomplete evidence or infeasible. Subset dominance keeps
minimal alternatives; no monetary value is assigned to days or rights. The
result states the examined count, the bound, and a legitimate
decline/wait/clarify recommendation when nothing clears.

`analyze_sensitivity` evaluates each evidenced single move, then pairs of
material moves (max 20), and reports resolved/worsened conditions and
admissibility changes. Interactions are re-evaluated, not summed, and each
records the singles it derives from.

## 8. W16 interoperability

W16's `frontend/src/features/viability/**` was inspected read-only. Shared
concepts and ownership are documented in `W17_INTEGRATION.md` §3. No W16 source
is imported; the types here are structural, and the integration owner owns wiring.

## 9. Tests and verification

| Check | Result |
|---|---|
| Focused backend (`tests/rescue_simulation`) | **109 passed** |
| Engine compatibility | **109 passed** against the published engine |
| Full backend | **883 passed, 17 skipped, 0 failed** (skips are the sealed held-out checks) |
| Ruff | clean |
| Frontend typecheck | clean |
| Focused frontend (`rescue_simulator*.test.tsx`) | **21 passed** (12 + 9) |
| Full frontend | **217 passed** |
| Production build | OK |

Measured on this machine with the release fixtures (`rules_only`, no network):

| Operation | Time |
|---|---|
| `simulate` with ranked replay | 2.9 ms min / 5.3 ms median |
| `simulate` policy replay only | 1.2 ms min / 2.2 ms median |
| `find_minimum_agreements` (48 packages examined) | ~131 ms |
| `analyze_sensitivity` (6 singles + interactions) | ~33 ms |

## 10. Browser, desktop and mobile evidence

The component is deliberately not routed (W8 owns application wiring), so no
page in this lane can render it in a real browser. Available evidence: jsdom
interaction tests for every state, labelled native controls, captioned tables,
`role="alert"` and status announcements, a single-column layout below the
`wide` breakpoint, no fixed pixel widths, and no animation classes (so reduced
motion needs no special case). A real 375 px and desktop browser capture is an
integration task for W8 once a route exists.

## 11. Known limitations

- Diagnosis and reconstruction are not replayed; the primary blocker is the
  recorded one.
- Policy parity is only `exact` when the caller supplies an effective policy
  snapshot; `defaults_only` results are restricted.
- The agreement search is minimal within a bounded evidenced grid, not globally
  optimal, and never invents a usage fee.
- The sandbox proves isolation from live services; it is not a security sandbox.
- Heuristic scores are not probabilities or guaranteed recovery.

## 12. Rollback

Nothing shared changed. Revert the Phase 2 publication commits, or after
integration revert the commit(s) that registered the route/component; this
lane's files have no runtime effect alone.
