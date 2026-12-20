# W17 - Reviewer Checklist for W8

This is a self-prepared checklist, not an independent review. A reviewer should
verify each item against the diff and re-run the commands rather than trust the
author's summary.

## Scope and ownership

- [ ] Only these paths are touched: `backend/app/rescue_simulation/**`,
      `backend/tests/rescue_simulation/**`,
      `frontend/src/features/rescue-simulator/**`,
      `frontend/tests/rescue_simulator.test.tsx`, `docs/w17/**`.
- [ ] No generated schema, shared contract, navigation, global style, migration
      or root-checkout change.
- [ ] No new dependency was added.
- [ ] The branch is based on the published W8-R8 checkpoint.

## Safety and correctness

- [ ] `SimulationSnapshot` deep-copies its state; a caller mutating the original
      cannot change a snapshot.
- [ ] Canonical state hash is identical before and after every simulation, and a
      mismatch raises instead of being reported as a pass.
- [ ] `ActionContext` (frozen dataclass) is never mutated; changes are applied
      with `dataclasses.replace` and rebuilt tuples.
- [ ] The sandbox is a fresh `ActionEngine` with `llm=None`, no store, no
      database, a frozen clock and a per-call in-memory `PreferenceManager`.
- [ ] `PreferenceManager.apply_feedback` and `ActionEngine.build_cycle` /
      `propose_actions` / `rank` are never reachable (tests monkeypatch them to
      raise).
- [ ] No network call is possible (test patches `socket.socket` and
      `socket.create_connection`).
- [ ] No decision, event, feedback, preference or database row is created.
- [ ] Every synthetic candidate is a proposal with an approval tier and
      `execution=simulated_proposal_only`.

## Allowlist and honesty

- [ ] Exactly five assumption fields exist; unknown/policy/consent/approval
      fields raise a validation error.
- [ ] Booleans, fractions, negatives and blank carve-outs are rejected.
- [ ] Absent facts stay `unknown`/`blocked`; no default silently becomes a fact.
- [ ] Hypothetical values are flagged and carry no invented evidence; evidence
      refs come from the snapshot.
- [ ] Paid-usage removal is described as hypothetical while the recorded grant
      still blocks acceptance.
- [ ] The result states `mode`, `delivery_tier`, `stage_scope` and
      `engine_result=null` when the replay did not run. A commercial preview is
      never labelled as an engine replay.
- [ ] A budget increase is shown not to resolve exclusivity, consent, terminal
      rejection or the rate floor.

## Determinism and boundaries

- [ ] Two runs with the same inputs produce identical JSON.
- [ ] Stale snapshots (evaluation time before capture, or no declared hash) are
      flagged.
- [ ] `ensure_preview_current` rejects a preview from another snapshot.
- [ ] Boundary values (0 days, 0 cents) are handled as values, not as absence.

## Frontend

- [ ] Props are structurally `detail`, `decision`, `events`, `stale`,
      `provenance` plus an injected `simulate`.
- [ ] Generated contract types are used; local types stay inside the module.
- [ ] Current facts and hypothetical inputs are visually distinct.
- [ ] Form controls have labels, errors use `role="alert"`, tables have captions,
      and the layout is usable at 375 px.
- [ ] Empty, loading, error, stale-decision and outdated-preview states are
      rendered distinctly.
- [ ] The component is not wired into the router or navigation.

## Verification

- [ ] `python -m pytest tests/rescue_simulation -q` -> 71 passed.
- [ ] `npx vitest run tests/rescue_simulator.test.tsx` -> 12 passed.
- [ ] `ruff check app/rescue_simulation tests/rescue_simulation` -> clean.
- [ ] `npm run typecheck` -> clean.
- [ ] Full backend and frontend suites remain green (numbers in
      `W17_REPORT.md`).
- [ ] `$0.00`: no LLM call, no provider, no private or held-out data.

## Questions for the owner

- [ ] Should W8 expose the simulator as an API route or keep it an injected
      client-side service?
- [ ] Should proposal generation and ranking also be replayed (raising the
      delivery tier toward A)?
- [ ] Does W16 produce a compatible snapshot type, or should W8 own the adapter?
