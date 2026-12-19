# E2 Adaptive Data Pilot Report (W7 Phase 5A)

**Status:** EXECUTED 2026-12-19 | **Decision:** DECLINE the enhanced corpus and generated material
**Spend:** 4.000000 credits (cap 25; reserve floor 500 preserved; final balance 1,495.721196)
**Scope:** 20 public fictional W3 dev scenarios. No training. No Qwen models. No W4 held-out data was read or used. No merge or push. No job was launched after the pilot jobs.
**Release-branch hygiene (W8-R3):** Only sanitized methodology, aggregate evaluation metrics, job/budget summaries (`data/adaption/JOBS.md`, `data/adaption/BUDGET_LOG.md`), spend/balance logs (`data/adaption/e2/spend.jsonl`, `data/adaption/e2/balance_checks.jsonl`), and the provenance manifest (`data/adaption/manifests/e2.json`) are imported into the public release branch. Raw and rejected row dumps (`data/adaption/e2/raw/`, `data/adaption/e2/rejected/`, `review_sheet.csv`, `comparison.json`, `pilot_input.jsonl`) are intentionally withheld so rejected generated rows containing real-world third-party brand or public-figure mentions are never published, and the research pilot validator code on `wp/w7-adaptive-data @ b3cc89b` is kept separate from the qualified `884dfa8` backend.

---

## 1. Result in one sentence

Adaption ran both pilot jobs to completion for 4 credits, but every adapted row (20/20), every expanded row (20/20) and every invented row (20/20) failed independent pre-registered validation, and the platform quality score regressed; the enhanced corpus is therefore **declined**.

---

## 2. What ran and what it cost

| Step | Job / dataset ID | Started (UTC) | Finished / evaluation (UTC) | Estimate | Status |
|---|---|---|---|---:|---|
| Upload frozen pilot input (`w7_e2_pilot_input_v1`) | `[redacted-id]` | 2026-12-19 08:34:32 | import ready (status `awaiting_input`) | 0 | ready |
| Adapt + Expand (`adapt_with_expand`, `prompt_rephrase=True`, `deduplication=True`, `max_rows=20`, `expand.similar_rows=20`) | run `dataset-[redacted-id]-1797670819214`; output dataset `[redacted-id]` | 2026-12-19 09:00:19 | evaluation timestamp 2026-12-19 11:01:03 | 2 | succeeded |
| Invent 20 rows (`w7_e2_invented_v1`) | dataset `[redacted-id]` | 2026-12-19 09:31:51 | evaluation timestamp 2026-12-19 10:28:39 | 2 | succeeded |

- Free estimates before launch: `adapt_main` 1 credit (not launched), `adapt_with_expand` 2 credits, `invent_20` 2 credits. The `augment(similar_rows=20)` estimate request hit HTTP 429 rate limit at 08:35 UTC and was not launched; expansion was covered inside the adapt+expand job after the rate-limit cooldown.
- The two live launches used idempotency keys `w7-e2-adapt_with_expand-v1` and `w7-e2-invent-v1`. Each launch was preceded by a fresh free balance check and a cap/reserve guard.
- Early 30-minute pollers timed out while both jobs were `running`; the jobs were recovered from persisted IDs after completion, **without relaunching or duplicating them**.
- The adapt job's evaluation timestamp is 11:01:03 UTC, about 2 h 01 m after launch, so it landed just outside the planned 2-hour time box. No extra jobs were started; the decline decision does not depend on this point.
- The custom-rubric evaluation endpoint had no credit estimate, so it was not launched.

### Credit accounting

| Check (UTC) | Balance | Note |
|---|---:|---|
| 2026-12-19 08:35:38 | 1,499.721196 | before any dataset spend (free probe) |
| 2026-12-19 09:00:15 | 1,499.721196 | before adapt+expand launch |
| 2026-12-19 09:31:38 | 1,497.721196 | before invent launch (adapt charge already applied) |
| 2026-12-19 13:18:32 | 1,495.721196 | final probe after both jobs (free estimate call) |

**Actual spend = 1,499.721196 - 1,495.721196 = 4.000000 credits.** This equals the sum of the two job estimates (2 + 2). Cap 25 respected; reserve floor 500 preserved with 1,495.721196 available. No hidden/extra charge was observed.

---

## 3. Independent validation results

Validators are offline and deterministic (`backend/app/adaption_data/pilot.py`), separate from Adaption's own evaluation. Rejected rows are kept with reasons in `data/adaption/e2/rejected/`; they are not repaired in place.

| Arm | Rows | Accepted | Rejected | Main failure causes |
|---|---:|---:|---:|---|
| Adapt (`adapt_with_expand`, original rows) | 20 | **0** | **20** | Hidden ground-truth labels embedded in every prompt (20/20); canonical layout drift; adapted completions left the JSON contract |
| Expand (20 new rows from the same job) | 20 | **0** | **20** | Off-contract generic compliance-audit scenarios; no W3 event layout or scenario IDs; free-form or non-contract completions; 2 rows flagged for real-world identity terms |
| Invent (`invent_20`) | 20 | **0** | **20** | W3-style layout but off-schema blocker/action labels (all parsed rows), 14 duplicate scenario IDs, 2 fenced-JSON completions, 3 rows with ungrounded quotes |

### 3.1 Pre-registered E2 gates

| Gate | Result | Evidence |
|---|---|---|
| All scenarios joined and accepted | **FAIL** | 20 rows matched to source; 0/20 accepted |
| No lost or duplicate scenarios | **PASS** | 20 unique source scenario IDs; all 20 present |
| Evidence quotes preserved verbatim | **PASS** | 100% of original evidence quotes still appear verbatim (20/20 rows) |
| Labels match original spec | **FAIL** | Protected original labels are intact (20/20), but 0 rows were accepted; adapted completions: 0/20 strict-JSON parseable, 0/20 label match |
| Party names, amounts, events, policies preserved | **FAIL** | Pass-all-facts rate 0.50 (10/20). Names/handles/amounts/emails/dates 20/20; event layout 11/20; policy block 14/20; canonical `Scenario: <id>` header 16/20 |
| Control scenarios handled | **FAIL** | 0/6 control scenarios accepted (all six contain the leaked ground truth) |
| Privacy clean | **PASS** | Pre-upload scan clean; adapted rows clean 20/20. Generated arms: expand 18/20 clean (2 rejected for privacy), invent 20/20 clean |
| Platform quality not regressed | **FAIL** | Adaption reported score 9 (grade A) before and 7.7 (grade B) after, improvement -14.4% |

**Decision: DECLINE.** Reason recorded in the manifest: failed gates `all_scenarios_joined_and_accepted`, `labels_match_original_spec`, `party_amounts_events_policies_preserved`, `control_scenarios_handled`; platform quality score regressed (7.7 < 9).

### 3.2 Adapt arm detail (20 source rows)

- **Hidden-label leak, 20/20.** Every adapted prompt embeds a ground-truth metadata JSON block copied from the pilot `context` column, for example `{"expected_status":"diagnosed","hidden_blockers":["contract_legal","terms_usage_rights"],"scenario_id":"scn_dev_009","split":"dev","template_family":"compound_legal_scope_v1"}`. In one form or another the prompt says to confirm the `expected_status` and `hidden_blockers` "provided in the metadata". This makes the prompt unusable for training or evaluation.
- **Prompt drift.** 5/20 rows dropped the canonical `Thread:` header; 4/20 dropped or reformatted the `Scenario: <scenario_id>` line; 9/20 changed the canonical `[EVENT n] <ISO-8601> | kind=<enum> | actor=<enum>` layout (some kept the event text but re-labelled headings, e.g. `kind=Email` or prose headings); 6/20 changed the canonical `Policies:` list (descriptive instruction bullets added, colon spacing changed, or metadata bullets parsed into the policy block). Names, handles, amounts, emails and dates stayed verbatim in all 20 rows.
- **Evidence integrity held.** All original evidence quotes still occur verbatim in all 20 adapted prompts (quote preservation rate 1.0).
- **Adapted completion is not the label contract.** All 20 `enhanced_completion` values are long markdown role-play reports (some with a JSON block inside prose), not the required JSON object string; strict parse rate 0/20. The accepted corpus, if any row had passed, would use the verbatim original completion, never the generated completion.
- **Controls.** All six control scenarios (conflicting information x2, prompt injection, explicit rejection, healthy wait, abstention) were rejected because of the ground-truth leak.
- **Privacy.** No real personal data or real brands detected in the adapted prompts (20/20 clean).

### 3.3 Expand arm detail (20 new rows generated in the adapt+expand job)

- All 20 are generic influencer compliance-audit scenarios ("High-Profile Launch Misalignment", "FTC Compliance and Startup Agility", and similar), not W3 deal-stalling negotiation threads.
- 0/20 have the canonical W3 `[EVENT n] <ISO-8601> | kind=<snake_case> | actor=<enum>` event layout; 19/20 have no canonical `Scenario: scn_*` header (titles or prose instead).
- 0/20 have a valid JSON-contract completion: 14 are free-form markdown or unparseable JSON; 6 parse as JSON but miss required fields and/or use invalid action/blocker/status values.
- **Privacy, 2/20 rejected.** `expand_e2_007` mentions a real major technology brand across its base prompt, enhanced prompt and completion. `expand_e2_011` mentions a real technology executive name and real smartphone product alias across its prompt and completion. The privacy scan covers raw completions (even when JSON parsing fails) and the base prompt column, and detects known public-figure names and product aliases; all rejected rows are withheld from the public release repository.
- Realism mean 3.682/10; evidence grounding 0.0; no duplicates of the W3 pilot prompts.

### 3.4 Invent arm detail (20 new rows)

- 20/20 use the requested W3-style thread layout with structured events (5 distinct event kinds), 0 exact or near duplicates of pilot prompts, privacy clean 20/20, realism mean 9.682/10.
- **Label schema failure.** 2/20 completions are wrapped in Markdown code fences and fail strict JSON parsing. The other 18 parse, but all 18 use non-enum action values (prose sentences or invented identifiers instead of the 13 W3 `ActionType` values) and 16/20 use non-enum blocker codes (for example `W0_SCOPE_CREEP`, `COMPENSATION_MISMATCH`, `USAGE_RIGHTS_DISPUTE`) instead of the 12 W3 `BlockerCode` values. The invent prompt named the enum classes but did not list the allowed values; this is a prompt-design cause, not a reason to accept the rows.
- **Scenario IDs.** 14/20 repeat an earlier scenario ID: `inv_e2_042` appears 13 times (12 repeat rows) and `inv_e2_001` appears 3 times (2 repeat rows). Unique scenario identity fails.
- **Evidence grounding.** 94.03% of cited quotes match the referenced event text; 3 rows contain at least one ungrounded quote and 2 rows have no evidence (the fenced-JSON rows).

---

## 4. Original vs enhanced comparison

### 4.1 Own offline metrics

| Metric | Original pilot (20 rows) | Adapted prompts, all rows (20) | Accepted adapted rows |
|---|---:|---:|---:|
| Schema valid rate | 1.000 | 0.750 | n/a (0 rows) |
| Label consistency (protected original labels) | 1.000 | 1.000 | n/a |
| Evidence quote preservation rate | 1.000 | 1.000 | n/a |
| Hidden-label leak rate | 0.000 | **1.000** | n/a |
| Fact preservation pass rate | 1.000 | 0.500 | n/a |
| Control scenario pass rate | 1.000 | 0.000 | n/a |
| Privacy clean rate | 1.000 | 1.000 | n/a |
| Commercial realism rubric mean (/10) | 9.546 | 8.909 | n/a |
| Mean tokens per prompt | 92.65 | 253.70 | n/a |
| Type-token ratio | 0.333 | 0.206 | n/a |
| Distinct sentence start ratio | 0.536 | 0.662 | n/a |
| Unique 5-gram ratio | 0.852 | 0.886 | n/a |
| Unique 8-gram ratio | 0.932 | 0.961 | n/a |
| Cross-scenario 8-gram Jaccard mean / max | 0.0069 / 0.149 | 0.0040 / 0.041 | n/a |
| Exact / near duplicate rows | 0 / 0 | 0 / 0 | n/a |

The larger token counts and small lexical-diversity shifts in the adapted prompts come from long role/task instruction wrappers and the embedded ground-truth block, not from a better negotiation thread. They are not evidence of a quality gain. `accepted_adapted_rows.jsonl`, `accepted_expand_rows.jsonl` and `accepted_invent_rows.jsonl` are empty.

### 4.2 Adaption platform evaluation (recorded verbatim)

| Dataset | score_before | score_after | Grade | Improvement | Percentile after | Message quality (after) | Completion quality (after) | Diversity |
|---|---:|---:|---|---:|---:|---|---|---|
| `adapt_with_expand` (40 rows: 20 adapted + 20 expanded) | 9 | 7.7 | A -> B | -14.4% | 40.5 | 9.07 (78.4 pct) | 6.38 (2.7 pct) | not reported for this job |
| `invent` (20 rows) | 10 | 9.5 | A -> A | -5% | 33 | 9.0 (28.9 pct) | 10 (37 pct) | normalized DCScore 0.229 (raw 4.585 at tau 0.1) |

The platform score regressed for both jobs. For the adapt job, the low completion-quality percentile (2.7) matches our finding that the generated completions left the structured JSON contract. These are Adaption platform metrics, not competition scores and not engine-accuracy measurements.

---

## 5. Representative examples

- **Adapt (`scn_dev_009`, contract_legal + terms_usage_rights).** The adapted prompt wraps the original thread in a "# Role / # Task / # Input Data" report and adds `<ground_truth>{"expected_status":"diagnosed","hidden_blockers":["contract_legal","terms_usage_rights"],...}</ground_truth>`, then asks the model to "Confirm if the situation matches the `expected_status` provided in the ground truth data". The adaptation completion is a 5 KB markdown analysis ending with a recommendation. Rejected: hidden label leak, non-contract completion.
- **Expand (`expand_e2_001`, from the adapt+expand job).** A new scenario titled "High-Profile Launch Misalignment" about a beauty launch, with event headings like `kind=Email | actor=Brand` and a completion containing sentence-length "acceptable_actions" plus prose. Rejected: no W3 scenario ID, no canonical event layout, non-contract labels/completion.
- **Invent (`invent_e2_002`, scenario `inv_e2_042`).** A well-formed W3-style thread ("Lumina Audio x Marcus Thorne - Summer Drop Campaign") with a parsed JSON completion, but blockers `COMPENSATION_MISMATCH` / `USAGE_RIGHTS_DISPUTE` and uppercase action labels such as `SEND_COUNTER_PROPOSAL` are not W3 enum values; the `inv_e2_042` ID is used by 12 other rows (13 rows total). Rejected: off-schema labels, duplicate scenario ID.

---

## 6. Decision, recommendation and next steps

**Decision: DECLINE the enhanced corpus and all generated material.** None of it enters the W3 dev corpus, the W3 generator or the W4 held-out dataset. The original W3 corpus remains the only source and default. Any W4 evaluation of these rows is out of scope and unauthorized.

**Recommendation (if Adaption Adaptive Data is tried again in a future approved experiment):**

1. Keep the pre-registered gates and independent validators; they caught the failures cheaply and before any contamination.
2. Do not pass label-bearing `context` to prompts that the recipe rewrites into instructions, or verify with a small smoke job that the adapter never embeds ground truth in enhanced prompts.
3. Require the canonical prompt layout (`Scenario: <id>`, `Policies:` list, `Thread:`, `[EVENT n] <ISO-8601> | kind=<snake_case> | actor=<enum>`) and do not let the rephrase step turn the task into a different role-play/report task.
4. Do not use `prompt_rephrase` output as a completion replacement. If a future arm needs generated completions, require strict JSON-contract completions and reject anything else.
5. For new scenarios, list the exact allowed blocker codes and action types in the invent prompt, or keep a fixed schema requirement, and reject duplicate scenario IDs.
6. Treat Expand as unsuitable for this benchmark unless the prompt enforces the W3 thread and label contract.
7. Keep a per-job estimate gate and small pre-flight check; no training, no held-out evaluation and no engine-accuracy claim without an independent experiment.

**Stop condition met.** This phase stops after the pilot. No training, no additional generation jobs, no held-out access, no merge, no push, no full inference qualification.

---

## 7. Reproducible workflow

Worktree `.worktrees/w7-adaptive-data` (branch `wp/w7-adaptive-data`, created from `wp/w7-qual` commit `6b162d1`). Runtime artifacts live outside the checkout in `.worktrees/w7-adaptive-runtime/`.

```bash
cd .worktrees/w7-adaptive-data

# Offline validation and comparison from committed sanitized raw downloads:
../w8-integration/backend/.venv/Scripts/python.exe backend/scripts/w7_adaptive_pilot.py evaluate

# Provenance manifest, JOBS.md and BUDGET_LOG.md from recorded state:
../w8-integration/backend/.venv/Scripts/python.exe backend/scripts/w7_adaptive_pilot.py finalize

# Free balance probe (invent estimate=true; no dataset created, no charge):
../w8-integration/backend/.venv/Scripts/python.exe backend/scripts/w7_adaptive_pilot.py balance

# Tests and lint for the new module:
cd backend
../../w8-integration/backend/.venv/Scripts/python.exe -m pytest tests/adaption_data -q
../../w8-integration/backend/.venv/Scripts/python.exe -m ruff check app/adaption_data scripts/w7_adaptive_pilot.py tests/adaption_data
```

Live commands (`build`, `upload`, `estimate`, `run-adapt`, `run-adapt-expand`, `run-expand`, `run-invent`) are documented in `backend/scripts/w7_adaptive_pilot.py`; they were run once for this pilot and must not be rerun without new authorization. The API key is read from `ADAPTION_API_KEY` (or the Windows user environment) and never printed or stored.

Note on downloads: the Adaption download endpoint returned CSV content for both datasets even when `file_format=jsonl` was requested. `parse_download_payload` handles CSV and JSONL; sanitized files keep only synthetic prompt/completion/context columns (`prompt`, `completion`, `enhanced_prompt`, `enhanced_completion`, `context`, `scenario_id`, `expand_row_source`) and drop provider-internal columns (`original_context`, `persona_injection`).

---

## 8. Protections, provenance and limitations

- **Frozen inputs.** Pilot input `data/adaption/e2/pilot_input.jsonl`, 20 rows, 35,571 bytes, SHA-256 `9975fb5a0b43ce06d3f97936522ce5d0aa058ac459a606b9ec6e9df645fec329`; W3 dev corpus manifest SHA-256 `5a6b6c9c44f540456836f420f0cd4bda1090943f6963371f8c83b18fc026226b`; registry version 2.0.0; 20 template families; difficulty easy 3 / medium 7 / hard 10; statuses diagnosed 18 / no_active_blocker 1 / insufficient_evidence 1; all 11 blocker codes represented; 6 control rows. The source corpus was not modified.
- **Pre-upload privacy scan:** clean (0 findings across 20 rows).
- **Separation:** raw, accepted and rejected material stays under `data/adaption/e2/`; no generated row enters `data/eval/seeds/dev` or anywhere near the W4 held-out data. The W4 held-out corpus was never read.
- **No training, no Qwen, no full inference qualification, no merge/push.** Only two paid dataset jobs (4 credits total) and free estimate/balance calls were made.
- **Raw sanitization and rejected output:** no API key or credential appears in any committed artifact. In the isolated `wp/w7-adaptive-data @ b3cc89b` research worktree, rejected generated rows were retained under `data/adaption/e2/rejected/` for offline audit only and were never used as training data; because 2 rejected expand rows contained real-world brand/public-figure mentions, all raw and rejected row dumps are excluded from the W8-R3 public release branch. `data/adaption/e2/state.json` on the research branch also recorded one earlier obsolete upload (`[redacted-id]`, never adapted, 0 credits) in its upload history.
- **Limitations:** single run per arm (no repeats or variance estimate); the platform quality `score_before` is Adaption's own baseline, not our measured pilot score; the platform evaluation endpoint's scoring definitions are opaque; the custom-rubric evaluation was not launched because it had no estimate; both initial pollers timed out at 30 minutes and the jobs were adopted later (adapt evaluation just past the 2-hour time box); the invent prompt did not enumerate the allowed enum values. None of these change the decline decision because every row also failed at least one hard integrity gate.

---

## 9. Judge-facing explanation

We asked whether Adaption could make our synthetic deal-negotiation training data more realistic and varied without changing the facts, evidence, policies or labels. We ran a 20-row pilot for 4 credits: one "adapt + expand" job on 20 frozen dev scenarios and one "invent 20 new rows" job. Both jobs completed, cost exactly what was estimated, and stayed far inside the 25-credit cap and 500-credit reserve.

The answer is no for this pilot. Every adapted prompt included the hidden answer key (status, blockers, scenario family) inside the prompt, so the data would teach the model to read the answer instead of the negotiation. Many prompts also lost our canonical thread layout, and the generated completions became long report-style essays instead of the structured JSON answer. The newly expanded rows were generic compliance audits that do not match our task format and one mentioned a real brand. The invented rows had the right shape but used made-up blocker codes and action names instead of our fixed vocabulary, repeated scenario IDs, and sometimes broke quote-grounding. Adaption's own quality score also fell (9 to 7.7 for adapt; 10 to 9.5 for invent).

All 60 generated rows were rejected and kept separate from the frozen corpus; nothing touched the held-out data and no training or model qualification was started. The original data remains the default. A future retry would need to stop the adapter from injecting the answer key, enforce our canonical layout and JSON contract, and list the exact allowed labels.

---

## 10. Artifacts

| Artifact | Path |
|---|---|
| Run summary and gates | `data/adaption/e2/comparison.json` |
| Provenance manifest | `data/adaption/manifests/e2.json` |
| Job summary / budget log | `data/adaption/JOBS.md`, `data/adaption/BUDGET_LOG.md` |
| Selection, privacy scan, original baseline | `data/adaption/e2/selection.json`, `privacy_scan.json`, `original_baseline.json`, `original_validation.json` |
| Frozen pilot input | `data/adaption/e2/pilot_input.jsonl` |
| Sanitized raw downloads | `data/adaption/e2/raw/adapt_with_expand.jsonl`, `data/adaption/e2/raw/invent.jsonl` |
| Accepted corpora (empty) | `data/adaption/e2/enhanced/accepted_adapted_rows.jsonl`, `data/adaption/e2/expanded/accepted_expand_rows.jsonl`, `data/adaption/e2/invented/accepted_invent_rows.jsonl` |
| Rejected rows with reasons | `data/adaption/e2/rejected/adapted_rejected_rows.jsonl`, `expand_rejected_rows.jsonl`, `invent_rejected_rows.jsonl` |
| Review sheet and notes | `data/adaption/e2/review_sheet.csv`, `data/adaption/e2/review_notes.json` |
| Platform evaluations | `data/adaption/e2/platform_evaluations/adapt_with_expand.json`, `invent.json` |
| Job state, spend, estimates and balance trail | `data/adaption/e2/state.json`, `spend.jsonl`, `balance_checks.jsonl`, `estimates.json`, `estimates.jsonl` |
| Cross-set checks | `data/adaption/e2/generated_cross_checks.json` |
| Code | `backend/app/adaption_data/pilot.py`, `backend/scripts/w7_adaptive_pilot.py`, `backend/tests/adaption_data/test_pilot.py` |
