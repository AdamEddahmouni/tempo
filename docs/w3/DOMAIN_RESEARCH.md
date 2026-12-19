# W3 Domain Research — Creator-Economy Operations & Stalled Deal Intelligence

**Workstream:** W3 (Domain Intelligence & Synthetic Data)
**Track:** OVO Hack 48 — Track 3: *Rescue the stalled deal*
**Working product name:** Adaptive Deal Intelligence (ADI)
**Date:** 2026-12-18
**Status:** Independent research handoff (reconciled read-only against W0 v1 contracts; no W0 files modified)

> **Epistemic labels used throughout W3 deliverables**
> - `[VERIFIED]` — Confirmed directly from an official primary source, workspace contract, or authoritative publication retrieved in this session (cross-referenced by Source ID in [SOURCES.md](SOURCES.md)).
> - `[RESEARCH-GEN]` — Research-supported industry or academic generalization across multiple credible sources.
> - `[INFERENCE]` — Reasonable analytical inference drawn from verified facts/literature, not directly stated by a source.
> - `[PROPOSED]` — Proposed W3 project/engineering decision for ADI (awaiting W0/founder approval where it touches contracts).
> - `[HYPOTHESIS]` — Unverified working hypothesis requiring empirical testing or organizer/domain-expert confirmation.
> - `[OPEN]` — Unknown; must not be guessed or fabricated.

---

## 1. Existing Foundation Check (Avoiding Redundant Work)

Before conducting external research, W3 audited all existing workspace artifacts (`README.md`, `docs/PROJECT_STATE.md`, `docs/PROPOSAL.md`, `backend/app/domain/*.py`, `backend/app/api/contracts.py`, `backend/app/interfaces/*.py`, `backend/app/store/schema.sql`, and `contracts/fixtures/*.json`).

### Confirmed decisions and constraints (not re-litigated)
- Primary track is **Track 3 — Rescue the stalled deal** (D6) `[VERIFIED]`.
- Product is a **companion intelligence engine + workspace for talent managers**, not a consumer creator app or full CRM replacement (D3, D7) `[VERIFIED]`.
- Core loop: hybrid AI reasoning + deterministic constraints + evidence-grounded explanations + human approval + feedback-driven adaptation + event-triggered re-evaluation (D4, D5, D8) `[VERIFIED]`.
- Solo participant (D12); build window closes **2026-12-20 07:00 ET** (internal target 05:00 ET) `[VERIFIED]`.
- Arena dataset/schema (`U1`) and starter-kit availability (`U2`) remain unresolved `[OPEN]`. No internal metric may be labeled official Arena accuracy (D10) `[VERIFIED]`.
- W0 has already exported Pydantic v1 contracts (`SCHEMA_VERSION = 1`) with strict `extra="forbid"`.

### High-impact findings from auditing W0 v1 against reality
1. **Internal inconsistency on conflict resolution:** `docs/PROPOSAL.md` line 151 states a universal hierarchy (`contract > written brand statement > creator statement > inference`), whereas `backend/app/domain/context.py` lines 208–211 explicitly rejects any universal precedence order in favor of *fact-specific authority* `[VERIFIED]`. **W3 confirms `context.py` is right**; universal precedence corrupts creator preferences, active-deal conflicts, and brand budget ceilings.
2. **Real brand names appear inside W0 mock fixtures:** `contracts/fixtures/deal_usage_rights_stall.json` references `"Gymshark renewal"` and `contracts/fixtures/operations_queue_response.json` uses `"brand_name": "Celsius"` `[VERIFIED]`. W3 recommends replacing them with fictional entities before final demo/submission to comply conservatively with synthetic-data hygiene.
3. **Flat 10-label `BlockerCode` conflates symptoms and root causes:** `communication_silence` sits alongside `terms_usage_rights`, `budget_mismatch`, and `payment_issue` with no causal role field (root cause vs. symptom vs. secondary consequence) and no representation for `explicit_rejection`, `changed_business_conditions`, `creator_availability`, `scope_deliverables`, `procurement_onboarding`, `compliance_disclosure`, or `relationship_trust` `[VERIFIED]`.
4. **Weight polarity trap in `ObjectiveWeights`:** In `contracts/fixtures/decision_usage_rights.json`, `relationship_risk` is scored `0.8` for the *safer* action (`act_propose_terms`) and `0.6` for the riskier perpetual counter (`act_counter_perpetual`) `[VERIFIED]`. Naming the field `relationship_risk` while encoding *relationship safety* (`1 - risk`) invites sign-inversion bugs.
5. **`ScenarioSpec` cannot natively represent abstention or non-stall cases:** `hidden_blockers: list[BlockerCode] = Field(min_length=1)` in `backend/app/domain/eval.py` requires at least one blocker code even when ground truth is `insufficient_evidence` or a healthy wait `[VERIFIED]`.

---

## 2. Competition & OVO Talent Context

### Competition requirements and rubric implications
- OVO Hack 48 Track 3 goal: *identify why a deal stopped moving and propose the next step* (`S01`, `S02`) `[VERIFIED]`.
- Judging rubric (70 project points): **Solves the real problem (25)**, **Works end to end (15)** (up to 10 OVO Arena accuracy + up to 5 judges on starter/synthetic data), **Code and AI use (15)**, **Demo (10)**, **Speed and ownership (5)** (`S01`, `docs/PROJECT_STATE.md`) `[VERIFIED]`.
- Synthetic/public data only; no private communications, PII, or credentials; all code built inside the 36-hour window; full disclosure of AI tools and reused code (`S02`) `[VERIFIED]`.
- Implication `[INFERENCE]`: **35.7% of the project score (25/70)** rewards solving an *authentic* talent-manager workflow rather than generic NLP. Getting usage rights, whitelisting, exclusivity, procurement blockers, and authority boundaries right directly lifts both "Solves the real problem" and "Demo" credibility with OVO judges.

### OVO Talent public operating context (strictly public sources)
- OVO Talent is a creator marketing and talent management company (Miami, FL; founder/CEO Alex Gunnarsson, Lucas listed in operations/interview prizes) working across lifestyle, beauty, fashion, fitness, and wellness creators (`S03`, `S04`, `S05`, `S06`) `[VERIFIED]`.
- Public positioning emphasizes managing brand inbox inquiries, creator casting/pitching, briefs, pricing negotiations, contracts, usage rights, exclusivity, approvals, invoicing/payments, and campaign reporting; creators approve every campaign (`S04`, `S05`) `[VERIFIED]`.
- **OVO's published commercial framework** (`S06`, `ovotalent.com/learn/usage-rights-and-whitelisting-for-creators/`): *three separate permissions, three separate line items* `[VERIFIED]`:
  1. Base fee covers content creation + organic posting on the creator's own channel.
  2. **Usage rights** (reposting, website, email, packaging, paid ads) — priced separately by duration, channels, organic vs. paid, territory, and permitted edits.
  3. **Whitelisting / Partnership Ads** (Meta Partnership Ads, TikTok Spark Ads; content-level vs. account-level access) — priced separately by duration, enabled posts, dark posts/edits, and ad-data access.
  4. **Exclusivity** (blocking competing categories for a set term) — priced separately by category breadth and duration.
- **Explicit non-fabrication boundary:** W3 has **zero** access to OVO's internal SOPs, software schemas, pricing multipliers, commission splits, escalation trees, or internal approval SLAs `[OPEN]`. Every policy number in ADI must be treated as a *configurable agency policy*, never attributed to OVO.

---

## 3. Creator-Economy Structural Findings

### 3.1 Market scale and institutional friction
| Finding | Data point | Source | Label |
|---|---|---|---|
| U.S. creator ad spend trajectory | \$29.5B (2024), ~\$37B (2025, +26% YoY), projected ~\$44B (2026); ~4× broader media growth | IAB 2025 & Nov 2026 (`S07`, `S08`) | `[VERIFIED]` |
| Top overall industry friction | 67% cite measurement/standardization deficits; 66% want unified "view" definition | IAB / FrontRow, Nov 2026 (`S08`, `S09`) | `[VERIFIED]` |
| #1 contract negotiation friction | **61%** report usage rights, whitelisting, and permission clauses cause the most friction | IAB / FrontRow, Nov 2026 (`S08`, `S09`) | `[VERIFIED]` |
| Exclusivity friction | **48%** report exclusivity clauses cause major negotiation hurdles | IAB / FrontRow, Nov 2026 (`S09`) | `[VERIFIED]` |
| Payment-term operational harm | **60%** report prolonged payment terms harm creators and smaller networks | IAB / FrontRow, Nov 2026 (`S09`) | `[VERIFIED]` |
| Historical late/wrong/non-payment rate | **87%** of 750 US/UK creators reported late, wrong-amount, or unpaid brand deals | Tipalti / Wakefield Research, **July 2022** (`S10`) | `[VERIFIED]` *(note 2022 vintage!)* |
| Revenue concentration & professionalization | Top 10% of creators capture >60% of brand payment volume; >60% operate with support teams/as businesses | CreatorIQ (`S11`) | `[VERIFIED]` *(exact report year verify in SOURCES)* |

**Why these stats matter for Track 3 `[INFERENCE]`:**
- Do **not** cite Tipalti's 87% figure as a "2026 survey" — always keep its July 2022 vintage explicit.
- Usage rights (61%), payment terms (60%), and exclusivity (48%) directly validate prioritizing those exact blocker families, policies, and demo scenarios in ADI.

### 3.2 Commercial terms & industry pricing heuristics (configurable, NOT laws)
Multiple contract guides and payment platforms report overlapping benchmark bands `[RESEARCH-GEN]`:
- **Base fee:** Content creation + organic post on creator's channel (`S06`, `S12`) `[VERIFIED]`.
- **Paid social usage rights:** Typically +15%–30% of base fee per 30 days (`S13`) `[RESEARCH-GEN]`.
- **Full buyout / perpetual usage:** Often 150%–300%+ of base rate; many unions/agencies recommend avoiding perpetuity entirely (`S13`, `S14`) `[RESEARCH-GEN]`.
- **Whitelisting / Partnership Ads / Spark Ads:** Typically +25%–50% of base fee per 30 days on top of usage, with content-level vs. account-level risk distinction (`S06`, `S13`, `S15`) `[RESEARCH-GEN]`.
- **Exclusivity:** Typically +15%–30% of base fee per 30 days, heavily sensitive to category breadth (e.g., "all fitness" vs. "electrolyte powders") (`S06`, `S13`, `S16`) `[RESEARCH-GEN]`.
- **Kill / cancellation fees:** Tiered norms — ~0%–25% before production/scripting, ~50% after production starts/drafts submitted, ~100% after final approval or on/after go-live (`S16`) `[RESEARCH-GEN]`.
- **Revisions:** Typically capped at 1–2 rounds of minor edits in base fee; reshoots or concept changes priced separately (`S17`) `[RESEARCH-GEN]`.
- **Agency / talent-manager commissions:** Traditional licensed talent agents ~10%; personal/digital talent managers typically ~15%–20% (sometimes stacking to 25%–40% if both are engaged) (`S18`) `[RESEARCH-GEN]`.
- **Payment clock ambiguity:** "Net 30/60/90" frequently stalls because contracts fail to specify *when the clock starts* — draft submission, final approval, live post date, valid invoice receipt, or agency "pay-when-paid" receipt from client (`S19`, `S20`) `[RESEARCH-GEN]`.

> **Design rule for ADI `[PROPOSED]`:** Encode pricing bands as *configurable agency heuristics/warnings*, **never** as hard legal truths or OVO-specific rates.

### 3.3 Legal, union, and regulatory boundaries
1. **FTC Endorsement Guides (16 CFR Part 255, revised June 2023) & Penalty Offense Authority (`S21`, `S22`, `S23`) `[VERIFIED]`:**
   - "Clear and conspicuous" disclosure required for any material connection (payment, gifts, free products, discounts, affiliates, personal ties). Video disclosures must be **both visual and audible**; disclosures hidden behind "more" fail.
   - Potential liability extends to **brands, influencers, agencies, and PR intermediaries**.
   - Under FTC Notice of Penalty Offenses authority (15 U.S.C. § 45(m)(1)(B)), companies with *actual knowledge* face civil penalties adjusted to **\$53,088 per violation** (effective Jan 17, 2025; **held unchanged for 2026** per OMB M-26-11 / Federal Register notice) (`S23`, `S24`).
2. **UK ASA / CAP Code & DMCC Act (2025–2026) (`S25`, `S26`) `[VERIFIED]`:**
   - `#ad` upfront is the safest standard; `"spon"`, `"gifted"`, `"aff"`, or native toggle alone ruled insufficient.
   - Under the UK Digital Markets, Competition and Consumers (DMCC) Act (effective April 2025), the CMA can impose direct administrative fines of **up to 10% of global annual turnover**. Shared brand/agency/creator responsibility.
   - Implication `[PROPOSED]`: Cross-border campaigns trigger **territory-specific compliance constraints**, making `territory` a first-class term and compliance blocker.
3. **SAG-AFTRA Influencer Agreement (`S14`, `S27`) `[VERIFIED]`:**
   - Applies to eligible incorporated, self-produced solo sponsored content: compensation freely bargained, ≥20% allocated to covered services for P&H contributions, **exclusivity is NOT automatic** (must be explicitly bargained), creators advised to retain copyright ownership rather than work-for-hire buyouts, and broader industrial/TV/banner reuse triggers Commercials Contract scale fees.
4. **California Talent Agencies Act (Cal. Lab. Code § 1700 et seq.) (`S28`) `[VERIFIED]`:**
   - Unlicensed "procurement" of employment/engagements in CA exposes a personal manager to contract voiding and commission disgorgement — a real authority/jurisdiction boundary when agents vs. managers act on creator deals.
5. **AI & Likeness / Synthetic Media Clauses (`S17`) `[RESEARCH-GEN]`:**
   - Emerging contract friction: whether brand can use creator voice/face/footage to train AI models or generate synthetic ad variants.
6. **ANA / 4A's / PR Council Guidelines (`S29`, `S30`) `[VERIFIED]`:**
   - Highlight hidden intermediary markups, equitable creator pay (objective metrics beyond follower count), sustainable payment timelines for independent contractors, and narrowly scoped exclusivity.
7. **Enterprise procurement bottlenecks (`S31`) `[RESEARCH-GEN]`:**
   - Deals routinely stall *after* verbal "yes" because of: **W-9 / W-8BEN tax entity mismatch** (personal SSN vs. LLC EIN vs. agency entity), **missing Purchase Order (PO) number**, **automated Certificate of Insurance (COI) demands** for remote digital creators, and **2–6 week new-vendor ERP onboarding backlogs**.

### 3.4 Why brand deals actually stall & ghosting dynamics
Combining agency reports (`S33`, `S34`) and principal-agent theory (`S35`, `S36`):
- **Substantive negotiation impasses:** unpriced perpetual usage / dark ads, late-introduced exclusivity, overly rigid briefs stripping creator voice, Net-60/90 terms, lowball offers.
- **Hidden brand-side stalls ("ghosting upward"):** mid-level partnerships lead pitches creator internally → legal/finance/CMO vetoes or freezes Q3/Q4 budget → rep goes silent rather than admitting internal disarray; contact turnover/reorg; brand was "benchmarking" 10–15 creators and quietly chose another.
- **Hidden creator-side stalls:** better competing offer arrived, admin/contract overwhelm ("freeze"), late brand-safety red flag discovered, scheduling/burnout, active renewal conflict.
- **Crucial diagnostic rule `[PROPOSED]`:** *Silence / inactivity is a symptom or observation (`evt.no_reply_72h`), never automatically a root cause.* A watchdog firing after 72 hours tells you **when to inspect**, not **why it stalled**.

---

## 4. Competitive Landscape Analysis

| Category | Representative platforms | Core strength | Gap relevant to Track 3 / ADI | Label |
|---|---|---|---|---|
| **Enterprise Brand-Side Platforms** | CreatorIQ, GRIN, Aspire, Traackr, Upfluence, Later Influence | Brand discovery, seeding, Shopify/affiliate tracking, campaign governance, reporting | Built for the *buyer* (brand), not the *roster-side talent manager*; lack deal-level root-cause diagnosis & constraint-checked rescue across conflicting roster deals | `[VERIFIED]` (`S37`, `S38`) |
| **Discovery & Self-Serve Marketplaces** | Modash, Collabstr, HypeAuditor, Agentio | Large creator indexes, media buying automation, direct post booking | Focus on matching/transactions; thin on multi-turn email/redline stall recovery | `[VERIFIED]` (`S37`, `S38`) |
| **Creator/Solo Deal CRMs & Payouts** | Passionfroot, Lumanu, Tipalti, Gigapay | Booking storefront, invoicing, merchant-of-record, fast payouts | Operational rails & solo storefronts, not causal stall intelligence or agency-wide exclusivity/policy reasoning | `[VERIFIED]` (`S10`, `S37`, `S39`) |
| **Roster-Side Talent Management CRMs** | Creato, July, CreatorsJet, Kitly Business, Circle Club | Roster pipelines, deal stages, commission tracking, contracts | Workflow/record-keeping; **publicly** focused on CRM/admin rather than adaptive, evidence-grounded blocker diagnosis and counterfactual re-ranking *(note: feature details of smaller vendors require deeper direct audit before claiming gaps definitively)* | `[RESEARCH-GEN]` / `[HYPOTHESIS]` (`S37`) |
| **Generic LLM Email Assistants / Copilots** | Built-in inbox drafting / chat summarizers | Fast thread summary & polite follow-up drafting | Frequently confuse silence with root cause, hallucinate unsupported commitments, miss hard constraints (rate floor / active exclusivity), and do not maintain living claim-conflict state | `[INFERENCE]` |

**ADI positioning `[PROPOSED]`:** Do *not* claim "no competitor has AI." Claim specifically: ADI complements existing agency software with a **Track 3 decision layer** combining fact-specific authority, root-cause-vs-symptom separation, deterministic hard-constraint blocking, transparent multi-objective ranking, and verifiable before/after adaptation diffs.

---

## 5. Cross-Disciplinary Literature Synthesis

| Discipline | Foundational works | Actionable engineering implication for ADI | Source | Label |
|---|---|---|---|---|
| **Principal-Agent Theory** | Broască et al. (2024); Zhu et al. (2023–25); Liu et al. (2025/26) | Creator-brand deals are multi-party principal-agent relationships (Brand ↔ Agency/Manager ↔ Creator) with asymmetric info, moral hazard, and tension between **brand control** and **creator autonomy**. Contracts & disclosures are control mechanisms; over-control triggers stalls. | `S35`, `S36`, `S40` | `[VERIFIED]` |
| **Negotiation Science** | Fisher, Ury & Patton (1981/2011); Raiffa (1982); Lax & Sebenius (1986, 2006 *3D Negotiation*) | Distinguish **positions** ("we need perpetual") from **interests** (evergreen paid-ad performance). Track **BATNA** (active renewals, competing deals) & **ZOPA** (rate floor vs. budget ceiling). Use **integrative unbundling** (trade usage term/whitelisting/exclusivity separately). Apply **3D Setup** (escalate *away from the table* to legal/finance/exec when rep lacks authority). | `S41`, `S42` | `[VERIFIED]` |
| **BPM & Declarative Case Mgmt** | van der Aalst; CMMN (OMG); Declare / MP-Declare; DCR Graphs | Deal recovery is **knowledge-intensive case management**, not rigid BPMN. Exceptions, loops, and skipped steps are normal. Model milestones + **guard/constraint rules** ("cannot accept if exclusivity conflicts") rather than linear stage gates. | `S43`, `S44` | `[VERIFIED]` |
| **Provenance, Argumentation & Belief Revision** | W3C PROV-DM; Dung (1995) AF; Alchourrón-Gärdenfors-Makinson (AGM, 1985) | Track **Entity–Activity–Agent** lineage (`wasDerivedFrom`, `wasAttributedTo`). Model conflicting claims via **attack/defeat** grounded in fact-specific authority, preserving defeated claims as history. Separate **expansion** (new info) from **revision** (contradicting info) from **contraction** (retracted/superseded info). | `S45`, `S46`, `S47` | `[VERIFIED]` |
| **Multi-Criteria Decision Analysis (MCDA)** | Keeney & Raiffa (1976) MAVT/MAUT; Saaty AHP; WSM rank-reversal theory | Additive weighted sums require **preferential independence** and **fixed global [0,1] attribute scales**. Local min-max normalization across current candidates causes **rank reversal** when a decoy/blocked candidate is added or removed! | `S48` | `[VERIFIED]` |
| **Selective Classification & Abstention** | Chow (1957, 1970); Geifman & El-Yaniv (2017, 2019); El-Yaniv & Wiener (2010) | Evaluate abstention via **Risk-Coverage Curves (RCC)** / **AURCC** (selective risk vs. coverage), not just binary accuracy. Combine evidence coverage, authority reliability, and conflict penalty to trigger abstention before guessing. | `S49`, `S50` | `[VERIFIED]` |
| **Interactive Constrained Preference Learning** | Lindner et al. (ICML 2022) *ACOL*; Xiong et al. / RLHF as KL-regularized contextual bandits | Separate **unknown hard constraints** (safety/feasibility boundaries requiring cautious elicitation) from **soft objective preferences**. Bounded, regularized updates prevent one noisy feedback event from collapsing learned weights. | `S51`, `S52` | `[VERIFIED]` |
| **Human-Automation Interaction** | Parasuraman, Sheridan & Wickens (2000), IEEE SMC-A 30(3):286–297 | Assign automation levels *per information-processing stage*: **high** (acquisition/analysis: reconstruction & signal detection), **moderate** (decision selection: ranked options + constraints), **low / human-approved** (implementation: Level 4–5 for external sends/commitments). | `S53` | `[VERIFIED]` |
| **Benchmark Contamination & Leakage** | Sainz et al. (2023/2024); Golchin & Surdeanu (2023/2024); CONDA shared tasks | Static templates leak structural fingerprints (**template overfitting**). Enforce **split by `template_family`**, lexical/surface variation, negative controls, and explicit **internal vs. external** reporting firewalls. | `S54`, `S55` | `[VERIFIED]` |

---

## 6. Research Limitations & Contradictions

1. **Public vs. private agency reality `[OPEN]`:** Public blogs and trade reports skew toward larger brands and well-resourced creators. Boutique talent-manager micro-workflows (SMS, WhatsApp, voice memos, Instagram DMs, informal Slack approvals) are under-reported in academic papers.
2. **Survey vintage and methodology variance:** Tipalti's 87% late-payment stat is from July 2022 (750 US/UK creators, commissioned by a payments vendor); IAB's 2026 stats come from industry leaders (brands/agencies/platforms), not necessarily solo micro-creators.
3. **Conflicting payment guidance:** Creator advocacy (FYPM, IAB) pushes for Net 15–30 / 50% deposits; agency/buyer templates (some 4A's drafting notes) favor Net 60+ or milestone-backloaded payments (`S29`, `S30`). ADI must surface this as a **negotiable commercial tension**, not a one-sided rule.
4. **Pricing heuristic variability:** Percentage add-ons (15–30% vs. 50% vs. 150–300%) vary wildly by creator tier, niche, seasonality, territory, and conversion value. Never hard-code a single percentage as "market law."
5. **Jurisdictional limits:** Legal/regulatory notes (FTC, ASA/DMCC, CA TAA, SAG-AFTRA) are **domain context only** — ADI explicitly includes a `"not legal advice"` boundary and escalates novel clauses to qualified human/legal review.
6. **Smaller talent-CRM vendors:** Public docs for tools like Creato/July/Superdeal/Clara change fast and may contain AI features not surfaced in web summaries; avoid sweeping uniqueness claims.

---

## 7. Prioritized Engineering Takeaways (36-Hour Filter)

| Priority | Capability | Rationale |
|---|---|---|
| **P0 Must** | Separate **root cause vs. symptom** (`communication_silence` ≠ root cause) | Core Track 3 differentiator; directly visible in demo & rubric |
| **P0 Must** | **Fact-specific authority** & preserved conflicting claims | Prevents fatal state bugs; matches W0 `context.py` |
| **P0 Must** | **Unbundled commercial terms** (base vs. usage vs. whitelisting vs. exclusivity + territory/duration) | Matches IAB's #1/#3 friction (61% / 48%) & OVO's public framework |
| **P0 Must** | **Deterministic hard-constraint blocking** + human approval gate (PSW Level 4–5) | Core D4/D5/D8 pillars; zero unsafe external sends |
| **P0 Must** | **Fixed absolute [0,1] MAVT scaling** + fix `relationship_risk` polarity semantics | Prevents silent rank reversal & inverted safety math |
| **P0 Must** | **Abstention** (`INSUFFICIENT_EVIDENCE` + gather info) & **non-template-leaking split** | Prevents hallucinated blockers & fake benchmark wins |
| **P1 Should** | **Procurement / W-9 / PO / COI** + **changed business conditions** blockers | High realism beyond pure negotiation terms |
| **P1 Should** | **3D Negotiation** actions (unbundle rights, escalate to legal/finance, schedule call, park/wait) | Makes interventions genuinely tactical |
| **P1 Should** | **Risk-Coverage / AURCC** & **dual adaptation test** (new fact vs. feedback) | Rigorous W4 evaluation story |
| **P2 Could** | Multi-jurisdiction compliance rules (FTC vs. ASA/DMCC vs. CA TAA) & AI-likeness clause checks | Strong differentiator if core slice finishes early |
| **Deferred** | Real ERP/email/DM connectors, live payment/escrow rails, dynamic pricing ML model, multi-agent autonomous senders | Out of scope for 36h solo build (D12) |
