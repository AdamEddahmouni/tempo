# OVO Hack 48 - Project State

> Single authoritative record of competition requirements, decisions, uncertainties and progress.
> Maintained by the founder and the AI development partner. Update it whenever a material fact or decision changes.
>
> **Last updated:** 2026-12-18 20:18 ET
> **Evidence labels:** `VERIFIED` = official source fetched directly. `REPORTED` = founder research or Discord, not yet independently confirmed. `OPEN` = unknown, do not guess. `ASSUMPTION` = working assumption, documented so it can be revisited.

---

## 1. Snapshot

| Item | Value |
|---|---|
| Event | OVO Hack 48 (online, hosted by OVO Talent) |
| Theme | Build the AI teammate for the creator economy |
| Build window | 2026-12-18 19:00 ET to 2026-12-20 07:00 ET (36 hours) |
| Submissions close | Sunday 2026-12-20 07:00 ET |
| Internal target | Submit by Sunday 05:00 ET (2-hour contingency buffer) |
| Time remaining | ~35h 10m as of this update |
| Primary track | **Track 3 - Rescue the stalled deal** (D6) |
| Project concept | **Adaptive Deal Intelligence** - final product name TBD (D7) |
| Participation | Solo (D12) |
| Phase | W0 complete - public foundation repository established; parallel workstreams ready for assignment |

---

## 2. Official sources

- Devpost: https://ovo-hack-48.devpost.com/
- Rules (still draft): https://ovo-hack-48.devpost.com/rules
- Schedule: https://ovo-hack-48.devpost.com/details/dates
- Resources: https://ovo-hack-48.devpost.com/resources
- Updates: https://ovo-hack-48.devpost.com/updates
- OVO competition portal: https://crm.ovotalent.com/hackathon/
- Sponsor (Adaption): https://adaptionlabs.ai/ - docs: https://docs.adaptionlabs.ai/

The Devpost rules page states: "Draft rules pending organizer approval. The 36-hour build period runs from December 18, 2026 at 7:00 PM ET to December 20, 2026 at 7:00 AM ET. Final eligibility and prize terms will be added after review." Treat final rules as subject to change.

---

## 3. Schedule (Eastern Time)

| Period | Begins | Ends |
|---|---|---|
| Submissions / build | Dec 18, 7:00 PM | Dec 20, 7:00 AM |
| Judging | Dec 20, 8:00 AM | Dec 20, 4:00 PM |
| Winners announced | - | Dec 20, 6:00 PM |
| Spotlight activities close | - | Dec 20, 1:00 PM (`REPORTED`) |

Opening ceremony and starter-kit release: Friday Dec 18, 4:30 PM ET (`VERIFIED` on Devpost overview).

---

## 4. Competition format

### 4.1 Tracks (`VERIFIED`)

Pick exactly one official primary track:

1. **Reply in 5 minutes** - classify incoming brand email, extract deal details, draft a reply.
2. **Get the creator's yes** - match a brand offer to creators, interpret replies (yes / no / counteroffer / question).
3. **Rescue the stalled deal** - identify why a deal stopped moving and propose the next step.

### 4.2 Judging rubric - project score, max 70 (`VERIFIED`)

| Criterion | Points | Notes |
|---|---|---|
| Solves the real problem | 25 | Would a creator or talent manager use it tomorrow? Does it save real time on a real task? |
| Works end to end | 15 | Up to 10 from OVO Arena accuracy, up to 5 from judges for a working flow on starter-kit data |
| Code and AI use | 15 | Clean readable code, thoughtful AI use, clear explanation of what the AI did vs what we did |
| Demo | 10 | 2-3 minute video: problem, working tool, what comes next |
| Speed and ownership | 5 | What shipped in 36 hours, working README, clear notes on choices |

### 4.3 Spotlight - max 30 (`REPORTED`; confirm against portal)

| Activity | Points | Cap |
|---|---|---|
| Instagram participation story | 3 | once |
| Instagram build updates | 2 each | 3 updates (6) |
| Public build vlogs (30-90s) | 5 each | 2 (10) |
| Genuine Discord assistance | 1 each | 3 (3) |
| LinkedIn or X project post | 2 each | 2 (4) |
| Public demonstration | 5 | once |
| Qualified friend referral | 3 each | 2 (6) |

Plan: reach 30 through legitimate activities without referrals. Record timestamps, links, screenshots and approval status. Never fabricate evidence.

### 4.4 Prizes (`VERIFIED`)

- Top 3 eligible individuals: final-round AI Engineer interview with Alex and Lucas (featured on hackathon page).
- Ranks 4-10: AI Engineer interview.
- Spotlight Award: best-ranked eligible individual outside top 10 with most Spotlight points.
- Track winners: best project per track (featured on page and social).

Interview eligibility notes: 18+, authorized to work in the US (`VERIFIED` on prize text). Final ranking requires project score >= 35/70 and share multiplier >= 0.75 (`REPORTED`).

### 4.5 Eligibility notes (`VERIFIED` on Devpost, worth re-checking)

Devpost lists: legal age of majority, students only, companies excluded, and "Team required" - but also "Teams can have one to four people" and individual prizes. The apparent conflict between "Team required" and individual ranking is `OPEN`; solo entrants are treated as one-person teams per founder research.

---

## 5. Submission requirements (`VERIFIED` unless noted)

- [ ] New public GitHub repository
- [ ] All new project code developed inside the authorized build window
- [ ] No imported preexisting Git history; no manipulated commit timestamps
- [ ] README explaining how to run the project (reproducible setup)
- [ ] Public 2-3 minute demo on YouTube or Vimeo
- [ ] Devpost project page: what we built, how, which AI tools were used, reused code disclosed
- [ ] `arena/answers.json` generated by the agent, format per starter-kit README (`OPEN` - see U1)
- [ ] Full disclosure of AI tools and their roles
- [ ] Full disclosure of reused code and templates, with attribution
- [ ] No private communications, personal contact information, access keys or credentials
- [ ] OVO portal submission after Devpost (`REPORTED`)
- [ ] Optional: code sample for judges - we intend to provide a strong one

Commit guidance (`VERIFIED`): commit from the founder's own GitHub account; add `Co-authored-by:` trailers for pair-programming contributions.

---

## 6. Sponsor resources - Adaption AI

- Account active with 1,500 credits; 1 credit = $1 platform usage; credits do not expire (`REPORTED`).
- **No additional purchases or subscriptions.**
- Capabilities to consider where justified: synthetic dataset invention, Adaptive Data, dataset augmentation and quality improvement, custom evaluation, AutoScientist specialized-model training, hosted inference, inference stacks, MCP integrations, Python SDK.
- Constraints:
  - Estimate cost before substantial jobs.
  - Establish a reliable baseline before specialized training.
  - Prove training success with independent held-out evaluation.
  - Never make experimental services critical dependencies without fallback.
  - Synthetic or authorized public data only; verify licensing and export rights.
- Integration path for OpenCode (`VERIFIED` in docs): Adaption serves an OpenAI-compatible Responses API; configure as a provider with `ADAPTION_API_KEY`, or connect the hosted MCP server. No API key is confirmed present in this session yet.

---

## 7. OVO Talent context (research, `VERIFIED` from public pages)

- Creator marketing/management company (Miami, FL; founder based in Charleston, SC), founded 2025.
- Runs influencer campaigns for consumer brands (Nike, Gymshark, Celsius, SKIMS, GNC, Cal AI, etc.) with lifestyle, beauty, fashion, fitness and wellness creators.
- Team pitches creators to brands, negotiates terms, handles briefs, contracts, usage rights, exclusivity and payment. Creators approve every campaign.
- Built its own operating software with AI so a lean team can run many creators while keeping human relationships.
- Core pains: brand inbox volume, pricing, contracts, usage rights, exclusivity, getting paid, keeping deals moving.

Implication: the strongest product framing is an internal teammate for the talent manager/agency operator, not a consumer creator app.

---

## 8. Approved decisions (founder)

| ID | Decision |
|---|---|
| D1 | Pursue all of: final-round interview, highest feasible score, innovative product, demonstrated engineering, something OVO could use, value beyond the event. Prioritize interview prospects, business value, competitive performance. |
| D2 | Track selection stays open until evidence-based research decides; Track 3 is a preliminary leading candidate. Select one clearly defined primary track. |
| D3 | Product = reusable modular intelligence engine + polished application workspace. Primary workflow exceptionally complete, not a superficial full CRM. Design for future talent-management integration. |
| D4 | Technical pillars: hybrid AI reasoning + deterministic rules/business constraints; explainable, evidence-grounded decisions; feedback-driven adaptation; specialized models and prediction only where demonstrated. Hybrid intelligence + explainability foundational; adaptation a signature differentiator. |
| D5 | Adaptive autonomy: proactive detection and prepared interventions, human approval for consequential actions; autonomy varies with confidence, risk, preferences, permissions and business constraints. Simulate higher automation in demos; never send real communications. |
| D6 | Primary competition track: **Track 3 - Rescue the stalled deal**. Other tracks' capabilities may only support deal recovery. |
| D7 | Concept: **Adaptive Deal Intelligence** - a modular, API-first intelligence engine plus a polished companion workspace for talent managers. Not a generic CRM, email assistant or chatbot. |
| D8 | Signature innovation: adaptive, constraint-aware next-best-action engine combining living business context, deal-state reconstruction, blocker/dependency diagnosis, candidate action generation, deterministic constraint validation, adaptive multi-objective ranking, evidence-grounded explanations, human approval and feedback, and re-evaluation on new events. Adaptation must change decisions, not just wording. |
| D9 | Workspace workflows: Operations (prioritize deals needing attention), Deal workspace (history, state, blockers), Decision workspace (compare interventions, evidence, approve), Intelligence lab (evaluation + adaptation). Secondary: relationship profiles, configurable objectives, policies and permissions. |
| D10 | Evaluation: compare deterministic baseline, conventional LLM baseline, our adaptive system, and optionally an Adaption-trained model on independent held-out synthetic scenarios; measure state accuracy, diagnosis accuracy, action appropriateness, constraint violations, unsupported claims, abstention, adaptation, latency and cost. Never present internal results as official Arena accuracy. |
| D11 | Demonstration concept: a stalled creator-brand partnership whose real obstacle is unresolved content-usage rights; the system diagnoses it, rejects constraint-violating interventions, then revises its understanding and recommendation when a new event (e.g. increased budget) arrives. Illustrative synthetic scenario, not final. |
| D12 | Participation: solo entrant (share multiplier 1.0 assumed). Scope excludes real payments, real autonomous communications, full CRM replacement, unvalidated outcome predictions and unnecessary infrastructure. |
| D13 | Development is organized as parallel workstreams W0-W10. This agent is an implementation agent assigned W0, not the project coordinator; no additional agents are launched without authorization. |
| D14 | Adaptation is a **Must Have**: initial recommendation -> explicit feedback or changed preference -> transparent bounded update -> re-ranked candidates -> meaningful recommendation change -> explanation. Hard constraints are never overridden by learned preferences, and a single approval/rejection is not treated as definitive preference evidence. |
| D15 | Evidence authority is fact-specific, with no universal brand-over-creator precedence. Effective dates, agreement status, provenance and contradictory evidence are considered; unresolved conflicts stay visible and trigger clarification. |
| D16 | Evaluation amendments: independent ground truth and acceptable-action sets; leakage prevention across template families and paraphrases; frozen held-out set; separate metrics for proposed-candidate vs final-action constraint violations, factual vs preference adaptation, diagnosis, decision, evidence and constraint compliance; heuristic confidence distinguished from calibrated probability; actual sample sizes and limitations reported. |
| D17 | Founder approved the concept and stack (FastAPI + SQLite backend; React/Vite/TypeScript/Tailwind frontend) with the amendments above. Product name remains Adaptive Deal Intelligence temporarily; branding is centralized and decided separately. |
| D18 | Adaption integration is owned by W7. W0 proceeds with the provider interface and deterministic mock; no credits are spent, no training is launched, and no global agent configuration is changed in W0. |
| D19 | Public competition repository established: https://github.com/AdamEddahmouni/adaptive-deal-intelligence (public, `main`, remote `origin`). The W0 foundation is the initial commit. |
| D20 | W0 refinement 1 applied the justified P0 findings from W3 and W6: fact-specific authority text corrected in PROPOSAL.md; synthetic fixtures use fictional brands only; `relationship_risk` documented as relationship-safety polarity (higher = safer, `1 - risk`) without a breaking rename; `ScenarioSpec` now represents abstention (`expected_status=insufficient_evidence`), healthy waits (`no_active_blocker`) and factual/preference adaptation without placeholder blockers; `Claim.party`/`modality`, `BlockerHypothesis.causal_role`/`sub_code`, `DiagnosisStatus.NO_ACTIVE_BLOCKER`, `BlockerCode.EXPLICIT_REJECTION`/`CONFLICTING_INFORMATION`, `ActionType.ABSTAIN_GATHER_EVIDENCE`/`VERIFY_INTERNAL_CONFLICT`, `ActionCandidate.approval_tier`/`requires_creator_consent`, `Decision.engine_mode`/`degraded_reasons`, `DealDetailResponse.latest_decision_id`, `FeedbackResponse.diff` and `DecisionDiffResponse` were added. All changes are additive or relaxations within schema_version 1; nothing was renamed, removed or retyped. |
| D21 | Held-out custody: W3 owns development data; W4 exclusively authors, freezes and guards the independent held-out corpus outside shared checkouts. Implementation agents never see held-out answers while optimizing; only the DatasetManifest may be shared. |
| D22 | Branch/worktree strategy established: `.worktrees/<workstream>-<slug>` on `wp/<workstream>-<slug>`, one agent per worktree. Existing untracked W3/W6/W7 work is preserved in the main checkout until its owner is idle and Adam coordinates migration; procedure in `docs/WORKTREE_PLAYBOOK.md`. |

---

## 9. Open decisions

| ID | Question | Status |
|---|---|---|
| O1 | Primary track (1, 2 or 3, or unified engine with one primary) | **Resolved** - Track 3 (D6) |
| O2 | Project concept and name | Concept resolved (D7); name open |
| O3 | UI surface and tech stack | Open - proposed in PROPOSAL.md |
| O4 | How Adaption AI is used (data generation, eval, training, inference) | Open |
| O5 | Solo or team | **Resolved** - solo (D12) |

---

## 10. Uncertainties and discrepancies

| ID | Issue | Evidence | Conservative approach |
|---|---|---|---|
| U1 | Arena dataset, `answers.json` schema, evaluation methodology | Not published; starter-kit README expected to define format (`VERIFIED` that resources page says so) | Build input adapters + canonical output serializer; document our schema; never claim official Arena scores for internal results |
| U2 | Starter kit availability | Devpost resources page says it goes live at opening ceremony and includes synthetic emails, creator profiles, replies, stalled threads, example app, Arena inputs (`VERIFIED`). Founder's Discord note says organizer confirmed there is no starter kit (`REPORTED`, Dec 18 ~5:21 PM) | Ask organizer / check portal; build compatible with either; generate our own synthetic data |
| U3 | Code-reuse scope | Rules only say no preexisting app history; "full disclosure" required | Use only generic open-source libraries and our own new code until clarified; disclose everything via the ledger in section 13 |
| U4 | Final rules | Draft pending approval | Re-check before submission; keep conservative |
| U5 | Team required vs solo | Devpost eligibility text vs individual prizes and founder research | Confirm with organizer if needed; proceed as one-to-four-person team possible |
| U6 | Share multiplier formula | `REPORTED` only | Assume solo multiplier = 1.0 until confirmed |

Never invent answers to open items.

---

## 11. Working assumptions

- A1: The authorized build window is 36 hours and already open; all application code we write is within it.
- A2: The project is judged as an AI teammate for talent managers; a strong internal-operator workflow is the core demo.
- A3: Arena inputs, if provided, are structured text (emails, threads, creator profiles, offers) that our engine can adapt to.
- A4: We may use established open-source libraries, but not an existing application implementation. Anything beyond generic libraries gets disclosed first.
- A5: Submission includes both Devpost and the OVO portal; the portal checks commit dates.

---

## 12. Compliance guardrails

- Fresh git history only; commit timestamps must be real. No history import.
- Disclose AI tools, reused code and templates accurately and completely.
- No secrets, API keys, private emails, phone numbers or personal contact data in the repo or demo.
- Synthetic or authorized public data only; check licensing.
- Do not send real communications or make commitments; simulate them.
- Do not purchase credits or subscriptions.
- Keep all work inside `C:\Users\adame\Desktop\ovohackathon48`.

---

## 13. Disclosure ledger (living)

| Asset / tool | Source / vendor | License | Used in project | Disclosed at submission |
|---|---|---|---|---|
| DevGrid | Local personal workspace (founder-owned) | Private | Context, skills, engineering guidance | Yes - describe as founder's own tooling |
| Adaption AI platform | Adaption Labs (sponsor) | Commercial API | TBD | Yes if used |
| OpenCode + AI assistant | OpenCode (Anysphere) | Commercial | Development partner | Yes |

---

## 14. Progress log

- **2026-12-18 19:22 ET** - Verified workspace: empty git-initialized directory at `C:\Users\adame\Desktop\ovohackathon48`. Verified DevGrid at `C:\Users\adame\Desktop\pdi\DevGrid` (v0.7.0) and the Codex skill-routing index.
- **2026-12-18 19:22-19:25 ET** - Fetched Devpost overview, rules, resources, updates and dates pages; fetched Adaption OpenCode integration docs; researched OVO Talent public information. Created this record.
- **2026-12-18 19:30-19:50 ET** - Founder approved Track 3, the Adaptive Deal Intelligence concept, the signature engine, workspace workflows, evaluation approach, demo concept and solo participation (D6-D12). Verified local toolchain: Python 3.10.11, Node 22.23.5, npm 11.12.1, git 2.55.0. DevGrid skill routing suggests React/Tailwind/frontend-design/webapp-testing for this build. Adaption API key is not set in this session.
- **2026-12-18 19:50-19:57 ET** - W0 foundation completed and founder amendments recorded (D13-D18): 40 JSON Schemas exported, 10 fixture payloads validated, canonical SQLite schema applied, engine and LLM interfaces defined, workstream ownership/dependency map written. 20 contract tests pass. Public GitHub repository created at https://github.com/AdamEddahmouni/adaptive-deal-intelligence and configured as `origin`; initial foundation commit pushed in-window (SHA in git history and the W0 report).
- **2026-12-18 20:00-20:18 ET** - W0 refinement 1 from W3 and W6 P0 findings (D20-D22): fact-specific authority text reconciled, real brand references removed from fixtures, relationship-safety polarity documented, ScenarioSpec extended for abstention/healthy-wait/adaptation, party+modality and causal-role metadata added, degraded-mode identification added, read-only latest-decision and feedback-diff contracts added, held-out custody assigned to W4, and worktree strategy documented. 51 tests pass; 14 fixtures validate; 41 schemas regenerated. Existing untracked W3/W6/W7 work was preserved untouched.
- Next: assign W1-W10 work packages in parallel per `docs/workstreams.json`; monitor starter-kit/Arena release and Adaption key configuration.
