# W17 - Rescue Simulator

> **Internal engineering record.** Hypothetical previews only. Nothing is sent,
> signed, approved, paid or persisted, and no model inference is involved.

## 1. Publication status

| | |
|---|---|
| Publication | Public `feature/rescue-simulator` branch, based on the W8-R8 checkpoint |
| Integration | Not mounted in the product app; the proposed wiring is in [W17_INTEGRATION.md](W17_INTEGRATION.md) |
| Runtime mode | `TEMPO_INFERENCE_MODE=rules_only`, `ADI_LLM_PROVIDER=mock`, `$0.00` |

The module is additive and isolated. No shared route, contract or navigation entry is changed by this branch.

## 2. What the manager can do

**Before:** there is no way to explore a commercial assumption without changing
the deal or reasoning it out by hand. A manager who wonders "would a $15,000
budget, a 20-day exclusivity and a Nike carve-out fix this?" has to guess which
requirement would move.

**After:** the manager edits five allowlisted assumptions in a read-only panel
and sees, for the same frozen snapshot:

- which commercial conditions resolved, worsened or stayed unresolved;
- which conditions still block (budget, rate floor, paid usage, usage
  duration, rival exclusivity, exclusivity limit, consent, disclosure,
  terminal rejection);
- the real deterministic policy verdicts before and after, per replayed
  option, including newly blocked and newly unblocked options;
- the evidence quotes behind each condition, and the assumptions and
  limitations of the preview;
- a read-only guard strip: state unchanged, preferences unchanged, no decision
  recorded, nothing sent, zero paid calls.

The deal itself never changes. No event, decision, feedback, preference or
database row is written.

## 3. Safety model

- **Immutable input.** `SimulationSnapshot` is a frozen dataclass holding a
  deep-copied `DealState`, a frozen `ActionContext`, a deep-copied diagnosis and
  copied candidates/checks. The simulator compares a canonical SHA-256 of the
  state before and after every run and raises `SimulationInvariantError` if it
  ever differs.
- **Separate hypotheticals.** `SimulationChanges` is a different object with a
  closed allowlist (`extra="forbid"`): brand budget, usage duration, paid usage
  included/removed, exclusivity duration, existing-partner carve-out. Booleans,
  fractions of a unit and blank carve-outs are rejected. Policy, weights,
  approval, consent, signature and status fields are not representable.
- **No authority transfer.** A hypothetical change cannot create consent, an
  approval, a signature, an agreed term or a terminal status. The condition
  layer holds consent, disclosure and rejection at their recorded values.
- **No hidden scenario behaviour.** Nothing keys on showcase ids, names or
  expected outcomes. All thresholds come from the existing `ActionContext` and
  `PolicySet` rules.
- **A missing fact stays missing.** Absent budgets, floors, durations or
  consent are reported as `unknown`/`blocked`, never assumed.

## 4. Isolation mechanism (first milestone)

A real rules-only engine instance **can** be constructed safely, and is:

```
ActionEngine(
    llm=None,                          # no provider, no mock, no network
    policies=PolicySet(),              # the built-in deterministic rules
    preferences=PreferenceManager(     # fresh, in-memory, per call
        manager_id="w17_simulation_sandbox", now=evaluation_time),
    library=CandidateLibrary(),
    ranker=Ranker(),
    now=lambda: evaluation_time,       # frozen clock
    context_provider=lambda state, now: hypothetical_context,
)
```

What it does **not** reuse: no `DecisionStore`, no database, no `Settings`, no
provider, no API app, no shared `IntegratedDealEngine` (whose decision and
preference caches are mutable process state), no persisted preferences and no
files. The sandbox is created per `simulate()` call, its preference state is
captured before and compared after, and it is discarded on return.

What actually re-runs: W2 stage 4, `ActionEngine.validate_candidates` over the
real `PolicySet`, for two synthetic proposals (accept-as-offered and a scoped
usage proposal) plus any candidates already on the snapshot's decision.

What does **not** re-run: reconstruction, diagnosis, proposal generation,
ranking and decision assembly. The preview is therefore declared **delivery tier
B**, not A: `mode=isolated_policy_replay` with `stage_scope` naming the policy
stage. If a caller disables replay, the result is `mode=commercial_preview`
with `engine_result=null` - never labelled as an engine replay.

## 5. Architecture and public interface

```
backend/app/rescue_simulation/
  changes.py     SimulationChanges, SimulationField, PaidUsageChange, AppliedChange
  snapshot.py    SimulationSnapshot, build_snapshot, canonical_state_hash
  conditions.py  ConditionId/Status/Outcome/Delta, evaluate_conditions, compare_conditions
  replay.py      build_sandbox, hypothetical_candidates, replay_policies,
                 PolicyReplay, EngineCheck, Sandbox
  simulation.py  simulate, SimulationResult, SimulationMode, SimulationGuards,
                 StalePreviewError, ensure_preview_current, apply_changes
```

Core call:

```python
simulate(snapshot, changes, evaluation_time, *, enable_engine_replay=True)
    -> SimulationResult
```

`SimulationResult` returns the mode, delivery tier and stage scope, original
state identifier/hash, snapshot fingerprint, applied changes, conditions before
and after, affected and unresolved conditions, evidence references,
assumptions, the recalculated `PolicyReplay` (or `None`), guards, warnings and
limitations. `ensure_preview_current(result, snapshot)` rejects a preview made
for another snapshot.

Frontend (not wired into the app):

```
frontend/src/features/rescue-simulator/
  RescueSimulator.tsx   component with the required props
  types.ts              local structural types (no shared contract edits)
  format.ts             pure form -> request, money and label helpers
  index.ts              public exports
```

Props contain `detail: DealDetailResponse`, `decision: Decision`,
`events: readonly Event[]`, `stale: boolean`, `provenance`, and an injected
`simulate` function (plus optional `onReset`). Keyboard access is native form
semantics, the layout is a single column at 375 px, and empty, error, stale and
outdated-preview states are explicit.

New paths in this lane (nothing else is modified):

```
backend/app/rescue_simulation/{__init__,changes,snapshot,conditions,replay,simulation}.py
backend/tests/rescue_simulation/{conftest,helpers,test_changes_and_snapshot,
    test_conditions,test_engine_replay,test_simulation_isolation}.py
frontend/src/features/rescue-simulator/{RescueSimulator.tsx,format.ts,index.ts,types.ts}
frontend/tests/rescue_simulator.test.tsx
docs/w17/{W17_REPORT,W17_INTEGRATION,W17_LICENSING,W17_REVIEW_CHECKLIST}.md
```

## 6. Reproduction

Backend (from `backend/`):

```powershell
$env:TEMPO_INFERENCE_MODE = "rules_only"
$env:ADI_LLM_PROVIDER = "mock"
python -m pytest tests/rescue_simulation -q
python -m ruff check app/rescue_simulation tests/rescue_simulation
```

Frontend (from `frontend/`):

```powershell
npm run typecheck
npx vitest run tests/rescue_simulator.test.tsx
npm run build
```

The W17 backend suite has no database, server or network dependency: it can run
with the system Python plus pydantic/pytest, or inside the worktree venv.

## 7. Verification

| Check | Result |
|---|---|
| W17 backend tests | **71 passed, 0 failed, 0 skipped** |
| W17 frontend tests | **12 passed** |
| Full frontend suite | **97 passed** (8 files). One pre-existing `tests/remediation.test.tsx` case flaked once in a full run, passed in isolation and on the next full run; it does not touch W17 code. |
| Full backend suite | **844 collected: 829 passed, 15 skipped, 0 failed** (worktree venv, pydantic 2.14.4). Skips are the opt-in sealed held-out checks. |
| `ruff check app/rescue_simulation tests/rescue_simulation` | clean |
| `npm run typecheck` | clean |
| `npm run build` | OK (441.40 kB JS / 126.64 kB gzip) |

No private evaluation, held-out data or paid test was run.

## 8. Negative controls and known limitations

Negative controls exercised by the suite: a budget increase cannot resolve
exclusivity overlap or the rate floor; a carve-out resolves overlap but not the
duration limit; shortening exclusivity resolves the limit but not the rival
overlap; paid-usage removal is flagged hypothetical while the acceptance replay
still fails on the recorded grant; a lower budget newly blocks the acceptance;
missing consent and terminal rejection are not resolved by money; a conflicting
consent claim is never treated as verified; missing facts stay `unknown` and a
sparse record still replays without inventing values; an insufficient-evidence
diagnosis still runs the deterministic rules; stale snapshots and stale previews
are rejected; no network, feedback, preference, decision or external action path
is reachable.

Limitations:

- Policy-stage replay only, as labelled above.
- The hypothetical package is two synthetic proposals, not a negotiated
  contract or an agreement.
- The sandbox proves isolation from this process's live services; it is not a
  security sandbox.
- Heuristic statuses and confidences are not probabilities.
- Rival obligations and consent are taken from the snapshot context; if the live
  context had richer policy overrides, W8 must pass that exact context in.

## 9. Zero spend and no private data

`$0.00`: no LLM is attached, no provider is configured, no network call is made
(a test patches `socket.socket` and `socket.create_connection` to raise), and no
paid test ran. No credential, environment value, W4 material, W14 holdout,
hidden label, prediction or benchmark generator was read. Every creator, brand,
quote and id in the tests and docs is invented.

## 10. Integration, W16 coordination and rollback

See [`W17_INTEGRATION.md`](W17_INTEGRATION.md).

## 11. Licensing

See [`W17_LICENSING.md`](W17_LICENSING.md): the organizer confirmed no specific
licensing requirement; Adam's proprietary ownership decision is preserved.

## 12. Owner decisions

1. Whether to integrate the simulator (W8), and under which route.
2. Whether a future contract should expose `SimulationResult` over the API, or
   keep it a client-side/injected service.
3. Whether the delivery tier can be raised to A by also replaying proposal
   generation and ranking (this lane deliberately stopped at policy validation).
