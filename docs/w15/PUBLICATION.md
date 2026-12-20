# W15: GitHub Publication Record

> **Status:** pre-submission candidate, **not the final frozen submission**.
> **Remote:** `https://github.com/AdamEddahmouni/tempo` (`main`, public).
> **Source checkpoint:** `wp/w8-release @ 85a4ef5` (W8-R8; runtime candidate `26db821` published), plus selected public-safe checkpoints from W17, W18 and W25.
> **Publication base:** `origin/main @ 1abdbef` (W8-R6 publication record). No remote history has been rewritten.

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

---

## 11. W8-R7/W8-R8 publication (2026-12-19)

| Item | Value |
|---|---|
| Publication date and time | 2026-12-19, 20:45-21:00 EST |
| Previous public `main` | `1abdbef2031d5c2a61632779dac9002ac4316ca7` |
| Published checkpoint | `8e15bf1` (first batch); this record is a follow-up fast-forward whose SHA is in the terminal handoff |
| Source workstreams | W8-R8 `85a4ef5`; W25 Phase 2 `5e29880` (selected content); W17 `9fbb077` and W17B `eb53b80`; W18 `ebe146b` |
| Integration owner | W8; publication by W15 |
| Remote operation | Fast-forward `git push origin HEAD:main`; no force, no history rewrite, no branch or tag deletion |

### 11.1 Commit mapping

| Public commit | Title | Source | Published content |
|---|---|---|---|
| `26db821` | `fix(engine): recover generalization and harden commercial safety` | W11-R3 `2008ef5`; W8-R7 `c3dbc17` | Engine recovery, scoped policy isolation, consent/revocation, terminal-rejection suppression, bounded signoff and refusal handling, regression tests and the W11 analyzer |
| `8ea8144` | `docs(evaluation): publish fresh-blind qualification governance` | W4 governance `72c8238` | Five public-safe records under `docs/w4/governance/`; no case material |
| `64782e0` | `feat(viability): derive evidence-backed commercial position` | W16 `11e99fa` | Viability arithmetic, derivation, panel and tests; W16 records; feature-module test discovery |
| `c2511ea` | `feat(intervention): derive a recovery plan from the recommendation` | W19 `c80e7fd` | Intervention derivation, plan component and tests; W19 records |
| `0f63b8c` | `feat(ui): mount viability and intervention with one staleness rule` | W8-R8 `85a4ef5` | Deal and Decision mounts, shared staleness, fee-row correction, R8 integration tests and review findings |
| `b4e6cd0` | `docs(release): record the R7 recovery and R8 integration review` | W8-R7/R8 | Public-safe R7 release record, W11-R3 report and W8 index |
| `4eb0483` | `docs(licensing): record the organizer confirmation and reconcile ownership claims` | W8-R7 `1a95f29` | Licensing wording in README, disclosures, project state, submission checklist and portal drafts |
| `5202cce` | `docs(engineering): establish agent instructions and maintenance workflows` | W25 Phase 2 `5e29880` | `AGENTS.md`, `CONTRIBUTING.md`, engineering docs, SOPs, templates, registry and `tempo_ops` with tests |
| `07e683b` | `chore(arena): regenerate participant answers from the recovered engine` | Generated from `26db821` | `arena/answers.json`, participant-defined format, rules-only, `$0.00` |
| `8e15bf1` | `docs(readme): reflect the published recovery checkpoint` | W15 | README feature/status refresh, documentation index, project state and submission supersession |

Feature branches (not merged into `main`):

| Branch | Tip | Base | Content |
|---|---|---|---|
| `feature/rescue-simulator` | `f0793bd` | `8e15bf1` | W17 and W17B isolated rescue simulation, counterfactual agreement search and sensitivity; not mounted in the app |
| `evaluation/behavioral-resilience` | `36f7358` | `8e15bf1` | W18 pre-registered 64-case metamorphic suite, opt-in by `TEMPO_RUN_RESILIENCE=1`, with retained failures documented |

### 11.2 Verified quality

| Check | Result |
|---|---|
| Backend `pytest` on `main` in the publication worktree | **786 passed, 15 skipped, 0 failed** |
| Backend `pytest` in a fresh clone | **774 passed, 17 skipped, 0 failed** (the difference is environment-dependent W3 corpus discovery, not a failure) |
| Backend `ruff check app tests scripts` | Clean |
| Frontend typecheck | Clean |
| Frontend Vitest | **196/196 passed** (13 files) |
| Frontend production build | OK (chunk-size warning only) |
| W25 `tempo_ops` tests | **82 passed** |
| Engineering `docs-check` | PASS: links resolve, no machine paths or secret patterns |
| Arena | Valid against the participant schema and six public showcase deals; 38/38 quotes exact; engine commit `26db821`; `$0.00` |
| Fresh-clone API smoke | `/api/health` ok; `/api/ready` ready (schema 1, foreign keys on); `/api/deals` served the 6 seeded deals |
| W17 branch | 109 focused backend tests; full backend **883 passed, 17 skipped**; frontend **217 passed**; typecheck and build OK; ruff clean |
| W18 branch, ordinary suite | **776 passed, 81 skipped** (the 64 challenge cases are skipped by default) |
| W18 branch, opt-in suite | **53 pass, 8 fail, 3 inconclusive**; **0 universal-control violations**; failures retained |

A single `tests/remediation.test.tsx` case flaked once under parallel worker load in a scratch checkout and passed in isolation and on every later full run. It is recorded rather than hidden.

### 11.3 Public-safety checks

- No credentials, API keys, tokens, private environment files, databases, logs or build outputs were published.
- No W4 held-out inputs, truth labels, case-level predictions or generators were published. The governance records contain hashes and aggregate outcomes only.
- No W14 training corpus or family holdout was published.
- No new account balance, voucher code, raw provider ledger or private job record was published. Existing historical Adaption spend disclosures were preserved, not expanded.
- Newly published documents were sanitized of machine-specific worktree paths and internal branch checkout instructions. Historical documents already public were left in place.
- The Arena artefact contains only public synthetic showcase inputs and participant-defined provenance.

### 11.4 Deferred content

| Lane | Checkpoint | Status | Reason | What would make it eligible |
|---|---|---|---|---|
| W21 Adaption evidence | `b1fee10` | Deferred | Useful claim matrix, but it contains account spend/balance figures and internal checkpoint references | Owner-approved public extract with account details redacted |
| W22 workflow study | `a1a4e28` | Deferred | Operator answer keys would compromise the prospective study if published now | Methodology/tooling branch after key separation or study completion |
| W4 Phase 3 tooling | `5a7cec5` | Deferred | Built against an older W4 workflow; needs rebase and verification on the current tree | Rebase plus full qualification-tooling verification |
| W4 held-out qualification | `0ef343e` | Equivalent content already public | The earlier aggregate held-out reports are already on `main`; the new material needs private-custody review | Public-safe aggregate increment with no per-case material |
| W4 safety requalification | `b6cfe4b` | Equivalent content already public | The aggregate W4-R3 safety report is already on `main` | Nothing unless a new aggregate is produced |
| W7 Adaptive Data and final qualification | `b3cc89b`, `2e09dac` | Equivalent content already public | Their sanitized aggregates are already represented in `docs/ADAPTION.md` and `docs/w7/` | No new publication needed |
| W7 Phase 5B experiments | `d9c3b86`, `ad07da3` | Experimental | Not release-qualified; contains experimental training and provider work | A release-qualified, public-safe checkpoint |
| W14 training corpus | `724e068` | Private / excluded | Raw synthetic training corpus and family-separated holdout | Never publish the raw corpus; a documentation-only summary could be considered |
| W9 compliance drafts | `8669fe3` | Superseded | Older submission copy; current W9 documents on `main` are newer | No action |
| W10 media capture | `7176115` | Integrated; capture pending | The final media capture has not been frozen | Final capture against the frozen release |
| W25 Phase 2 records | `5e29880` | Partially represented | Engineering guidance is published; volatile workstream records and phase reports are internal state | A curated owner guide, if useful |

### 11.5 Rollback

Revert the publication commits on `main` in reverse order; no data migration or runtime state is involved. The two feature branches can be deleted by the owner if they are not wanted. No published history is rewritten.

### 11.6 Remaining limitations

The repository remains a pre-submission candidate. Held-out safety is **HOLD** and the historical fresh-blind verdict is **NOT QUALIFIED**; model-assisted mode is not requalified on the current engine; the W18 challenge suite retains eight behavioral failures; the rescue simulator is not mounted in the product; and the final demo video, media capture and competition submission are pending owner action.

### 11.7 Follow-up publication: verified R8 corrections and evidence

| Item | Value |
|---|---|
| Previous public `main` | `ffc20e2` |
| Published checkpoint | `8e92186` (this note is a later documentation fast-forward) |
| Source | W8-R8 verified checkpoint `ed99187` (`w8-r8-verified`) |
| Commits | `8925fb2` `fix(ui): corrections from the mounted R8 live run`; `8e92186` `docs(w8): publish the R8 integration report and curated evidence` |
| Functional content | Viability before any decision exists; list-number option naming; shared 4 s async test ceiling; R8 integration regressions |
| Documentation content | Public-safe W8-R8 report, findings F13-F16, W8 index, 11 curated screenshots and `flow_results.json` |
| Tests | Frontend **197/197 passed**, typecheck clean, production build OK. Backend and engine unchanged (previous 786 passed / 15 skipped). |
| Public-safety checks | Screenshots show synthetic showcase data only; the flow record contains no machine paths or credentials. |
| Not included | W8-R9 in-progress work (simulations API and what-if workspace), W17B integration after this checkpoint, W18, W21, W22, W14, W7 Phase 5B |
| Rollback | Revert `8e92186` and `8925fb2`; no runtime state or migration is involved |
