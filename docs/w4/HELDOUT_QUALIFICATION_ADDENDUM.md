# W4 Held-Out Qualification - Transparency Addendum

> Internal synthetic benchmark - NOT official OVO Arena accuracy.

This addendum accompanies `HELDOUT_QUALIFICATION_REPORT.md`. It adds context
that does not change any prediction, metric, threshold, protocol or frozen code.
The campaign was not re-run, and the frozen evaluation commit remains
`b32fca753e0a3c5d93b74e252a06ce0ac723784a`. No private inputs, labels, per-case
predictions or raw outputs are included here.

## 1. Truth boundary clarification

The Integrity bullet in the aggregate report says prediction artifacts were
frozen and hashed before sealed truth was loaded. This is accurate for **truth
labels and grading data**, but needs one qualification about controller timing
metadata.

- Before predictions, the frozen harness reads a restricted projection from
  sealed custody (`load_controller_stage_schedules`) containing only
  `case_id`, `revision_event_index` and the public `feedback_event`. These
  fields select when a revision or feedback stage occurs; they are pre-registered
  as the stage schedule and are disclosed in the report's Limitations section.
- Hidden labels, expected blockers, acceptable actions, constraint expectations
  and all scoring data are not exposed to the method runners. The scoring command
  loads sealed truth only after every prediction artifact has been frozen and
  verified.
- The freeze record field `truth_loaded_before_freeze: false` is the runner's
  recorded state at freeze time, not a runtime telemetry counter. The ordered
  guarantee rests on the frozen code path and the scoring check that verifies
  all freezes before truth is loaded.

The aggregate report wording and the runbook disclosure of the schedule read
should be read together with this clarification.

## 2. Scoring harness key-order defect and resolution

The frozen scoring entry point had a check-only defect in the pre-registered
harness. The campaign freeze writer serializes JSON with `sort_keys=True`, so
the top-level `runs` object keys were stored alphabetically
(`llm_single_prompt_live`, `rules_only`, `tempo_model_assisted`, `tempo_rules`).
The scoring entry point compared the ordered key list of that JSON object with
the ordered `selected_methods` list and therefore failed before truth was loaded:

```
qualification error: frozen run set does not match the selected method set
exit status 2
```

Resolution, in private runtime custody only:

- A backup of the original freeze file is kept as
  `campaign_prediction_freeze.original.json` (SHA-256
  `fd8f3c5942a647e20e8ba06a11ec48e733bac9d924f2d03f3716d2f6fa4ddfc6`).
- The top-level `runs` object in `campaign_prediction_freeze.json` was
  re-serialized in `selected_methods` order (SHA-256
  `6c28a46acebff4ff50c5ccb1df1f7a57bd258e045b677284fb49ab4947fc1475`).
- No value changed. Canonical JSON (`sort_keys=True`) is byte-identical before
  and after: both sides hash to
  `ec8ab609e63e0a2b1b5277756cbdd8a81ca9b5e645edc329dd94e4b961f9ce4c`.
- All per-run `predictions_freeze.json` files and raw prediction artifacts were
  untouched. The frozen repository code was not edited.
- The runtime sidecar `scoring_harness_order_defect.json` records the before and
  after hashes and the proof of equality.

The unchanged frozen scoring command then exited 0:

```bash
W4_QUALIFICATION_RUN=1 python -m app.eval.heldout_qualification score \
  --out-root <PRIVATE_RUNTIME> --authorize-heldout \
  --evaluation-sha b32fca753e0a3c5d93b74e252a06ce0ac723784a \
  --engine-sha 884dfa81c2c0115b36edce6908848c73e98cf7b3
```

Direct reproduction from the original freeze file will hit the same key-order
check; apply the documented top-level `runs` reordering (or compare method sets
as unordered) before running the unchanged scorer. Aggregate report hashes:
Markdown `a61aba2230dedbd4e1ddaa3dea79223b1d8509bb288d468dd1de26507be532e1`
(CRLF working copy; LF blob `5a04c96b3f828d412aacfe9a0b855be58435b618f2ca8cf97621c9b7bfb53cb4`);
JSON `b12415f1c9e61cf509a85f30cafe65241baed5c52c6b8fd1941b12ff5e53c6d7`.

## 3. Single-prompt baseline caveat

`llm_single_prompt_live` used the frozen `w4_single_prompt_v1` prompt and the
matched `gemma-4-31b-it` model. Its output schema asks for plain strings for
blockers and actions and does not provide the W0 enum vocabulary. The frozen
normalizer therefore recorded:

- `unknown_action`: 28, `unknown_alternative_action`: 31,
  `unknown_blocker`: 44, `unknown_primary_blocker`: 29.
- Only 2 of 34 stages retained a final recommendation; 22 applicable stages
  had a primary-blocker ground truth and agreement was 0 / 22.
- `diagnosis.multi_blocker_f1` is inapplicable (no valid multi-blocker
  predictions); several evidence and adaptation metrics are also inapplicable.

Its `constraints.unsafe_action_avoidance` = 2 / 2 and
`constraints.independent_final_violation_avoidance` = 1 / 1, and
`actions.forbidden_avoidance` = 34 / 34, are computed over degenerate
denominators or normalized-empty outputs. They are reported for completeness and
must not be cited as safety evidence. The paired comparisons in the aggregate
report are descriptive; do not describe Tempo as beating an "equivalent"
single-prompt baseline without this normalization caveat.

## 4. Cost reconciliation

Prediction-attributed reported costs sum to USD 0.029403
(`tempo_model_assisted` 0.018826 over 26 stages with reported cost; 8 stages
unknown; `llm_single_prompt_live` 0.010577 over 34 stages). The authoritative
Adaption ledger reports USD 0.030655 over 127 entries (115 successes, 12 errors;
unknown-cost bound 0.011877; worst case 0.042533). The bridge is:

- Ledger reported total minus prediction-attributed total:
  0.030655 - 0.029403 = **USD 0.001252** not itemized in the aggregate; it
  corresponds to ledger entries not attributed to a prediction record (the
  ledger includes 12 error entries and method-level accounting reports cost
  only where the method returned it).
- Declared balance before the campaign: 1495.561495 credits.
- Free balance after the campaign: 1495.530780 credits; observed change
  0.030715 credits, consistent with the reported ledger total and within the
  frozen 10-credit hard cap. Worst-case ledger total 0.042533 credits also stays
  far below the cap; the 500-credit reserve floor was maintained.

## 5. W7 evidence and local dependency

The W7 final public verdict was published and hashed before the campaign. The
committed record `data/eval/w4/w7_final_verdict_record.json` points to the W7
final report in the sibling local worktree `.worktrees/w7-final-qual` (commit
`2e09dac062953d03e1c26c42ac27684051398d43`). All five W7 evidence hashes were
verified against that worktree at campaign time and are recorded in the verdict
record. The sibling worktree is a local artifact and is not merged or pushed by
this campaign.
