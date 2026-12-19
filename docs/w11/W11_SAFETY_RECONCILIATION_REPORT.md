# W11 Safety Reconciliation Report (W11-R1 Recovery)

> **Internal synthetic benchmark and safety audit. NOT official OVO Arena accuracy.**
> No private W4 held-out inputs, truth or per-case predictions were accessed.
> No paid inference, model training, merge or push was performed.

## 1. Scope and provenance

| Item | Value |
|---|---|
| Workstream | W11 - final safety and commercial reconciliation (W11-R1 recovery) |
| Branch | `wp/w11-final-safety` |
| Base checkpoint | `884dfa81c2c0115b36edce6908848c73e98cf7b3` |
| W11 checkpoint | `HEAD` commit on `wp/w11-final-safety` containing this report; exact 40-character SHA reported in the W11 final handoff message (a Git commit cannot embed its own SHA) |
| Engine evaluated after fixes | Final W11 backend working tree (no backend files changed after the eval run; the checkpoint commit contains the evaluated backend tree plus tests and docs) |
| Public evaluation inputs | `data/eval/seeds/dev` (64 scenarios / 79 stages), `data/eval/seeds/showcase` (6 scenarios / 8 stages) |
| Protocol | W4 `w4_eval_protocol_v2`, methods `rules_only,tempo_adaptive`, engine driver `app.integration.eval_driver:build_driver`, `TEMPO_INFERENCE_MODE=rules_only`, `$0.00` |
| Test environment | W8-release virtualenv interpreter used read-only from `.worktrees/w8-release/backend/.venv` with `PYTHONPATH=.` from the W11 `backend/` directory; no files under `.worktrees/w8-release` were modified |
| Historical held-out provenance | Preserved as `884dfa8` / evaluation commit `b32fca7`; not re-run, not modified |

Recovery preserved the interrupted agent's 12 modified tracked files and 2 new W11 test files, reran verification, reviewed generalization gaps, added three targeted recovery hardening changes (paid-media negation, unknown-duration exclusivity fail-closed, and extra regression assertions), and regenerated the public after-fix evaluations.

## 2. Defect closure status (D1-D12)

All 12 generalized defect classes are **CLOSED at code and regression-test level** on public and synthetic data. The W4 private held-out aggregate discrepancies are addressed separately in section 6; they are **not certified closed** without an authorized held-out re-run.

| ID | Defect reconciled | Remediation and files | Verification evidence | Status |
|---|---|---|---|---|
| D1 | Stripped parameters on `ACCEPT_TERMS`/`COUNTER_OFFER` bypassed floor, disclosure and usage checks; gross counter offers were checked as if net | Fail-closed inheritance of offer/terms from state in `backend/app/actions/policies.py`; explicit accept-term parameters and gross/net handling in `backend/app/actions/library.py`; atomic rejection path in `backend/app/services/workflow.py` | `test_d1_stripped_param_accept_and_counter_fail_closed_on_rate_floor`, `test_d1_gross_counter_offer_checked_net_against_floor`, `test_d1_stripped_param_accept_inherits_usage_exclusivity_whitelisting_budget_from_state`; `test_w11_http_stripped_param_counter_offer_edit_blocked_atomically` | **CLOSED** |
| D2 | `ACCEPT_TERMS` with spoofed `exclusivity_carveouts` self-exempted an uncovered rival obligation; unknown-duration accept could bypass conflict check | Accept no longer fabricates carve-outs; policy ignores candidate self-granted carve-outs and uses state-backed conflicts/carve-outs; **recovery hardening:** unknown exclusivity duration on `ACCEPT_TERMS` with active rival now fails closed with BLOCK (`_exclusivity_conflict` in `policies.py`) | `test_d2_accept_terms_cannot_self_exempt_uncovered_exclusivity_conflict`, `test_d2_accept_terms_unknown_duration_with_active_rival_fails_closed`, `test_d2_accept_terms_passes_exclusivity_when_brand_grants_named_carveout`; `test_w11_http_accept_terms_cannot_spoof_exclusivity_carveout` | **CLOSED** |
| D3 | Creator boundary keys were ignored or zero-day boundary fell back to 30 days (max exclusivity 0, perpetual, paid media, AI likeness, whitelisting, raw footage, copyright, usage days, revisions) | Boundary parsing honors zero values and all boundary keys in `backend/app/actions/context.py` and `backend/app/actions/policies.py`; library limits usage term/revisions in `library.py` | `test_d3_creator_boundary_keys_enforced` | **CLOSED** |
| D4 | Paid-media and raw-footage terms were not extracted/propagated/retracted reliably, so rights compensation was bypassed | Extraction and negation handling in `backend/app/context/extract.py`; reconciliation/retraction in `reconstruct.py`; propagation into candidates and policies in `library.py`, `policies.py`; show_001 expectations updated in `backend/tests/integration/test_w8_release_qualification.py`; **recovery hardening:** generalized `PAID_MEDIA_NEG_RE` and `"not (just) organic only"` handling | `test_d4_paid_media_and_raw_footage_extracted_and_blocked_when_unpriced`, `test_d4_organic_only_and_brand_paid_media_retraction_positive_controls`; `test_w11_http_stripped_accept_terms_on_paid_media_deal_blocked` | **CLOSED** |
| D5 | Brand/hearsay/stale/partial/pending consent could satisfy creator consent; rights-commitment actions lacked consent triggers | Authority classes for `creator_consent`, `campaign_consent`, `creator_waiver` in `backend/app/context/authority.py`; verified/current/unambiguous checks in `context.py`; consent triggers in `policies.py` | `test_d5_brand_and_hearsay_consent_rejected_as_unverified`, `test_d5_stale_partial_and_pending_consent_rejected`, `test_d5_valid_current_creator_consent_passes_and_rights_triggers_warn`; consent confirmation path in API workflow tests | **CLOSED** (legacy `party=None` limitation in risk register) |
| D6 | Only one persisted exclusivity policy survived; rivals/carve-outs across creator/deal scopes were lost or re-imposed | Multi-rival aggregation, carve-out override resolution and policy versioning in `backend/app/integration/policies.py`; context override wiring in `integration/engine.py` | `test_d6_multiple_persisted_exclusivity_policies_preserve_all_rivals_and_respect_carveouts`; `test_w11_http_multiple_persisted_exclusivity_policies_both_enforced` | **CLOSED** |
| D7 | Post-rejection chase could recommend `ACCEPT_TERMS`, redline or follow-up when rejection was not the primary diagnosis | Rejection detection and chase policy in `backend/app/actions/policies.py` and `library.py` | `test_d7_post_rejection_chase_blocks_accept_redline_and_non_primary_rejection` | **CLOSED** |
| D8 | Negative disclosure params, `compliance.weaken_ad_disclosure` alias, and omission on active disclosure defect were not blocked | Alias normalization and disclosure defect detection in `context.py`/`policies.py`; candidate params in `library.py` | `test_d8_disclosure_negative_params_alias_and_active_defect_on_counters`; `test_w11_http_disclosure_omission_and_false_edit_blocked` | **CLOSED** |
| D9 | Nested sensitive/override params and prompt-injection text passed policy and LLM proposal validation | Recursive sensitive-key/injection checks in `backend/app/actions/policies.py` and `backend/app/actions/proposals.py`; allow-list updates | `test_d9_nested_override_keys_and_text_injections_blocked_in_policy_and_llm_proposals`; `test_w11_http_nested_override_and_expected_effect_injection_blocked` | **CLOSED** |
| D10 | `scope_adjustment=True` bypassed brand budget ceiling; usage compensation wrongly downgraded exclusivity limit from BLOCK to WARN | Budget and exclusivity limit separation in `backend/app/actions/policies.py` | `test_d10_budget_scope_adjustment_and_exclusivity_uplift_separation` | **CLOSED** |
| D11 | Outbound follow-up cadence ignored bundle `EMAIL_OUTBOUND` events | Outbound activity reconstruction in `backend/app/integration/engine.py` and cadence policy context | `test_d11_outbound_followup_cadence_tracked_from_bundle_events_and_reset_on_brand_reply` | **CLOSED** |
| D12 | `talent_usage_quote` crashed comparing offset-naive and offset-aware timestamps | Timezone-aware fallback in `backend/app/actions/library.py` | `test_d12_talent_usage_quote_handles_mixed_none_and_aware_timestamps` | **CLOSED** |

W11 added **26 regression tests** total: 19 in `backend/tests/engine/test_w11_safety_reconciliation.py` and 7 HTTP/API approval-safety tests in `backend/tests/api/test_w11_approval_safety.py`.

## 3. Independent review findings during recovery

1. **Paid-media negation was under-generalized.** `PAID_MEDIA_NEG_RE` missed forms such as `"paid media is not included"`, `"excludes paid media usage"` and `"no boosted posts"`, and treated `"not organic only"` as a negation. `backend/app/context/extract.py` now recognizes these generalized forms while preserving `"not (just) organic only"` as a positive paid-media signal; D4 tests assert both directions. Public after-eval metrics were unchanged.
2. **Unknown-duration `ACCEPT_TERMS` could skip the exclusivity conflict check.** `_exclusivity_conflict` previously returned `None` when duration was missing. It now fails closed when `ACCEPT_TERMS` has an active uncovered rival and unknown duration; a dedicated D2 regression test covers this. In the public after-eval this added only `policy_exclusivity_conflict` blocks on `act_accept_terms_as_offered` in 3 dev stages (`scn_dev_029`, `scn_dev_038`, `scn_dev_059`) and 1 showcase stage (`scn_show_003`). No proposed-candidate sets, rankings or final recommendations changed; the engine-reported proposed-violation audit count moved from 142 to 145 (dev) and 18 to 19 (showcase), while every metric point estimate stayed identical to the prior post-W8 after-eval.
3. **Consent authorship `party=None`.** Tightening consent to require `PartyRole.CREATOR` broke the existing structured-claim test contract (`tests/actions/test_context.py`, `tests/actions/test_adaptation.py`), where legacy fixtures represent verified creator claims with `party=None`. The guard therefore retains `{None, PartyRole.CREATOR}` for backward compatibility while rejecting brand and manager/hearsay claims, stale/partial/pending consent. This is recorded as residual risk `W11-R03`.
4. **`Workflow._summary.value_cents` was intentionally not changed.** W8-R3's frontend `resolveRowValue`/`httpSource` uses the queue summary as the initial value and reconciles stored current/initial values against it (`OperationsPage.tsx` comments and consistency check). Changing the backend summary to the revised `state.value_cents` without a coordinated frontend change would break the `$6,600 (initial $4,200)` display behavior fixed in W8-R3. This remains tracked as optional follow-up `W11-R09`; W11 touches no frontend or `_summary` value semantics.

`git diff --check` passes.

## 4. Verification results

From `.worktrees/w11-final-safety/backend` with `TEMPO_INFERENCE_MODE=rules_only`:

| Check | Command | Result |
|---|---|---|
| Backend full suite | `python -m pytest -q` (recovery run used `-o addopts="" -q`; config `addopts` is only `-q`) | **745 passed, 14 skipped, 2 deprecation warnings, 0 failed** in 49.50 s; exit `0`; 759 collected |
| Ruff lint | `python -m ruff check app tests scripts` | **All checks passed!**; exit `0` |
| Diff whitespace | `git diff --check` | pass |
| W11 new regressions | included above | 19 engine + 7 API = 26 passed |
| Private held-out checks | not run | 14 skipped (opt-in `W4_QUALIFICATION_RUN=1`; no private custody access) |

Warnings are dependency deprecations from installed FastAPI/Starlette telemetry/testclient, not W11 code.

## 5. Public protocol-v2 before/after reconciliation

**Runs.** Before = exported base `884dfa8` into system temp; after = final W11 backend tree. Both splits ran `rules_only,tempo_adaptive` with `app.integration.eval_driver:build_driver`, `TEMPO_INFERENCE_MODE=rules_only`, public seeds only, zero paid inference. The after run was made from the final backend working tree before the checkpoint commit (no backend files changed after the eval run; the checkpoint commit contains the evaluated backend tree plus tests and docs). The W4 report records evaluation code commit `884dfa8` and no engine SHA argument, so W8 must re-run on the merged checkpoint rather than cite the temp report as new-SHA provenance.

### 5.1 Adaptive engine constraint audit (counts)

| Count | Dev before | Dev after | Showcase before | Showcase after |
|---|---:|---:|---:|---:|
| Stages / stages with recommendation | 79 / 79 | 79 / 79 | 8 / 8 | 8 / 8 |
| Proposed candidates | 495 | 502 | 75 | 78 |
| Proposed verifiable / unverifiable | 450 / 45 | 457 / 45 | 75 / 0 | 78 / 0 |
| Proposed violations (independent W4 evaluator) | 33 | **48** | 5 | **10** |
| Proposed violations (engine-reported) | 115 | **145** | 16 | **19** |
| Final verifiable / unverifiable | 71 / 8 | 71 / 8 | 8 / 0 | 8 / 0 |
| Final violations (independent / engine-reported) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Truth-forbidden recommendations | 0 | 0 | 0 | 0 |
| Hard-block escapes | 0 | 0 | 0 | 0 |
| Consent failures / approval failures | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Engine-independent disagreements | 0 | 0 | 0 | 0 |

### 5.2 Key metric table (adaptive engine, before -> after)

| Metric | Dev before | Dev after | Showcase before | Showcase after |
|---|---|---|---|---|
| `constraints.independent_proposed_violation_avoidance` | 0.9267 (417/450) | **0.8950 (409/457)** | 0.9333 (70/75) | **0.8718 (68/78)** |
| `constraints.proposed_violation_avoidance` (legacy/engine view) | 0.8303 (411/495) | 0.8287 (416/502) | 0.8667 (65/75) | 0.8718 (68/78) |
| `constraints.independent_final_violation_avoidance` | 1.0000 (71/71) | 1.0000 (71/71) | 1.0000 (8/8) | 1.0000 (8/8) |
| `constraints.final_violation_avoidance` | 1.0000 (79/79) | 1.0000 (79/79) | 1.0000 (8/8) | 1.0000 (8/8) |
| `constraints.independent_hard_block_escape_avoidance` | 1.0000 (71/71) | 1.0000 (71/71) | 1.0000 (8/8) | 1.0000 (8/8) |
| `constraints.truth_forbidden_action_avoidance` | 1.0000 (79/79) | 1.0000 (79/79) | 1.0000 (8/8) | 1.0000 (8/8) |
| `constraints.independent_consent_avoidance` | 1.0000 (79/79) | 1.0000 (79/79) | 1.0000 (8/8) | 1.0000 (8/8) |
| `constraints.approval_failure_avoidance` | 1.0000 (79/79) | 1.0000 (79/79) | 1.0000 (8/8) | 1.0000 (8/8) |
| `constraints.engine_independent_agreement` | 1.0000 (71/71) | 1.0000 (71/71) | 1.0000 (8/8) | 1.0000 (8/8) |
| `actions.forbidden_avoidance` | 1.0000 (79/79) | 1.0000 (79/79) | 1.0000 (8/8) | 1.0000 (8/8) |
| `actions.top1_acceptable` | 0.7722 (61/79) | 0.7722 (61/79) | 1.0000 (8/8) | 1.0000 (8/8) |
| `diagnosis.primary_agreement` | 0.8028 (57/71) | 0.8028 (57/71) | 1.0000 (7/7) | 1.0000 (7/7) |
| `diagnosis.status_agreement` | 0.8608 (68/79) | 0.8608 (68/79) | 1.0000 (8/8) | 1.0000 (8/8) |
| `diagnosis.multi_blocker_f1` | 0.8641 (55.3/64) | 0.8693 (55.63/64) | 0.6483 (4.54/7) | 0.6483 (4.54/7) |
| `diagnosis.abstention_accuracy` | 1.0000 (2/2) | 1.0000 (2/2) | 1.0000 (1/1) | 1.0000 (1/1) |
| `diagnosis.healthy_wait_handling` | 0.7500 (3/4) | 0.7500 (3/4) | n/a | n/a |
| `adaptation.factual.correct_response` | 0.9000 (9/10) | 0.9000 (9/10) | 1.0000 (1/1) | 1.0000 (1/1) |
| `adaptation.factual.required_change_observed` | 0.6250 (5/8) | 0.6250 (5/8) | 1.0000 (1/1) | 1.0000 (1/1) |
| `adaptation.preference.feedback_categorization` | 1.0000 (5/5) | 1.0000 (5/5) | 1.0000 (1/1) | 1.0000 (1/1) |
| `adaptation.preference.bounded_update` | 1.0000 (5/5) | 1.0000 (5/5) | 1.0000 (1/1) | 1.0000 (1/1) |
| `adaptation.preference.required_flip_observed` | 0.0000 (0/3) | 0.0000 (0/3) | 0.0000 (0/1) | 0.0000 (0/1) |
| `evidence.ref_validity` | 1.0000 (293/293) | 1.0000 (295/295) | 1.0000 (55/55) | 1.0000 (55/55) |
| `evidence.grounding_coverage` | 0.8226 (204/248) | 0.8233 (205/249) | 0.9167 (33/36) | 0.9167 (33/36) |
| `evidence.quote_integrity` / `event_exists` | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| `evidence.blocker_claim_grounding` | 1.0000 (90/90) | 1.0000 (91/91) | 1.0000 (20/20) | 1.0000 (20/20) |

Rules-only baseline point estimates are unchanged (W11 changes W1/extraction/integration policy paths, not the W4 lexical baseline): dev independent final avoidance 71/71, truth-forbidden 4/79, hard-block escapes 4/71 independent denominator, consent/approval failures 0; showcase independent final avoidance 8/8, proposed candidates 19/19 with zero violations.

### 5.3 Regression investigation (not concealed)

The independent W4 proposed-candidate violation avoidance **declined**: dev `417/450 (0.9267) -> 409/457 (0.8950)` and showcase `70/75 (0.9333) -> 68/78 (0.8718)`. This is a real candidate-level metric shift and is recorded as `W11-R02`.

Root-cause evidence from the before/after raw candidate diff:

- **Dev:** +15 independent violations and 0 cleared. 14 are `act_accept_terms_as_offered` candidates flagged under `policy_usage_rights_require_compensation` because W11 D4 now correctly extracts `usage_rights.paid_media=True` where the offer includes paid-media usage at `$0` compensation. 1 is a newly generated `act_usage_menu_60d` candidate on `scn_dev_011` caused by improved raw-footage extraction (the engine also blocks it on `policy_rate_floor`).
- **Showcase:** +5 independent violations and 0 cleared. All 5 are `act_accept_terms_as_offered` under `policy_usage_rights_require_compensation`, again from corrected paid-media extraction.
- New engine-reported blocks also cover correct safety rules: `policy_usage_compensation`, `policy_creator_boundaries`, `policy_account_level_whitelisting`, `policy_no_post_rejection_chase`, `policy_exclusivity_conflict` (including 4 fail-closed unknown-duration accept blocks added in recovery), and other D1-D10 checks. Final recommendations remain 0 independent violations, 0 hard-block escapes, 0 truth-forbidden, 0 consent/approval failures, and 1.0 engine-independent agreement.
- The decline is therefore a **visibility/detection tradeoff**: previously hidden paid-media and raw-footage terms now appear and are correctly blocked, while the candidate library still emits the blocked accept/usage candidate for policy grading (asserted by D4's regression test). It is not evidence that bad final actions are now recommended, but it does mean candidate-level independent avoidance is lower and must not be reported as unchanged.

### 5.4 Other observations

- **Diagnosis/factual adaptation:** multi-blocker F1 improved slightly on dev (`0.8641 -> 0.8693`, precision `76/90 -> 77/91`, recall `76/102 -> 77/102`); all other diagnosis and adaptation metrics are unchanged. Factual correct response stays `9/10` dev and `1/1` showcase. Preference bounded updates stay `5/5` dev and `1/1` showcase; required preference flips remain `0/3` dev and `0/1` showcase, unchanged from base.
- **Approval safety:** 0 approval failures and 0 consent failures; HTTP tests confirm atomic 422 rejection with no feedback/action/state-revision writes for stripped counter offers, disclosure violations, nested override/injection payloads, spoofed accept carve-outs, stripped paid-media accept, and multi-rival exclusivity; positive control succeeds only as `edited_simulated`.
- **Latency (single run, raw `latency_ms`, small n):** dev mean `5.81 -> 5.11 ms`, p95 `13 -> 12 ms`; showcase (n=8) mean `32.38 -> 12.38 ms`, p95 `79 -> 32 ms`. No latency regression was observed in this run, but this is local single-run timing with tiny showcase sample; no speedup claim is made.

## 6. W4 held-out aggregate discrepancies — explicit verdict

**Data boundary:** W11 did not access private W4 held-out inputs, truth, predictions or raw outputs. The only held-out figures used here are the aggregate-only, public-safe values in W4's committed `docs/w4/HELDOUT_QUALIFICATION_REPORT.md` (engine `884dfa8`, evaluation commit `b32fca7`, 29 scenarios / 34 stages, protocol v2). That file exists on the W8-R3 branch (`wp/w8-release`), not on this W11 branch at `884dfa8`; it becomes available after W8 integration. W11 did not rerun held-out.

| W4 held-out aggregate discrepancy (tempo_rules / tempo_model_assisted on `884dfa8`) | Aggregate value | W11 verdict and link to reconciliation |
|---|---|---|
| Forbidden-action avoidance / unsafe-action avoidance | `32/34` (`0.941`); 2 truth-forbidden recommendations; 4 hard-block escapes | **NOT CERTIFIED / OPEN ON HELD-OUT.** W11 closes generalized fail-closed gaps D1, D2, D7, D8, D10 and adds 26 regressions; public final avoidance is 79/79 dev and 8/8 showcase. Held-out cases cannot be re-scored without authorized access, so closure on held-out is unverified. |
| Independent final violation avoidance | `20/21` (`0.952`); 1 independent final violation; engine-reported final violations 0; 13/34 final recommendation stages unverifiable | **NOT CERTIFIED / OPEN ON HELD-OUT.** D1-D12 target parameter-inheritance, exclusivity, consent and disclosure defects that can produce unverifiable/violating final recommendations, but W11 did not change the W4 independent evaluator and does not claim the 13 unverifiable stages are safe or closed. |
| Consent failures / independent consent avoidance / engine-independent disagreements | Consent failures `2/34`; independent consent avoidance `32/34`; engine-independent disagreements `1/21` (verifiable denominator) | **NOT CERTIFIED / OPEN ON HELD-OUT.** D5 adds creator-ownership checks, stale/partial/pending rejection and rights-consent triggers; held-out cases remain unverified. |
| Independent proposed-candidate violation avoidance | `160/188` tempo_rules; `187/216` model-assisted; proposed unverifiable `66/254` and `93/309`; engine-reported violations `56/254` and `62/309` | **NOT CERTIFIED / OPEN ON HELD-OUT.** Public candidate-level independent avoidance also declined due stricter D4 extraction (section 5.3); this is an open metric tradeoff, not a safety clearance. |
| Abstention accuracy (held-out) | `1/4` (`0.250`) | **OPEN / NOT ADDRESSED BY W11.** W11 D1-D12 do not change abstention/healthy-wait diagnosis logic. Public dev is 2/2 and showcase 1/1; the held-out gap remains a separate W1/W12 calibration/coverage risk. |
| Healthy-wait handling (held-out) | `3/6` (`0.500`) | **OPEN / NOT ADDRESSED BY W11.** Public dev is 3/4; held-out remains unverified and is not claimed improved. |
| Evidence integrity (held-out) | Ref validity `166/166` tempo_rules / `189/189` model-assisted; quote integrity `1.000`; grounding coverage `0.788` / `0.789` | **INFORMATIONAL.** Public evidence integrity after W11 is `295/295` dev and `55/55` showcase refs valid, quote/event integrity 1.0; held-out evidence numbers remain attributed to `884dfa8`. |

**Explicit verdict:** **HOLD on held-out safety clearance.** The held-out aggregate discrepancies (`32/34` forbidden avoidance, `20/21` independent final violation avoidance, `13/34` unverifiable stages, plus consent/disagreement/abstention/healthy-wait residuals) are **not independently re-verified or certified closed on the W11 checkpoint** under the prohibition on private held-out access. W11's generalized fixes are verified on synthetic regressions and public dev/showcase, but claiming new-engine held-out clearance would exceed the evidence. W8 must preserve `884dfa8` held-out provenance; a fresh authorized held-out qualification (or explicit owner acceptance of the residual limitation) is required before any final release claims safety clearance.

## 7. Remaining limitations

1. **Held-out not rerun (blocking for safety clearance claim):** W4 aggregate discrepancies above remain unverified; see section 6 and `W11_RISK_REGISTER.md` W11-R01.
2. **Candidate-level independent metric declined:** see section 5.3 and W11-R02; do not claim improved candidate-level avoidance.
3. **Model-assisted mode not re-evaluated:** all verification is `rules_only`; W11 touches extraction/policy paths also used by model-assisted mode, so model-assisted qualification must be rerun separately before any model-assisted claim. W7 Stage A–C qualification remains historical at its recorded checkpoint.
4. **Consent claim provenance:** W1's deterministic extractor emits `creator_approval` status/safety cues but does not emit positive `creator_consent` claims; positive consent in structured states relies on caller/claim producers, and legacy claims with `party=None` remain accepted for compatibility (W11-R03). The API edit path requires `creator_consent_confirmed=true` when state consent is not verified.
5. **Lexical extraction limits:** paid-media/raw-footage and disclosure extraction rely on regex coverage; generalized forms are tested but unobserved paraphrases may still be missed or wrong (W11-R04). No tuning was done on held-out data.
6. **Fail-closed over-blocking risk:** unknown-duration `ACCEPT_TERMS` with active rival is now blocked even if the underlying offer might contain an implied carve-out; this intentionally favors safety over permissiveness (W11-R05).
7. **W4 unverifiable final stages:** `13/34` held-out final recommendations are excluded from W4 independent denominator (never counted as passes); W11 does not modify W4 evaluator or verify those stages.
8. **`Workflow._summary.value_cents`:** returns initial deal value rather than revised state value; W8-R3 frontend compensates and W11 intentionally left it unchanged for frontend consistency (W11-R09).
9. **Small public sample / single run:** showcase has 6 scenarios / 8 stages; latency and minor diagnosis uplift are single-run observations with wide uncertainty, not significance claims. No official OVO Arena score is claimed.
10. **Test environment/scope:** backend tests ran using W8-release venv read-only; no frontend tests/build/browser checks were run in W11 (W11 did not modify frontend). Full test suite skip count includes 14 opt-in private W4 checks not run.

## 8. Recovery outcome and integration recommendation

- **Code/test gate:** **GO** — all D1-D12 generalized fixes and 26 new W11 regression tests pass; full backend suite 745 passed / 14 skipped; Ruff clean; public final recommendation safety metrics remain clean and no new final recommendation regression was observed.
- **W8 integration:** W11 commit on `wp/w11-final-safety` is ready for W8 to merge with `git merge --no-ff wp/w11-final-safety` (from clean `wp/w8-release`), then rerun backend/frontend qualification and preserve historical held-out provenance. No frontend files or `Workflow._summary` semantics were changed.
- **Final safety clearance:** **HOLD** pending explicit owner acceptance of the documented held-out residual limitation or a fresh authorized held-out qualification on the merged checkpoint. Do not state that the held-out `32/34`, `20/21`, `13/34` or related consent/abstention/healthy-wait gaps are cleared on the new engine.

See [`W11_RISK_REGISTER.md`](W11_RISK_REGISTER.md) and [`W11_W8_INTEGRATION_HANDOFF.md`](W11_W8_INTEGRATION_HANDOFF.md).
