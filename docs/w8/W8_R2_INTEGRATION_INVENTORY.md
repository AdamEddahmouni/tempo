# W8-R2 Integration Inventory (Phase 1)

- **Release worktree:** `.worktrees/w8-release`
- **Branch:** `wp/w8-release`
- **Starting baseline:** `48838242d2c13df495c45da60313ae00dcc7b936` (`4883824`)
- **Authoritative finding map:** `.worktrees/independent-audit/audit/FINDINGS_REGISTER.json`
  (`AUD-001`..`AUD-022`). Where a workstream document disagrees with the
  register, the register wins and the discrepancy is recorded in the W8-R2 report.

## 1. Verified remediation checkpoints

Every commit was resolved with `git rev-parse --verify <ref>^{commit}` and its
reachable branch checked with `git branch --contains` before integration.

| Workstream | Branch | Checkpoint | Verified | Relation to baseline |
|---|---|---|---|---|
| W5 backend safety | `wp/w5-remediation` | `6ad6216901cfe91c85dcd4786b6114f488629f21` | yes | 4 commits on `4883824` |
| W1/W2 intelligence | `wp/w12-remediation` | `5d1526f48faf704fe6b451d107c5d1c5f9ae914d` | yes | 6 commits on `4883824` |
| W4 evaluation integrity | `wp/w4-remediation` | `275641deb1a6b904e40c689435b4714d422278a2` | yes | 3 commits on `4883824` |
| W7 inference recovery | `wp/w7-qual` | `6f2b5f0` (code), `6b162d1` (docs + sanitized ledger) | yes | branched from `e10cfaf`, **7 commits behind the baseline** |
| W9 documentation | `wp/w9-remediation` | `176060f98ffe3a424fb43f35b65fe788fc0353a3` | yes | 1 commit on `4883824` |
| W10 branding | `wp/w10-capture` | `7176115` (`717611582b8daa2ea500c8ff25b6133f1c3ff577`) | yes | 1 commit on `4883824` |
| W6 frontend | `wp/w6-remediation` | none | **not available** | branch tip is still W5's `6ad6216`; no frontend commit exists |

W7's base divergence matters: `git diff 4883824..wp/w7-qual` lists the Arena
exporter and `backend/app/cli.py` as deleted, but those files were added *after*
W7's merge base `e10cfaf`. A three-way merge keeps them; a naive
`checkout w7 -- <path>` or a rebased cherry-pick would not. W7 is therefore
merged (three-way), never copied wholesale.

## 2. Branch / file overlap matrix

Only six paths are touched by more than one remediation branch:

| File | Branches | Nature of overlap | Resolution rule |
|---|---|---|---|
| `backend/app/actions/preferences.py` | W5 + W12 | W5 adds `RLock` wrappers + `capture_state`/`restore_state`; W12 changes direction interpretation, corroboration keys and bounded steps inside the same methods | Keep both: W5 lock/capture must snapshot W12's internal fields unchanged (W12 adds no new instance attributes; `_direction_counts` keys become sign-aware and are captured as-is) |
| `backend/app/context/reconstruct.py` | W12 + W7 | W12 adds multi-valued rivals, requirement satisfaction, SLA commitments and timing unknowns; W7 adds extraction diagnostics and rejection provenance | Keep both: W7 diagnostics wrap the extraction loop; W12's ledger/revision logic is downstream and must stay intact |
| `backend/app/eval/records.py` | W4 + W7 | W4 extends `MetricValue`/`PairedComparison` and adds `ConstraintAuditSummary`; W7 adds `degraded_reasons`/`diagnostics` to `MethodPrediction` | Keep both (different records) |
| `backend/app/integration/engine.py` | W5 + W7 | W5 adds the engine `RLock`, preference capture/restore, scoped sync; W7 adds per-decision diagnostics and feedback reuse provenance in `decide`/`record_feedback_cycle` | Keep both: diagnostics written inside the locked sections; capture also snapshots `_decision_diagnostics` |
| `docs/ADAPTION.md` | W7 + W9 | W7 updates provider/qualification evidence; W9 updates submission wording | W9's judge-facing text wins on product claims; W7's technical evidence stays |
| `docs/EVALUATION.md` | W4 + W9 | W4 documents protocol v2; W9 documents judge-facing evaluation scope | Keep v2 as the authoritative method; preserve W9's CLI corrections |

## 3. Area inventory (the integration-critical surfaces)

| Area | Producing branch(es) | Files | Integration risk |
|---|---|---|---|
| PreferenceManager locking, capture/restore, internal state | W5 (+ W12 state semantics) | `actions/preferences.py`, `integration/engine.py`, `services/workflow.py` | Rollback must restore corroboration counters and scoped states exactly |
| Structured preference direction and scope | W5 (transport/scope) + W12 (learning math) + W8 eval driver | `api/contracts.py`, `services/workflow.py`, `api/routes/preferences.py`, `actions/preferences.py`, `integration/eval_driver.py` | `preference_direction` must reach W2 as `context["direction"]` over HTTP and in the eval driver |
| W1 diagnosis and fact revision | W12 | `context/reconstruct.py`, `context/extract.py`, `diagnosis/rules.py`, `diagnosis/view.py` | Requirement satisfaction must not be undone by W7's extraction diagnostics |
| W2 candidate generation, consent, policy checks, scoring | W12 (+ W5 server consent) | `actions/context.py`, `library.py`, `policies.py`, `scoring.py`, `diff.py` | Multi-rival sets, `exclusivity_carveouts` key, net floors, approval gating |
| W7 model/rules diagnosis fusion, degradation observability | W7 | `diagnosis/engine.py`, `diagnosis/llm.py`, `observability.py`, `context/llm_extract.py`, `context/verify.py`, `providers/adaption.py` | Model-only hypotheses must never enter rule control flow |
| W4 evaluation adapter, fresh/reused diagnostics | W4 + W7 | `eval/*`, `integration/eval_driver.py` | Protocol v1 history preserved; v2 independent grading on top; reused feedback diagnostics excluded from fresh counts |
| W5 API feedback transport | W5 | `api/contracts.py`, `api/middleware.py`, `services/workflow.py`, `store/repository.py`, `services/reader.py` | OpenAPI + frontend generated types must be regenerated |
| Frontend generated contracts | W0 contracts + W5 | `contracts/schemas/*`, `frontend/src/api/contracts.gen.ts` | Regenerate after contract reconciliation; W6 consumes it |
| Documentation and CLI | W4, W7, W9 | `README.md`, `docs/**`, `backend/app/eval/cli.py`, `backend/scripts/w8_showcase.py`, `backend/app/qualification/cli.py` | W9 owns judge-facing commands; verify every documented command |

## 4. Integration sequence and justification

1. **W5** (`wp/w5-remediation`) - safety, consent, staleness, idempotency,
   request limits and the engine/preference locking scaffold. Nothing else can
   be qualified until this invariant layer exists.
2. **W12** (`wp/w12-remediation`) - intelligence corrections on top of the
   locked state. Resolving here lets W5's capture/restore be checked against
   W12's exact internal state instead of retrofitting it later.
3. **W4** (`wp/w4-remediation`) - protocol v2 evaluation. It changes only the
   measurement layer plus `eval/records.py`, so it must be in place before the
   final engine is graded; v1 stays untouched.
4. **W7** (`wp/w7-qual`) - model-assisted recovery. It is last of the engine
   branches because it touches `integration/engine.py`,
   `context/reconstruct.py` and `eval/records.py`, i.e. one file shared with
   each of W5, W12 and W4. Its three-way merge base is older, so it needs the
   final integrated tree to resolve against.
5. **W9** (`wp/w9-remediation`) - judge-facing documentation, CLI corrections
   and submission checklist. It overlaps W4's and W7's docs, so it lands after
   both.
6. **W10** (`wp/w10-capture`) - Tempo branding. Independent of the backend; it
   lands last before frontend integration.

**W6** is not merged. Its branch has no frontend commit yet and its worktree is
active. Frontend integration resumes at `frontend/src/api/contracts.gen.ts`
regeneration + `ApprovalBar` consent/direction wiring once a verified W6
checkpoint is supplied.

## 5. Constraints carried into integration

- Rules-only (`TEMPO_INFERENCE_MODE=rules_only`), $0 inference, no held-out
  run, no training, no external communication, no deal execution.
- No push to `main`, no modification of `main` or other worktrees.
- Public/private dataset separation preserved (`data/eval/heldout/` stays
  ignored and untouched).
- License selection is an owner decision: no `LICENSE` file is added by W8.
