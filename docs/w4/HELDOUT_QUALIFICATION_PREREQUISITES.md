# Held-out Qualification Prerequisites (protocol v2)

The `w4_v1` held-out corpus is frozen and private. Nothing here authorizes a run;
this is the checklist that must hold **before** Adam authorizes one.

## Authorization gates

1. Adam explicitly authorizes a qualification run in writing.
2. `W4_QUALIFICATION_RUN=1` is set for that run only (the loader refuses inputs or
   truth otherwise).
3. `W4_HELDOUT_HOME` points at the private custody directory (default
   `%USERPROFILE%\.w4_heldout`). Custody never lives in the checkout.
4. `python -m app.eval.cli verify-heldout` prints
   `OK: 29 scenarios, hash matches the manifest` and the public manifest is unchanged.

## Protocol prerequisites

5. `data/eval/w4/protocol_v2.json` is committed **before** the run, and no
   held-out result has influenced any code, metric, prompt or threshold.
6. Predictions are produced and frozen first; truth is loaded only afterwards
   (`load_heldout_inputs` never reads truth, `load_heldout_truth` is a separate call).
7. One repetition, seed 7, temperature 0, `TEMPO_INFERENCE_MODE=rules_only` unless a
   paid model-assisted run is separately authorized by W7.
8. The same methods run on the same stages as the public evaluation; no scenario is
   dropped after seeing results.
9. The engine commit is frozen and recorded; the eval code commit is recorded.

## Reporting prerequisites

10. Aggregate-only reporting. No per-case held-out input, truth, prediction or raw
    output is copied into the checkout or the report.
11. Every primary metric is reported with exact numerator/denominator,
    `scenario_count`, `stage_count`, and a scenario-clustered interval. No significance
    claim.
12. The constraint audit is reported in full, including unverifiable checks. They are
    never counted as passes.
13. Failures (missing, invalid, errored, timed out, inapplicable) are reported
    separately and stay in their denominators.
14. The report states that the corpus is 29 internal synthetic scenarios, not official
    OVO Arena data.

## Preflight and postflight

```powershell
cd backend
$env:W4_QUALIFICATION_RUN="1"   # only for the authorized run
$env:TEMPO_INFERENCE_MODE="rules_only"
python -m app.eval.cli verify-heldout
python -m app.eval.cli run --dataset heldout --methods rules_only,tempo_adaptive `
  --engine-driver app.integration.eval_driver:build_driver --authorize-heldout `
  --out-root <private-output-dir> --run-id heldout_v2
```

Postflight: confirm the custody hash still matches the manifest, confirm no held-out
bytes were written under the checkout (`git status` clean of held-out artifacts), and
record the $0 cost (rules-only) or the authorized W7 spend.
