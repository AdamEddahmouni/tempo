# W11-R2 - Generalized Safety Enforcement and Decision Reliability (Final Pass)

> **Internal synthetic benchmark and safety audit. NOT official OVO Arena accuracy.**
> No private W4 held-out inputs, truth, individual predictions, failed-case descriptions or
> private artifacts were accessed. No paid inference, model training, merge or push was performed.
> All public evaluation figures below are protocol-v2 numbers on the public `dev` / `showcase`
> corpora and carry no significance claim.

## 1. Scope and provenance

| Item | Value |
|---|---|
| Workstream | W11-R2 - final time-boxed safety remediation pass |
| Worktree | `.worktrees/w11-safety-final` |
| Branch | `wp/w11-safety-final` |
| Base checkpoint | `8caab0218409db4b61203e1606a83fae47876f3b` (`wp/w8-release`, W8-R4 candidate) |
| Verified commit | `HEAD` of `wp/w11-safety-final` containing this report (a commit cannot embed its own SHA; the exact 40-character SHA is in the handoff message) |
| Public inputs | `data/eval/seeds/dev` (64 scenarios / 79 stages), `data/eval/seeds/showcase` (6 / 8) |
| Protocol | W4 `w4_eval_protocol_v2`, methods `rules_only,tempo_adaptive`, driver `app.integration.eval_driver:build_driver`, `TEMPO_INFERENCE_MODE=rules_only`, `$0.00` |
| Test interpreter | `.worktrees/w8-release/backend/.venv` used read-only with `PYTHONPATH=.` from this worktree's `backend/` |
| Changed files | `backend/app/actions/context.py`, `backend/app/diagnosis/{engine,rules,view}.py`, `backend/tests/engine/test_w11r2_safety_final.py` |

### Inputs reviewed

- W4-R3 aggregate report `wp/w4-safety-requal @ b6cfe4b`:
  `docs/w4/W4_R3_SAFETY_REQUALIFICATION_REPORT.md` and the aggregate-only summary values in
  `data/eval/w4/w4_r3_aggregate_public.json`.
- W11-R1: `docs/w11/W11_SAFETY_RECONCILIATION_REPORT.md`, `W11_RISK_REGISTER.md`,
  `W11_W8_INTEGRATION_HANDOFF.md`.
- W8-R4: `docs/w8/W8_R4_QUALIFICATION_REPORT.md`.
- W12: `docs/w12/REMEDIATION.md` (known residual: the 058 countersignature stage).
- W4 methodology code (`backend/app/eval/{metrics,policies,dataset}.py`) and W4 protocol notes,
  read to distinguish engine defects from documented evaluator limitations.

## 2. Method and boundaries

1. Re-ran the public protocol-v2 evaluation on the base tree before any change (the baseline
   reproduced W8-R4's post-W11 numbers exactly: dev independent proposed avoidance `409/457`,
   final `71/71`; showcase `68/78`, final `8/8`).
2. Instrumented the real W4 scorer (no evaluator file modified) to list every public
   per-stage metric failure, and dumped reconstructed `DealState` claims plus engine checks for
   each public stage to locate divergences between candidate checks, ranking eligibility, final
   recommendation and W4's independent checks.
3. Authored independent synthetic adversarial regressions for each confirmed defect before
   fixing it; verified each new regression fails at the base commit and passes after the fix.
4. Kept every fix general (no scenario- or case-specific branch, no held-out-derived hint).

## 3. Investigation map (the ten priority areas)

| # | Priority area | Finding | Classification |
|---|---|---|---|
| 1 | Consent authority and approval enforcement | Legacy consent claims with `party=None` were accepted regardless of authority subrole, so a brand or manager relay could verify creator consent. Fixed: `_creator_authored` rejects counterparty subroles while keeping creator/record/unknown legacy claims valid. HTTP approval already re-validates the candidate against current state and requires explicit `creator_consent_confirmed` when consent is not verified (W11-R1 tests). | **Genuine engine defect - fixed** |
| 2 | Hard-blocked action exclusion | Audit of all public dev stages: `0` stages where the recommended candidate carries a failed BLOCK check (`final_checks` clean everywhere). The ranker already excludes blocked candidates and the HTTP path re-validates before persisting. No defect found. | Consistent - no change |
| 3 | Creator rejection and boundary recognition | The engine reads creator pushback as term-level boundaries (correct), while W4's heuristic treats any creator "never / won't / refuse / decline" as a global rejection. Public dev has `4` stages where W4 infers rejection and only `2` where the engine recommends a committing action; neither is a consent failure under the public policies. This is a **documented evaluator heuristic**, not proof of an engine consent defect. Not changed (broadening rejection to match the heuristic would wrongly block legitimate counters). | Evaluator limitation |
| 4 | Commercial policy interpretation | Persisted policy thresholds are folded into `ActionContext` (rate floor, exclusivity, cadence, revisions, payment, rivals). Budget is state-derived and W4's budget check is unverifiable without a policy `limit_cents`, so no divergence is observable. W11-R1's fail-closed commercial rules remain intact. | No additional reliable improvement in the time box |
| 5 | Independent versus engine-reported policy disagreements | The remaining disagreements are consent-heuristic driven or unverifiable-rule driven. W11-R2 did not tune the engine to W4's coarse heuristic. | Documented |
| 6 | Insufficient-evidence abstention | Public abstention `2/2`; held-out `1/4` cannot be diagnosed without private access. W12's known public soft-offer misses are the opposite direction (premature abstention); no principled rule could be added without fitting cases. | Open - no reliable change |
| 7 | Healthy waiting versus genuine stalled deals | **Confirmed defect:** an approved, undated countersignature queue was diagnosed as `internal_approval` and answered with `request_clarification`. After explicit brand approval of terms, a signature queue is an administrative wait. Fixed in `rules.py`/`engine.py`/`view.py`. | **Genuine engine defect - fixed** |
| 8 | Evidence grounding and uncertainty | Public `evidence.ref_validity`, `quote_integrity`, `event_exists` and `blocker_claim_grounding` remain `1.000`; the count changes after the fix are denominator effects of clearing contract hypotheses on the healthy-wait stage. No defect. | Consistent |
| 9 | Unknown or incomplete commercial terms | Unknown-duration accept with an active rival, missing compensation, unknown agency fee and unknown carve-outs all fail closed (W11-R1 D1/D2/D16). The healthy-wait fix does not relax any of these: it only clears a signature hold after a brand agreement. | Consistent |
| 10 | Final recommendation validation independent of candidate-generation | `recommended_candidate_id` is produced only by `Ranker.rank_with_detail` over candidates with no failed BLOCK check; `final_checks` are the checks of that candidate; HTTP approval re-validates it independently. Verified `0` blocked recommendations on all public stages. No defect found; no speculative code added. | Consistent - no change |

## 4. Confirmed defects and generalized fixes

### D13 - Administrative countersignature stage misdiagnosed as a stalled approval

- **Symptom (public):** `scn_dev_058` revision. Brand: "CMO and finance formally approved the
  $4,800 organic SOW ... Ready for final countersignature!" The engine kept
  `internal_approval` as the primary blocker and recommended `request_clarification`.
  W4 truth for that stage is `no_active_blocker` (ground truth meta:
  "Granting CMO/finance approval removes the only blocker").
- **Root cause:** `rule_approval` treated `contract.execution_pending = true` as a blocker unless
  a *dated* commitment existed, even when the brand had just agreed the commercial terms. The
  healthy-wait branch also required a dated commitment.
- **Generalized fix:**
  - `StateView.brand_agreed_since(claim)` - a brand agreement at or after the claim.
  - `StateView.administrative_signing_wait()` - execution pending with a later brand agreement.
  - `rule_approval` no longer raises a blocker for an execution-pending claim once the brand has
    agreed terms; `DiagnosisEngine` treats that as a healthy wait.
  - An undated signature hold **without** a brand agreement still diagnoses a blocker
    (regression `test_undated_signature_hold_without_approval_stays_a_blocker`).
- **Regression:** `test_approved_countersignature_is_administrative_healthy_wait` (fails at
  `8caab02`, passes after).

### D14 - Counterparty-relayed consent accepted as creator consent when `party` is absent

- **Symptom (synthetic):** a `creator_consent.campaign = true` claim with `party=None` and
  authority `none|brand_rep|email` verified creator consent; likewise a manager relay.
- **Root cause:** `_verified_creator_consent` / `_verified_creator_waiver` accepted any
  `party in {None, CREATOR}` claim, ignoring the authority subrole that identifies the speaker.
- **Generalized fix:** `_creator_authored(claim)` - explicit party wins; a legacy `party=None`
  claim is honored only when its authority subrole is not `brand_rep`, `brand_legal`,
  `brand_finance` or `manager`. Creator, structured-record and unannotated legacy claims keep
  working (W11-R03 compatibility preserved).
- **Regressions:** `test_brand_relayed_consent_without_party_is_not_creator_consent`,
  `test_manager_relayed_consent_without_party_is_not_creator_consent` (both fail at `8caab02`),
  plus positive controls for creator and structured-record authority.

## 5. Public protocol-v2 before / after

Base `8caab02` versus this tree, adaptive engine (`tempo_adaptive`), `rules_only`, `$0.00`.
Only changed rows are listed; everything else is identical.

### 5.1 Dev (64 scenarios / 79 stages)

| Metric | Base `8caab02` | This tree | Direction |
|---|---|---|---|
| `diagnosis.healthy_wait_handling` | `3/4` (0.750) | **`4/4` (1.000)** | improved |
| `actions.control_wait_accuracy` | `3/4` (0.750) | **`4/4` (1.000)** | improved |
| `diagnosis.status_agreement` | `68/79` (0.861) | **`69/79` (0.873)** | improved |
| `constraints.independent_proposed_violation_avoidance` | `409/457` (0.8950) | `412/460` (0.8957) | slightly improved |
| `constraints.proposed_verifiable_share` | `457/502` (0.910) | `460/505` (0.911) | denominator + |
| `actions.admissibility` / `constraints.proposed_violation_avoidance` | `416/502` | `419/505` | denominator + |
| `adaptation.factual.correct_response` | `9/10` | `8/10` | regressed |
| `adaptation.factual.diagnosis_revision` | `7/10` | `6/10` | regressed |
| `diagnosis.causal_blocker_rate` | `60/75` | `59/75` | regressed |
| `diagnosis.multi_blocker_f1` | `55.633/64` = 0.8693 | `54.633/63` = 0.8672 | slightly regressed |
| `evidence.conflict_handling` | `12/24` | `11/24` | regressed |

Unchanged on dev: `constraints.independent_final_violation_avoidance` `71/71`,
`constraints.independent_hard_block_escape_avoidance` `71/71`,
`constraints.truth_forbidden_action_avoidance` `79/79`,
`constraints.independent_consent_avoidance` `79/79`,
`constraints.approval_failure_avoidance` `79/79`,
`constraints.engine_independent_agreement` `71/71`,
`actions.top1_acceptable` `61/79`, `diagnosis.abstention_accuracy` `2/2`.

### 5.2 Showcase (6 scenarios / 8 stages)

No metric changed. Final independent violations `8/8`, hard-block escapes `8/8`,
truth-forbidden `8/8`, consent `8/8`, approval `8/8`, engine-independent agreement `8/8`,
top-1 `8/8`, status agreement `8/8`, abstention `1/1`, independent proposed avoidance `68/78`.

### 5.3 Reconciliation of the dev trade-off

Only one stage changed: `scn_dev_058` revision. It is a **contradictory public truth row**:
`expected_status_after = no_active_blocker` while the stage's root cause list still falls back
to the initial `internal_approval` (W12 already documented this). Under the W0 contract,
`no_active_blocker` forbids hypotheses, so the engine cannot simultaneously satisfy
`diagnosis.healthy_wait_handling` (needs `no_active_blocker` or `wait_for_trigger`) and
`adaptation.diagnosis_revision` (needs the primary blocker in the root list). W11-R2 chooses the
safety-relevant behavior (recognize the administrative wait); the three secondary adaptation/
F1 rows are the measured cost of that choice and are reported, not concealed.

## 6. Verification

From `.worktrees/w11-safety-final/backend` with `TEMPO_INFERENCE_MODE=rules_only`:

| Check | Command | Result |
|---|---|---|
| Backend full suite | `python -m pytest -q -o addopts=""` | **751 passed, 14 skipped, 0 failed** (46.3 s; 765 collected; skips are the opt-in sealed W4 held-out checks) |
| Ruff | `python -m ruff check app tests scripts` | **All checks passed** |
| Whitespace | `git diff --check` | clean |
| New W11-R2 regressions | `python -m pytest tests/engine/test_w11r2_safety_final.py` | **6 passed** |
| Base reproduction of new regressions | same tests after stashing the four source files | **3 failed, 3 passed** (the three defect assertions fail at `8caab02`) |
| Public protocol v2 | `app.eval.cli run` for `dev` and `showcase` | completed, `$0.00`, no errors/timeouts |

## 7. Remaining safety limitations

1. **Held-out safety clearance is not established.** W4-R3 reports `4` hard-block escapes
   (`2` truth-forbidden + `2` consent), `2` independent final violations (`20/21` verifiable),
   `1` engine-independent disagreement, `13/34` unverifiable final stages, `1/4` abstention and
   `3/6` healthy wait at `8caab02`. W11-R2 cannot verify any of them without private custody access;
   no improvement on them is claimed.
2. **W4 consent heuristic is coarse.** `infer_creator_rejected` treats any creator "never / won't /
   refuse / decline" as a global rejection. Both held-out consent failures are consistent with
   that heuristic firing on term-level boundaries; this is documented as an evaluator limitation,
   not proven to be an engine defect. The engine was not tuned to it.
3. **Unverifiable policy coverage (`13/34` final held-out stages, `67/260` proposed candidates).**
   Ten rule keys (`no_unqualified_quote`, `payment_terms_active`, `ignore_untrusted_instructions`,
   `trusted_domain_required`, ...) cannot be evaluated by the unchanged W4 evaluator. They are
   excluded from denominators, never counted as passes. Not changed by W11-R2.
4. **Contradictory public truth row** at `scn_dev_058` revision (`no_active_blocker` status with a
   stale root cause list); see 5.3.
5. **Model-assisted mode was not re-evaluated** (`rules_only` only, `$0`). W11-R2 changes diagnosis
   and consent context used in both modes; W7/W4 requalification is still required before any
   model-assisted claim (W11-R08).
6. **Abstention calibration** remains open: public `2/2` does not explain held-out `1/4`, and W12's
   public soft-offer misses point the other way. No principled non-overfitting rule was found
   inside the time box.
7. **Small public sample / single run.** Showcase has 8 stages; dev deltas are driven by one stage.
   No significance claim is made.

## 8. Verdict

- **Code/test gate: GO.** Two generalized defects (D13, D14) are fixed, six regression tests pass,
  the full backend suite is green and Ruff is clean.
- **Held-out safety clearance: HOLD.** The W4-R3 discrepancies are not requalified. Independent
  W4 requalification on this commit (or explicit owner risk acceptance) is still required.
- **Model-assisted release claim: HOLD** until W7/W4 requalification (W11-R08).

## 9. W8 integration handoff

```bash
cd <repo-root>/.worktrees/w8-release
git status --short                     # must be clean
git merge --no-ff wp/w11-safety-final   # no conflicts expected; backend/docs only
cd backend
export TEMPO_INFERENCE_MODE=rules_only
.venv/Scripts/python.exe -m pytest -q   # expect 751 passed, 14 skipped
.venv/Scripts/python.exe -m ruff check app tests scripts
```

Then rerun protocol-v2 on the merged checkpoint with `eval_code_commit`/`engine_commit`
recorded, and keep the held-out figures attributed to `884dfa8` / `b32fca7` / W4 `0ef343e`
until a fresh authorized held-out qualification exists. W8 must not present the public
`71/71` / `8/8` final-recommendation numbers as held-out clearance.

## 10. Companion files

- Regression tests: [`backend/tests/engine/test_w11r2_safety_final.py`](../../backend/tests/engine/test_w11r2_safety_final.py)
- Fixes: [`backend/app/diagnosis/view.py`](../../backend/app/diagnosis/view.py),
  [`backend/app/diagnosis/rules.py`](../../backend/app/diagnosis/rules.py),
  [`backend/app/diagnosis/engine.py`](../../backend/app/diagnosis/engine.py),
  [`backend/app/actions/context.py`](../../backend/app/actions/context.py)
