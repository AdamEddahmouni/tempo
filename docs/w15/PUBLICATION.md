# W15: GitHub Publication Record

> **Status:** pre-submission candidate, **not the final frozen submission**.
> **Remote:** `https://github.com/AdamEddahmouni/tempo` (`main`, public).
> **Source checkpoint:** `wp/w8-release @ 05cc088` (W8-R6; runtime candidate `a00af81`).
> **Publication base:** `origin/main @ 7c24035` (W8-R5 publication record). No remote history has been rewritten.

This record documents what was published, what was deliberately excluded, how the
publication was verified, and how later qualified checkpoints are integrated. The
internal development history, branches and worktrees remain local.

## 1. Remote repository audit

| Item | Observed state |
|---|---|
| Canonical repository | `AdamEddahmouni/tempo` (already renamed from `adaptive-deal-intelligence`; the old URL redirects) |
| Visibility | Public; unchanged by this publication (no private repository was made public) |
| Default branch | `main` at `1503d4d` before the first publication; `7c24035` before the W8-R6 republication |
| Relationship to W8-R5 | `117` commits ahead of `origin/main`, with `origin/main` as its merge base (`0` commits on the other side) |
| Licence | None declared (proprietary, all rights reserved); unchanged |
| Topics / description | Empty topics, pre-Tempo description; updated separately as repository metadata |
| Dirty checkouts | The root `main` checkout has modified and untracked files; it was never reset, cleaned or staged during this work |

## 2. Publication strategy

Remote `main` could have been fast-forwarded to the W8 ancestry, but that ancestry
contains internal worktree notes, local path fragments and provider-side identifiers
that should not become permanently public. Instead, a curated snapshot was published
on top of the existing remote history:

- Internal history is preserved locally (`wp/w8-release` and every workstream branch).
- The published commits are curated, sanitized and verified.
- No force-push and no history rewrite occurred.

## 3. Safety audit and exclusions

Both the W8 tree and the history that would become reachable were audited. The
following were **excluded or redacted** before the first publication commit:

| Category | Handling |
|---|---|
| API keys, credentials, tokens, private keys | None found. The only key-shaped strings are deliberate fake fixtures in defensive tests. |
| Environment files with secrets | None present. `.env*`, `*.pem`, `*.key` are git-ignored. |
| Private W4 held-out inputs, labels, per-case predictions | Not published. The corpus and truth are sealed outside the repository; only hashes, freeze records and aggregate metrics are public. |
| Raw rejected Adaption dataset rows | Not published (excluded upstream by W8). |
| Provider response handles (`resp_...`) | Redacted from the committed Adaption result records. |
| Internal storage paths (`s3://...`) | Redacted from the committed Adaption manifest. |
| Account-scoped dataset, job and run identifiers | Redacted from committed Adaption data and the docs that quoted them. |
| Personal absolute filesystem paths | Replaced with `<repo-root>` in the frozen W7 metrics JSONL. |
| Runtime SQLite databases, debug logs, virtual environments, `node_modules`, caches, build output, worktree directories | Never tracked; git-ignored and committed only through their manifests/lock files. |
| Unnecessary large binaries | None. The largest files are product screenshots used by the README. |

The public W4 manifest is retained: it contains scenario IDs, a reserved seed range
and template-family labels only, with no inputs, labels, per-case predictions or
generator code. The held-out dataset itself remains sealed outside the repository.

## 4. Source-to-publication mapping

| Publication commit | Content | Source |
|---|---|---|
| `3add1cf` | Integrated Tempo product: engine, API, frontend, contracts, public evaluation evidence, documentation | `wp/w8-release @ 7a50955`, curated and sanitized |
| `9e68f14` | Regenerated participant `arena/answers.json` | Generated offline from `3add1cf` |
| `0c2d68a` | W8-R6 increment: W11-R2 safety fixes, W4-R4 fresh-blind infrastructure, custody fix, regenerated Arena artefact, reconciled documentation and tests | `wp/w8-release @ 05cc088` (runtime candidate `a00af81`) |

Later publication commits add this record and presentation fixes. Every
publication commit names its source checkpoint in its message.

## 5. Verification at publication

| Check | Result |
|---|---|
| Backend tests (`rules_only`) | **745 passed, 14 skipped, 0 failed** |
| Backend lint (`ruff check`) | Clean |
| Frontend typecheck (`tsc --noEmit`) | Clean |
| Frontend tests (Vitest) | **85/85 passed** (7 files) |
| Frontend production build | OK |
| Contract compatibility | OpenAPI (`16` paths), `41` JSON Schemas and generated TypeScript types regenerated with **no content drift** |
| Documentation links | **247** relative links and anchors across **109** tracked Markdown files resolve |
| Reproducible startup | 6 showcase deals seeded; `/api/health` ok; `/api/ready` ready (schema 1, foreign keys on); `/api/deals` served data; frontend served Tempo and proxied `/api` to the API |
| Arena artefact | `rules_only`, mock provider, `$0.00`; schema-valid; all invariants passed; participant-defined format, not an official OVO Arena result |
| Secret and privacy scan | Clean apart from deliberate fake test fixtures |

## 6. Claims preserved on `main`

- Tempo is a simulated, human-reviewed hackathon prototype; nothing is sent.
- The latest W4 safety verdict remains **HOLD**.
- Historical held-out discrepancies persisted after W11-R1.
- Model-assisted qualification belongs to engine `884dfa8`; it was not re-qualified after W11.
- Internal evaluations are **not** official OVO Arena scores.
- Experimental Adaption capabilities are not release-qualified.

## 7. Repository metadata proposal

These settings are prepared but not applied without owner confirmation.

| Setting | Proposed value |
|---|---|
| Description | `Tempo - adaptive deal intelligence for creator-brand partnerships. OVO Hack 48 Track 3, simulated human-reviewed prototype.` |
| Topics | `ovo-hack-48`, `hackathon`, `tempo`, `deal-intelligence`, `creator-economy`, `fastapi`, `react`, `typescript`, `sqlite`, `adaption-labs`, `human-in-the-loop` |
| Social preview | [`social-preview.png`](social-preview.png) (1280×640, regenerate with `make_social_preview.py`) |
| Local remote URL | Still uses the old `adaptive-deal-intelligence` name, which GitHub redirects to `tempo`; update only with owner confirmation |

The repository has already been renamed to `tempo` on GitHub. No visibility or
licence change is proposed.

## 8. Incremental publication workflow

W8 remains the authoritative product-integration branch. W7, W11-R2, W14, W4-R4,
W9 and W10 checkpoints are not merged into `main` independently. When W8 produces a
new qualified checkpoint:

1. Diff it against the last published checkpoint.
2. Review new artifacts for privacy, provenance and claim accuracy.
3. Transfer only qualified, public-safe changes into a publication branch.
4. Re-run the verification suite.
5. Push normally (never force) and verify the remote commit.

### Pending handoffs at this publication

These local checkpoints are **not** published and were not merged into `main`
independently. They wait for W8 reconciliation.

| Lane | Checkpoint | Status |
|---|---|---|
| W11 safety follow-up | `wp/w11-safety-final @ b9b3a2c` | Integrated by W8-R6 as `a98143b`; published in `0c2d68a` |
| W4-R4 fresh blind evaluation | `wp/w4-fresh-blind @ 8449d85` | Integrated by W8-R6 as `bd488a4`; published in `0c2d68a` |
| W4 Phase 3 tooling | `wp/w4-final-prep @ 5a7cec5` | Reviewed, not merged: it refactors to the older `w4_v1` workflow and conflicts with the R6 tree |
| W7 Phase 5B experiments | `wp/w7-phase5b @ 9556025` | Experimental; not release-qualified and **not published** |
| W9 submission copy | `wp/w9-compliance @ 8669fe3` | Reviewed, not merged; its current artifacts are already superseded by W4-R3-reconciled copies on `main` |
| W14 training corpus | `wp/w14-training-corpus @ 8caab02` | Integrated; no newer checkpoint |
| W10 media capture | `wp/w10-capture @ 7176115` | Integrated; final capture pending freeze |

## 9. Publication readiness checklist

- [x] Remote audit and history relationship established
- [x] Safety audit of tree and newly reachable history
- [x] Curated publication on the existing remote ancestry
- [x] First verified remote checkpoint
- [x] Arena artefact regenerated from the published engine
- [x] Repository presentation reconciled (README, docs, URLs)
- [x] W8-R6 increment published incrementally with preserved history (`0c2d68a`)
- [ ] Final Arena regeneration on official inputs or schema (if OVO publishes them)
- [ ] Owner decision on the W4 safety HOLD
- [ ] Final W10 media capture and demo link
- [ ] Final freeze, release tag and submission publication

## 10. W8-R6 incremental republication

| Item | Value |
|---|---|
| Publication commit | `0c2d68a` on top of `7c24035` (fast-forward, no force-push) |
| W8 source checkpoint | `wp/w8-release @ 05cc088` |
| Runtime candidate | `a00af815890c2aca8d3ea136ad815e4c9b0d0e04` |
| Engine code | `0eb00937a992c4dcd97cad5dea2ed2bcb4da2f85` |
| Diff scope | 21 files: W11-R2 code + regressions, W4-R4 custody loader + tests, public manifest/protocol/freeze records, the regenerated Arena artefact, W8-R6/W11-R2/W4-R4/W10/W15 documentation, and README/EVALUATION/DEVPOST metric reconciliation |

Pre-publication scans (same rules as §3): no personal filesystem paths, no credentials or private keys, no held-out inputs, truth, generators or case-level predictions. The fresh-blind custody directory in the repository contains only the public manifest. The only key-shaped strings are pre-existing deliberate fake test fixtures.

Verification on the publication snapshot (`0c2d68a`):

| Check | Result |
|---|---|
| Backend `pytest` (`rules_only`) | **758 passed, 15 skipped, 0 failed** |
| Backend lint (`ruff check app tests scripts`) | Clean |
| Frontend typecheck (`tsc --noEmit`) | Clean |
| Frontend tests (Vitest) | **85/85** (7 files) |
| Frontend production build | OK (441.40 kB JS / 126.64 kB gzip) |
| Arena artefact (`--validate-only`) | **Valid** against the participant schema and the 6-scenario public corpus |
| Relative documentation links | **264** links across **116** Markdown files resolve |
| Secret and privacy scan | Clean; only deliberate fake test fixtures |

This checkpoint carries **no** fresh blind qualification claim: the W4 fresh-blind run remains unauthorized here and is running independently, held-out safety remains **HOLD**, and model-assisted results remain historical (`884dfa8`). No release tag was created.
