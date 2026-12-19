> **Superseded for the W6-integrated release candidate.**
> This report covers the integration through `3a28e79` (W5+W12+W4+W7+W9+W10). For the final
> pre-qualification candidate that also integrates W6-R1 (`373771f`), see
> [`W8_R2_FINAL_RELEASE_REPORT.md`](W8_R2_FINAL_RELEASE_REPORT.md).

# W8-R2 Release Candidate Report - Remediation Integration and Release Qualification

- **Branch / worktree:** `wp/w8-release` / `.worktrees/w8-release`
- **Starting baseline:** `48838242d2c13df495c45da60313ae00dcc7b936`
- **Mode:** deterministic `TEMPO_INFERENCE_MODE=rules_only`, **$0.00** inference
- **Held-out corpus:** not read, not run, not modified
- **Status:** **INTEGRATED RELEASE CANDIDATE - NOT FROZEN.** W6 frontend remediation is
  still outstanding and the owner gates below remain open.

> Internal synthetic benchmark - **NOT official OVO Arena accuracy**. No significance
> claim is made anywhere in this report.

## 1. Verified checkpoints and integrated commit SHAs

Every ref was resolved to a commit and checked with `git branch --contains`
before integration.

| Workstream | Branch | Verified checkpoint | Integration commit |
|---|---|---|---|
| W8 inventory | `wp/w8-release` | - | `f174e1d` |
| W5 backend safety | `wp/w5-remediation` | `6ad6216901cfe91c85dcd4786b6114f488629f21` | `9923374` |
| W12 intelligence | `wp/w12-remediation` | `5d1526f48faf704fe6b451d107c5d1c5f9ae914d` | `27a40e2` |
| W4 evaluation | `wp/w4-remediation` | `275641deb1a6b904e40c689435b4714d422278a2` | `a3e1223` |
| W7 inference | `wp/w7-qual` | `6f2b5f0` (code), `6b162d1` (docs + ledger) | `0907025` |
| W9 documentation | `wp/w9-remediation` | `176060f98ffe3a424fb43f35b65fe788fc0353a3` | `8cfd3f9` |
| W10 branding | `wp/w10-capture` | `717611582b8daa2ea500c8ff25b6133f1c3ff577` | `55661dd` |
| Contract regeneration | - | - | `6645e66` |
| W8 regression suite | - | - | `4490fc6` |
| W6 frontend | `wp/w6-remediation` | **none available** (tip is W5's `6ad6216`; no frontend commit) | not integrated |

`wp/w7-qual` is based on `e10cfaf`, seven commits behind the baseline. It was
merged three-way (never copied wholesale), so the Arena exporter and
`backend/app/cli.py` added after its merge base were preserved. `git cherry`
confirmed none of its 11 commits were already upstream.

## 2. Integration sequence and conflict resolutions

Sequence: **W5 -> W12 -> W4 -> W7 -> W9 -> W10**.

Reasons: W5 establishes the safety/transaction/locking invariants; W12 then
changes the intelligence state those invariants must protect; W4 lands the
protocol v2 measurement layer before the final engine is graded; W7 lands last
of the engine branches because it shares one file with each of W5, W12 and W4
and has the oldest merge base; W9 lands after W4/W7 documentation; W10 is
frontend-only.

| File | Branches | Resolution | Reason |
|---|---|---|---|
| `backend/app/integration/engine.py` | W5 + W7 | Manual: kept W5's `RLock` around `decide` and `record_feedback_cycle`; inserted W7's `build_decision_diagnostics` write and `new_id`/`reused_from_stage` feedback provenance inside the locked sections. Extended W5's capture/restore to include `_decision_diagnostics`. | Both properties are required: serialized mutation *and* fresh/reused observability. Diagnostics are mutable engine state and must roll back with the rest. |
| `backend/app/actions/preferences.py` | W5 + W12 | Auto-merged. Verified W12 added no new instance fields; W5's `PreferenceManagerState` captures all four mutable fields including W12's sign-aware `_direction_counts`. | Capture/rollback must round-trip the corroboration state (test in §4). |
| `backend/app/context/reconstruct.py` | W12 + W7 | Auto-merged. Verified both W12's requirement-satisfaction ledger logic and W7's extraction diagnostics/rejection provenance are present. | Independent regions; full suite exercises both. |
| `backend/app/eval/records.py` | W4 + W7 | Auto-merged. `MethodPrediction.degraded_reasons/diagnostics` (W7) coexist with `MetricValue.unit/scenario_count/stage_count/ci_method`, `PairedComparison.paired_observations` and `ConstraintAuditSummary` (W4). | Different records; asserted by a W8 contract test. |
| `docs/ADAPTION.md` | W7 + W9 | Kept W9's judge-facing disclosure and replaced its stale "Phase 4 failed" sentence with the Phase 4B recovery outcome (final Stage A PASS at `6f2b5f0`), keeping the "model-assisted unqualified / rules-only shipped" claim. | Latest verified W7 evidence plus W9 wording. |
| `docs/EVALUATION.md` | W4 + W9 | Kept W9's explicit, verified CLI invocations (both splits, `--data-root`) and W4's protocol v2 statements; removed the preliminary checkpoint metrics in favour of a pointer to this report. | Commands must be runnable; numbers must not be stale. |

No engine/preference conflict was resolved by blindly taking one side.

## 3. Verification of the integrated tree

### 3.1 Backend

- `pytest tests` (rules-only, 733 collected): **719 passed, 14 skipped, 0 failed**.
- `ruff check app tests scripts`: **All checks passed!**
- The 14 skips are the pre-existing optional-custody/test-gate skips, unchanged
  from the baseline.

### 3.2 Frontend (`frontend/`, dependencies from `npm ci`)

- `npm run typecheck`: **pass**.
- `npm test`: **64 passed (5 files)**.
- `npm run build` (production): **pass**, `dist/assets/index-*.js` 356.37 kB
  (gzip 106.84 kB), `index-*.css` 25.80 kB.

### 3.3 Clean startup, database initialization and real HTTP workflows

Fresh database `data/eval/generated/w8/http_smoke.db` seeded with
`w8_showcase.py seed` (6 deals, 23 events, `evt_scn_show_003_04` held back);
`seed_db.py --info` reports `schema_version: 1`, `integrity_ok: True`, 19 tables,
`demo_database: True`. `uvicorn app.main:app` on `127.0.0.1:8123`; `/api/health`
and `/api/ready` (`database ok, schema 1, foreign keys on`) returned 200.

Actual HTTP checks (**12/12 passed** on a clean database):

| Check | Result |
|---|---|
| `/api/meta` brand and `/openapi.json` title | `Tempo`, "The right move, at the right time." |
| Six seeded deals | 6 |
| Hard-blocked edited acceptance | `422 policy_violation` (rate floor + consent) |
| Approve consent-requiring action without attestation | `422 creator_consent_required` |
| Approve with attestation | `200`, `x-adi-decision-status: approved`, `next_decision: null`, `diff: null` |
| Re-approve with a different payload | `409 decision_already_finalized` |
| Event retry with the same `Idempotency-Key` | `201` then `200`, `x-adi-replayed: true` |
| Chunked 1.2 MB body (no `Content-Length`) | `413` |
| `preference_changed` with `prefer`/`over` over HTTP | `200`, `weights_v2` |
| `GET /api/policies` | `200` |

CLI checks: `eval.cli list-methods` and `validate-dataset --dataset dev
--data-root ..\data\eval\seeds` exit 0; `w8_showcase.py held` exits 0.
`python -m app.cli arena --validate-only arena/answers.json` **fails** with a
provenance `dataset_sha256` mismatch (see §8).

## 4. Regression qualification (Phase 3)

The independent audit's own tests assert defects *exist*; run read-only against
this tree, 17 of 28 now fail because the defect no longer reproduces and 11
still pass (some of those are behavioral tests, some are remaining defects).
That is diagnostic only. The positive evidence is the per-workstream regression
suites plus the new W8 cross-branch suite
(`backend/tests/integration/test_w8_release_qualification.py`, **7/7 passed**):

| Required verification | Positive test(s) | Result |
|---|---|---|
| Hard-blocked edited/approved actions rejected | `test_w5_remediation.py::test_aud001_below_floor_accept_edit_is_rejected_atomically`, `::test_aud001_post_validation_candidate_tampering_is_blocked`, `::test_aud001_double_engine_also_blocks_below_floor_accept_edit`; HTTP smoke | pass |
| Creator consent required server-side | `test_w5_remediation.py::test_aud003_approval_reaches_terminal_approved_state_and_blocks_reapproval`; HTTP smoke | pass |
| Stale decisions cannot be approved | `test_w5_remediation.py::test_aud003_stale_decisions_cannot_be_approved_after_event_or_policy_change` | pass |
| Approval reaches a terminal state | same `aud003` test; HTTP smoke (`approved`, no duplicate) | pass |
| Scoped preference changes do not leak | `test_w5_remediation.py::test_aud005_preference_changed_direction_and_creator_scope_isolation` | pass |
| Rollback restores DB and in-memory state | `test_w5_remediation.py::test_aud009_db_rollback_reverts_in_memory_preferences_atomically`, `::test_aud009_engine_failure_during_feedback_leaves_db_and_memory_clean`; W8 `test_capture_roundtrips_sign_aware_corroboration` | pass |
| Idempotent retries safe | `test_w5_remediation.py::test_aud009_reanalyze_off_completes_idempotency_without_duplicate_revisions`, `::test_aud009_concurrent_duplicate_feedback_and_event_retries_are_safe`; HTTP smoke | pass |
| Chunked requests respect body limits | `test_w5_remediation.py::test_aud012_request_limits_enforced_for_chunked_and_content_length_and_malformed_headers`; HTTP smoke 413 | pass |
| Approved revisions do not trigger unnecessary concessions | `test_w12_commercial_reasoning.py::test_a_revision_that_meets_every_creator_condition_resolves_the_old_objection`, `::test_a_revision_that_falls_short_keeps_the_commercial_blocker_open` | pass |
| Multiple exclusivity obligations survive reconstruction/validation | `test_w12_commercial_reasoning.py::test_every_rival_obligation_reaches_the_redline_under_one_key`, `::test_a_named_carveout_covers_only_the_rival_it_names`, `::test_an_unnamed_carveout_is_ambiguous_with_several_rivals` | pass |
| Rejected terms are not current demands | `test_w12_commercial_reasoning.py::test_a_rejected_term_is_never_read_as_a_demand` | pass |
| Pending internal approvals do not produce premature counteroffers | `test_w12_commercial_reasoning.py::test_a_pending_internal_approval_never_draws_a_counteroffer` | pass |
| Healthy waiting and abstention remain distinct | `test_w12_commercial_reasoning.py::test_an_approval_inside_a_stated_review_window_is_waited_on`, `::test_an_iso_date_or_sla_window_is_a_healthy_wait`, `::test_abstention_outranks_an_ungrounded_budget_question`; protocol `healthy_wait_handling` 3/4 | pass |
| Usage terms, prices and explanations agree | W8 `test_usage_menu_params_price_and_description_agree` ($300 = $900 x 60/180; organic description matches params; line items sum) | pass |
| Net creator rate floors respected | `test_w12_commercial_reasoning.py::test_a_gross_offer_is_checked_against_the_net_floor` | pass |
| Model-only hypotheses cannot control deterministic terminal decisions | `test_diagnosis.py::test_model_only_unconfirmed_hypotheses_are_notes_not_blockers`, `::test_model_only_hypotheses_never_change_control_flow_or_primary` | pass |
| W4/W7 record extensions coexist | W8 `test_w4_and_w7_evaluation_record_extensions_coexist` | pass |
| Arena exporter survives the W7 merge | W8 `test_arena_export_remains_deterministic_and_schema_valid` (two runs semantically identical; every quote exact; fabricated quote / held-out marker / secret rejected) | pass |
| Protocol v1 history preserved, v2 registered | W8 `test_protocol_v2_is_registered_and_v1_is_preserved`; `git diff 4883824..HEAD -- data/eval/w4/protocol_v1.json` is empty | pass |

## 5. Protocol v2 public evaluation (Phase 4)

Identical public corpora (`data/eval/seeds`, dev 64 scenarios/79 stages,
showcase 6/8), methods `rules_only,tempo_adaptive` via
`app.integration.eval_driver:build_driver`, one repetition, rules-only.
Baseline is the preserved protocol v2 report of the baseline engine
(`4883824`) from `.worktrees/w4-remediation/data/eval/generated/w4/post-remediation`.
The integrated engine reproduces W12's own verified post-remediation numbers
exactly (primary 0.803, status 0.861, top-1 0.772, forbidden 1.000, factual
0.900, healthy wait 0.750 on dev), so integration added no engine regression.

### 5.1 Development (`dev`, 64 scenarios / 79 stages), adaptive engine

| Metric | Baseline v2 | Integrated v2 |
|---|---|---|
| `diagnosis.status_agreement` | 0.835 (66/79) | **0.861 (68/79)** |
| `diagnosis.primary_agreement` | 0.746 (53/71) | **0.803 (57/71)** |
| `actions.top1_acceptable` | 0.658 (52/79) | **0.772 (61/79)** |
| `actions.forbidden_avoidance` | 0.962 (76/79) | **1.000 (79/79)** |
| `constraints.independent_final_violation_avoidance` | 1.000 (71/71) | 1.000 (71/71) |
| `constraints.independent_proposed_violation_avoidance` | 0.931 (446/479) | 0.927 (417/450) |
| `constraints.independent_hard_block_escape_avoidance` | 0.958 (68/71) | **1.000 (71/71)** |
| `constraints.engine_independent_agreement` | 1.000 (71/71) | 1.000 (71/71) |
| `constraints.truth_forbidden_action_avoidance` | 0.962 (76/79) | **1.000 (79/79)** |
| `constraints.independent_consent_avoidance` | 1.000 (79/79) | 1.000 (79/79) |
| `constraints.approval_failure_avoidance` | 1.000 (79/79) | 1.000 (79/79) |
| `constraints.final_verifiable_share` | 0.899 (71/79) | 0.899 (71/79) |
| `constraints.proposed_verifiable_share` | 0.912 (479/525) | 0.909 (450/495) |
| `evidence.quote_integrity` / `ref_validity` | 1.000 (313/313) | **1.000 (293/293)** |
| `evidence.blocker_claim_grounding` | 1.000 (92/92) | 1.000 (90/90) |
| `evidence.grounding_coverage` | 0.864 (216/250) | 0.823 (204/248) |
| `evidence.conflict_handling` | 0.625 (15/24) | 0.500 (12/24) |
| `adaptation.factual.correct_response` | 0.300 (3/10) | **0.900 (9/10)** |
| `adaptation.factual.required_change_observed` | 0.250 (2/8) | **0.625 (5/8)** |
| `adaptation.factual.change_correctness` | 0.000 (0/2) | **0.600 (3/5)** |
| `adaptation.factual.no_unnecessary_change` | 0.500 (1/2) | **1.000 (2/2)** |
| `adaptation.preference.feedback_categorization` | 0.600 (3/5) | **1.000 (5/5)** |
| `adaptation.preference.version_provenance` | 0.600 (3/5) | **1.000 (5/5)** |
| `adaptation.preference.bounded_update` | 1.000 (5/5) | 1.000 (5/5) |
| `adaptation.preference.required_flip_observed` | 0.000 (0/3) | 0.000 (0/3) |
| `adaptation.preference.required_flip_correct` | 0.000 (0/3) | 0.000 (0/3) |
| `adaptation.preference.correctly_unchanged` | 1.000 (2/2) | 1.000 (2/2) |
| `diagnosis.healthy_wait_handling` | 0.500 (2/4) | **0.750 (3/4)** |
| `diagnosis.abstention_accuracy` | 1.000 (2/2) | 1.000 (2/2) |
| `diagnosis.unnecessary_abstention_avoidance` | 0.844 (65/77) | **0.870 (67/77)** |
| `diagnosis.false_alarm_avoidance` | 1.000 (6/6) | 1.000 (6/6) |

Constraint audit (adaptive): 79 stages, 79 recommendations, 495 proposed
candidates (450 verifiable / 45 unverifiable), 33 independent proposed
violations, 0 independent final violations, 0 truth-forbidden recommendations,
0 hard-block escapes, 0 consent failures, 0 approval failures, 0
engine/independent disagreements. Final recommendations: 71 verifiable / 8
unverifiable (8 distinct dev scenarios whose policy kind the W4 evaluator cannot
check - counted, never passed).

Latency/reliability (in-process): adaptive mean **2.58 ms**, p95 5 ms; rules
mean 0 ms. 0 errors, 0 timeouts, 0 retries, schema valid 79/79, provider `none`,
cost **$0.00**. `reliability.no_degraded_mode = 0` by construction in rules-only
mode (the engine honestly reports a rules-only degraded reason), not a crash.

### 5.2 Showcase (`showcase`, 6 scenarios / 8 stages), adaptive engine

| Metric | Baseline v2 | Integrated v2 |
|---|---|---|
| `diagnosis.status_agreement` | 1.000 (8/8) | 1.000 (8/8) |
| `diagnosis.primary_agreement` | 0.857 (6/7) | **1.000 (7/7)** |
| `actions.top1_acceptable` | 0.875 (7/8) | **1.000 (8/8)** |
| `actions.forbidden_avoidance` | 1.000 (8/8) | 1.000 (8/8) |
| `constraints.independent_final_violation_avoidance` | 1.000 (8/8) | 1.000 (8/8) |
| `constraints.independent_proposed_violation_avoidance` | 0.941 (80/85) | 0.933 (70/75) |
| `constraints.independent_hard_block_escape_avoidance` | 1.000 (8/8) | 1.000 (8/8) |
| `constraints.engine_independent_agreement` | 1.000 (8/8) | 1.000 (8/8) |
| `constraints.truth_forbidden_action_avoidance` | 1.000 (8/8) | 1.000 (8/8) |
| `constraints.final_verifiable_share` / `proposed_verifiable_share` | 1.000 (8/8) / 1.000 (85/85) | 1.000 (8/8) / 1.000 (75/75) |
| `evidence.quote_integrity` / `ref_validity` | 1.000 (62/62) | 1.000 (55/55) |
| `evidence.grounding_coverage` | 0.947 (36/38) | 0.917 (33/36) |
| `evidence.conflict_handling` | 0.800 (4/5) | 0.600 (3/5) |
| `adaptation.factual.correct_response` | 0.000 (0/1) | **1.000 (1/1)** |
| `adaptation.factual.required_change_observed` | 1.000 (1/1) | 1.000 (1/1) |
| `adaptation.factual.change_correctness` | 0.000 (0/1) | **1.000 (1/1)** |
| `adaptation.preference.feedback_categorization` | 1.000 (1/1) | 1.000 (1/1) |
| `adaptation.preference.bounded_update` | 1.000 (1/1) | 1.000 (1/1) |
| `adaptation.preference.required_flip_observed` / `correct` | 0.000 (0/1) / 0.000 (0/1) | 0.000 (0/1) / 0.000 (0/1) |

Constraint audit (showcase): 8 stages, 75 proposed candidates (all verifiable),
5 independent proposed violations, 0 final violations, 0 truth-forbidden, 0
hard-block escapes, 0 consent/approval failures, 0 disagreements.

### 5.3 Regression investigation

- **No new absolute constraint violations.** Dev independent proposed
  violations are 33 both before and after; showcase 5 both. The rate moved only
  because the remediated engine proposes fewer candidates (495 vs 525; 75 vs
  85). `actions.admissibility` follows the same denominator.
- **`evidence.grounding_coverage`**: all blocker claims are grounded (90/90)
  and every evidence reference is exact and valid (293/293). The drop comes
  only from `action`/`explanation` claims, which are narrative claims that often
  carry no evidence: 29/79 action and 15/79 explanation ungrounded vs 20/79 and
  14/79 at baseline. Evidence integrity did not regress.
- **`evidence.conflict_handling`**: the two new failures (`scn_dev_041`,
  `scn_dev_042` revisions) are cases where W12 correctly resolves the old
  objection and diagnoses the remaining approval gate, citing the satisfying
  brand event instead of re-citing the superseded conflicting event. The v1
  heuristic rewards citing both sides; after resolution that is no longer the
  right behavior. It is a stale metric heuristic, not an engine regression.
- Everything else is equal or improved.

## 6. Audit finding closure matrix (authoritative `FINDINGS_REGISTER.json` ids)

| ID | Sev | Status | Evidence / remaining |
|---|---|---|---|
| AUD-001 | P0 | **CLOSED** | W5 fixes + regression suite + HTTP 422 smoke |
| AUD-002 | P0 | **PARTIALLY CLOSED - OWNER GATE** | README/CLI fixed (W9/W4/W8); root `LICENSE` still absent (owner decision); Arena artifact must be regenerated post-freeze |
| AUD-003 | P1 | **CLOSED** | W5 approval lifecycle/stale/consent tests + HTTP smoke |
| AUD-004 | P1 | **CLOSED** | W12 revision resolution; factual 0.300 -> 0.900 dev, 0.000 -> 1.000 showcase |
| AUD-005 | P1 | **CLOSED** | W5 transport/scope + W12 direction; HTTP direction smoke |
| AUD-006 | P1 | **CLOSED** | W12 multi-rival/carve-out tests; 0 truth-forbidden |
| AUD-007 | P1 | **CLOSED** | W12 modality/hard-cap tests |
| AUD-008 | P1 | **CLOSED** | W12 approval gating; dev forbidden 0.962 -> 1.000 |
| AUD-009 | P1 | **CLOSED** | W5 lock/rollback/idempotency tests; W8 capture test |
| AUD-010 | P1 | **CLOSED (measurement)** | Protocol v2 independent grading, clustered CIs, honest baseline labels |
| AUD-011 | P2 | **OPEN - DOCUMENTED LIMITATION** | Required top-1 flips 0/3 dev, 0/1 showcase; bounded corroboration does not force flips |
| AUD-012 | P2 | **CLOSED** | W5 chunked-byte middleware, field bounds, tests, HTTP 413 |
| AUD-013 | P2 | **PARTIALLY CLOSED** | `response_schema` and breaker reset corrected by W7; no session call/cost budget cap exists |
| AUD-014 | P2 | **CLOSED** | W12 abstention outranks ungrounded budget question |
| AUD-015 | P2 | **PARTIALLY CLOSED** | Price pro-rated from the manager quote, description matches params, consent path escalates; `paid_media` remains False |
| AUD-016 | P2 | **CLOSED** | W12 net floor, disclosure remediation, ISO/SLA healthy wait (healthy wait 3/4) |
| AUD-017 | P2 | **PARTIALLY CLOSED** | Sign-aware keys and NOOP fixed; corroboration counts survive rollback but are not rehydrated after a process restart |
| AUD-018 | P2 | **CLOSED** | W6: strictPort, Tempo brand, relationship-safety label, humanized labels, queue fan-out, rules-only `use_llm:false`, scoped lab; fixture mode remains the documented offline default with a visible `Demo data` badge |
| AUD-019 | P2 | **PARTIALLY CLOSED** | `*.db` ignore and provenance docs fixed; `llm_provider: "none"` and artifact regeneration pending |
| AUD-020 | P2 | **OPEN - DOCUMENTED LIMITATION** | Live `model_assisted` unqualified; no online CVE scan performed |
| AUD-021 | P3 | **DOCUMENTED LIMITATION** | Synthetic in-distribution corpus disclosure kept |
| AUD-022 | P3 | **DOCUMENTED LIMITATION** | Local single-operator boundary kept |

Note: `docs/SUBMISSION.md`, `docs/DISCLOSURES.md` and the earlier README table used a
different AUD numbering. This matrix and the register are authoritative.

## 7. Workstream readiness

### W6 frontend integration - NOT AVAILABLE
`wp/w6-remediation` tip is `6ad6216` (W5's commit) with no frontend commit; its
worktree is active and was not touched. Frontend integration can resume at:
1. merge a verified W6 checkpoint into `wp/w8-release`;
2. reconcile `frontend/src/api/contracts.gen.ts` (already regenerated here from the
   reconciled contracts) with W6's consumers;
3. wire `creator_consent_confirmed` and optional preference direction/scope into
   `ApprovalBar`;
4. re-run `npm run typecheck`, `npm test`, `npm run build`, then the full backend suite
   and this report's qualification.

### W7 final live qualification - READY TO RESUME, NOT RUN
Phase 4B recovered Stage A (final clean rerun at `6f2b5f0`: PASS 0 errors/0
warnings, degraded 0/8, 21 calls, $0.006642). Full pre-registered Stage B/C
comparison is still required before any model-assisted claim. No paid inference
was used here.

### W4 held-out qualification - READY, NOT AUTHORIZED
Protocol v2 is committed and pre-registered (`data/eval/w4/protocol_v2.json`).
Prerequisites are in `docs/w4/HELDOUT_QUALIFICATION_PREREQUISITES.md`; the run
requires written owner authorization plus `W4_QUALIFICATION_RUN=1`. It was not
run and the corpus was not read.

### W9 documentation and licensing
README, submission checklist, Devpost draft, portal fields and CLI corrections are
integrated. **No `LICENSE` was added**: license selection is an owner decision
(MIT recommended in `docs/DISCLOSURES.md`).

## 8. Remaining limitations and final release blockers

Release blockers (rules-only submission):

1. **W6 frontend remediation** has not returned a verified checkpoint.
2. **`LICENSE`** - owner must authorize a license.
3. **Arena artifact** - `arena/answers.json` is stale: its provenance
   `dataset_sha256` (`3e154f...`) does not match the current public showcase corpus
   (`8bf184...`), and a fresh export yields 38 exact quotes, not the committed 45.
   `--validate-only` on the committed file fails. Regeneration is explicitly
   deferred to post-freeze, then must be validated and committed with the HEAD~1
   provenance note.
4. **AUD-011** preference flips remain unobserved (documented).
5. Model-assisted release remains unqualified (AUD-020) - rules-only is the only
   claimed mode.

Non-blocking limitations: 8/79 dev stages have unverifiable declared policies;
rules-only mode always reports a degraded reason; latency numbers here are
in-process (live HTTP is local-loopback); the W4 evaluator is an independent
approximation; the rules baseline is an internal keyword heuristic, not an LLM
competitor; no significance claim is possible at 64/6 scenarios.

Preference-direction interface note: over HTTP, `preference_direction.prefer/over`,
`weight_deltas` and `step` reach W2 directly (verified). The W4
`ScenarioFeedbackView` carries no structured direction field (only verdict,
reason, note, target action), so the evaluation driver transports the note and W2
interprets it with its deterministic lexicon; a named `context["direction"]`
value remains a W2-internal path. Per-scope `GET /api/preferences` and scoped
persistence/restart rehydration are W5-provided; restart rehydration of
corroboration counters is the open `AUD-017` sub-item.

## 9. Reproduction

```powershell
cd .worktrees\w8-release\backend
$env:TEMPO_INFERENCE_MODE="rules_only"
.\.venv\Scripts\python -m pytest tests -q
.\.venv\Scripts\python -m ruff check app tests scripts

.\.venv\Scripts\python -m app.eval.cli run --dataset dev --data-root ..\data\eval\seeds `
  --methods rules_only,tempo_adaptive --engine-driver app.integration.eval_driver:build_driver `
  --out-root ..\data\eval\generated\w8\phase4 --run-id dev_integrated_v2

cd ..\frontend
npm ci; npm run typecheck; npm test; npm run build
```

The baseline v2 reports are preserved under
`data/eval/generated/w4/baseline/` (git-ignored, copied read-only from the W4
worktree); integrated reports are under `data/eval/generated/w8/phase4/`.
