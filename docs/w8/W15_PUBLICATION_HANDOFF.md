# W15 Publication Handoff

> W8 does not push to public `main`. This records what W15 should review and publish, and what must not change in the public claims.

## 1. Current public state

| Item | Value |
|---|---|
| Public repository | `https://github.com/AdamEddahmouni/tempo` |
| Published `main` checkpoint | `7c24035f19471f8923f9477f24931b69a6194705` |
| Source of the published product snapshot | `wp/w8-release @ 7a50955` (W8-R5) |
| Publication strategy | Curated snapshot on the existing remote ancestry; no force-push, no history rewrite |

## 2. New local candidate

| Item | Value |
|---|---|
| **Runtime candidate** | `a00af815890c2aca8d3ea136ad815e4c9b0d0e04` |
| Engine code | `0eb00937a992c4dcd97cad5dea2ed2bcb4da2f85` |
| Relationship to published source | Descendant of `7a50955`; 2 integration merges + 2 fixes + 1 Arena regeneration, then documentation |

New commits since `7a50955`:

1. `a98143b` - W11-R2 safety fixes (`b9b3a2c`): consent authority, administrative countersignature wait, 6 regressions.
2. `bd488a4` - W4-R4 fresh-blind benchmark infrastructure (`8449d85`): public manifest, pre-registered protocol, freeze record, custody gate, tests and docs.
3. `0eb0093` - custody path sourced from the existing W4 loader (keeps W8's isolation guard strict).
4. `a00af81` - `arena/answers.json` regenerated at engine freeze `0eb0093` and validated.
5. Documentation: W8-R6 report and handoffs, metric reconciliation in `README.md`, `docs/EVALUATION.md` and `docs/w9/DEVPOST_DRAFT.md`, path scrub in the W11-R2 report.

## 3. Publication review notes

- **Public-safe new artifacts.** The W4-R4 files contain no inputs, truth, case text, generator code or case-level predictions. They contain hashes, counts, a seed range, template-family labels and the public manifest - the same class of material already published for `w4_v1`. The custody directory was never opened.
- **No credentials.** No API keys, tokens or private keys were added. The only key-shaped strings in the tree are deliberate fake test fixtures.
- **No personal paths.** `git grep -nI "C:[/\\]Users[/\\]"` leaves only the frozen W7 metrics JSONL (owner decision) - the W11-R2 report path was scrubbed.
- **Arena artifact.** `arena/answers.json` is participant-defined, schema-valid, produced by the frozen engine at `$0.00`, and is not an official OVO Arena result.
- **Claims that must not be upgraded.** Held-out safety remains **HOLD**; W11-R2 did not clear it. Model-assisted results remain historical (`884dfa8`). The factual-adaptation decline and the proposed-avoidance decline must stay disclosed.
- **Stale handoff entry.** `docs/w15/PUBLICATION.md` lists W4-R4 as `ae5247c`; the verified branch tip is `8449d85`. W15 should update that row when it publishes.

## 4. Suggested publication sequence

1. Diff the candidate against the last published source: `git diff 7a50955 a00af81 --stat`.
2. Review every new or changed artifact for privacy, provenance and claim accuracy (see §3).
3. Transfer only qualified, public-safe changes onto the publication branch, as W15 did for W8-R5.
4. Re-run the verification suite on the publication snapshot: backend tests/Ruff, frontend typecheck/Vitest/build, Arena validation, docs link check, secret scan.
5. Push normally (never force) and verify the remote commit.
6. Record the new published checkpoint and its W8 source SHA in `docs/w15/PUBLICATION.md`.

Suggested commit subject:

```
feat(tempo): publish W8-R6 candidate from a00af81
```

## 5. Still blocking a *final* submission publication

- Owner decision on the W4 safety HOLD (W11-R01).
- Model-assisted release claim decision (W11-R08).
- W10 final media capture and demo link.
- Owner sign-off on the frozen candidate.
