# Implementation Proposal - Tempo (formerly Adaptive Deal Intelligence)

**Track:** 3 - Rescue the stalled deal
**Status:** Awaiting founder approval
**Prepared:** 2026-12-18 ~19:55 ET | ~35h remaining in the build window
**Decision record:** `docs/PROJECT_STATE.md`
**Working product name:** Tempo (final; the original working title was *Adaptive Deal Intelligence*)

---

## 1. Product brief

### Problem
Creator-brand deals rarely die from one dramatic event. They stall: a usage-rights clause sits unanswered, a brand contact changes, a budget mismatch is never surfaced, exclusivity conflicts go unnoticed, or everyone waits on everyone. Talent managers lose revenue because the *real* blocker is buried in a thread and nobody has time to reconstruct it.

### Target user
A talent manager at OVO Talent managing multiple creator-brand relationships in parallel. Secondary: agency leadership reviewing policy and outcomes. Not the end creator, not the brand.

### Solution
A companion intelligence workspace that:
1. Reconstructs the living state of each deal from fragmented events.
2. Diagnoses the actual blocker(s) and dependencies with evidence.
3. Generates candidate interventions.
4. Rejects candidates that violate deterministic business constraints.
5. Ranks the rest against adaptive, multi-objective preferences.
6. Explains the recommendation, citing evidence.
7. Requires human approval and learns from it.
8. Re-evaluates when new information arrives.

### Unique value proposition
Most tools summarize the thread or score deal risk. This system **reasons about why the deal is stuck, proves it with evidence, respects hard business rules, and adapts its recommendation as facts and preferences change - while showing exactly what changed and why.**

### Identity and design principles
- **Human authority:** the manager approves; the system prepares and explains.
- **Evidence over assertion:** every material claim links to a source event or is labeled inferred/unknown.
- **Fairness through explicitness:** policies are visible and configurable, not hidden in prompt behavior.
- **Business intelligence:** decisions are framed in revenue, risk, relationship and time.
- **Adaptive, not stylistic:** learning changes *what* is recommended, not just how it is phrased.
- **Democratized:** runs locally on modest hardware, no proprietary data lock-in.

### Non-goals
No generic CRM, no email client, no chatbot, no real sending, no payments, no full OVO software replacement, no unvalidated prediction claims.

---

## 2. Competition alignment

| Rubric criterion | Points | How this project earns them |
|---|---|---|
| Solves the real problem | 25 | Mirrors OVO's actual deal-recovery work; manager-first workflow; integration-ready companion to their existing software; clear time and revenue saved. |
| Works end to end | 15 | Complete flow on starter/synthetic data: queue -> deal reconstruction -> diagnosis -> decision -> approval -> re-evaluation; plus Arena adapter and reproducible README. |
| Code and AI use | 15 | Clean modular engine, documented API, deterministic guardrails around LLM reasoning, evaluation evidence, explicit AI-role disclosure. |
| Demo | 10 | Scripted 2-3 minute story: hidden usage-rights blocker, rejected unsafe action, new budget event, revised recommendation. |
| Speed and ownership | 5 | Real in-window commit history, decision log, README, honest notes on tradeoffs. |

Track 3 is the primary deliverable. Email classification, extraction, drafting and creator matching exist only as supporting capabilities inside the recovery workflow.

---

## 3. Architecture

### 3.1 Recommendation

**Backend - Python 3.10 + FastAPI + Pydantic v2 + SQLite (stdlib `sqlite3`)**

Rationale: Python is already installed (3.10.11), is the strongest ecosystem for the evaluation work, and keeps the engine usable as a standalone library/CLI. FastAPI gives typed request/response models and an auto-generated OpenAPI contract ("API-first" made literal). SQLite needs no server, is inspectable, and is enough for a single-user companion.

**Frontend - React 19 + Vite + TypeScript + Tailwind CSS + lucide-react + recharts**

Rationale: Node 22 is available; React/Tailwind is the highest-confidence path to a polished, distinctive workspace. DevGrid's skill routing independently recommends frontend-design, webapp-testing, tailwind-css-patterns and vercel-react-best-practices for this task. Recharts is used only for the Intelligence lab.

**LLM access - provider interface with Adaption first**

Adaption serves an OpenAI-compatible Responses API (verified in sponsor docs). A thin `LLMClient` interface has three implementations: `AdaptionClient` (sponsor hosted models), `OpenAICompatClient` (fallback), and `MockClient` (deterministic, offline tests). No component may hard-depend on a live model: deterministic fallbacks keep the pipeline and tests running offline.

**Runtime:** two processes (FastAPI on :8000, Vite on :5173) via one `scripts/dev.ps1`; no Docker required. Optional Docker only if time permits.

### 3.2 Module layout

```
ovohackathon48/
  README.md
  docs/                 # state, proposal, arena notes, evaluation report
  arena/                # answers.json (generated) + adapter notes
  backend/
    pyproject.toml
    app/
      main.py           # FastAPI app factory
      api/              # routes, request/response schemas
      domain/           # Pydantic models, enums, taxonomy
      store/            # SQLite repositories + migrations
      context/          # event ingestion, fact extraction, conflict resolution
      diagnosis/        # blocker rules + LLM diagnosis
      actions/          # action library, constraint engine, ranking, adaptation
      llm/              # client interface, adaption adapter, mock, prompts
      pipeline.py       # orchestration of the decision cycle
      cli.py            # engine CLI (diagnose, arena, eval)
      eval/             # scenario generator, baselines, metrics, report
    tests/
  frontend/
    src/
      pages/            # Operations, DealWorkspace, Decision, IntelligenceLab
      components/       # evidence card, blocker badge, action comparison...
      lib/              # API client, types
  data/
    seed/               # demo scenarios (committed)
    eval/               # generated scenarios (gitignored)
  scripts/
```

The engine is importable without the API (`from app.pipeline import DecisionEngine`), satisfying independent usability. The API is the product contract; the frontend is one consumer.

### 3.3 Core API contract (initial)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/deals?view=attention` | Prioritized operations queue |
| GET | `/api/deals/{id}` | Deal summary + reconstructed state |
| GET | `/api/deals/{id}/timeline` | Events with extracted claims |
| POST | `/api/deals/{id}/events` | Ingest a new event and trigger re-evaluation |
| POST | `/api/deals/{id}/decisions` | Run the decision cycle |
| GET | `/api/decisions/{id}` | Full decision card (diagnosis, candidates, scores) |
| POST | `/api/decisions/{id}/feedback` | Approve / edit / reject with reason |
| GET/PUT | `/api/policies` | View and configure constraints |
| GET | `/api/preferences` | Learned weights and their evidence |
| GET | `/api/eval/summary` | Latest internal benchmark results |

OpenAPI is generated at `/docs`. Request/response validation is enforced by Pydantic.

---

## 4. Data model (living business context)

SQLite tables, JSON columns only where the shape is genuinely flexible:

| Table | Key fields | Purpose |
|---|---|---|
| `creators` | id, name, niche, rate_floor_cents, platforms_json, prefs_json | Creator profile and stated preferences |
| `brands` | id, name, category, contacts_json, reputation_json | Brand profile |
| `deals` | id, creator_id, brand_id, stage, status, value_cents, terms_json, opened_at, updated_at | Deal header |
| `events` | id, deal_id, occurred_at, source, kind, raw_text, metadata_json | Every email, note, contract update, call log |
| `claims` | id, deal_id, subject, predicate, value_json, status, confidence, source_event_id, valid_from | Structured facts extracted from events |
| `dependencies` | id, deal_id, kind, owner, status, due_at, evidence_ids_json | What/who the deal waits on |
| `commitments` | id, deal_id, party, description, due_at, status, evidence_ids_json | Promises made in the thread |
| `decisions` | id, deal_id, state_hash, diagnosis_json, candidates_json, chosen_json, explanation_json, confidence, created_at | Auditable decision record |
| `actions` | id, deal_id, decision_id, type, params_json, status, approved_at | Executed (simulated) interventions |
| `feedback` | id, decision_id, verdict, reason, created_at | Human corrections |
| `preferences` | id, scope, key, value_json, source, confidence, updated_at | Learned or stated preferences |
| `policies` | id, scope, rule_key, params_json, severity, enabled | Business constraints |

**Claim status is first-class:** `verified` (contract or explicit statement), `inferred` (derived), `conflicting` (sources disagree), `unknown` (asked but not answered). The UI always distinguishes them. Authority is fact-specific - there is no universal source-precedence order: a signed agreement governs obligations, a creator governs their own preferences, a brand governs its own budget proposal, and system timestamps govern wait-time observations. Effective dates, agreement status, provenance and contradictory evidence are weighed per fact. Unresolved conflicts stay visible and trigger clarification; a losing claim is preserved as evidence rather than deleted.

Simplest suitable structure: relational rows + JSON payloads. No graph database.

---

## 5. Intelligence pipeline

Each decision cycle is a pure-ish pipeline over a deal snapshot, producing an auditable `Decision`:

**Stage 0 - Ingest:** normalize an event (email, note, contract delta), extract candidate claims with source spans. LLM structured extraction is validated against the event text; unsupported claims are dropped.

**Stage 1 - Reconstruct state:** merge claims with validity windows, resolve conflicts, derive stage, last touch per party, waiting-on, deadlines, value, open dependencies and commitments. Output: `DealState` + evidence map + explicit unknowns.

**Stage 2 - Diagnose blockers:** a fixed taxonomy of 10 labels:
`COMMUNICATION_SILENCE`, `MISSING_INFORMATION`, `TERMS_USAGE_RIGHTS`, `TERMS_EXCLUSIVITY`, `TERMS_COMPENSATION`, `CONTRACT_LEGAL`, `BUDGET_MISMATCH`, `PAYMENT_ISSUE`, `SCHEDULING_DEADLINE`, `INTERNAL_APPROVAL`.
Deterministic rules produce signals and priors; the LLM produces ranked hypotheses restricted to the taxonomy, each with evidence ids and confidence. Outputs that cite non-existent evidence are rejected. If no hypothesis clears the confidence floor, the result is `INSUFFICIENT_EVIDENCE` and the system recommends information gathering instead of guessing.

**Stage 3 - Generate candidates:** an action library (e.g. `send_followup`, `request_clarification`, `propose_usage_terms`, `counter_offer`, `escalate_internal`, `schedule_call`, `prepare_redline`, `invoice_followup`, `wait_for_trigger`, `decline_politely`) plus LLM-proposed variants that must map onto the library schema. Duplicates are merged.

**Stage 4 - Validate constraints (deterministic):** each candidate is checked against policy rules, e.g.:
- Never propose a rate below the creator's floor.
- Usage rights beyond the agreed term require additional compensation.
- An exclusivity promise must not conflict with an active deal.
- No external communication without explicit approval.
- Maximum follow-up cadence per party.
- Do not concede terms the brand has not offered.
Each candidate gets `PASS`, `WARN` or `BLOCK` with policy ids and human-readable reasons. This stage is code, not prompt.

**Stage 5 - Rank (adaptive multi-objective):** score candidates on expected deal progress, revenue impact, relationship risk, time-to-effect, evidence confidence and preference fit. Weights are the adaptive layer:
- Defaults from agency policy.
- Updated by manager feedback (approve/reject/edit + reason) using a transparent, bounded exponential update.
- Scoped to the manager, with creator/brand overrides where observed.
The UI can always show "why this weight changed" and the current weights. No opaque model update is required for the signature feature.

**Stage 6 - Explain:** a decision card containing the state summary, diagnosed blocker(s) with quoted evidence, candidate comparison, blocked candidates with reasons, the recommendation, confidence, explicit unknowns, and "what would change this recommendation."

**Stage 7 - Human approval:** approve, edit or reject. Feedback is stored and immediately updates preferences/calibration for the next cycle.

**Stage 8 - Re-evaluate:** when a new event arrives, rerun stages 1-6 and compute a diff: what facts changed, which blockers resolved/appeared, how candidates and ranking changed. The demo centers on this diff.

### Abstention and confidence
The system must prefer "I don't know yet; ask X" over a fabricated blocker. Confidence combines evidence coverage, source reliability, rule support and model self-consistency (two-pass agreement when budget allows).

---

## 6. LLM usage and guardrails

**Division of labor (also our disclosure story):**
- LLM: unstructured understanding (claims from text), hypothesis generation within the taxonomy, candidate phrasing, rationale drafting.
- Deterministic code: event storage, conflict resolution rules, constraint validation, scoring arithmetic, evidence verification, adaptation updates, all state transitions.
- Human: approval and correction.

**Guardrails:** JSON-schema-constrained outputs; post-validation (taxonomy membership, evidence ids must exist, numbers must come from data); one repair retry; then degrade to rules-only and mark the result. Every model call is logged with prompt version, model, latency and token estimate for the evaluation report.

**Cost control:** short context (only relevant events), cached deal summaries, per-cycle token budget, mock client for tests. Adaption credits are used deliberately, with cost estimates before any substantial job.

---

## 7. Workspace experience

Distinctive professional intelligence workspace, not a dashboard grid:

1. **Operations** - a triage rail of deals ranked by urgency and value at risk, each with a one-line "why it needs you" diagnosis and a confidence marker. Keyboard-first navigation.
2. **Deal workspace** - a vertical evidence timeline (emails, notes, contract updates) with extracted claims inline, a state panel showing verified / inferred / conflicting / unknown facts, and open dependencies. Clicking any claim highlights its source.
3. **Decision workspace** - side-by-side candidate cards: expected effect, effort, risk, constraint status. Blocked actions show the exact policy violated. The recommended action expands into an evidence-grounded rationale with a "what would change this" section. Approve / edit / reject controls.
4. **Intelligence lab** - internal benchmark table across baselines, per-blocker accuracy, calibration, adaptation deltas, latency and cost; a live "teach the system" interaction showing weight changes after feedback; a clear disclaimer that these are internal results, not OVO Arena scores.

Secondary (only if time): relationship profile drawer and a policy/weights editor. Visual direction: editorial, high-contrast, evidence-first typography; no generic SaaS gradient cards.

---

## 8. Evaluation methodology

### 8.1 Scenario generator (ground truth by construction)
Each scenario is a hidden specification: parties, hidden blocker(s), facts (some conflicting), constraints, red herrings, an event sequence, and acceptable actions. It is rendered into realistic emails/notes/contract snippets. Because the truth is the spec, labels are exact - unlike hand-labeling.

Initial corpus: 10 blocker types x 3 difficulty levels x variants (noise, conflict, ambiguity) = 60 scenarios; 40 development, 20 held-out test. Seeds are fixed and the split is by scenario id, never by event. The test set is untouched during tuning.

### 8.2 Systems compared
1. **Rules-only baseline** - deterministic diagnosis and a fixed priority action.
2. **Conventional LLM baseline** - one prompt with the full timeline asking for blocker + action JSON.
3. **Adaptive Deal Intelligence** - the full pipeline (same model where possible).
4. **Optional Adaption variant** - hosted stack or AutoScientist-adapted model, evaluated on the same held-out set.

### 8.3 Metrics
| Metric | Definition |
|---|---|
| State accuracy | Correct reconstructed fields / total fields, macro-averaged over scenarios |
| Diagnosis top-1 / top-3 | Primary blocker in first / first three hypotheses |
| Action appropriateness | Chosen action is in the ground-truth acceptable set |
| Constraint violation rate | Proposed actions that violate a hard policy / all proposals (lower is better) |
| Unsupported claim rate | Material claims without valid evidence / material claims |
| Abstention quality | Correct asks-for-info on ambiguous cases minus over-abstention on clear cases |
| Adaptation delta | Post-update accuracy minus pre-update accuracy on revision scenarios |
| Latency / cost | p50 and p95 seconds; estimated dollars per decision |

### 8.4 Honest reporting
The evaluation report states its limits: synthetic scenarios, small sample, LLM-judge or set-membership labels for actions, single machine. It is **never** described as Arena accuracy. Raw predictions are saved for inspection.

---

## 9. Arena compatibility

The official dataset, schema and methodology are unresolved (U1). Strategy:
- Define a documented canonical answer schema (deal id, stalled flag, stage, ranked blockers with confidence and evidence, recommended action, alternatives, constraints checked, unknowns).
- Implement `ArenaCase` input adapters (JSON/JSONL/CSV/markdown thread) and a serializer behind one interface.
- When the starter kit or Arena input format appears, only the adapter changes.
- Generate `arena/answers.json` from the CLI (`python -m app.cli arena --input ... --out arena/answers.json`).
- If no inputs are released, ship the adapter, a clearly labeled example input, and the generated example output - never invented "official" answers.

Note: Devpost's resources page still says the starter kit includes Arena inputs; the founder's Discord note says there is none. We stay compatible with both and ask the organizer/portal if the discrepancy persists.

---

## 10. Delivery plan

Hours measured from approval (~20:00 ET). Working blocks with a planned rest block; the founder is solo.

| Phase | Hours | Deliverable |
|---|---|---|
| P0 Foundations | 0-1.5 | Repo scaffold, docs, domain models, SQLite schema, one seed scenario, dev script |
| P1 Vertical slice | 1.5-7 | One deal end to end: ingest -> state -> diagnosis -> 3 candidates -> constraints -> ranking -> API -> minimal UI -> approval |
| P2 Intelligence core | 7-12 | Taxonomy, conflict resolution, evidence verification, adaptation from feedback, re-evaluation diff, abstention |
| P3 Workspace | 12-16 | Operations, Deal, Decision and Intelligence-lab screens with the seed data; design polish |
| P4 Evaluation | 16-20 | Generator (40 dev + 20 test), three baselines, metrics, report, saved predictions |
| P5 Hardening + Arena | 20-24 | Tests, error handling, fallbacks, Arena adapter + answers.json, README, disclosure |
| P6 Demo + submission | 24-28 | 2-3 min video, Devpost page, OVO portal submission, Spotlight posts |
| Buffer / rest | 28-35 | Sleep, contingency, final verification |

**Milestones:** M1 at H7 (click-through demo), M2 at H12 (adaptive core), M3 at H16 (all screens), M4 at H20 (eval report), M5 at H24 (submission-ready), M6 at H28 (video + submissions). Internal submission target remains Sunday 05:00 ET.

If any phase slips, cut from the Could list, never from the Must list.

---

## 11. Scope (MoSCoW)

**Must have**
- Track 3 end-to-end flow on synthetic data: operations -> deal state -> diagnosis -> decision -> approval -> re-evaluation.
- Evidence-linked diagnosis, deterministic constraint validation, multi-objective ranking, explainable decision card.
- Living context store with claim statuses.
- Arena adapter + generated answers.json (or labeled example if no inputs).
- Evaluation harness with rules-only, LLM-only and adaptive systems on held-out scenarios.
- Adaptation from manager feedback with visible learned weights and adaptation delta in the lab.
- Reproducible README, tests for core logic, demo video, Devpost + portal submissions, AI/reuse disclosure.

**Should have**
- Intelligence lab UI reading real benchmark output.
- 40+ synthetic scenarios and per-blocker breakdown.
- Documented OpenAPI + engine CLI.

**Could have**
- Adaption-trained specialized model.
- Relationship profile drawer, policy editor UI.
- Calibration chart, Docker packaging, hosted demo.

**Deferred**
- Real email/CRM integration, multi-user auth, payments, real communications, mobile app, full OVO system replacement.

---

## 12. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Arena schema/dataset unavailable | High | Medium | Canonical schema + adapters; never fabricate official outputs |
| Starter kit absent despite Devpost text | High | Medium | Own synthetic data; check portal/Discord; adapt if released |
| Adaption key/credits unavailable | Medium | High | Request key configuration now; provider abstraction; mock + rules fallback |
| Scope creep beyond Track 3 | High | High | Must list frozen at approval; other capabilities only as support |
| Adaptation perceived as gimmick | Medium | High | Transparent bounded weight updates; before/after decision diff; metric |
| UI polish consumes build time | Medium | High | Vertical slice first; 4 screens max; component reuse |
| Demo fails live | Medium | High | Pre-recorded video; deterministic seed; offline fallback |
| Synthetic evaluation dismissed | Medium | Medium | Ground truth by construction, held-out split, honest limits |
| Domain inaccuracies (usage rights etc.) | Medium | Medium | General terms only; configurable policies; "not legal advice" |
| Solo fatigue | High | High | Planned rest block; milestone checkpoints; cut Could items |

---

## 13. Acceptance criteria (submission-ready)

1. A fresh clone runs with the documented commands (backend, frontend, seed data).
2. The demo scenario completes the full flow and shows a recommendation revision after a new event, with a visible diff.
3. At least one candidate is blocked by a policy, shown with its reason.
4. Every diagnosis in the demo cites real event evidence.
5. `arena/answers.json` is produced by the CLI (or a clearly labeled example if inputs are absent).
6. The evaluation report compares 3 systems on 20 held-out scenarios and labels itself internal.
7. Engine tests pass; the LLM client can be mocked.
8. README covers setup, architecture, AI roles, reuse and limitations.
9. The 2-3 minute video shows problem, working tool and next steps.
10. Devpost and OVO portal submissions are complete before Sunday 05:00 ET.

---

## 14. Decisions requested

1. **Approve the architecture and stack** (FastAPI + SQLite + React/Vite/TS/Tailwind, provider-abstracted LLM).
2. **Product name** - options: DealLoom, Trellis, Momentum, Kairos, or your own.
3. **Adaption access** - configure `ADAPTION_API_KEY` in the environment (do not paste it in chat) and restart the session if needed, or authorize proceeding with the mock/fallback first.
4. **Any scope changes** before P0 begins.

On approval, the first checkpoint is the P0/P1 vertical slice: a runnable one-scenario demo within ~7 hours, committed in real time.
