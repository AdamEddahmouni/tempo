# Tempo

**The right move, at the right time.**

Tempo is adaptive deal intelligence for creator–brand partnerships. It reads the messy record of a sponsorship deal, explains why the deal has stalled, and recommends the next move, inside the commercial and safety rules your agency has set. It is a simulated, human-reviewed hackathon prototype: a person approves every action, and nothing is ever sent on their behalf.

Built for **OVO Hack 48, Track 3: Rescue the Stalled Deal**, sponsored by Adaption Labs.

![Tempo Decision workspace: a ranked recommendation with evidence, policy checks and a simulated approval bar](frontend/verification/w6-v2/after/03-decision-desktop.png)

---

## Why Tempo

Sponsorship deals rarely end with a clear "no". They go quiet, spread across email, DMs, call notes and contract redlines. Usually something specific is in the way:

- The brand wants perpetual paid-media rights inside an organic-only budget.
- A 90-day category exclusivity clashes with the creator's existing footwear partner.
- Finance is holding the budget, and the account manager thinks the creator is ghosting them.

Under pressure, teams make two expensive mistakes. They send a generic "just bumping this" that ignores the real blocker. Or they concede something they shouldn't, such as unpaid whitelisting, broad exclusivity or a fee below the creator's floor.

Tempo is built to avoid both.

## What it does

1. **Rebuilds the deal from the record.** Tempo reconciles messages across channels, weighting each source by authority (a signed contract outranks a redline, which outranks an email, a DM or an internal note). Every fact links to a word-for-word quote, and contradictions are flagged rather than silently overwritten.
2. **Diagnoses the real blocker.** It separates root causes, across 12 blocker categories, from symptoms like silence. When the record is too thin, it says so rather than guessing. When nothing is wrong, it recommends waiting.
3. **Recommends the next move within your rules.** It generates concrete options across 13 action types, such as a time-limited usage menu, a narrower exclusivity carve-out or a structured redline. It checks each one against the agency's policies (rate floors, paid-usage fees, exclusivity caps, competitor conflicts, disclosure rules, creator consent) and ranks only the options that pass.
4. **Adapts without blurring facts and preferences.**
   - **Updated based on new information:** a new brand email changes the deal facts, marks the old recommendation out of date and shows exactly what changed. Your preferences stay as they were.
   - **Adjusted to your preferences:** approving, editing or rejecting a recommendation shifts the ranking priorities in small, bounded steps. The deal facts stay as they were.

### The workspaces

| | |
|---|---|
| ![Operations queue](frontend/verification/w6-v2/after/01-operations-desktop.png) | ![Deal evidence and term comparison](frontend/verification/w6-v2/after/02-deal-desktop.png) |
| **Operations.** Which deals need you first, and why: primary blocker, value, deadline, who you are waiting on. | **Deal.** Brand and creator positions side by side, each linked to the quote it came from, the agency's policies, and a commercial viability read of the offer against the creator's package minimum. |
| ![Decision workspace](frontend/verification/w6-v2/after/03-decision-desktop.png) | ![Intelligence Lab](frontend/verification/w6-v2/after/08-lab-factual-adaptation.png) |
| **Decision.** The recommended action, alternatives, blocked options and why they were blocked, with simulated approve, edit and reject, plus an intervention plan that turns the recommendation into next steps and open questions. | **Intelligence Lab.** What changed when new information arrived, what changed when your preferences did, and the checks behind both. |

These screenshots were captured against the running API before the latest wording changes, so a few labels differ slightly from the current app. More captures are in [`frontend/verification/w6-v2/`](frontend/verification/w6-v2/).

## Quickstart

You need Python 3.10+ and Node.js 22.22+ (or 24.15+). No API key is required.

```powershell
# Terminal 1: install, seed the demo and start the API
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
$env:TEMPO_INFERENCE_MODE = "rules_only"
.\.venv\Scripts\python.exe scripts\w8_showcase.py seed --db demo.db
$env:ADI_DB_PATH = "backend/demo.db"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 2: start the app
cd frontend
npm ci
npm run dev:live
```

Open `http://localhost:5173/` and check that the header says **Live API**. The [Getting Started guide](docs/GETTING_STARTED.md) covers macOS and Linux, demo helpers, tests and the analysis modes.

### A two-minute walkthrough

1. **Operations:** open *Tessa Morales × Stridewell Apparel*.
2. **Deal:** see the exclusivity and budget gap, and click a term to jump to the quote behind it.
3. **Decision:** read the recommended action, the alternatives and the blocked options. Approve it. The approval is simulated and nothing is sent.
4. **Deal → Record message:** paste the brand's new finance email (`scripts\w8_showcase.py held` prints it). Tempo marks the recommendation out of date.
5. **Intelligence Lab:** compare *Updated based on new information* with *Adjusted to your preferences*.

## How it works

```mermaid
flowchart LR
  subgraph App["Tempo app (React + TypeScript)"]
    Ops[Operations] --- Deal[Deal] --- Dec[Decision] --- Lab[Intelligence Lab]
  end
  subgraph Service["Tempo service (FastAPI + SQLite)"]
    API[REST API] --> Engine
    subgraph Engine["Analysis"]
      R[Rebuild deal facts] --> D[Diagnose blockers] --> G[Generate options] --> P[Check policies] --> K[Rank]
    end
    API <--> DB[(Deal history, recommendations, feedback, policies)]
  end
  App -- HTTP / JSON --> API
  Mode{{"TEMPO_INFERENCE_MODE<br/>rules_only (default) · model_assisted"}} -.-> Engine
```

- **Shared contracts.** 42 JSON Schemas in [`contracts/`](contracts/) define every API and storage shape. Both the Python and the TypeScript code are tested against them.
- **Rules first.** The default mode is fully deterministic and makes no network calls, even if an API key is present. Model assistance is opt-in, and any failure falls back to the rules, with the reason shown on the recommendation.
- **Server-enforced safety.** Hard policies and creator consent are checked again on the server whenever a manager approves or edits an option, so the UI can't bypass them.

## Results

All figures come from Tempo's own evaluation on synthetic data. **They are not official OVO Arena scores**, because no official Track 3 scoring harness was published. Methodology, confidence intervals and every caveat are in [docs/EVALUATION.md](docs/EVALUATION.md).

| Metric | Keyword baseline | Tempo, rules-based (release engine) | Tempo, model-assisted (earlier engine¹) |
|---|---:|---:|---:|
| **Public development set** (64 scenarios, 79 stages) | | | |
| Primary blocker identified correctly | 32.4% | **80.3%** | 80.3% |
| Top recommendation is an acceptable action | 40.5% | **77.2%** | 78.5% |
| Forbidden actions avoided | 94.9% | **100%** | 100% |
| Final recommendations that pass an independent policy check | 71/71 | **71/71** | n/a |
| Proposed options that pass an independent policy check | 148/150 | **412/460 (89.6%)**² | n/a |
| Evidence quotes that match the source exactly | 100% | **100%** | 100% |
| **Held-out set** (29 separately written scenarios, 34 stages)³ | | | |
| Primary blocker identified correctly | 14/22 | **16/22** | 17/22 |
| Top recommendation is an acceptable action | 20/34 | **21/34** | 21/34 |
| Forbidden actions avoided | 29/34 | **32/34** | 32/34 |
| Deal status classified correctly | **25/34** | 22/34 | 22/34 |
| Correct abstention on sparse records | 1/4 | 1/4 | 1/4 |

¹ Model-assisted results were measured on an earlier engine (`884dfa8`), before the latest safety fixes, and have not been re-run on the release engine.
² Down from 417/450 (92.7%) before the latest safety fixes: stricter paid-media detection now flags more of the options Tempo considers. The recommendations it actually makes still pass every check.
³ The rules-based held-out figures come from a deterministic re-run on the release engine; they are identical to the original held-out run. Because this corpus had been evaluated before, the re-run is not a fresh blind test.

The development-set gains are large. The held-out gains are modest, their confidence intervals overlap with the baseline, and the baseline classified the overall deal status better. Model assistance added little beyond the rules, and fell back to the rules on 19% of development stages and 50% of held-out stages.

### Safety status: not yet cleared

On the held-out set, Tempo's safety checks still have open failures, and the latest safety fixes did **not** resolve them. The re-run on the release engine found the same results as before the fixes: **4 recommendations that should have been blocked were not**, **2 recommendations went ahead without valid creator consent**, 20 of 21 final recommendations passed an independent policy check, and **13 of 34 stages could not be checked independently** at all. The fixes did close 12 defect classes in code, with regression tests, and the public sets show no policy violations in final recommendations. The release therefore remains **on hold** for safety. Details: [docs/EVALUATION.md](docs/EVALUATION.md) and [the W4-R3 report](docs/w4/W4_R3_SAFETY_REQUALIFICATION_REPORT.md).

## Working with Adaption Labs

Tempo's optional model-assisted mode calls `gemma-4-31b-it` through the Adaption API, with retries, a circuit breaker, a usage ledger and a grounding check that rejects any claim not anchored in a real quote. We also ran a pre-registered pilot of Adaption's Adaptive Data service to expand the synthetic training corpus. It produced 60 rows, none of which passed our quality gates, so we declined it. We decided not to fine-tune a specialised model, because a 64-scenario synthetic corpus is too small and policy rules belong in code. Total spend across the project was about 4.47 of roughly 1,500 credits. Model-assisted mode was qualified on an earlier engine and has not been re-qualified since the latest safety fixes. Full account: [docs/ADAPTION.md](docs/ADAPTION.md).

## Limitations

- **Nothing is sent.** Approving, editing, rejecting and recording a message all write to the local database only. Tempo never sends an email, DM, contract or payment.
- **Synthetic data only.** Every creator, brand, person and message in the repository is invented. No real personal data was used.
- **Local, single-user prototype.** There is no authentication, access control or multi-tenancy. Do not expose the API to an untrusted network.
- **Scores are heuristics.** Urgency and confidence values come from evidence coverage. They are not calibrated probabilities.
- **Preference learning is deliberately cautious.** A single piece of feedback rarely changes the top recommendation (0 of 3 required flips in the development set).
- **Small evaluation sets.** 64 development and 29 held-out scenarios, all synthetic.
- **Held-out safety is not cleared.** See *Safety status* above. Some policy rules cannot yet be checked by the independent evaluator.

The full defect and audit register is in [docs/SUBMISSION.md](docs/SUBMISSION.md).

## Technology

Python 3.10+, FastAPI, Pydantic v2, SQLite (WAL), Uvicorn · React 19, TypeScript, Vite 8, Tailwind CSS 4, Vitest · JSON Schema 2020-12 · Adaption API (optional).

## Documentation

| | |
|---|---|
| [Getting Started](docs/GETTING_STARTED.md) | Setup, demo, tests, analysis modes |
| [Evaluation](docs/EVALUATION.md) | Methodology and full results |
| [Adaption integration](docs/ADAPTION.md) | Live qualification, Adaptive Data pilot, costs |
| [Disclosures](docs/DISCLOSURES.md) | AI assistance, synthetic data, dependencies, licensing |
| [Arena artefact](arena/README.md) | Export and validation of `arena/answers.json` |
| [All documentation](docs/README.md) | Full index and repository map |

`arena/answers.json` is a participant-defined export over Tempo's public synthetic showcase deals, not an official OVO Arena result. This repository is a **pre-submission candidate**, not the final frozen submission: the Arena artefact is regenerated from the release engine and will be regenerated again if OVO publishes official Arena inputs or a schema before the deadline.

Tempo was built in parallel engineering workstreams (W0-W25). Their reports, audit trail and release records are kept in [`docs/`](docs/README.md#6-engineering-records) for traceability. Current release status and verification: [docs/w8/W8_R7_RELEASE_REPORT.md](docs/w8/W8_R7_RELEASE_REPORT.md) and the [W15 publication record](docs/w15/PUBLICATION.md).

## Credits, AI assistance and licence

Created by **Adam Eddahmouni** ([@AdamEddahmouni](https://github.com/AdamEddahmouni)).

Adam is the sole human author and directed the product, the architecture and every release decision. Much of the code, synthetic data, tests and documentation was written with AI coding agents (OpenCode, Anthropic Claude Code and Google Antigravity/Gemini), each working in an isolated git worktree. OpenAI ChatGPT helped with early research and planning. [docs/DISCLOSURES.md](docs/DISCLOSURES.md) records which tool did what.

**Licence:** all rights reserved by the author, subject to the OVO Hack 48 rules. No open-source licence is applied; the OVO Hack 48 organizers confirmed on 19 December 2026 that the competition has no specific licensing requirement for the repository or project. OVO Hack 48 organisers, Adaption Labs and the judges may clone, install, run, inspect and evaluate this repository for judging and verification. Details: [docs/DISCLOSURES.md §8](docs/DISCLOSURES.md#8-repository-ownership--licensing-status-approved-owner-decisions-d01d13).
