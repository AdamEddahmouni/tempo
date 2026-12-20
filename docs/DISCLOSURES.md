# AI Assistance, Provenance, Originality & Dependency Disclosure Ledger

> **Project:** **Tempo** (*"The right move, at the right time."*; repository: `adaptive-deal-intelligence`)
> **Competition:** OVO Hack 48 — Track 3: Rescue the Stalled Deal (`Rescue`)
> **Founder & Sole Human Entrant:** Adam Eddahmouni (`https://github.com/AdamEddahmouni/tempo`)
> **Reconciled:** `2026-12-19` (W8-R4 safety integration on `wp/w8-release`: W11 `10f768b` merged at `7d0825d`, model-assisted results remain attributed to `884dfa8`; W4-R3 replayed the deterministic held-out run on `8caab02` with identical results (safety HOLD); previously W8-R3 release consolidation — reconciled against git commit trailers, manifests, dependency files, independent audit findings `AUD-001`..`AUD-022`, W6-V2 `8f913a8`, W7 live qualification `2e09dac`, W7 E2 Adaptive Data pilot `b3cc89b`, and W4 blind held-out qualification `0ef343e` on qualified engine `884dfa8`)

OVO Hack 48 rules require full, honest disclosure of AI tools and their roles, reused code/templates, synthetic data, simulated actions, and third-party attribution. This ledger is the canonical source of truth for [`README.md`](../README.md), Devpost, OVO Portal (`≤1,200`-character summaries), and judge review.

---

## 1. Human Authorship & Ownership

AI tools are **not** human contributors or teammates. **Adam Eddahmouni** is the solo human entrant, product owner, and responsible author of this submission, directing:

- Problem selection, creator-brand talent-management domain framing, and Track 3 product vision (*Tempo*).
- Architectural boundaries: deterministic-first guardrails (`TEMPO_INFERENCE_MODE=rules_only` default), exact-quote evidence verification, strict separation of factual adaptation vs. bounded preference adaptation, human-in-the-loop approval tiers, and honest degraded-mode reporting.
- Multi-workstream task decomposition, contract review, safety/spend gates (including pre-registered Adaption qualification caps, `500`-credit reserve floor, declining the E2 Adaptive Data generated corpus, and the AutoScientist specialized-model `NO-GO` decision), independent pre-release audits (`AUD-001`..`AUD-022` and W11 safety review), and final release decisions (`D01`–`D13`).

---

## 2. AI-Assisted Development Tools & Recorded Models (Git Provenance Audit)

The table below reconciles **every AI coding agent and model** recorded across workstream git commits, handoff documents, qualification campaigns, and release consolidation worktrees:

| Tool / Platform | Recorded Model Name(s) | Role in Project | Verified Workstreams / Commits |
|---|---|---|---|
| **OpenCode coding agent** | `SubQ Savant 1.4 Free` (`opencode-go/subq-savant-1.4-free`) | Architecture proposals, W0 Pydantic contracts & SQLite DDL, W2 adaptive decision engine (`backend/app/actions/`), W5 FastAPI/SQLite API (`backend/app/api/`, `persistence/`), W7 Adaption provider client & qualification tooling (`backend/app/providers/adaption.py`, `backend/app/qualification/`) | `main` (`4dfbea1`..`1503d4d`), `wp/w2-adaptive-decision-engine` (`597e459`), `wp/w5-api` (`ab70d12`), `wp/w7-adaption-integration` (`4b6030a`) |
| **Claude Code / Anthropic** | `Claude Opus 5.5` / `Claude Opus 5` (`Co-Authored-By`) | W1 context reconstruction, 5-step exact-quote verifier, prompt-injection quarantine, causal blocker diagnosis (`backend/app/context/`, `intelligence/`); W12 commercial reasoning & preference corroboration remediations (`5d1526f`); W5-R1 server safeguard & lifecycle remediations (`6ad6216`); W8 integration & W8-R2 qualification (`8607057`..`884dfa8`); W5-T4 deterministic Arena exporter & validator (`backend/app/arena/`); W7 final Stages A–C live qualification (`2e09dac`) & E2 Adaptive Data pilot (`b3cc89b`); W4 blind held-out qualification (`0ef343e`) | `wp/w1-core-intelligence` (`e34bb0f`), `wp/w5-arena-export` (`f7a38e3`..`4883824`), `wp/w8-release` (`884dfa8`), `wp/w7-final-qual` (`2e09dac`), `wp/w7-adaptive-data` (`b3cc89b`), `wp/w4-heldout-qual` (`0ef343e`) |
| **Claude Code / Anthropic** | `Claude Sonnet 5.5` (`Co-Authored-By`) | Initial W6 four-workspace React 19 / TypeScript UI, Vitest suite, and W6-R1 live-HTTP safeguard integration (`373771f`) | `wp/w6-frontend` (`5aa1aaa`..`fb9fd8a`), `wp/w5-remediation` (`373771f`) |
| **Antigravity / Google** | `Gemini Helium` / `Gemini 4 Neon` / `Gemini` | W3 synthetic scenario taxonomy & 70-scenario generator (`e198d65`..`1c803b0`); W9 compliance audit, participant Arena schema, & W9-R1 command reproducibility (`8669fe3`, `176060f`); independent full-stack audit (`AUD-001`..`AUD-022`); W10 Tempo brand & provisional media capture (`7176115`); W6-V2 obsidian dark executive visual refinement (`8f913a8`); W8-R3 visual integration, W10 UI polish, and release evidence consolidation (`wp/w8-release`) | `wp/w3-synthetic-data` (`1c803b0`), `wp/w9-compliance` (`8669fe3`), `wp/w6-visual-excellence` (`8f913a8`), `wp/w8-release` |
| **ChatGPT / OpenAI** | ChatGPT / Codex planning & coordination | Early competition research, requirements interview, concept framing, and workstream coordination planning; **zero code imported directly from chat** | Planning & coordination discussions |
| **DevGrid** | Founder-owned local tooling (not an LLM) | Local skill-routing and engineering index consulted during development; **zero third-party code imported** | Local developer workflow only |

**Commit-Trailer Gaps Disclosed Honestly:**
- **W3 Phase 1 (`d5719c2`), W4 (`ec15f74`..`bab950e`), and minor W8 lint commits (`5eacf4c`, `3b81e5f`):** Earlier commits without explicit AI co-author trailers are disclosed transparently here rather than retroactively rewriting commit history.

---

## 3. Runtime & Qualified AI Inference Models (Adaption Labs)

Tempo runs **deterministically offline by default** (`TEMPO_INFERENCE_MODE=rules_only`, zero external API calls, `\$0.00` spend). When explicitly opted in (`TEMPO_INFERENCE_MODE=model_assisted` and `ADI_LLM_PROVIDER=adaption` with `ADAPTION_API_KEY`), `AdaptionClient` (`backend/app/providers/adaption.py`) targets **Adaption Labs** hosted inference behind Tempo's deterministic evidence verifier, constraint engine, and fallback rails.

### 3.1 Qualified Hosted Model Matrix (Engine `884dfa8`, W7 `2e09dac` & W4 `0ef343e`; not requalified on integrated engine `7d0825d`)

| Model ID (Adaption Hosted) | Qualification Status | Verified Role & Measured Notes |
|---|---|---|
| `gemma-4-31b-it` | **Qualified optional default on `884dfa8`** (`extract_claims`, `diagnose`, `propose_actions`); requalification on the integrated W11 engine pending a W7 decision | Passed W7 Stages A, B, and C on `884dfa8` (`docs/w7/FINAL_LIVE_QUALIFICATION_REPORT.md`): public `dev` primary agreement `80.3%` (`57/71`), top-1 acceptable `78.5%` (`62/79` vs `77.2%` deterministic), multi-blocker F1 `88.0%` (vs `86.4%`), factual adaptation `90.0%` (`9/10`), Stage C degraded rate `19.0%` (`15/79`). Also evaluated once on W4 blind held-out (`17/22` primary, `21/34` top-1, `17/34` degraded under rate limits). |
| `gemma-4-26b-a4b-it` | Configured `explain` default (`0` runtime calls) | Configured for `ADAPTION_MODEL_EXPLAIN`; runtime explanations use deterministic grounded templates (`0` live `explain` calls). |
| `deepseek-v4.1-flash-1017`, `glm-5.3-flash`, `nemotron-SEA-LION-v4.8-120b-a12b` | Historical Phase B/B2 stage probes | Benchmarked during isolated stage selection (`4b6030a`); not used in final integrated qualification. |
| `glm-5.2` | Disqualified in Phase B | Excluded from diagnosis defaults. |

- **Zero Qwen models called:** `0` `qwen` calls across all development, qualification, Adaptive Data, and held-out ledgers.
- **Adaptive Data Pilot (`wp/w7-adaptive-data @ b3cc89b`, Declined):** Two authorized jobs succeeded (`adapt_with_expand` + `invent`), generating `60` rows for **`4.000000` credits**; **`0` rows were accepted** due to 100% hidden ground-truth leakage in adapted prompts, off-contract completions/enums, duplicate scenario IDs, ungrounded quotes, and 2 real-world entity mentions in expanded rows (`docs/w7/E2_ADAPTIVE_DATA_PILOT_REPORT.md`). Rejected raw rows are withheld from git; **zero training was performed** (`docs/w7/SPECIALIZED_MODEL_GATE.md` `NO-GO`).
- **Complete Adaption Credit Reconciliation (`data/adaption/BUDGET_LOG.md`):**
  - Opening balance `~1,500` credits -> **`1,495.530780` credits remaining** (`4.469220` credits total consumed across the entire hackathon; `500.0`-credit reserve floor untouched):
    - Phase A/B/B2 isolated stage probes (`112` calls): `\$0.044588` reported -> balance `1,499.922480`.
    - Phase 4B recovery & E1 development probes: `0.201284` credits delta -> balance `1,499.721196`.
    - Phase 5A E2 Adaptive Data pilot (`2` jobs, `60` rows, `0` accepted): `4.000000` credits -> balance `1,495.721196`.
    - W7 Final integrated live qualification Stages A–C (`720` ledger rows: `693` HTTP-200, `27` HTTP-429): `\$0.159353` reported (`+\$0.020996` unknown-cost 429 bound = `\$0.180349` worst case; `0.159701` balance delta) -> balance `1,495.561495`.
    - W4 Single blind held-out qualification (`127` ledger rows: `115` successes, `12` errors): `\$0.030655` reported (`+\$0.011877` unknown-cost bound = `\$0.042533` worst case; `0.030715` balance delta) -> final balance **`1,495.530780` credits**.

---

## 4. Data Generation, Evaluation, Simulated Actions & Privacy Provenance

| Corpus / Surface | Generation / Execution Method | Privacy & Competition Compliance |
|---|---|---|
| **W0 shared contract fixtures** (`data/fixtures/`, `frontend/src/fixtures/`) | Synthetic JSON/TS contract fixtures | 100% fictional names, brands, and `.example` addresses; zero PII or real emails. |
| **W3 public synthetic dev & showcase corpora** (`data/eval/seeds/`, `70` scenarios: `64` dev `w3_dev_corpus_v1` + `6` showcase `w3_showcase_v1`) | 100% offline deterministic Python generator (`\$0.00` API cost) | Tagged `is_internal_synthetic: true`, `not_official_arena: true`. Zero real creator/brand data or credentials (`docs/w3/SOURCES.md`). |
| **W4 blind held-out qualification corpus** (`adi_heldout_w4_v1`, `29` scenarios / `34` stages) | Separately authored offline synthetic corpus sealed outside the repository (`%USERPROFILE%\.w4_heldout\w4_v1`) | Executed once on `884dfa8` (`0ef343e`); deterministically replayed (not re-blinded) on `8caab02` by W4-R3 with aggregate-only output (`data/eval/w4/w4_r3_aggregate_public.json`). Only public SHA-256 manifest, freeze records, and aggregate metrics + transparency addendum (`docs/w4/HELDOUT_QUALIFICATION_REPORT.md`, `HELDOUT_QUALIFICATION_ADDENDUM.md`) are committed. Zero private inputs, truth labels, per-case predictions, or raw outputs are imported. |
| **OVO Arena separation** | All benchmarks are labeled **"Internal synthetic benchmark — NOT official OVO Arena accuracy."** | Public dev, blind held-out, and participant `arena/answers.json` are clearly differentiated everywhere. |
| **Simulated Outbound Actions** | Local SQLite writes only (`outbound_actions: "simulated_only"`, `real_outbound_actions: false`) | Approving, editing, or rejecting actions and recording deal messages never transmit external emails, DMs, Slack messages, contracts, or payments. |

---

## 5. Branding, UI & Visual Assets

- **Product identity:** **Tempo** (*"The right move, at the right time."*) — integrated across `frontend/src/brand.ts`, `/api/meta`, OpenAPI metadata, and the W6-V2 obsidian dark executive workspace (`#0B0E14` canvas, `#6E7BFF` accent).
- **Icons & Typography:** `lucide-react` (ISC License); `@fontsource-variable/newsreader` and `@fontsource-variable/schibsted-grotesk` (SIL Open Font License 1.1).
- **Screenshots / Demo media:** Local Playwright Chromium captures of Tempo running against the live FastAPI backend (`frontend/verification/w6-v2/after/`, `frontend/verification/w6-v2/responsive/`). Zero third-party copyrighted stock assets.

---

## 6. Reused Code, Templates & Git Provenance Audit

- **Reused application code or starter templates:** **None.** Every line of Tempo application code was written from scratch inside the authorized 36-hour OVO Hack 48 build window (`Fri 2026-12-18 19:00 EST` – `Sun 2026-12-20 07:00 EST`; initial commit `4dfbea1` at `2026-12-18 19:57:10 EST`).
- **Official OVO starter kit:** None was published (`settings.kit = ""` on the OVO Portal; confirmed absent in Discord).
- **Repository hygiene rules enforced in `.gitignore`:** Excludes `*.db`, `*.db-shm`, `*.db-wal`, `*.db-journal`, `*.sqlite*`, `.env*` (except `!.env.example`), `*.pem`, `*.key`, `.handoff/`, `.worktrees/`, `data/eval/generated/`, `data/eval/heldout/`, and runtime `data/adaption/` logs.

---

## 7. Open-Source Third-Party Dependencies (`pyproject.toml` & `package.json`)

All third-party libraries are consumed strictly as declared package dependencies under permissive licenses (MIT, BSD-3-Clause, ISC, Apache-2.0, PSF-2.0, OFL-1.1):

- **Backend (`backend/pyproject.toml`, Python `>=3.10`):** Python stdlib (`sqlite3`, `urllib`, etc.), `pydantic >=2.7,<3`, `fastapi >=0.110,<1`, `uvicorn[standard] >=0.29,<1`, `setuptools >=68`, `pytest >=8,<10`, `httpx >=0.27`, `ruff >=0.4`, `jsonschema >=4.18`.
- **Frontend (`frontend/package.json`, Node `20+` / `22+`):** `react` / `react-dom ^19.3.1`, `lucide-react ^1.94.0`, `@fontsource-variable/newsreader ^5.3.1`, `@fontsource-variable/schibsted-grotesk ^5.3.1`, `vite ^8.4.4`, `@vitejs/plugin-react ^6.3.1`, `typescript ^7.1.2`, `tailwindcss` / `@tailwindcss/vite ^4.3.5`, `vitest ^5.1.2`, `@testing-library/react ^16.3.3`, `@testing-library/dom ^10.4.2`, `jsdom ^31.3.0`, `ajv ^8.20.0`, `ajv-formats ^3.0.1`, `json-schema-to-typescript ^16.0.0`, `@types/node`, `@types/react`, `@types/react-dom`.

---

## 8. Repository Ownership & Licensing Status (Approved Owner Decisions D01–D13)

- **Proprietary Ownership Retained:** Per approved founder decisions `D01`–`D13`, **Tempo retains proprietary ownership** (Copyright © 2026 Adam Eddahmouni, All Rights Reserved). The OVO Hack 48 organizers confirmed there is no specific licensing requirement for the repository or project (§8.1), so this ownership decision stands unchanged.
- **No Automatic MIT License:** MIT (or any other open-source `LICENSE` file) is **intentionally not applied**. The organizer confirmation (§8.1) does not require one. Any future open-source or commercial license grant, change of repository visibility or change of ownership requires explicit written authorization and action by Adam Eddahmouni.
- **Hackathon Judging & Evaluation Grant:** OVO Hack 48 organizers, sponsors (Adaption Labs), and competition judges are explicitly granted full permission to clone, install, build, execute, inspect, and evaluate this repository and its artifacts for OVO Hack 48 competition judging and verification.
- **Third-party licences unchanged:** the dependencies in §7 keep their own licences (MIT, BSD-3-Clause, ISC, Apache-2.0, PSF-2.0, OFL-1.1) and notices. The proprietary notice covers only Tempo's own code, data and documentation.

### 8.1 Organizer licensing confirmation (evidence)

| Field | Record |
|---|---|
| Question | Does the GitHub repository or project have specific licensing requirements? |
| Answer | "Nope" |
| Respondent | Hrushikesh Gangala, OVO Hack 48 organizer |
| Channel | OVO Hack 48 Discord |
| Time | 2026-12-19, 7:36 PM EST |
| Recorded by | Relayed by Adam Eddahmouni to the W8 release workstream; recorded at W8-R7 |
| Original | The Discord message itself is the primary evidence and is kept by Adam Eddahmouni; this table is a transcription, not a substitute for it |

What this settles: there is no competition-imposed licence to adopt, so the outstanding licensing question (`AUD-002`, risk register `R24`) is closed. What it does not change: Tempo's proprietary ownership, the absence of an open-source licence, repository visibility, the judging and evaluation grant above, and the third-party licences of dependencies. None of those changes without Adam Eddahmouni's explicit authorization.
