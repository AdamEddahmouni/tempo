# W5-T4 - Arena Exporter and Reproducible Submission Outputs

**Branch:** `wp/w5-arena-export` | **Worktree:** `.worktrees/w5-arena-export`
**Base:** `wp/w8-integration @ e10cfaf` (the qualified integration checkpoint)
**W9 schema source:** `wp/w9-compliance @ 8669fe3` (`arena/README.md`, `arena/schema/participant_arena_answers.schema.json`)

## 1. What was implemented

`backend/app/arena/` is a thin exporter around the already-integrated engine:

| Module | Responsibility |
|---|---|
| `inputs.py` | `ArenaInputAdapter` boundary plus the `w3-showcase` adapter. Reads the index, bundles, and only `constraints`, `revision_event_index`, `feedback_event` from each scenario spec. Computes the label-free dataset digest. |
| `execution.py` | Runs the legitimate `initial` -> `revision` / `feedback` sequence on `IntegratedDealEngine`, one fresh engine and preference manager per case, with a deterministic scenario clock. |
| `mapping.py` | Maps the final `Decision` into the W9 entry, verifies every evidence reference, and checks the safety invariants. Refuses to write a blocked recommendation or an unverified quote. |
| `provenance.py` | Computes commit, cleanliness, dataset digest, inference configuration, versions, timestamp and command from the actual run. |
| `validation.py` | Mandatory JSON Schema validation (`jsonschema`, Draft 2020-12) plus semantic, provenance, held-out and secret/PII checks. |
| `writer.py` | Atomic `os.replace` output; refuses to clobber unrelated files. |
| `export.py` | Orchestration and semantic-reproducibility helpers. |
| `cli.py`, `../cli.py` | `python -m app.cli arena`. |

There is no second engine and no duplicated Tempo logic. Policies come from
W4's public `build_policies_from_constraints` over the scenario constraints,
exactly as W4's evaluation driver does.

## 2. How W8 should integrate it

1. Merge `wp/w5-arena-export` after `wp/w8-integration` (the ancestry is intact:
   `e10cfaf` is the base commit).
2. Keep `TEMPO_INFERENCE_MODE=rules_only` for the release artifact. No credential
   is needed and none is read.
3. Regenerate `arena/answers.json` on the frozen integration commit (see §4),
   then re-run the backend suite and lint.
4. The only shared-file changes are new files plus one `pyproject.toml` line
   (`jsonschema` in the `dev` extra).

## 3. How W9 should validate the final artifact

```powershell
cd backend
.venv\Scripts\python -m app.cli arena --validate-only ..\arena\answers.json
```

This checks the schema and the semantic layer. The checklist in
`arena/README.md` §4.12 still applies before checking the portal box. W9 should
also confirm `provenance.engine_commit_sha` equals the release commit and that
`arena/answers.json` was regenerated after the last engine change.

## 4. Regenerating after the engine freeze

```powershell
cd backend
$env:TEMPO_INFERENCE_MODE = "rules_only"
.venv\Scripts\python -m app.cli arena --input ..\data\eval\seeds\showcase --out ..\arena\answers.json
```

The command refuses a dirty tracked worktree (the recorded commit must contain
the running code). Commit the code first, generate, then commit the artifact.
Semantic equality across runs is verified by
`backend/tests/arena/test_reproducibility.py`; byte equality is not claimed
because `generated_at_utc` and the unique `decision_id` suffix vary.

## 5. Scenario execution results (rules-only, public showcase)

| Scenario | Sequence | Diagnosis | Recommendation |
|---|---|---|---|
| `scn_show_001` | initial | diagnosed `terms_usage_rights` | `propose_usage_terms` |
| `scn_show_002` | initial | diagnosed `terms_exclusivity` | `propose_usage_terms` |
| `scn_show_003` | initial -> revision | diagnosed `terms_usage_rights` | `propose_usage_terms` (re-evaluated) |
| `scn_show_004` | initial -> feedback | diagnosed `terms_usage_rights` | `propose_usage_terms` (`weights_v1` -> `weights_v2`) |
| `scn_show_005` | initial | insufficient evidence, no primary blocker | `request_clarification` |
| `scn_show_006` | initial | diagnosed `terms_compensation` | `counter_offer` |

All six decisions are `engine_mode=rules_only` with an explicit degraded
reason. No paid inference was performed; inference cost is $0.00.

## 6. Dependencies and schema concerns

- `jsonschema` is required by the exporter and now declared in the `dev` extra.
  Without it the command errors; validation is never silently skipped.
- The W9 schema has no field for per-stage adaptation deltas or stakeholder
  positions. The exporter executes the sequence and maps the final decision;
  the limitation is documented in `arena/README.md` §3.1 and §4.11.
- `policy_version` and `weights_version` in provenance are comma-joined unique
  values across the six entries because each case has its own policy set and
  showcase 004's feedback moves the weights.
- No official Arena input corpus or schema exists, so this remains a
  participant-defined artifact and never an official OVO Arena result.

## 7. Commits to integrate

On `wp/w5-arena-export` (base `e10cfaf`):

- `24cd041` - import the W9 Arena spec and schema at `8669fe3`
- `bdca480` - the exporter, CLI and `jsonschema` dev dependency
- `e2ec678` - 102 focused tests
- documentation commit (`arena/README.md`, this handoff)
- artifact commit (`arena/answers.json`)

## 8. Verification summary

- Arena tests: 102 passed.
- Backend suite: 580 passed, 14 skipped (the W8 baseline plus the new tests;
  the previously skipped optional-`jsonschema` test now runs).
- `ruff check app tests scripts`: clean.
- Schema validation: the generated artifact passes the W9 schema plus the
  semantic layer; 45 evidence references in the six final entries, all verbatim.
- No frontend or contract changes were made.

**Verdict: ARENA EXPORTER QUALIFIED - READY FOR FINAL RELEASE INTEGRATION**
