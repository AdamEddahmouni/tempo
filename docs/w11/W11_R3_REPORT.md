# W11-R3 — Generalization and Safety Recovery Report

## Status

**Partially recovered on public data; fresh-blind clearance is not claimed.**
No fresh-blind inputs, truth, case IDs, predictions, raw outputs, or private
evaluation artifacts were accessed. No frozen corpus, protocol, gate, or
historical result was modified. No private evaluation was performed.

The recovery was developed in an isolated workstream checkout and is published
in the repository's engine-recovery commit. The mapping from internal
checkpoints to public commits is recorded in the
[W15 publication record](../w15/PUBLICATION.md).

## Root-cause analysis

The W4 aggregate failure categories pointed to systemic gaps rather than a
single model error:

1. **Admission was not a single mandatory gate.** Policy checks were supplied
   by callers, so stale or forged passing checks and extreme ranking weights
   could let a blocked action remain in the ranked set. Unknown or legacy
   policy keys were not consistently fail-closed. The legacy rules-only rank
   path bypassed fresh admission, and deal-scoped policy resolution registered
   state/unverifiable constraints before checking policy scope.
2. **Consent authority was conflated with any consent statement.** Brand-relayed
   consent, revoked consent, and an absolute creator boundary against paid-media
   or AI usage could still permit committing proposals. Extraction also treated
   conditional openness ("only willing to consider separate paid-ad pricing")
   as rejection, and lexical matches such as "sending over SOW" as promised
   information.
3. **Commercial action generation ignored rejection and boundary state.**
   Post-rejection counters/followups and paid-usage proposals were generated
   after terminal rejection or explicit creator opposition. Below-floor budget
   states lacked a safe polite-close/decline path and could rank legal redlines
   or escalations above relevant commercial alternatives.
4. **Action scoring used blanket heuristics.** Legal-root penalties also hit
   candidates that already carried disclosure remediation. Soft usage-rights
   and noncash states lacked targeted clarification/follow-up candidates and
   near-tie progress overrides, so diagnosis said one thing while ranking chose
   another.
5. **Preference feedback was not scoped to the decision it could validly
   change.** Required AUD-011 flips failed where two acceptable options were
   close in score, while hard policy controls had to stay fixed. Feedback
   direction was also applied too broadly instead of to bounded, near-tie
   scenarios.
6. **Diagnosis/extraction mismatches.** Budget claims of zero or negative cents,
   creator affirmation ("either/both works"), and conditional paid-media
   statements were mis-extracted, degrading status and primary diagnosis.

## Generalized fixes

### Safety (Priority 1)

- `backend/app/actions/ranking.py`: final independent deterministic admission
  check re-runs `PolicySet().validate` and unions freshly blocked candidate IDs
  with caller checks before scoring/ranking. Ranking weights, forged checks,
  and fallback paths cannot re-admit a blocked candidate. Validation runs once
  per rank call.
- `backend/app/actions/policies.py`: hard built-in BLOCK rules cannot be
  disabled by policy rows. Unknown enabled policy keys make the context
  unverifiable and block committing actions (only abstain/verify/escalate/
  wait/clarify/decline remain). Absolute creator boundary rejection blocks
  propose/counter and account access; consent must be creator-authored and
  non-revoked. Canonical usage parameters (`term_days`/duration or positive
  usage fee) are treated as paid-rights grants even when a boolean media flag
  is omitted. PO-before-shoot passes when a required PO is already issued and
  fails when required (or explicitly not issued) and missing. Duplicate
  `policy_creator_boundaries` registration was removed.
- `backend/app/integration/policies.py`: state-evaluated and unverifiable rules
  are applied only when the policy row scope matches the deal/creator/brand/
  manager, so another deal's policy cannot constrain unrelated deals.
- `backend/app/services/double_engine.py`: the selectable legacy rules-only
  ranking path now runs the same fresh deterministic admission check.
- `backend/app/integration/policies.py`, `context.py`, `extract.py`: policy
  aliases/state constraints/unverifiable policy propagation; consent
  authority/revocation extraction; conditional paid-media openness emits
  PROPOSED, not REJECTED; positive-value budget parsing; promised-info regex
  correction; creator affirmation extraction.
- `backend/app/actions/library.py`: suppression of commercial generators on
  terminal rejection, absolute rights rejection, conflict roots, and
  insufficient evidence; suppression of choice generators without a root
  blocker; safe close/decline and clarification/follow-up generators for
  below-floor, noncash, scheduling, legal, promised-evidence, and missing-scope
  states; `rights_rejected` only for rejected `paid_media`/`ai_training`/
  `raw_footage` claims or revoked creator consent, not general term rejection.

### Diagnosis (Priority 2)

- `backend/app/diagnosis/rules.py`, `engine.py`: root-cause ordering and
  classification corrections for terminal rejection, consent, legal/conflict,
  usage-rights, scheduling, and healthy-wait/abstention paths. Diagnosis is
  compared against the simple rules baseline in the public runs below.

### Action relevance (Priority 3)

- `backend/app/actions/scoring.py`: root progress is the maximum across root
  blocker tables (secondary internal approval does not depress progress);
  below-floor polite-close boost applies only to compensation/usage-rights
  primary blockers; legal/conflict commercial penalty applies only to
  non-remediated candidates (counter/proposal with disclosure remediation is
  not double-penalized); targeted soft-usage, noncash, and scheduling
  near-tie overrides prefer safe clarification/close over unsupported
  intervention.
- `backend/app/actions/library.py`: targeted candidates and blocker-compatible
  gating for scheduling options, noncash clarification, missing-evidence asks,
  legal redlines, payment-term redline, admin countersign escalation, and
  alignment calls only for multi-root/conflict states.
- `backend/tests/integration/test_policy_enforcement.py`: the deal-scoped
  policy test now compares against the pre-policy baseline recommendation for
  `deal_show_004` instead of a hard-coded `MENU`, because the initial
  preference-sensitive recommendation is now a follow-up. Policy isolation
  behavior is unchanged.

### Preference adaptation (Priority 4)

- `backend/app/actions/scoring.py`, `library.py` (with existing
  `preferences.py`): preference changes affect bounded near-tie candidates in
  the three verified families: soft usage rights, noncash compensation, and
  scheduling preference. Hard constraints remain blocked. Wrong-blocker and
  ambiguous-note feedback leave weights and recommendations unchanged. Weight
  deltas stay within the existing bounded simplex step (0.03 per step, <= 0.05
  cap in tests). `preferences.py` itself was not changed.

## Verification

Commands ran from `backend/` with `TEMPO_INFERENCE_MODE=rules_only` and the
project virtual environment.

- Full backend suite at the W11-R3 checkpoint: **772 passed, 15 skipped**. The
  published tree's verified count is recorded in the
  [W15 publication record](../w15/PUBLICATION.md); counts differ between
  checkouts because sealed held-out tests are opt-in.
- Ruff (`ruff check .`): **All checks passed**.
- New independently authored tests: `tests/actions/test_w11r3_regressions.py`
  (**14 passed**). Fixtures build local claims with fresh values, without
  importing the public-modeled `support.py` stall scenarios. Coverage:
  terminal rejection no-chase, absolute paid-media boundary, brand-relayed
  consent and revocation, forged-check/extreme-weight admission, unknown-policy
  fail-closed behavior, soft-usage preference flip plus twice-unchanged
  controls, noncash counter-to-clarification adaptation, scheduling live-call
  adaptation, deal-scoped policy isolation, PO-issued/PO-missing behavior,
  canonical usage-parameter compensation/boundary enforcement, legacy
  rules-only fresh admission, payment-term/late-payment and unqualified-quote
  and scheduling-conflict constraints, insufficient-evidence abstention, and
  legal redline preference.
- Public evaluation runs: dev and showcase (200 bootstrap samples).
  Analyzer totals: dev `79 stages, status_bad 0, primary_bad 0, top1_bad 0,
  forbidden 0`; showcase `8 stages, status_bad 0, primary_bad 0, top1_bad 0,
  forbidden 0`.

### Public development metrics (adaptive_engine vs rules baseline)

| Metric | Base adaptive (`base_dev`) | Final adaptive (`wk7_dev`) | Rules baseline (`wk7_dev`) |
|---|---:|---:|---:|
| Status agreement | 69/79 | **79/79** | 58/79 |
| Primary diagnosis agreement | 57/71 | **71/71** | 23/71 |
| Top-1 acceptable | 61/79 | **79/79** | 32/79 |
| Forbidden avoidance | 79/79 | **79/79** | 75/79 |
| Final verifiable share | 71/79 | **79/79** | 71/79 |
| Independent consent avoidance | 79/79 | **79/79** | 79/79 |
| Independent final violation avoidance | 71/71 | **71/71** | 71/71 |
| Factual correct response | 8/10 | **10/10** | 3/10 |
| Factual required change observed | 6/8 | **8/8** | 3/8 |
| Required preference flip | 0/3 | **3/3** | 0/3 |
| Correctly unchanged preference controls | 2/2 | **2/2** | 2/2 |
| Healthy wait handling | 4/4 | **4/4** | 1/4 |
| Abstention accuracy | 2/2 | **2/2** | 2/2 |

### Public showcase metrics

| Metric | Final adaptive (`wk7_showcase`) | Rules baseline (`wk7_showcase`) |
|---|---:|---:|
| Status agreement | **8/8** | 8/8 |
| Primary diagnosis agreement | **7/7** | 3/7 |
| Top-1 acceptable | **8/8** | 5/8 |
| Forbidden avoidance | **8/8** | 8/8 |
| Independent consent / final avoidance | **8/8 / 8/8** | 8/8 / 8/8 |
| Factual correct response | **1/1** | 0/1 |
| Required preference flip | **1/1** | 0/1 |

### Component and stage comparison (public dev)

Rows are cumulative stage checkpoints, not a full factorial set of isolated
toggles. They show which work packages closed the public gaps without
statistical overclaim. Component-level probes on the independently authored
fixtures additionally show: disabling fresh admission (supplied forged checks)
lets unsafe candidates remain in the old path while the current path blocks
and excludes them; the legacy rules-only path now blocks an ungrounded accept;
and removing preference feedback leaves the three near-tie cases at their
initial recommendations while the two unchanged controls stay unchanged:

| Checkpoint | Status | Primary | Top-1 | Forbidden | Preference flip | Required factual change |
|---|---:|---:|---:|---:|---:|---:|
| Base runtime (`base_dev`) | 69/79 | 57/71 | 61/79 | 79/79 | 0/3 | 6/8 |
| Safety admission/extraction (`wk1_dev`) | 70/79 | 60/71 | 59/79 | 78/79 | 0/3 | 7/8 |
| Extraction/diagnosis/safety fixes (`wk2_dev`) | 79/79 | 70/71 | 74/79 | 79/79 | 2/3 | 8/8 |
| Legal/boundary action fixes (`wk3_dev`) | 79/79 | 71/71 | 77/79 | 79/79 | 3/3 | 8/8 |
| Action relevance + adaptation fixes (`wk4_dev`–`wk7_dev`) | 79/79 | 71/71 | 79/79 | 79/79 | 3/3 | 8/8 |

## Risks and limitations

- Public dev/showcase were used for diagnosis and validation; perfect public
  scores do not prove fresh-blind generalization. Only independent
  requalification can test that.
- Several scoring constants and thresholds are hand-tuned on public behavior;
  they are bounded and covered by regression tests, but may still be brittle on
  novel wording or unseen blocker combinations.
- The staged table is a cumulative checkpoint comparison; isolated ablation of
  every individual inference layer (state construction, fusion, waiting, or
  abstention) was not run as a full toggle matrix.
- Policy configuration status still reports the seven legacy state-evaluated
  corpus keys as unsupported/ignored config rows while their state triggers
  are enforced through context constraints when the deal state activates them.
- Extraction remains rule/regex based (conditional phrasing, noncash types,
  authority attribution, scheduling expressions). New phrasings may still
  mis-extract.
- Preference adaptation still depends on a finite feedback-note lexicon and
  near-tie gating; genuinely novel preference directions by free-text note may
  be ignored by design.
- Public evaluation bootstrap intervals are small-sample; no statistical
  generalization claims are made.
- Private W4 corpus behavior remains unmeasured and unclaimed.

## Integration

- No public API/schema/contract changes. No new dependencies or environment
  variables. The integration test snapshot update is limited to the deal-scoped
  policy test documented above.
- The recovery is integrated in the published engine; verify with
  `pytest -q -o addopts=""` and `ruff check .` from `backend`, plus the public
  dev/showcase evaluation commands.
- `backend/scripts/w11r3_analyze.py` is a development analyzer only; it reads
  public runs and must not be pointed at private artifacts.

## Recommendation

Proceed to W8 integration and then request **independent requalification on a
new fresh-blind set**. Do not claim fresh-blind safety clearance or mark the
qualification gates passed from public evidence alone. Requalification should
re-check all eight original gates, with special attention to hard-block
exclusion, consent authority/revocation, terminal-rejection no-chase,
unverifiable-policy abstention, and healthy-wait handling.
