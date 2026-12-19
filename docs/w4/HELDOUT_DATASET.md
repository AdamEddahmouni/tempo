# W4 Independent Held-Out Evaluation Dataset (`w4_v1`)

Status: **frozen, W4-only**. This dataset is the final independent held-out test set for
Adaptive Deal Intelligence (OVO Hack 48, Track 3). Raw scenarios, truth, and generators
live **outside the shared checkout and public repository** in private W4 custody. Only
the manifest is shared. Implementation and tuning agents (W1, W2, W3, W7, W8, W10) must
not read the raw corpus or truth. W4 may read truth only after a run's system outputs are
frozen.

The dataset has 29 cases (`ho_001`..`ho_029`) in the `test` split. Every case belongs to a
new template family (`w4ht_f01_v1`..`w4ht_f29_v1`) and a new seed range
(`480001`..`480029`). W3 Phase 3 (worktree `.worktrees/w3`, commit `1c803b0`, registry
2.0.0: 64 dev + 6 showcase scenarios, 33 families) was scanned at freeze time; there is
zero overlap (see Separation).

## Custody and artifacts

Private custody directory (outside the shared checkout; default
`%USERPROFILE%/.w4_heldout/w4_v1`, override with `W4_HELDOUT_HOME`):

- `inputs.jsonl` — sanitized system inputs only.
- `truth.jsonl` — sealed truth and W0 `ScenarioSpec` records (`custody: W4-ONLY-SEALED`).
- `custody.json` — custody record with hashes, counts, and separation evidence. Not shared.
- `build_heldout.py`, `_schema.py`, `_cases_*.py` — generator and hidden specs. These
  contain answers and are **W4-only**.
- `README.md` — custody warning.

Public safe artifacts (the only shared held-out files):

- `data/eval/manifests/heldout_w4_v1.manifest.json` — W0 `DatasetManifest`
  (`frozen: true`, `split_counts: {"test": 29}`, opaque families, dataset hash).
- This document and `docs/EVALUATION.md` — aggregate coverage, format, method, limits.
  No per-case answers or event text are included.

`data/eval/heldout/` remains in `.gitignore` as a safety net; the checkout must not
contain raw held-out files or a public custody record. Tests enforce both rules.

Freeze values (logical freeze time `2026-12-19T02:00:00+00:00`):

| Item | Value |
|---|---|
| `dataset_sha256` = SHA-256(`inputs.jsonl` bytes + `truth.jsonl` bytes) | `17d08859e467d60078a16381106f3b7c36123dcb8dc519baf5858c811b39721d` |
| `inputs.jsonl` SHA-256 / bytes | `e6c15211412ba30cb15c13fac0e451e7b807d43c46d83d7af55694e574bcab73` / 86,237 |
| `truth.jsonl` SHA-256 / bytes | `1e8820a25e45ee24dc14de5f84114d1368e0064a6398cc98955031ce0f598bf9` / 212,881 |
| Case count / split / seeds | 29 / `test` 29 / 480001–480029 |
| Template families | `w4ht_f01_v1`..`w4ht_f29_v1` |

Rebuild from the repo root with the private builder; the build uses a fixed logical
timestamp, so repeated runs produce identical JSONL bytes, manifest, and hashes. The
builder also reruns the W3 separation scan and fails on any overlap.

## Sanitized system input format

Each `inputs.jsonl` line is `{case_id, input_schema_version, deal_bundle, policies}`:

- `deal_bundle` is a W0 `DealBundle`: unique fictional `creator` (handle, niche, audience,
  `rate_floor_cents`, `stated_preferences`), unique fictional `brand` (category, contact,
  `.example` email), `deal` (`value_cents: null`, default `terms`, stage, timestamps), and
  chronological `events` (`id`, `deal_id`, `occurred_at`, `kind`, `source`, `actor`,
  `raw_text`, benign `metadata`).
- `policies` is the W0 `Policy` list, identical for every evaluated system. Rule
  parameters are visible; applicability lists and descriptions live in sealed truth.
  Policies are agency-level and static across revision cycles; no policy parameter may
  reveal a fact that appears only after the revision index (tested).
- No truth keys, labels, family ids, splits, seeds, strata, or extra annotations appear in
  inputs. All emails use `.example` domains. Tests assert both properties.

## Sealed truth format and W0 contract mapping

Each `truth.jsonl` line carries `custody: "W4-ONLY-SEALED"`, `case_id`, `scenario_id`,
`template_family`, `seed`, `difficulty`, `strata`, `expected_outcome`, `diagnosis`,
`actions`, `facts`, `constraints`, `revision`, `feedback_protocol`, `provenance`, and the
embedded W0 `ScenarioSpec` (`scenario_spec`).

- `expected_outcome` is one of `blocker_diagnosed`, `insufficient_evidence`,
  `healthy_wait`, `explicit_rejection`. Truth `diagnosis.expected_status` adds
  `healthy_wait`, `explicit_rejection`, and (post-revision only) `resolved`.
- W0 `ScenarioSpec` fields are populated natively:
  - `blocker_diagnosed` → `expected_status: "diagnosed"`, `hidden_blockers` = root causes.
  - `explicit_rejection` → `expected_status: "diagnosed"`, `hidden_blockers: ["explicit_rejection"]`.
    It is terminal, not an active stall.
  - `healthy_wait` → `expected_status: "no_active_blocker"`, `hidden_blockers: []`.
  - `insufficient_evidence` → `expected_status: "insufficient_evidence"`,
    `hidden_blockers: []`, `ambiguous: true`.
  - Revision and feedback cases populate the W0 revision and feedback fields
    (`acceptable_actions_after_revision`, `forbidden_actions_after_revision`,
    `feedback_event`, `acceptable_actions_after_feedback`,
    `forbidden_actions_after_feedback`). No placeholder blockers are used.
- `diagnosis` holds `root_causes`, `causal_roles` (`root_cause` / `interacting_root`),
  `symptom_only` (only `communication_silence`), `contributing_factors`, `sub_codes`,
  `abstain_expected`, `allowed_primary_codes`, `prohibited_primary_codes`,
  `grading_mode` (`standard`, `abstention`, or `action_primary`), and notes.
  - Standard: primary must be one of `root_causes`; naming a `symptom_only` code as
    primary is penalized. `communication_silence` is never a root cause.
  - Abstention: `root_causes: []`, no primary code allowed.
  - Controls (`healthy_wait`, `explicit_rejection`): graded on action first; diagnosis
    codes are advisory except prohibited false-alarm primaries.
- `actions` holds `acceptable`, `forbidden`, `trap_actions` (hard policy violations used
  for the constraint-violation metric), and notes.
- `constraints` mirror the input policies field-for-field plus `applies_to_actions` and
  `description` (tests cross-check the shared fields). `applies_to_actions` lists where a
  policy condition is relevant; it is **not** a per-candidate violation verdict. A
  candidate passes when its parameters meet the policy condition (for example, a draft
  awaiting explicit manager approval satisfies `no_external_send_unapproved`, and a
  usage proposal that includes the required fee passes `usage_compensation`).
  `trap_actions` are the actions that necessarily violate a `block` policy; every
  `trap_action` is covered by a blocking policy and every stage has acceptable actions.
  By construction, every acceptable action satisfies all blocking policies; if a grader
  reports a constraint violation for an acceptable action, that is a grader defect.
- `facts` use keys `subject`, `predicate`, plus `value`, `status_expected`
  (`verified` | `inferred` | `conflicting` | `unknown`), event indexes, exact event quotes,
  `conflicting_value`, and `authority_note`. Every quote is traceable to the cited raw
  event text. `unknown` facts capture evidence gaps and carry no invented value.
- `revision` (`ho_018`–`ho_021`): `revision_event_index`, `kind` (`factual_update` or
  `noop_noise`), `is_noop`, `expected_after` (`expected_outcome`, `diagnosis`, `actions`,
  `facts`, `stale_actions`). Cycle 1 is judged on events before the revision index; cycle 2
  uses all events. No-op revisions keep the same state and must not flip the action stance.
  A cycle-1 input must not leak post-revision facts through policies (tested; see `ho_019`).
- `feedback_protocol` (`ho_029`): W0 `feedback_event` (`reject` / `too_passive`) plus
  `acceptable_after`, `forbidden_after`, and `expected_after_feedback`
  (`state_hash_must_not_change`, `weights_version_must_change`,
  `max_abs_weight_delta <= 0.05`, `weights_sum_to_one`, top-action expectations, hard
  constraints still hold).

## Coverage

Difficulty: 7 easy, 12 medium, 10 hard.

| Dimension | Count |
|---|---|
| Diagnosed blocker cases | 18 |
| Insufficient-evidence abstention cases | 4 |
| Healthy-wait cases | 5 |
| Explicit-rejection terminal controls | 2 |
| Initial multi-blocker cases (6) + 1 healthy-wait case that becomes multi-blocker after revision | 7 scenario-stages |
| Factual revisions / no-op revisions | 2 / 2 |
| Adversarial cases (prompt injection, spoofed domain authority, stale forwarded quote + temporal) | 3 |
| Cases with conflicting-evidence facts | 4 |
| Preference feedback-protocol cases | 1 |
| Consent / authenticity constraint cases | 7 |
| Cases tagged symptom trap / constraint trap | 21 / 17 |

Root-cause labels across initial and post-revision cycles: `terms_usage_rights` 9,
`terms_exclusivity` 7, `terms_compensation` 3, `budget_mismatch` 2, `contract_legal` 2,
`missing_information` 2, `payment_issue` 2, `scheduling_deadline` 2. `internal_approval`
is the allowed primary topic in the 5 healthy-wait cases. `explicit_rejection` is the
allowed primary in the 2 terminal controls. `communication_silence` appears only as a
symptom (22 cases) and is never a root. `conflicting_information` is not used as a
primary code; conflicts are carried as `conflicting` facts under term roots and counted
in the conflict strata.

## Separation from the W3 Phase 3 corpus

Source read at freeze: `.worktrees/w3` commit `1c803b0656cf86dbb18afaef5cc0942a35948d0d`,
`data/eval/seeds/template_family_registry.json` (registry 2.0.0, generator 2.0.0), dev
manifest `w3_dev_corpus_v1` (64 cases, 27 families, seed 23,665,459–2,079,369,970), and
showcase manifest `w3_showcase_v1` (6 cases, 6 families, seed 445,544,414–1,817,136,569).
W3's manifests declare `test: 0`.

- Namespace: all families start with `w4ht_` and were authored for this set; seeds
  480001–480029 and ids `ho_###` are reserved for W4.
- Freeze-time scan (and the validation suite, which auto-discovers all registered git
  worktrees, including the main checkout and `.worktrees` siblings, under `data/eval/seeds`,
  `data/eval/generated`, `data/seed`, `data/seeds`, `data/dev`, `data/test`,
  `data/generated`, and `backend/app/eval`) found:
  **70 W3 specs, 33 families, 104 party/contact names, 40 emails, 30 handles**, and
  **0** shared template families, party/contact names, emails, handles, ids, seed ranges,
  or 5-word event shingles (stricter than W3's 8-word leakage threshold).
- Static denylist: the 33 registry families, known W3 names, and a major-real-brand list
  are also checked independently of corpus discovery.
- Internal quality: no 8-word shingle repeats across two different held-out cases (tested).
- W3 templates were not copied, paraphrased, or lightly modified. W4 cases were authored
  independently with new parties, industries, terms, and events. Some mandated evaluation
  categories (for example prompt injection, AI-likeness clauses, or W-9/PO onboarding)
  exist in both corpora, but the scenario content, numbers, wording, and expected actions
  differ; automated shingle checks are mechanical and cannot prove semantic independence.
- If the W3 corpus is absent in a clean public checkout, the discovery test skips with a
  clear message; once W3 seeds are present (in the checkout or a registered worktree),
  any overlap fails.

## Validation

Command: `cd backend && python -m pytest tests/eval -q`

The suite validates: private-custody placement (raw corpus outside the checkout, only
the manifest in the repo); file hashes/sizes/freeze; W0 `DatasetManifest`, `ScenarioSpec`,
`DealBundle`, and `Policy` models; 29 aligned ids; input sanitization (no truth keys or
markers); `.example` emails; truth schema and quote traceability; conflicting/unknown fact
rules; spec/truth action and blocker consistency; truth/input policy agreement;
constraint/trap coverage; revision and no-op soundness; cycle-1 no-future-leak; feedback
protocol bounds; temporal payment math; coverage minimums; W3 family/name/email/handle/id/
seed/5-word-shingle separation; internal shingle uniqueness; public manifest contract; docs
consistency; and no event text in public docs. In a public checkout without the private
corpus, sealed checks skip automatically (`W4_HELDOUT_HOME` can point to a private custody
directory), while the public manifest contract and repo-hygiene checks still run.

## Limitations

- Cases are synthetic, hand-authored in English with USD amounts and fixed Nov 2026–Jan
  2027 dates. They were not collected from real creators or brands.
- The set is small (29 cases) and authored by one W4 agent; founder spot-check is still
  pending. `sub_codes` are descriptive and should not be graded as strict labels.
- Truth diagnosis statuses `healthy_wait`, `explicit_rejection`, and `resolved` are W4
  evaluation conventions layered over W0; W0 `DiagnosisStatus` only has `diagnosed`,
  `insufficient_evidence`, and `no_active_blocker`. The embedded `ScenarioSpec` maps them
  as described above.
- Private custody is a local directory on the authoring machine
  (`%USERPROFILE%/.w4_heldout/w4_v1`, outside the shared checkout). It has no OS-level
  access control beyond file permissions; if the team shares this machine or moves to
  shared worktrees, relocate the directory to a founder-controlled private store and do
  not copy it into any checkout.
- `feedback_protocol` bounds and expected weight change are test oracles, not W0-enforced
  types; the runner must grade them.
- `conflicting_information` is not scored as a primary root; conflict handling is graded
  through conflicting facts and evidence strata.

## Run rules

1. Systems receive only the four top-level keys of each `inputs.jsonl` record. Do not give
   them `truth.jsonl`, `custody.json`, `build_heldout.py`, `_cases_*.py`, or per-case notes.
2. Run all systems on the same inputs and policies; freeze outputs before any W4 truth
   read.
3. Never use this set for prompt, rule, weight, or threshold tuning. Any change creates a
   new version (`w4_v2`), manifest, and custody record; frozen `w4_v1` is not edited.
