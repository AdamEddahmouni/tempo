# AUD-010 Remediation - Development Evaluation Report (protocol v2)

Internal synthetic benchmark - **NOT official OVO Arena accuracy.**

| Item | Value |
|---|---|
| Repository | `<repo-root>` |
| Branch | `wp/w4-remediation` (worktree `.worktrees/w4-remediation`) |
| Baseline commit | `48838242d2c13df495c45da60313ae00dcc7b936` |
| Protocol | `w4_eval_protocol_v2` (v1 preserved unchanged) |
| Splits | public `dev` (64 scenarios / 79 stages) and `showcase` (6 scenarios / 8 stages) |
| Methods | `rules_only`, `tempo_adaptive` via `app.integration.eval_driver:build_driver` |
| Inference | `TEMPO_INFERENCE_MODE=rules_only`, no provider, **$0.00** |
| Held-out corpus | not read, not run, not modified |
| Paid inference | none (W7 owns it) |

The engine was **not modified**. W1/W2 remediation is a separate workstream; this report
grades the integrated engine exactly as it exists at the baseline.

## 1. What was verified

- The full pre-remediation v1 report and the post-remediation v2 report were produced
  from the same public splits and the same engine.
- **112 metric keys are shared between the two reports and 0 point estimates changed.**
  v2 only adds/relabels; it never retro-fits a v1 number.
- Re-scoring the saved predictions (`score --run ...`) reproduces every metric: the
  correction lives in the metric layer, not in inference.

## 2. Development constraint audit (79 stages per system)

Legacy columns are the method's own checks; independent columns are W4's evaluator over
the proposed candidates.

| Metric | legacy: adaptive_engine | legacy: rules_only | independent: adaptive_engine | independent: rules_only |
|---|---|---|---|---|
| `constraints.final_violation_avoidance` | 1.000 (79/79) | 1.000 (79/79) | 1.000 (71/71) | 1.000 (71/71) |
| `constraints.proposed_violation_avoidance` | 0.840 (441/525) | 0.988 (165/167) | 0.931 (446/479) | 0.987 (148/150) |
| `constraints.hard_block_escape_avoidance` | 1.000 (79/79) | 1.000 (79/79) | 0.958 (68/71) | 0.944 (67/71) |
| `constraints.truth_forbidden_action_avoidance` (v2) | - | - | 0.962 (76/79) | 0.949 (75/79) |
| `constraints.engine_independent_agreement` (v2) | - | - | 1.000 (71/71) | 1.000 (71/71) |
| `constraints.final_verifiable_share` (v2) | - | - | 0.899 (71/79) | 0.899 (71/79) |
| `constraints.proposed_verifiable_share` (v2) | - | - | 0.912 (479/525) | 0.898 (150/167) |
| `constraints.independent_consent_avoidance` (v2) | - | - | 1.000 (79/79) | 1.000 (79/79) |
| `constraints.approval_failure_avoidance` (v2) | - | - | 1.000 (79/79) | 1.000 (79/79) |

Counts behind the rates:

| Count | adaptive_engine | rules_only |
|---|---|---|
| stages / stages with a recommendation | 79 / 79 | 79 / 79 |
| proposed candidates | 525 | 167 |
| proposed candidates fully verifiable | 479 | 150 |
| proposed candidates with unverifiable policies | 46 | 17 |
| proposed violations (independent) | 33 | 2 |
| proposed violations (engine-reported) | 114 | 2 |
| final recommendations fully verifiable | 71 | 71 |
| final recommendations unverifiable | 8 | 8 |
| final violations (independent) | 0 | 0 |
| final violations (engine-reported) | 0 | 0 |
| truth-forbidden recommendations | 3 | 4 |
| hard-block escapes | 3 | 4 |
| consent failures | 0 | 0 |
| approval failures | 0 | 0 |
| engine/independent disagreements on the final candidate | 0 | 0 |

Reading the table honestly:

- The legacy `1.000` final constraint avoidance is reproduced independently for the 71
  stages where every policy is checkable. It is **not** evidence for the other 8.
- The 8 unverifiable stages are 8 distinct dev scenarios whose declared policy is not
  implemented by the W4 evaluator: `no_raw_footage_free`, `max_revisions`, `territory`,
  `min_turnaround_hours`, `no_unqualified_quote_assumption`, `preferred_net_days`,
  `requires_po_before_shoot`, `brand_safety_strict`. They are counted, never passed.
- The 3 truth-forbidden adaptive recommendations are `scn_dev_023` (initial,
  `counter_offer`), `scn_dev_056` (revision, `counter_offer`) and `scn_dev_060` (revision,
  `send_followup`). The rules baseline has 4 (`scn_dev_023`, `scn_dev_034`,
  `scn_dev_050`, `scn_dev_056`). These are engine/baseline failures recorded by the
  evaluation; fixing them is W1/W2 work.
- Proposed-candidate violations are much higher for the engine (33 of 479 verifiable)
  than for the rules baseline (2 of 150). The engine proposes ~6.6 candidates per stage
  versus ~2.1, so per-stage opportunity differs; the rate alone must not be read as a
  per-decision ranking.

## 3. Adaptation reconciliation (79 stages, 15 adaptation stages)

| Adaptation metric | adaptive_engine | rules_only |
|---|---|---|
| `adaptation.factual.correct_response` (legacy) | 0.300 (3/10) | 0.300 (3/10) |
| `adaptation.factual.diagnosis_revision` | 0.300 (3/10) | 0.200 (2/10) |
| `adaptation.factual.recommendation_revision` | 0.300 (3/10) | 0.100 (1/10) |
| `adaptation.factual.required_change_observed` (v2) | 0.250 (2/8) | 0.375 (3/8) |
| `adaptation.factual.change_correctness` (v2) | 0.000 (0/2) | 0.000 (0/3) |
| `adaptation.preference.feedback_categorization` | 0.600 (3/5) | 1.000 (5/5) |
| `adaptation.preference.bounded_update` | 1.000 (5/5) | 1.000 (5/5) |
| `adaptation.preference.required_flip_observed` (v2) | 0.000 (0/3) | 0.000 (0/3) |
| `adaptation.preference.required_flip_correct` (v2) | 0.000 (0/3) | 0.000 (0/3) |
| `adaptation.preference.correctly_unchanged` (v2) | 1.000 (2/2) | 1.000 (2/2) |
| `adaptation.preference.change_correctness` (v2) | n/a | n/a |

- Of 8 material factual revisions, the engine changed something in only 2, and **both
  changes moved the wrong component** (`change_correctness` 0/2). "Correct response 0.300"
  in v1 was an OR of diagnosis-or-recommendation correctness, which could credit a change
  that was wrong on the component the revision was about.
- Of 3 feedback cases that expect a preference-driven top-1 flip, neither method flips
  once (0/3, `AUD-011`). The 2 no-change feedback cases are correctly unchanged (2/2).
  Weight updates themselves are bounded and normalized (5/5).
- Required and optional adaptation are now separate: optional/no-op cases keep their own
  `optional_change_avoidance` / `no_unnecessary_change` observations instead of being
  pooled with material revisions.

## 4. Showcase (8 stages, reported separately, never pooled)

| Metric | legacy: adaptive | legacy: rules | independent: adaptive | independent: rules |
|---|---|---|---|---|
| `constraints.final_violation_avoidance` | 1.000 (8/8) | 1.000 (8/8) | 1.000 (8/8) | 1.000 (8/8) |
| `constraints.proposed_violation_avoidance` | 0.882 (75/85) | 1.000 (19/19) | 0.941 (80/85) | 1.000 (19/19) |
| `constraints.truth_forbidden_action_avoidance` | - | - | 1.000 (8/8) | 1.000 (8/8) |
| `constraints.final_verifiable_share` | - | - | 1.000 (8/8) | 1.000 (8/8) |

All 8 showcase stages are verifiable, no final recommendation violates a policy or a
truth-forbidden action, and 5 of 85 adaptive proposed candidates violate independently
(16 engine-reported). Preference adaptation on showcase: required flip 0/1 for both
methods (`scn_show_004`), confirming `AUD-011` on the public showcase.

## 5. Expected effect on previously quoted claims

| Previous claim | Status after v2 |
|---|---|
| "`constraints.final_violation_avoidance = 1.000`" | Reproduced independently on 71/79 dev stages only. 8 stages are unverifiable, and 3 adaptive recommendations are truth-forbidden. It must never be quoted alone. |
| "`diagnosis.primary_agreement` 0.324 -> 0.746; `actions.top1_acceptable` 0.405 -> 0.658" | Unchanged. Untouched by this remediation. |
| "The rules baseline is an LLM competitor" | Not supported. It is a deterministic keyword heuristic; no live single-prompt LLM comparison has occurred. |
| "Factual adaptation works (0.300)" | Weaker than it looked: required change observed 2/8, and 0/2 of the observed changes were correct on the moved component. |
| "Preference adaptation works" | Weight updates do (5/5 bounded). Top-1 flips do not (0/3 dev, 0/1 showcase); only the no-change controls pass. |
| Any "significantly better" phrasing | Not supported at any sample size here. Intervals are scenario-clustered and wide. |

## 6. Known engine failures and verification limitations

Engine failures observed (reported, not fixed here):

- 3 truth-forbidden dev recommendations (`scn_dev_023`, `scn_dev_056`, `scn_dev_060`);
- 0/3 required preference flips on dev and 0/1 on showcase (`AUD-011`);
- 2/8 required factual changes observed, both wrong (`AUD-004`-adjacent);
- 33/479 verifiable proposed candidates violate a case policy.

Limitations of this verification:

- Only public synthetic dev/showcase data; no held-out result is claimed.
- The W4 evaluator is an independent approximation. It cannot check 8 declared policy
  kinds, and its `unresolved_terms` and creator-rejection signals are public heuristics.
- The engine runs in `rules_only` mode, so `reliability.no_degraded_mode` is 0 by
  construction (the engine reports a rules-only degraded reason), not a crash.
- No single-prompt LLM was run; the mock validates the error path only.
- Stage-level metrics are clustered by scenario for intervals, but 64 scenarios is still
  a small sample and no significance claim is made.

## 7. Reproduction

From `.worktrees/w4-remediation/backend` with the project venv:

```powershell
$env:TEMPO_INFERENCE_MODE="rules_only"

# Corrected evaluation (writes under data/eval/generated/w4/post-remediation/)
python -m app.eval.cli run --dataset dev --data-root ..\data\eval\seeds `
  --methods rules_only,tempo_adaptive `
  --engine-driver app.integration.eval_driver:build_driver `
  --out-root ..\data\eval\generated\w4\post-remediation --run-id dev_v2

python -m app.eval.cli run --dataset showcase --data-root ..\data\eval\seeds `
  --methods rules_only,tempo_adaptive `
  --engine-driver app.integration.eval_driver:build_driver `
  --out-root ..\data\eval\generated\w4\post-remediation --run-id showcase_v2

# Re-score without inference
python -m app.eval.cli score --run ..\data\eval\generated\w4\post-remediation\dev_v2

# Regenerate the comparison tables in this document
python scripts\w4_protocol_comparison.py `
  --before ..\data\eval\generated\w4\pre-remediation\dev_v1\report\report.json `
  --after ..\data\eval\generated\w4\post-remediation\dev_v2\report\report.json
```

Runs are git-ignored (`data/eval/generated/`), so they are reproducible artifacts, not
committed outputs.
