# W3 Verifiable Source Inventory

**Workstream:** W3 | **Date:** 2026-12-18

> **Citation integrity policy:**
> - URLs are listed **verbatim** only when directly provided in the prompt/workspace docs or directly confirmed in official records; sources discovered via web-search summaries whose direct canonical URL was wrapped behind a search redirect are recorded with exact organization, title, publication details, and `[URL: resolve via search summary / redirect — do not hard-code unverified slug]` so zero fabricated URLs enter this repo.
> - Publication dates are stated **only** when confirmed; uncertain years are explicitly flagged.

---

## 1. Competition, Official OVO Talent & Workspace Sources

| ID | Organization / Author | Title / Page | Date | Verified URL | Access / Verification | Used In |
|---|---|---|---|---|---|---|
| `S01` | OVO Talent / Devpost | OVO Hack 48 Overview (tracks, rubric, prizes, timeline) | Dec 2026 | https://ovo-hack-48.devpost.com/ | `[VERIFIED]` via workspace `PROJECT_STATE.md` + web search | `DOMAIN_RESEARCH`, `ENGINEERING_HANDOFF` |
| `S02` | OVO Talent / Devpost | OVO Hack 48 Rules (draft pending approval) | Dec 2026 | https://ovo-hack-48.devpost.com/rules | `[VERIFIED]` via workspace `PROJECT_STATE.md` + web search | `DOMAIN_RESEARCH`, `DATA_GENERATION_PLAN` |
| `S03` | OVO Talent | Official Homepage & Company Profile (leadership: Alex Gunnarsson, CEO; Lucas, Head of Ops) | 2025–2026 | https://ovotalent.com/ | `[VERIFIED]` via prompt + `PROJECT_STATE.md` + web search | `DOMAIN_RESEARCH` |
| `S04` | OVO Talent | For Brands (casting, briefs, approvals, usage rights, reporting) | 2025–2026 | https://ovotalent.com/brands/ | `[VERIFIED]` via prompt + web search | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE` |
| `S05` | OVO Talent | For Creators (inbox, negotiation, contracts, payments; creators approve every campaign) | 2025–2026 | https://ovotalent.com/for-creators/ | `[VERIFIED]` via prompt + web search | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE` |
| `S06` | OVO Talent | Usage Rights and Whitelisting for Creators ("three separate permissions, three separate lines") | 2025–2026 | https://ovotalent.com/learn/usage-rights-and-whitelisting-for-creators/ | `[VERIFIED]` via prompt + web search | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE`, `INTERVENTION_TAXONOMY` |
| `S00` | W0 Workspace | Local foundation (`docs/PROJECT_STATE.md`, `docs/PROPOSAL.md`, `backend/app/domain/*.py`, `backend/app/store/schema.sql`, `contracts/fixtures/*.json`) | 2026-12-18 | `<repo-root>/` | `[VERIFIED]` read directly | All W3 docs |

---

## 2. Industry Reports, Surveys & Trade-Association Guidelines

| ID | Organization / Author | Title / Finding | Date | URL / Retrieval Note | Verification Level | Used In |
|---|---|---|---|---|---|---|
| `S07` | Interactive Advertising Bureau (IAB) | *2025 Creator Economy Ad Spend & Strategy Report* (2024: \$29.5B; 2025 est.: \$37B, +26% YoY; 48% "must-buy") | 2025 | `iab.com` (via web search; verify direct PDF URL before external publication) | `[VERIFIED]` summary (corroborated with Forbes coverage) | `DOMAIN_RESEARCH` |
| `S08` | Interactive Advertising Bureau (IAB) & FrontRow Insights & Strategy | *The Creator Economy's Next Chapter* / Trusted Creator Brand Deal Initiative (2026 forecast ~\$44B; 67% measurement challenge; 66% unified "view" definition) | Nov 2026 | `iab.com` (via web search; corroborate exact report landing URL) | `[VERIFIED]` summary across IAB + secondary summary | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE` |
| `S09` | IAB / FrontRow (reported via `builtbyfoundry.io` & IAB press) | Contract friction breakdown: **61%** usage rights/whitelisting, **48%** exclusivity, **60%** prolonged payment terms | Nov 2026 | `iab.com` / `builtbyfoundry.io` (via web search) | `[VERIFIED]` summary *(recommend checking primary PDF table wording if citing verbatim in Devpost)* | `DOMAIN_RESEARCH`, `BLOCKER_TAXONOMY` |
| `S10` | Tipalti (survey by Wakefield Research; covered by Business Insider) | Creator Payment Study (n = 750: 500 US, 250 UK; **87%** experienced late, wrong-amount, or non-payment) | **July 2022** | `businessinsider.com` / Tipalti (via web search) | `[VERIFIED]` summary — **2022 vintage always disclosed!** | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE` |
| `S11` | CreatorIQ | Creator Economy Market Data (>60% revenue to top 10%; >60% creators with support teams) | 2024–2026 *(exact report edition OPEN — check before quoting exact year)* | `creatoriq.com` / `businessinsider.com` (via web search) | `[VERIFIED]` directional summary | `DOMAIN_RESEARCH` |
| `S12` | July / Aurelia Talent / 1DS Management / Kolect / Tokfluence | Influencer contract structure guides (deliverables, usage, whitelisting, exclusivity, revisions, terms) | 2024–2026 | `withjuly.com`, `aureliatalent.com`, `1dsmgmt.com`, `kolect.ai` (via web search) | `[RESEARCH-GEN]` | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE` |
| `S13` | Gigapay | Pricing benchmark guide (paid social usage +15–30%/30d, buyout 150–300%+, whitelisting +25–50%/30d, exclusivity +15–30%/30d) | 2024–2026 | `gigapay.com` (via web search) | `[RESEARCH-GEN]` — **treat as configurable heuristic only!** | `DOMAIN_RESEARCH`, `CONSTRAINT_AND_PREFERENCE_MODEL` |
| `S15` | DataAlly / GrowthCurve | Whitelisting / Partnership Ads / Spark Ads content-level vs. account-level access & dark-post risks | 2024–2026 | `dataally.ai`, `growthcurve.co` (via web search) | `[RESEARCH-GEN]` | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE`, `BLOCKER_TAXONOMY` |
| `S16` | ScaleGrowth Digital | Kill fee tiers (0–25% / 50% / 100%), exclusivity scope, morals clauses | 2024–2026 | `scalegrowth.digital` (via web search) | `[RESEARCH-GEN]` | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE` |
| `S17` | Superdeal | Revision caps (1–2 rounds), AI & likeness training rights clauses | 2024–2026 | `superdeal.io` (via web search) | `[RESEARCH-GEN]` | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE`, `SCENARIO_ARCHETYPES` |
| `S19` | Infmap / Digiday / FYPM (#paid) | Payment clock trigger ambiguity ("pay-when-paid", Net 30/60/90), upfront 50% deposits, late fees | 2022–2026 | `infmap.com`, `digiday.com`, `hashtagpaid.com` (via web search) | `[RESEARCH-GEN]` | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE`, `BLOCKER_TAXONOMY` |
| `S20` | Lumanu / CreatorVersed | Extended Net terms / 4–6 month payment lag claims & payout automation context | 2024–2026 | `lumanu.com`, `creatorversed.com` (via web search; vendor-published) | `[RESEARCH-GEN]` *(vendor bias noted)* | `DOMAIN_RESEARCH` |
| `S29` | ANA / 4A's / PR Council | *Influencer Pay Equity Guide: Considerations for Influencer Marketing Campaigns & Contracts* | 2022–2025 *(verify exact edition)* | `ana.net`, `aaaa.org` (via web search) | `[VERIFIED]` institutional guidance | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE` |
| `S30` | 4A's (American Association of Advertising Agencies) | Agency-side influencer drafting & transparency guidance (supply-chain markups, milestone payments) | 2022–2025 | `aaaa.org` (via web search) | `[VERIFIED]` institutional guidance | `DOMAIN_RESEARCH` |
| `S31` | Zamp / Infmap / Aurelia / 1DS | Enterprise procurement onboarding bottlenecks (W-9/W-8BEN EIN mismatch, PO requirement, COI waiver, 2–6 week vendor onboarding) | 2024–2026 | `zamp.ai`, `infmap.com`, `aureliatalent.com`, `1dsmgmt.com` (via web search) | `[RESEARCH-GEN]` | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE`, `BLOCKER_TAXONOMY`, `SCENARIO_ARCHETYPES` |
| `S33` | Contles / PortalBunny / CreatorPulse | Why influencer brand deals stall and ghosting mechanics (benchmarking, budget cuts, internal veto, admin overwhelm, brand-safety) | 2024–2026 | `contles.com`, `portalbunny.com`, `creatorpulse.io` (via web search) | `[RESEARCH-GEN]` | `DOMAIN_RESEARCH`, `BLOCKER_TAXONOMY` |
| `S34` | Warsaw Creatives / PR Agency One | Long-term "brand hero" partnerships & negotiation friction drivers | 2024–2026 | `warsawcreatives.com`, `pragencyone.co.uk` (via web search) | `[RESEARCH-GEN]` | `DOMAIN_RESEARCH` |
| `S37` | UseCreato / Cohley / Refunnel / Upfluence / Modash | Competitive landscape: brand-side platforms (CreatorIQ, GRIN, Aspire, Modash, Upfluence, Traackr, Agentio) vs. creator/roster CRMs (Passionfroot, Creato, July, CreatorsJet, Kitly Business, Circle Club) | 2025–2026 | `usecreato.com`, `cohley.com`, `refunnel.com`, `upfluence.com`, `modash.io` (via web search) | `[VERIFIED]` positioning / `[HYPOTHESIS]` on uninspected private roadmap features | `DOMAIN_RESEARCH` |
| `S38` | Streamforge / American Influencer Council | Enterprise governance & messaging features (Aspire / CreatorIQ) | 2024–2026 | `streamforge.com`, `americaninfluencercouncil.com` (via web search) | `[RESEARCH-GEN]` | `DOMAIN_RESEARCH` |
| `S39` | Lumanu / Quasa | Tipalti vs. Lumanu payout / merchant-of-record comparison | 2024–2026 | `lumanu.com`, `quasa.io` (via web search) | `[RESEARCH-GEN]` | `DOMAIN_RESEARCH` |

---

## 3. Legal, Union & Regulatory Sources

| ID | Authority / Body | Statute / Guidance / Fact | Date | Source Ref / Note | Verification Level | Used In |
|---|---|---|---|---|---|---|
| `S14` | SAG-AFTRA & Joint Policy Committee | Influencer Agreement (freely bargained fee, ≥20% covered services allocation, P&H ~20.5%, non-automatic exclusivity, retain copyright ownership) | Current guidance | `sagaftra.org`, `jointpolicycommittee.org` (via web search) | `[VERIFIED]` | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE` |
| `S18` | Boesch Law Group / FilmTVLaw / McPherson LLP / MakeInfluence | Traditional talent agent (~10%) vs. personal manager (~15–20%) commission benchmarks & stacking risk | 2023–2026 | `boeschlawgroup.com`, `filmtvlaw.com`, `mcpherson-llp.com` (via web search) | `[RESEARCH-GEN]` | `DOMAIN_RESEARCH` |
| `S21` | U.S. FTC | Revised *Endorsement Guides*, 16 CFR Part 255 ("clear and conspicuous", audio+visual in video, intermediary liability) | June 2023 | `ftc.gov` (via web search) | `[VERIFIED]` | `DOMAIN_RESEARCH`, `BLOCKER_TAXONOMY`, `CONSTRAINT_AND_PREFERENCE_MODEL` |
| `S22` | U.S. FTC | *Notice of Penalty Offenses Concerning Endorsements*, 15 U.S.C. § 45(m)(1)(B) (actual-knowledge civil penalty authority) | 2021 (continuing) | `ftc.gov` (via web search) | `[VERIFIED]` | `DOMAIN_RESEARCH`, `CONSTRAINT_AND_PREFERENCE_MODEL` |
| `S23` | U.S. Federal Register / FTC | Annual Civil Monetary Penalty Inflation Adjustment — **\$53,088** per violation (up from \$51,744) | Effective Jan 17, 2025 | `federalregister.gov` / `ftc.gov` (via web search) | `[VERIFIED]` | `DOMAIN_RESEARCH`, `SCENARIO_ARCHETYPES` |
| `S24` | U.S. Federal Register / OMB | OMB Memorandum M-26-11 — 2026 adjustments cancelled due to missing Oct 2025 CPI-U data; FTC **\$53,088** level remains in effect for 2026 | 2026 | `federalregister.gov` / `regulations.gov` (via web search) | `[VERIFIED]` | `DOMAIN_RESEARCH` |
| `S25` | UK ASA / CAP / CMA | *Influencers' guide to making clear that ads are ads* (4th ed.); CAP Code Section 2 (`#ad` upfront; `"spon"`/`"gifted"`/`"aff"` insufficient) | 2024–2026 | `asa.org.uk` (via web search) | `[VERIFIED]` | `DOMAIN_RESEARCH`, `CONSTRAINT_AND_PREFERENCE_MODEL` |
| `S26` | UK Parliament / CMA (DMCC Act) | Digital Markets, Competition and Consumers (DMCC) Act — direct CMA fines up to **10% of global annual turnover** (effective Apr 2025) | Effective Apr 2025 | `rpclegal.com`, `refluenced.com`, `ritualnetwork.com` (via web search) | `[VERIFIED]` legal summary | `DOMAIN_RESEARCH` |
| `S27` | SAG-AFTRA | Branded-deal checklist (avoid perpetuity, define categories/territory, LLC requirement for Influencer Agreement) | Current guidance | `sagaftra.org` (via web search) | `[VERIFIED]` | `DEAL_LIFECYCLE` |
| `S28` | State of California (Labor Code § 1700 et seq.) | Talent Agencies Act (TAA) — unlicensed procurement voiding/disgorgement risk | Statutory (active) | `legal500.com`, `boeschlawgroup.com` (via web search) | `[VERIFIED]` legal summary *(not legal advice)* | `DOMAIN_RESEARCH` |

---

## 4. Peer-Reviewed Academic & Standards Literature

| ID | Authors | Title / Venue | Year | Verification Level | Used In |
|---|---|---|---|---|---|
| `S35` | Broască, A., Mucundorfeanu, M., & Balaban, D. C. | *"Between Autonomy and Control: Influencer-Marketers Relations and Campaign Development."* *Romanian Journal of Communication and Public Relations*, 26(3), 51–67 | 2024 | `[VERIFIED]` bibliographic & abstract summary | `DOMAIN_RESEARCH` |
| `S36` | Zhu, B., Karimireddy, S. P., Jiao, J., & Jordan, M. I. | *"Online Learning in a Creator Economy."* (Principal-agent platform-creator contract theory; arXiv / RePEc) | 2023–2025 | `[VERIFIED]` | `DOMAIN_RESEARCH` |
| `S40` | Borchers, N. S., et al.; Liu, Y., et al. | Political-party influencer principal-agent study (Emerald, 2025/2026); *"Online Contract Design for Creator Economy in the Era of GenAI"* (2025/2026) | 2025–2026 | `[VERIFIED]` citation presence *(treat as secondary context; primary PDFs not read in full)* | `DOMAIN_RESEARCH` |
| `S41` | Fisher, R., Ury, W., & Patton, B.; Raiffa, H. | *Getting to Yes* (1981; rev. eds. incl. 2011) — BATNA, ZOPA, principled negotiation; *The Art and Science of Negotiation* (1982) | 1981–2011 | `[VERIFIED]` foundational canon | `DOMAIN_RESEARCH`, `INTERVENTION_TAXONOMY` |
| `S42` | Lax, D. A., & Sebenius, J. K. | *The Manager as Negotiator* (1986); *3D Negotiation* (2006) — Tactics, Deal Design, Setup | 1986, 2006 | `[VERIFIED]` foundational canon | `DOMAIN_RESEARCH`, `INTERVENTION_TAXONOMY` |
| `S43` | van der Aalst, W. M. P. | Process Mining / flexible knowledge-intensive workflows (`processmining.org`, `vdaalst.com`) | Ongoing | `[VERIFIED]` | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE` |
| `S44` | OMG (CMMN); Declare / MP-Declare; DCR Graphs (`DisCoveR`) | Declarative & case-management modeling (constraints, inclusion/exclusion, exceptions as norm) | Standard / peer-reviewed | `[VERIFIED]` | `DOMAIN_RESEARCH`, `DEAL_LIFECYCLE` |
| `S45` | W3C | *PROV-DM: The PROV Data Model* (Entity, Activity, Agent, `wasDerivedFrom`, `wasAttributedTo`) | W3C Rec. 2013 | `[VERIFIED]` standard | `DOMAIN_RESEARCH`, `EVIDENCE_AUTHORITY_MATRIX` |
| `S46` | Dung, P. M. | *"On the acceptability of arguments and its fundamental role in nonmonotonic reasoning, logic programming and n-person games."* *Artificial Intelligence* (abstract argumentation / attack & extensions) | 1995 | `[VERIFIED]` foundational canon | `DOMAIN_RESEARCH`, `EVIDENCE_AUTHORITY_MATRIX` |
| `S47` | Alchourrón, C. E., Gärdenfors, P., & Makinson, D. (AGM) | *"On the logic of theory change."* *J. Symbolic Logic* (expansion, revision, contraction) | 1985 | `[VERIFIED]` foundational canon | `DOMAIN_RESEARCH`, `EVIDENCE_AUTHORITY_MATRIX`, `CONSTRAINT_AND_PREFERENCE_MODEL` |
| `S48` | Keeney, R. L., & Raiffa, H.; Saaty, T. L. | *Decisions with Multiple Objectives: Preferences and Value Trade-Offs* (1976); AHP & rank-reversal literature | 1976, 1980s | `[VERIFIED]` foundational canon | `DOMAIN_RESEARCH`, `CONSTRAINT_AND_PREFERENCE_MODEL` |
| `S49` | Chow, C. K. | Optimal reject option / error-reject trade-off (1957, 1970) | 1957, 1970 | `[VERIFIED]` foundational canon | `DOMAIN_RESEARCH`, `EVIDENCE_AUTHORITY_MATRIX` |
| `S50` | Geifman, Y., & El-Yaniv, R.; El-Yaniv, R., & Wiener, Y. | *"Selective Classification for Deep Neural Networks"* (NeurIPS 2017); *SelectiveNet* (ICML/PMLR 2019); Risk-Coverage Curves (RCC / AURCC) | 2010–2019 | `[VERIFIED]` | `DOMAIN_RESEARCH`, `EVIDENCE_AUTHORITY_MATRIX`, `ENGINEERING_HANDOFF` |
| `S51` | Lindner, D., Tschiatschek, S., Hofmann, K., & Krause, A. | *"Interactively Learning Preference Constraints in Linear Bandits"* (ACOL), **ICML 2022, PMLR Vol. 162** | 2022 | `[VERIFIED]` exact authors/year/venue | `DOMAIN_RESEARCH`, `CONSTRAINT_AND_PREFERENCE_MODEL` |
| `S52` | Xiong, W., et al. (ICML) / OpenReview active RLHF | *"Iterative Preference Learning from Human Feedback: Bridging Theory and Practice for RLHF under KL-Constraint"* (reverse-KL regularized contextual bandit framing) | 2024 *(verify author list before formal academic bib)* | `[VERIFIED]` venue & summary | `DOMAIN_RESEARCH`, `CONSTRAINT_AND_PREFERENCE_MODEL` |
| `S53` | Parasuraman, R., Sheridan, T. B., & Wickens, C. D. | *"A Model for Types and Levels of Human Interaction with Automation."* *IEEE Trans. SMC—Part A*, 30(3), 286–297 | May 2000 | `[VERIFIED]` exact citation | `DOMAIN_RESEARCH`, `INTERVENTION_TAXONOMY` |
| `S54` | Golchin, S., & Surdeanu, M. | *"Time Travel in LLMs: Tracing Data Contamination in Large Language Models"* (arXiv / OpenReview) | 2023–2024 | `[VERIFIED]` | `DOMAIN_RESEARCH`, `DATA_GENERATION_PLAN` |
| `S55` | Sainz, O., et al. (CONDA) | *"NLP Evaluation in Trouble: On the Need to Measure LLM Data Contamination for Each Benchmark"* & contamination auditing frameworks | 2023–2024 | `[VERIFIED]` | `DOMAIN_RESEARCH`, `DATA_GENERATION_PLAN` |

---

## 5. Gaps Requiring Manual Verification Before Public/Devpost Citations

1. `S07`–`S09`: Resolve and paste canonical `iab.com` PDF URLs if quoting percentages directly in the Devpost submission text.
2. `S11`: Confirm exact publication year/title of the CreatorIQ report edition before citing a year.
3. `S29`: Confirm exact publication year of the ANA/4A's *Influencer Pay Equity Guide* if cited externally.
4. `S52`: Confirm exact full author list for *Iterative Preference Learning from Human Feedback* if cited formally in README/paper.
5. `S01`–`S02`: Re-check Devpost **Rules** page before submission (`PROJECT_STATE.md` U4 notes rules were marked draft pending organizer approval).
