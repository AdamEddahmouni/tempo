# Naming Conventions

Rules for naming files, folders and identifiers in this repository. They apply to new work. Existing names that already follow their ecosystem's convention stay as they are, and stable machine-readable identifiers never change just to look tidier (see §4).

## 1. Source code

| Kind | Convention | Examples in the repo |
|---|---|---|
| Python modules and packages | `snake_case` | `backend/app/integration/eval_driver.py` |
| Python functions and variables | `snake_case` | `build_driver`, `discover_seeds_root` |
| Python classes and enums | `PascalCase` | `TempoEngine`, `BlockerCode`, `AdaptionClient` |
| Python constants | `UPPER_SNAKE_CASE` | `PRODUCT_NAME`, `API_VERSION` |
| React components (file and export) | `PascalCase.tsx` | `DecisionPage.tsx`, `EvidenceQuote.tsx` |
| TypeScript modules without a component | `camelCase.ts` | `httpSource.ts`, `createSource.ts`, `labels.ts` |
| TypeScript types and interfaces | `PascalCase` | `DataSource`, `DecisionView` |
| TypeScript functions and variables | `camelCase` | `blockerLabel`, `factValue` |
| Generated code | `*.gen.ts`, never edited by hand | `contracts.gen.ts` |

## 2. Tests

| Kind | Convention |
|---|---|
| Python | `backend/tests/<area>/test_<behaviour>.py`, mirroring `backend/app/<area>/` |
| Frontend | `frontend/tests/<topic>.test.ts(x)` |
| Workstream regression suites | `test_w<N>_<topic>.py` is acceptable when the suite pins a specific qualification or safety gate (for example `test_w8_release_qualification.py`). Prefer a behaviour name for new general tests. |

## 3. Documentation and assets

| Kind | Convention | Examples |
|---|---|---|
| Entry points | Ecosystem names | `README.md`, `LICENSE`, `pyproject.toml`, `package.json` |
| Top-level guides in `docs/` | `UPPER_SNAKE_CASE.md`, descriptive | `GETTING_STARTED.md`, `EVALUATION.md`, `PRODUCT_LANGUAGE.md` |
| Engineering records | `docs/w<N>/` folder per workstream, `UPPER_SNAKE_CASE.md` inside | `docs/w8/W8_R3_RELEASE_REPORT.md` |
| Frontend design research | `frontend/design/NN-topic.md` (numbered reading order) | `03-experience-spec.md` |
| Screenshots | lowercase, hyphenated, ordered: `NN-<workspace>-<state>-<viewport>.png` | `03-decision-desktop.png` |
| Machine-readable records | lowercase `snake_case.json` / `.jsonl` | `qualification_summary.json` |

Avoid redundant prefixes (`docs/w4/W4_…` is tolerated in existing records but not needed in new ones), unexplained abbreviations in file names, and words like `final`, `new` or `v2` unless the file really is a versioned artefact (for example a frozen protocol).

## 4. Protected identifiers: never rename

These names are contracts with other code, other workstreams, judges or frozen evidence. A cosmetic rename would break compatibility or provenance.

- API paths (`/api/deals/{id}/events`, `/api/decisions/{id}/feedback`, …) and HTTP error codes (`decision_stale`, `policy_violation`, …)
- JSON Schema properties and contract type names in `contracts/schemas/`
- Enum values: `BlockerCode`, `ActionType`, `FeedbackReason`, `engine_mode`, `TEMPO_INFERENCE_MODE` values
- Scenario, deal, event, evidence, action, candidate and policy IDs (`scn_show_003`, `evt_scn_show_003_04`, `policy_rate_floor`, …)
- Database table and column names, and `schema_version`
- Frozen manifests, SHA-256 files and provenance hashes under `data/eval/`, `data/adaption/` and `arena/`
- Historical evaluation outputs and qualification ledgers
- `arena/answers.json` and `arena/schema/` (public submission paths)
- Paths referenced from code or tests: `docs/w5/openapi.json`, `docs/workstreams.json`, `docs/w4/…`, `docs/w7/…`, `docs/w8/…`
- Environment variables: `TEMPO_INFERENCE_MODE`, `ADI_*`, `ADAPTION_*`, `VITE_*`
- The Python distribution and npm package names (`adaptive-deal-intelligence`, `adaptive-deal-intelligence-frontend`) until a planned migration (see `docs/w13/W13_REPORT.md` §6)

## 5. When a rename is justified

1. Search every reference first: `git grep -n "<old name>"`, including code, tests, data manifests and docs.
2. Move with `git mv` so history follows the file.
3. Update every reference in the same commit.
4. For anything importable or addressable, keep a compatibility shim or alias for at least one release, and note it in the changelog or report.
5. Run the full verification set: backend tests, frontend typecheck, tests and build, and a link check.
