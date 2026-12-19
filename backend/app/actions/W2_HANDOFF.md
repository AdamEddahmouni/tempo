# W2 Handoff - Adaptive Decision Intelligence Engine

**Workstream:** W2 | **Track:** 3 - Rescue the stalled deal
**Worktree:** `.worktrees/w2` | **Branch:** `wp/w2-adaptive-decision-engine`
**Base:** W0 commit `1503d4d` (refinement 1 landed) | **Owned paths:** `backend/app/actions/**`, `backend/tests/actions/**`

---

## 1. What was built

A deterministic, offline-first action engine that turns a reconstructed
`DealState` plus a `DiagnosisResult` into an explainable, constraint-validated,
multi-objective recommendation - and that adapts that recommendation from
bounded, auditable preference updates.

| Module | Responsibility |
|---|---|
| `context.py` | `StateFacts` (authority-ordered, conflict-preserving claim lookup) and `ActionContext` (rate floor, budget ceiling, consent, boundaries, cadence, policies derived from state + explicit overrides). |
| `library.py` | 17-intervention structured library, deterministic generation, semantic de-duplication, stable ids, approval tiers, consent flags, `simulated_proposal_only` execution marker. |
| `proposals.py` | Optional `LLMClient` proposals: prompt-injection-resistant prompt, strict parameter allowlist, authority recomputation, evidence dropping, duplicate merge to `HYBRID`, graceful degradation. |
| `policies.py` | 19 deterministic hard/soft rules with explainable `ConstraintCheck`s, contract-policy overrides, block grouping. |
| `scoring.py` | Six objectives with fixed absolute `[0,1]` anchors (no local min-max), polarity documentation, heuristic confidence. |
| `ranking.py` | Admissible-only ranking, deterministic tie-break, Pareto frontier, block exclusion. |
| `preferences.py` | Reason-routed, bounded, scoped, versioned preference snapshots with history and rollback. |
| `diff.py` | Fact-level state comparison and `DecisionDiff` with `factual` / `preference` / `mixed` / `noop` kinds. |
| `engine.py` | `ActionEngine` orchestration and W1-facing methods. |

## 2. W1 integration surface

```python
from app.actions import ActionEngine, ActionContext, PreferenceManager

engine = ActionEngine(llm=provider_or_none)          # all deterministic parts work with llm=None

# Protocol-shaped stages (W1 keeps pipeline.py orchestration):
candidates = engine.propose_actions(state, diagnosis, use_llm=True)
checks     = engine.validate_candidates(state, candidates, diagnosis=diagnosis)
ranking    = engine.rank(state, diagnosis, candidates, checks)

# Full W2 slice / decision card:
cycle      = engine.build_cycle(deal_id, state, diagnosis, options=DecisionOptions())
decision   = cycle.decision

# Stage 7 and 8:
result     = engine.record_feedback(decision, feedback, state=state, diagnosis=diagnosis)
snapshot   = engine.record_feedback_snapshot(...)     # engine-protocol shape
reeval     = engine.reevaluate(previous_decision, previous_state, new_state, new_diagnosis)
pref_reeval= engine.reevaluate_preferences(previous_decision, state, diagnosis, snapshot)
```

`ActionEngine` deliberately does **not** implement `reconstruct_state` or
`diagnose` (W1 owns them).  It never sends, signs, pays or commits anything:
every candidate carries `params.execution = "simulated_proposal_only"` and an
`approval_tier`; the policy engine blocks any candidate that claims otherwise.

## 3. Hard constraints (code, not prompt)

`PolicySet` rules, all explainable: external-send-without-approval, creator
consent, rate floor, usage compensation, exclusivity conflict, exclusivity
limit, disclosure compliance, account-level access, AI-likeness training,
post-rejection chasing, unoffered concessions (WARN), follow-up cadence,
payment net cap (WARN), revision cap (WARN), blind nudge on terms stall (WARN),
brand budget, stale/contradicted figures, explicit creator boundaries, and
untrusted override content.

A failed `BLOCK` removes a candidate from `RankingResult.ranked` and from
recommendation eligibility but keeps it in `Decision.checks` and
`explanation.rejected_actions` with its reason. `WARN` never excludes.
Contract `Policy` rows can override severity or disable a rule, but preference
learning cannot: `PreferenceManager` only ever touches `ObjectiveWeights`.

## 4. Ranking

Six benefit-oriented objectives, weights summing to 1: `expected_progress`,
`revenue_impact`, `relationship_risk` (relationship **safety**, higher =
safer), `time_to_effect`, `evidence_confidence`, `preference_fit`. Anchors are
fixed and absolute (see `ANCHOR_DESCRIPTIONS`), so adding or removing a
candidate never shifts another candidate's score (rank-reversal guard, tested).

`ActionScore.heuristic_confidence` is explicitly a heuristic, never a
calibrated probability. Revenue bands are qualitative - no recovery
probability or financial outcome is predicted.

## 5. Preference adaptation

* Only `too_passive`, `too_aggressive` and an explicit `preference_changed`
  direction move weights.
* `wrong_blocker`, `insufficient_evidence`, `policy_concern`, `wrong_action`,
  `other` and plain approvals record an audit note with zero weight change.
* Step `|delta| <= 0.05` (default 0.03), weights in `[0.05, 0.45]`, exact sum
  1.0 after every update.
* Every snapshot is versioned (`weights_vN`) with per-key
  `PreferenceUpdate` explanations; history supports audited rollback.
* Deal-scoped (temporary) updates start from the effective parent and never
  mutate the persistent manager/agency baseline; `valid_to` expiry restores
  the baseline. A single feedback is labelled provisional; two consistent
  events are labelled confirmed.
* Human-edited actions are revalidated first: a `BLOCK` (or an unvalidated
  edit) means no learning and the block reason is returned.

## 6. Verified adaptation results

Reproduced by `backend/tests/actions/test_adaptation.py` on W3-modelled
development fixtures (internal synthetic data, **not** an Arena score).

**Preference adaptation** (`preference_tradeoff`, a real near-tie between a
60-day menu and a 12-month renewal):

| Step | Recommended | Scores (top two) | Weights |
|---|---|---|---|
| initial | `act_usage_renewal_instead_of_perpetual` | 0.72846 / 0.72781 | progress .30, revenue .20, safety .15 |
| after 1x `too_aggressive` | `act_usage_menu_60d` | 0.72874 / 0.72716 | progress .30, revenue .17, safety .18 |
| after 2x `too_aggressive` (confirmed) | `act_usage_menu_60d` | 0.72967 / 0.72585 | progress .30, revenue .14, safety .21 |

The reversal is computed by the real anchor functions, not asserted by fiat;
the bounded update only decides a near-tie, which is the honest and intended
property of a small step size.

**Factual adaptation** (`scn_show_003`-modelled: finance email raises the cap
to $6,600, narrows exclusivity to 30 days with a Ridgeway carve-out, and the
creator's stated price conditions are met):

| | Recommended | Weights version | Blocked |
|---|---|---|---|
| before | `act_usage_renewal_instead_of_perpetual` (0.72846) | `weights_v1` | `accept_terms` |
| after | `act_accept_terms_as_offered` (0.76400) | `weights_v1` | none |

Five fact changes are reported (`budget.cents`, `compensation.cents`,
`creator_consent.campaign`, `exclusivity.duration_days`,
`usage_rights.compensation_cents`), `change_kind = factual`, weights fixed.

**No-op invariance:** an immaterial event leaves `change_kind = noop` and the
recommendation unchanged; `wrong_blocker` / `insufficient_evidence` feedback
leave the weights version and ranking unchanged.

## 7. Assumptions and limitations

* `ActionContext` derives operational facts from claim naming conventions
  (`usage_rights`, `budget`, `exclusivity`, ...). W1 can pass richer explicit
  overrides; the derivation is a bridge, not a second reconstruction engine.
* Price figures in candidates are proposals anchored on stated fees/floors or
  a documented heuristic (25% of the anchor), never predicted outcomes.
* Progress/safety/time tables are transparent expert heuristics; they are not
  learned and not calibrated.
* Preference learning is deterministic and bounded; it intentionally cannot
  overturn a large score gap.
* The optional LLM path is exercised with the deterministic mock only. Real
  provider behavior is W7's responsibility; malformed output, provider errors
  and injection attempts are tested.
* W3's corpus integration test rebuilds neutral states from `DealBundle`
  terms and never reads hidden labels or W4's held-out corpus.

## 8. Open contract dependencies

* W0 contracts are sufficient for the implemented surface; no contract change
  is requested. `Decision.explanation.summary` carries approval-tier and
  consent text so W6 can render it without inventing conclusions.
* `PreferenceSnapshot.updates` models one update batch per snapshot; history
  is W2-internal (`PreferenceManager.history`) until W5 persists it.
* W1 must supply a `DealState` whose claim subjects follow the documented
  conventions (or pass `ActionContext` overrides); W5 persists snapshots and
  policies.

## 9. Integration guidance

* **W1:** call `propose_actions` / `validate_candidates` / `rank` from
  `pipeline.py`, or `build_cycle` for the whole W2 slice. Pass the
  `DiagnosisResult` to validation - several rules use it (post-rejection,
  blind nudge).
* **W4:** `Decision.checks`, `RankingResult.ranked` (admissible only),
  `DecisionDiff.change_kind` and `PreferenceSnapshot.updates` are the scoring
  surfaces. Use `engine.propose_actions(use_llm=False)` for the rules-only
  baseline. Never present these as Arena accuracy.
* **W5:** persist `Decision`, `DecisionFeedback`, `PreferenceSnapshot`
  versions and `Policy` rows; rehydrate `PreferenceManager` history for
  rollback. `ActionContext.policies` accepts stored `Policy` rows.
* **W6:** render `candidates` with `approval_tier` / `requires_creator_consent`
  badges, blocked checks with their policy ids, `ranking.components` (label
  `relationship_risk` as "Relationship safety (higher = safer)"), Pareto ids,
  `explanation.what_would_change` and the diff's `change_kind`.

## 10. Verification

From `backend/`:

```powershell
python -m pytest tests/actions -q     # 118 focused W2 tests
python -m pytest -q                  # 137 backend tests total
ruff check app/actions tests/actions  # clean
```
