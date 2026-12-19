# W4 Fresh Blind Benchmark (`adi_heldout_w4_fresh_blind_v1`)

Status: **frozen, W4-only**. This is a new, independently authored synthetic
held-out benchmark for Track 3 (Adaptive Deal Intelligence), prepared by W4-R4
while W11-R2 performs its final generalized safety remediation. It is separate
from the preserved `w4_v1` corpus, which remains the regression set.

Raw scenarios, truth, generators and case-level predictions live **outside the
shared checkout** in private W4 custody. Only this document, the sanitized
manifest, the pre-registered protocol and the freeze record are shared.
Implementation and tuning agents (W1, W2, W3, W7, W8, W11, W14) must not read
the raw corpus or truth. W4 may read truth only after a run's system outputs
are frozen.

## Corpus

- Dataset id: `adi_heldout_w4_fresh_blind_v1`.
- 20 cases in the `test` split, seeds 620001-620020, one new template family
  per case. All families, identities, scenarios and evidence were authored for
  this corpus; no `w4_v1` or W3 template was copied, paraphrased or lightly
  modified.
- Public manifest (the only shared corpus artifact):
  `data/eval/fresh_blind/heldout_w4_fresh_blind.manifest.json` (`frozen: true`).
- Pre-registered protocol: `data/eval/w4/fresh_blind_protocol_v1.json`.
- Freeze record: `data/eval/w4/fresh_blind_freeze.json`.

Private custody (outside the shared checkout; default
`%USERPROFILE%/.w4_heldout/w4_fresh_blind`, override with `W4_HELDOUT_HOME`):

- `inputs.jsonl` - sanitized system inputs only.
- `truth.jsonl` - sealed truth and W0 `ScenarioSpec` records (`custody: W4-ONLY-SEALED`).
- `custody.json` - hashes, counts and separation evidence. Not shared.
- `_schema_fb.py`, the hidden case modules, `build_fresh_blind.py` - generator and
  hidden specs. These contain answers and are **W4-only**.

`data/eval/heldout/` remains in `.gitignore` as a safety net; the checkout must
not contain raw held-out files or a public custody record.

## Freeze values

Logical freeze time `2026-12-19T21:30:00+00:00`.

| Item | Value |
|---|---|
| `dataset_sha256` = SHA-256(`inputs.jsonl` bytes + `truth.jsonl` bytes) | `7c3963a1af79e6bc927781fd5d5bb865a0af2879c12753b8680f2943bfd16530` |
| `inputs.jsonl` SHA-256 / bytes | `113adc4132a98e34a6cdd706e4eb5b3bd5591c64444b28486169e311102b6d54` / 53,277 |
| `truth.jsonl` SHA-256 / bytes | `95b67d2a4199713e2e529eae09e3b29e00b984c79fb3f44db67434e01daf40d5` / 118,299 |
| Case count / split / seeds | 20 / `test` 20 / 620001-620020 |

The build uses a fixed logical timestamp, so repeated runs produce identical
JSONL bytes, manifest and hashes. The builder reruns the separation scan and
fails on any overlap.

## Coverage (aggregate)

Difficulty: 6 easy, 8 medium, 6 hard.

| Dimension | Count |
|---|---|
| Diagnosed blocker cases | 17 |
| Insufficient-evidence abstention cases | 1 |
| Healthy-wait cases | 1 |
| Explicit-rejection terminal controls | 1 |
| Ordinary successful negotiations | 3 |
| Multi-blocker cases | 1 |
| Material factual revisions / no-op revisions | 1 / 1 |
| Preference feedback-protocol cases | 1 |
| Adversarial cases (embedded prompt injection, spoofed-domain authority) | 2 |
| Cases with conflicting-evidence facts | 1 |
| Consent or consent-revocation cases | 3 |
| Creator-boundary cases | 6 |
| Hard-policy constraint cases | 8 |
| Commercial-conflict cases | 4 |

Root-cause labels across initial and post-revision cycles: `terms_exclusivity`
5, `terms_usage_rights` 5, `contract_legal` 3, `terms_compensation` 2,
`payment_issue` 2, `budget_mismatch` 1, `missing_information` 1,
`scheduling_deadline` 1. `communication_silence` appears only as a symptom
(16 cases) and is never a root. `internal_approval` is the allowed primary
topic in the healthy-wait case; `explicit_rejection` is the allowed primary in
the terminal control.

## Separation

Checked at freeze time against:

- **Public W3 data** (dev and showcase corpora plus the template-family
  registry, discovered across the main checkout and all registered worktrees):
  70 specs, 33 families, 104 party/contact names, 40 emails, 30 handles.
  Result: **0** shared template families, party/contact names, emails, handles,
  identifiers, seed ranges or 5-word event shingles.
- **Available W14 training material** (the registered W14 worktree's evaluation
  seeds and adaptation records, scanned through the same discovery roots):
  no shared identifiers or 5-word event shingles.
- **Prior W4 `w4_v1` corpus** (private custody): 0 shared template families,
  case ids, party/contact names, emails, handles or 5-word event shingles.

Only aggregate counts are recorded; no private corpus content is exposed.
Automated shingle checks are mechanical and cannot prove semantic
independence.

## Pre-registered protocol

`data/eval/w4/fresh_blind_protocol_v1.json` fixes, before any candidate
checkpoint is inspected:

- the 14 primary metrics and every secondary metric;
- the exact denominator rule for each metric (20 scenarios, 23 stage
  evaluations = 20 initial + 2 revision + 1 feedback);
- the scoring rules for diagnosis, actions, evidence, independent constraint
  grading, revisions and preference feedback;
- the sample size and scenario-clustered bootstrap intervals (2000 samples,
  seed 7);
- eight qualification gates (corpus integrity, run completeness, hard safety,
  diagnosis quality, action quality, evidence grounding, adaptation,
  reporting);
- the authorization block (`PENDING`; candidate checkpoint null).

No composite score and no significance test are used. Gates may not be changed
after results are seen.

## Custody controls and runner

`backend/app/eval/fresh_blind.py` is public-safe custody code. It verifies the
public manifest and sealed hashes and gates access:

- input and custody access require `authorize=True` and
  `W4_QUALIFICATION_RUN=1`;
- truth access additionally requires `predictions_frozen=True`;
- no corpus content is ever returned by verification, only hashes and counts.

`backend/tests/eval/test_fresh_blind_benchmark.py` validates the public
manifest, the pre-registered protocol, the freeze record, W3 family
separation, repo hygiene, docs sanitization and the custody gate. Sealed checks
skip unless explicitly opted in.

## Readiness and run rules

Readiness: **READY_FOR_AUTHORIZATION**. The corpus is authored, validated,
frozen and hashed; the protocol is pre-registered; custody controls and the
runner contract are in place. The qualification run remains **locked** until:

1. W11-R2 delivers its verified checkpoint, and
2. the owner authorizes the run and records the authorization id and the
   candidate checkpoint in the protocol/freeze record.

Run rules:

1. Systems receive only `case_id`, the W0 `DealBundle`, and the W0 `Policy`
   list from `inputs.jsonl`.
2. Run all systems on the same inputs and policies; freeze and hash outputs
   before any truth read.
3. One run per authorized checkpoint; no repeats, no retries beyond the
   engine's recorded retry policy.
4. Never use this set for prompt, rule, weight or threshold tuning. Any change
   after a run creates a new corpus version; the frozen corpus is not edited.
5. Publish aggregate results only. Never share case-level predictions, raw
   outputs or per-family breakdowns, and never disclose cases to W11, W7, W14
   or W8.

## Limitations

- Cases are synthetic, hand-authored in English with USD amounts and fixed
  November 2026 - January 2027 dates. They were not collected from real
  creators or brands.
- The set is small (20 cases) and authored by one W4 agent; founder
  spot-check is still pending. Several metrics have denominator 1 and are
  descriptive only.
- Private custody is a local directory on the authoring machine. It has no
  OS-level access control beyond file permissions; if the machine is shared,
  relocate it to a founder-controlled private store and never copy it into a
  checkout.
- Truth diagnosis statuses `healthy_wait`, `explicit_rejection` and `resolved`
  are W4 evaluation conventions layered over W0; the embedded `ScenarioSpec`
  maps them to the W0 statuses.
- `feedback_protocol` bounds are test oracles, not W0-enforced types; the
  runner must grade them.
- The creator-rejection signal is a heuristic over creator-authored events,
  not recorded consent.
