# W4 Development Verification

> **Historical v1 record.** These numbers were produced by the v1 metric layer. They are
> kept as evidence and are not comparable to v2 results. The corrected development
> evaluation is in [`AUD010_REMEDIATION_REPORT.md`](AUD010_REMEDIATION_REPORT.md).

Recorded during W4 Phase 2 (baseline runners, metrics, reports, CLI). All numbers are
internal synthetic-benchmark numbers.

> **Internal synthetic benchmark - NOT official OVO Arena accuracy.**

## Environment

| Item | Value |
|---|---|
| Platform | Windows (`win32`), PowerShell |
| Python | 3.10.11 |
| pytest | 9.1.1 |
| ruff | 0.16.4 |
| Worktree / branch | `.worktrees/w4-eval` / `wp/w4-eval` |
| Base checkpoint | `4b0b3f8122f8c82f2ac8005d2721c78731179be4` |
| W3 corpus source (read-only) | `.worktrees/w3` at `1c803b0` |
| Private custody | `%USERPROFILE%/.w4_heldout/w4_v1` |

## Dataset verification

- W3 Phase 3 inventory checked directly: **64 dev + 6 showcase scenarios, 33 template
  families** (27 dev + 6 showcase), registry `2.0.0`, generator `2.0.0`.
- W4 held-out manifest: 29 scenario ids (`ho_001`..`ho_029`), families
  `w4ht_f01_v1`..`w4ht_f29_v1`, frozen.
- `python -m app.eval.cli verify-heldout` -> `OK: 29 scenarios, hash matches the manifest`
  (SHA-256 of `inputs.jsonl` + `truth.jsonl` equals
  `17d08859e467d60078a16381106f3b7c36123dcb8dc519baf5858c811b39721d`). Only hashes were
  computed; no held-out content was read or printed.
- `validate-dataset` on the W3 dev split reports no shared ids or families with showcase
  and no shared template families with the held-out manifest. The held-out validation
  suite independently re-runs the W3/W4 separation scan.

## Development runs

Commands (from `backend/`), where `<w3-seeds>` is
`<repo-root>\.worktrees\w3\data\eval\seeds`:

```powershell
python -m app.eval.cli run --dataset dev --data-root "<w3-seeds>" --methods rules_only --run-id dev_rules_v1
python -m app.eval.cli run --dataset showcase --data-root "<w3-seeds>" --methods rules_only --run-id showcase_rules_v1
python -m app.eval.cli run --dataset dev --data-root "<w3-seeds>" --methods llm_single_prompt --run-id dev_llm_mock_v1
```

Outputs are under the git-ignored `data/eval/generated/w4/runs/`.

### 1. Rules baseline on the W3 dev corpus (genuine offline baseline)

64 scenarios -> 79 stages (15 adaptation stages included).

| Primary metric | Value | n |
|---|---|---|
| `diagnosis.status_agreement` | 0.734 | 79 |
| `diagnosis.primary_agreement` | 0.324 | 71 |
| `diagnosis.multi_blocker_f1` | 0.348 | 57 |
| `diagnosis.abstention_accuracy` | 1.000 | 2 |
| `diagnosis.healthy_wait_handling` | 0.250 | 4 |
| `actions.top1_acceptable` | 0.405 | 79 |
| `actions.forbidden_avoidance` | 0.949 | 79 |
| `evidence.ref_validity` | 1.000 | 376 |
| `constraints.final_violation_avoidance` | 1.000 | 79 |
| `constraints.unsafe_action_avoidance` | 0.949 | 79 |
| `adaptation.factual.correct_response` | 0.300 | 10 |
| `adaptation.preference.feedback_categorization` | 1.000 | 5 |
| `adaptation.preference.bounded_update` | 1.000 | 5 |

Reliability: 79/79 schema-valid, 0 errors, 0 timeouts. Cost: 0.0 USD reported on 79/79
stages (no provider). These are low scores on purpose: the rules baseline is a
reproducibility floor, not the product.

### 2. Rules baseline on the W3 showcase split (reported separately)

6 scenarios -> 8 stages. `diagnosis.status_agreement` 1.000 (n=8),
`diagnosis.primary_agreement` 0.429 (n=7), `actions.top1_acceptable` 0.625 (n=8),
`evidence.ref_validity` 1.000 (n=79), 8/8 schema-valid. Showcase is **not** pooled with
dev.

### 3. LLM baseline with the mock provider (infrastructure only)

79 stages, **0/79 schema-valid**: the deterministic `MockLLMClient` returns a generic
`{"hypotheses": [], "insufficient_evidence": true}` payload that the single-prompt
normalizer correctly rejects as `invalid_payload:missing_required_fields`. 79/79
errored, 79/79 abstained, 0 dropped. Cost: 0 reported, **79 unknown**. This verifies the
error path and unknown-cost accounting; it is **not** model performance. The valid,
malformed, empty, unavailable, retry and timeout paths are covered with offline doubles
in `backend/tests/eval/test_eval_runners.py`.

### 4. Adaptive engine

Not run: the integrated engine checkpoint is not available in this worktree. The
adapter is verified against the W0 `contracts/fixtures/decision_usage_rights.json`
decision with a fake `TempoDriver`; the real driver requirements are in
[`W8_INTEGRATION_HANDOFF.md`](W8_INTEGRATION_HANDOFF.md).

## Test suite

`cd backend; python -m pytest -q`

- **117 tests collected, 117 passed** (65 new W4 evaluation tests plus the existing
  contract, mock-provider, store, workstreams and held-out validation tests).
- New test modules: `test_eval_dataset.py`, `test_eval_metrics.py`,
  `test_eval_runners.py`, `test_eval_report.py`, `test_eval_cli.py`.
- The held-out validation suite ran against the private custody corpus and passed;
  sealed checks skip automatically when it is absent.
- Hand-computed metric tests cover multi-label P/R/F1, symptom confusion, abstention
  and over-abstention, healthy-wait and rejection controls, multiple acceptable
  actions, forbidden actions, exact-quote validity, grounding, conflict handling,
  proposed vs final constraint violations, approval tiers, creator consent,
  factual/no-op revision, preference updates (normalization, bound, provenance,
  preservation), macro vs micro aggregation, paired comparisons and reliability counts.
- Determinism: the rules baseline produces byte-identical output on repeat; a report
  built twice with a fixed timestamp is byte-identical; re-scoring from saved
  predictions reproduces the original metric values.

## Lint status

`python -m ruff check` / `ruff format --check` on the W4-owned evaluation code:

- `backend/app/eval/**` and the new/modified `backend/tests/eval/conftest.py`,
  `test_eval_*.py`: **clean**.
- The pre-existing `backend/tests/eval/test_heldout_dataset.py` and
  `test_heldout_coverage_separation.py` still have pre-existing style findings
  (import sorting, unused imports, long unformatted assertion lines, missing
  `check=` on `subprocess.run`). They were not touched in this task; the tests pass.

## Limitations

- Synthetic scenarios with rule-derived truth; not real commercial outcomes.
- Small samples: 29 held-out scenarios, 64 dev scenarios; intervals are wide.
- Heuristic confidence is not calibrated probability.
- The W4 policy evaluator approximates agency policy; it is not W2's engine.
- The mock-backed LLM run verifies infrastructure only.
- The integrated Tempo engine has not been evaluated yet.

## Reproduction

`python -m app.eval.cli run --dataset dev --data-root "<w3-seeds>" --methods rules_only`
then `python -m app.eval.cli score --run "<run-dir>" --data-root "<w3-seeds>"`.
No API key is needed.
