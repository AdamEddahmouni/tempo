# W17 Phase 2 - Reviewer Checklist (prepared by the author, not an independent review)

Re-run the commands rather than trusting the summary. Claims are only valid
when the listed behaviour is observed.

## Scope and isolation

- [ ] Phase 2 builds on Phase 1 without changing Phase 1's published commit.
- [ ] Only `backend/app/rescue_simulation/**`,
      `backend/tests/rescue_simulation/**`,
      `frontend/src/features/rescue-simulator/**`,
      `frontend/tests/rescue_simulator*.test.tsx` and `docs/w17/**` changed.
- [ ] No shared route, generated schema, navigation, theme, migration or W16
      file changed.
- [ ] The sandbox has no store/database, no LLM, a fresh `PreferenceManager`
      and a frozen clock; `sqlite3.connect`, `socket.socket` and feedback
      application are proven unreachable by tests.
- [ ] State canonical hash, context and preference state are unchanged after
      every simulation; a violation raises instead of passing.

## Commercial correctness

- [ ] Budget and offer are independent controls; a budget change alone never
      raises the offer.
- [ ] An offer above the budget stays blocked.
- [ ] Base rate, additional usage compensation, package minimum (with basis),
      manager target, offer and ceiling are separate values.
- [ ] Multiple mutually exclusive rights options are never summed.
- [ ] The proposal total equals base + usage only when usage is explicitly
      additional; an accept never injects new consideration.
- [ ] Unknown currency is preserved; missing prices stay `null` with a reason.

## Policy parity and R7

- [ ] `defaults_only` and `mismatch` are restricted and warned about; unknown
      rule keys are reported, not silently treated as enforced.
- [ ] `exact` requires an explicit effective policy snapshot; scoped policies
      are passed through, not re-resolved.
- [ ] Unverifiable rules from R7 restrict the claim.
- [ ] Revocation, conditional status and brand-relayed consent never render as
      verified consent, even if a boolean flag says otherwise.
- [ ] R7 compatibility run: 105+ W17 tests pass on the unmodified R7 tree.

## Replay honesty

- [ ] `simulation_tier` is `isolated_ranked_replay` and never
      `isolated_full_replay`; `stage_scope` says reconstruction and diagnosis
      are not recomputed.
- [ ] `hypothetical_primary_blocker` is empty and `blocker_basis` says why.
- [ ] `baseline_matches_submitted`, `candidate_set_matches_original` and
      `recommended_matches_original` are reported as `null` when there is
      nothing to compare, and a mismatch is warned about.
- [ ] `commercial_preview` (no replay) carries no `engine_result` and no
      `ranked_replay`.
- [ ] Ranking uses snapshot weights or documented defaults; the default case is
      warned about.

## Agreement and sensitivity

- [ ] The search grid is bounded and built only from evidenced values; no
      invented rate or step.
- [ ] Alternatives are subset-minimal; no monetary exchange rate between days,
      rights and money is assumed.
- [ ] Classification distinguishes feasible, needs approval, incomplete
      evidence and infeasible; a no-solution answer is allowed.
- [ ] Sensitivity singles come from evidenced values; interactions are
      re-evaluated and record their two source moves.
- [ ] Repeated runs are byte-identical.

## Frontend

- [ ] Props are structurally `detail`, `decision`, `events`, `stale`,
      `provenance` plus the injected `simulate`.
- [ ] No localStorage/sessionStorage, no fixed pixel widths, no animations
      (reduced motion needs no special case).
- [ ] A late response after reset or a snapshot change is ignored.
- [ ] Changing decision, state hash, reconstructed-at, policy version or
      weights version invalidates the preview.
- [ ] Form controls are labelled; errors use `role="alert"`; the result has a
      status announcement; tables have captions.
- [ ] Empty, error, stale and outdated states are distinct.
- [ ] At most three in-memory scenarios are compared; reset clears them.
- [ ] Browser/mobile layout: the component is deliberately not routed, so a
      real 375 px browser check is deferred to W8 wiring; jsdom tests and the
      absence of fixed widths are the available evidence.

## Verification

- [ ] `python -m pytest tests/rescue_simulation -q` -> 109 passed.
- [ ] Full backend suite -> see `W17B_REPORT.md` (0 failures).
- [ ] `python -m ruff check app/rescue_simulation tests/rescue_simulation` -> clean.
- [ ] `npm run typecheck`, `npm test`, `npm run build` -> clean.
- [ ] No network, provider, database, paid call or private data was used.
