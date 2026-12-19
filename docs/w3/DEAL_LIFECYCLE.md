# W3 Deal Lifecycle, Dependencies & Stakeholder Authority

**Workstream:** W3 | **Track:** 3 — Rescue the stalled deal | **Date:** 2026-12-18
**Contract cross-reference:** W0 `backend/app/domain/context.py` (`DealStage`, `DealStatus`, `PartyRole`, `DependencyKind`, `DealTerms`)

> **Core modeling principle (`[VERIFIED]` BPM literature, `S43`, `S44`):**
> Influencer partnerships are **knowledge-intensive cases**, not rigid linear pipelines. Following OMG **CMMN** and **declarative process modeling** (Declare / MP-Declare / DCR Graphs), model stages as *milestones* that may be revisited, overlapped, skipped, or dynamically re-opened — never as an immutable waterfall.

---

## 1. End-to-End 14-Stage Partnership Lifecycle

Below is the full operational lifecycle synthesized from OVO Talent public pages (`S04`–`S06`), IAB/4A's/ANA guidance (`S09`, `S29`, `S30`), and creator-economy contracting guides (`S12`, `S16`, `S17`, `S31`), mapped to W0's existing `DealStage` enum so compatibility gaps are crystal clear.

| # | Operational Stage | Entry Criterion | Exit / Milestone Criterion | Typical Loop / Exception Paths | W0 `DealStage` Mapping |
|---|---|---|---|---|---|
| 1 | **Initial Brand Inquiry** | Inbound email/DM/form/agency brief arrives (or outbound pitch sent) | Inquiry logged, spam/gifting filtered, thread linked to brand | Misdirected contact; duplicate thread; gifting-only offer rejected | `inbound` |
| 2 | **Opportunity Qualification** | Real paid opportunity with identifiable brand/product | Budget signal, timeline, product/brand-safety fit, and category conflict pre-checked | Lowball/unpaid gifting; reputational red flag; missing brief details | `qualifying` |
| 3 | **Creator Identification & Matching** | Brief & fit criteria sufficient to shortlist | Candidate creator(s) selected by audience/niche/brand history | Primary creator declines → **pivot to alternate roster creator**; brand asks for roster deck | `qualifying` *(gap: sub-stage)* |
| 4 | **Availability & Conflict Assessment** | Shortlisted creator(s) identified | Calendar window, active/pending **exclusivity**, and creator initial interest confirmed (`creators approve every campaign`, `S05`) | Active competitor renewal blocks deal; travel/burnout; delayed creator reply | `qualifying` *(gap: sub-stage)* |
| 5 | **Scope Definition** | Mutual interest in exploring partnership | Draft deliverables, platforms, formats, revisions, posting window, territory, brief flexibility, disclosure requirements outlined | Vague brief; scope creep introduced late; script rigidity dispute | `proposal` |
| 6 | **Compensation Negotiation** | Baseline scope defined | Base creation/organic fee, agency fee handling, affiliate/bonus structure, payment schedule/clock trigger, deposit/kill fee discussed | Counteroffer loops; budget freeze; benchmark-shopping silence | `negotiation` |
| 7 | **Rights & Exclusivity Negotiation** | Base scope/comp in active ZOPA | **Separate line items** agreed or explicitly excluded: organic usage, paid-media usage, whitelisting/Spark/Partnership Ads, raw footage, AI/likeness, exclusivity (category, duration, territory, carve-outs) | Brand legal insists on perpetual/account-level access; late surprise clause; unbundle loop back to Stage 6 | `negotiation` *(gap: often intertwined with Stage 6)* |
| 8 | **Contract Approval & Vendor Onboarding** | Commercial business terms aligned (email "yes") | Redlines resolved, authorized signatories execute written contract/SOW; **W-9/W-8BEN, EIN/LLC match, PO number, COI waiver (if needed)** cleared | Redline ping-pong; legal backlog; W-9 mismatch; missing PO; brand contact turnover; **cancellation before signature** | `contract` |
| 9 | **Content Production** | Contract executed (or authorized fast-track) + product/assets/brief received + deposit paid (if required) | Draft video/post assets + caption + required disclosures produced on schedule | Product shipping delay; defective sample; reshoot/equipment issue; creator schedule slip | `production` |
| 10 | **Content Approval & Compliance Review** | Draft + caption submitted to brand/agency | Written approval of creative, brand claims, FTC/ASA disclosures, music licensing; revisions within capped rounds | Excessive revision creep (>2 rounds) loops back to Stage 9 or triggers change-order (Stage 6); legal/regulated claim hold | `production` *(gap: sub-stage)* |
| 11 | **Publication & Paid-Access Activation** | Final written approval + live-window confirmed | Post published on time, native disclosure toggle + `#ad`/verbal-visual disclosure verified, Spark/Partnership Ad code sent (if licensed) | Missed window; missing disclosure (2–4h emergency fix); broken link/tracking code; creator forgets to stay live for required term | `production` *(gap: sub-stage)* |
| 12 | **Campaign Reporting** | Live flight window / post-live metric window elapsed | Screenshots, reach/views/engagement/CTR/conversions, and usage-expiry reminder logged | Platform metric discrepancy ("what is a view?" `S08`); missing creator insights screenshot; early takedown dispute | `production` *(gap: missing stage!)* |
| 13 | **Invoicing & Payment** | Trigger milestone met (delivery / approval / live post / invoice receipt) | Accurate invoice matching PO/legal entity submitted; Net-X tracked; full payment received & creator payout remitted (less agency fee) | **PO mismatch**, W-9 error, "pay-when-paid" agency delay, Net-60/90 overrun, disputed usage overage, partial/missing payment | `payment` |
| 14 | **Renewal & Relationship Development** | Payment settled & report accepted | Usage-right expiry check (upsell renewal or takedown notice), debrief, retainer/multi-quarter pitch, or clean archive | Brand continues running expired ads (licensing breach/upsell); contact moves to new brand (warm lead!) | `closed_won` *(gap: no `renewal` / `post_campaign`)* |

**Cross-cutting terminal / pause states** (orthogonal to stage — never overwrite stage history!):
- **Paused / On Hold** (`on_hold`): Valid external wait (e.g., Q1 budget reopen, product launch delayed, maternity/travel pause) with an explicit `next_trigger_at`.
- **Closed Won** (`closed_won`): Campaign obligations and payment settled (may transition to new renewal deal linked via `parent_deal_id`).
- **Closed Lost / Declined / Abandoned** (`closed_lost`): Explicit rejection, unresolvable hard-constraint clash, brand non-response past policy cutoff, or cancellation with kill-fee resolution.

> **Key W0 contract observation (`[PROPOSED]`):** Keep W0's 10 `DealStage` values intact for v1 compatibility, and add an optional `operational_substage` string field (or metadata key) in v2 covering `matching`, `availability_check`, `rights_negotiation`, `vendor_onboarding`, `content_approval`, `publication`, `reporting`, and `renewal`. Separate **lifecycle position** (`stage`) from **deal health** (`status`: `active`, `stalled`, `at_risk`, `waiting_normal`, `won`, `lost`, `archived`) — note `waiting_normal` is currently missing from W0 `DealStatus`, forcing healthy waits to look `active` or falsely `stalled`!

---

## 2. Lifecycle Flow & Exception Loops (Declarative View)

```mermaid
flowchart LR
    S1["1. Inquiry"] --> S2["2. Qualify"]
    S2 --> S3["3-4. Match & Availability"]
    S3 --> S5["5. Scope"]
    S5 --> S6["6. Comp Negotiation"]
    S6 --> S7["7. Rights & Exclusivity"]
    S7 --> S8["8. Contract & Onboarding"]
    S8 --> S9["9. Production"]
    S9 --> S10["10. Approval & Compliance"]
    S10 --> S11["11. Publication"]
    S11 --> S12["12. Reporting"]
    S12 --> S13["13. Invoicing & Payment"]
    S13 --> S14["14. Renewal / Archive"]

    S3 -.->|"Primary unavailable / conflict"| S3
    S7 -.->|"Unbundle rights / re-price"| S6
    S8 -.->|"Redline reopens term"| S7
    S8 -.->|"Late budget cut / no PO"| H["On Hold / Kill Fee"]
    S10 -.->|"Revision > cap (change order)"| S6
    S10 -.->|"Minor edit round"| S9
    S11 -.->|"Disclosure fix"| S10
    S14 -.->|"Usage renewal / new flight"| S5
    S2 & S5 & S6 & S7 & S8 -.->|"Explicit no / hard clash"| L["Closed Lost"]
```

**Declarative guard constraints (CMMN / MP-Declare style, `[PROPOSED]`):**
1. *Precedence:* `Publication` requires `Contract Executed` AND `Creative Approval` (unless explicit documented emergency waiver).
2. *Response:* `Contract Sent` implies eventually `Contract Signed` OR `Redline` OR `Cancelled`; overdue triggers `dependency:blocked`, **not** automatic failure.
3. *Exclusion:* Active signed `Exclusivity(category, [t1, t2])` forbids signing a competing deal in overlapping `(category, territory, [t1, t2])` without written carve-out/waiver.
4. *Inclusion (dynamic):* `paid_media_allowed = true` dynamically includes `Usage Rights Fee` + `Term/Territory` + (if handle-based) `Whitelisting Access` checkpoints.
5. *Inclusion (dynamic):* `campaign_value >= ERP_threshold` or `new_vendor = true` dynamically includes `W-9/W-8BEN`, `PO`, and (often) `COI/waiver` dependencies.
6. *Cancellation (dynamic):* `Cancelled` after `Production Started` dynamically includes `Kill Fee Check` milestone.

---

## 3. Commercial Negotiation Term Anatomy

To avoid collapsing distinct deal-killing clauses into `terms_notes`, W3 breaks commercial terms into **8 modular clusters** (`[VERIFIED]` `S06`, `S14`, `S21`, `S25`, `[RESEARCH-GEN]` `S12`–`S17`, `S19`, `S20`):

| Cluster | Key Attributes Needed for Diagnosis & Constraints | Common Ambiguity / Stall Trigger |
|---|---|---|
| **1. Deliverables & Scope** | `platform`, `format` (Reel/TikTok/YT integration/Story set/static/UGC), `count`, `length`, `must_include_points`, `creative_control_level`, `link_in_bio_days`, `live_post_retention_days` (e.g., stay up 90 days), `revision_rounds_included`, `reshoot_policy` | "A couple of videos" with no count/length; extra cutdowns requested post-agreement; open-ended revisions |
| **2. Compensation & Fee Split** | `base_fee_cents`, `currency`, `fee_type` (`flat`, `affiliate`, `hybrid`, `gifted`, `cpm_bonus`), `agency_commission_pct` (never confused with brand budget!), `gross_vs_net`, `travel_production_expenses`, `performance_bonus_thresholds` | Unclear if quoted \$5k is creator net or gross incl. 20% agency fee; gifting disguised as "exposure"; unrealistic ROAS/conversion guarantees |
| **3. Usage Rights (Content Licensing)** | `ownership` (`creator_retains_license` vs. `work_for_hire_buyout`), `organic_repost` (brand social/web/email/packaging), `paid_media_allowed`, `raw_footage_included`, `editing_cutting_allowed`, `duration_days` or `perpetual`, `term_start_trigger` (signing vs. first live post vs. first ad run), `territory`, `compensation_cents`, `renewal_option_rate` | Unpriced perpetual paid-media buyout; "all digital forever"; hidden raw-footage demand; unclear when 90-day clock begins |
| **4. Whitelisting / Partnership Ads** | `whitelisting_allowed`, `access_level` (`content_level` code like Spark Ad / Partnership Ad **vs.** `account_level` Business Manager — vastly higher risk!), `dark_posting_allowed`, `copy_edit_approval_required`, `ad_spend_cap`, `lookalike_audience_rights`, `duration_days`, `compensation_cents` | Brand assumes usage rights include Spark/Partnership Ad access; account-level access scares creator; unapproved dark-post copy |
| **5. Exclusivity & Non-Compete** | `category_definition` (narrow SKU vs. broad vertical), `named_competitors[]`, `duration_days`, `term_start_trigger`, `territory`, `platforms`, `organic_vs_paid_only`, `carve_outs[]` (existing/renewal deals!), `compensation_cents` | "Wellness exclusivity" blocking unrelated protein/sleep deals; missing carve-out for existing renewal; duration unclear (campaign vs. +90 days post-live) |
| **6. AI, Likeness & Digital Rights** | `ai_training_allowed` (usually prohibited!), `synthetic_voice_likeness_allowed`, `derivative_ai_edits_allowed`, `morals_clause_symmetry` (mutual vs. brand-only) | Boilerplate legal clause grants broad "in any media now known or hereafter devised" / AI training rights |
| **7. Schedule & Cancellation** | `product_ship_at`, `concept_due_at`, `draft_due_at`, `brand_review_sla_days`, `go_live_window`, `deemed_approval_rule` (rarely granted by brands), `kill_fee_schedule` (0-25% / 50% / 100%), `force_majeure`, `postponement_limit` | Missed launch window due to brand review lag; cancellation after shoot with no kill fee |
| **8. Payment, Compliance & Onboarding** | `payment_terms_days` (Net 15/30/45/60/90), `payment_clock_trigger` (delivery / approval / go-live / valid invoice / **client-pays-agency**), `deposit_pct`, `late_fee_pct_monthly`, `po_required`, `tax_form_status` (`W-9`, `W-8BEN`, `EIN_match`), `coi_required_or_waived`, `disclosure_rules` (FTC `#ad`/audio+visual; UK ASA `#ad`; regulated claims), `indemnity_scope` | Net 60 starting "upon agency receipt from brand"; missing PO holds approved invoice; regulated health/financial claim triggers legal hold |

> **W0 compatibility note:** W0's `DealTerms` currently covers `deliverables`, `usage_rights` (basic), `exclusivity` (basic), `payment_terms_days`, and `notes`. **Do not break v1 schemas.** W3 recommends extending `UsageRightsTerms` / `ExclusivityTerms` / `DealTerms` via **optional defaulted fields** in v2 (see [ENGINEERING_HANDOFF.md](ENGINEERING_HANDOFF.md)).

---

## 4. Stakeholder Ecosystem & Authorization Map

Real stalls happen when the person **speaking** in a thread is **not authorized** to commit the fact they are discussing (`S05`, `S31`, `S33`, `S35`).

| Stakeholder | Core Objectives | Authorized to Establish / Commit | **NOT** Authorized to Unilaterally Establish | Typical Stall Contribution |
|---|---|---|---|---|
| **Creator** | Fair pay, brand authenticity, audience trust, creative autonomy, calendar/energy, protecting existing partners & IP | Own creative comfort, availability, personal values/brand-safety veto, final campaign **yes/no** (`S05`), exclusivity disclosure of own deals, platform handle codes | Brand budget, brand legal redlines, agency-wide policy, other creators' terms | Slow reply during travel/shoots; late brand-safety veto; undocumented side deals causing exclusivity clashes |
| **Talent Manager** *(primary ADI user)* | Close healthy deals, protect creator & agency margin/reputation, maximize portfolio yield/time, prevent burnout & legal exposure | Internal triage/prioritization, negotiation drafts, scheduling, fee recommendations within pre-approved mandate, escalation routing | Binding acceptance of terms violating creator consent/hard constraints; unapproved external comms; legal advice | Bottlenecked inbox; forgetting active roster renewals; sending passive nudges instead of solving blockers |
| **Agency Leadership / Legal** *(internal)* | Risk mitigation, margin, TAA/regulatory compliance, reusable vendor terms, key-account retention | Agency-wide hard policies, commission structure, waiver of agency-level rules (NOT creator consent!), template contracts, dispute escalation | Creator personal consent; brand internal budgets | Slow internal sign-off on non-standard liability/AI/indemnity clauses |
| **Brand Partnerships / Marketing Rep** *(most common external sender)* | Hit launch dates, stay in allocated budget, find authentic creators, hit reach/CAC/ROAS KPIs | Campaign brief intent, creative wishes, timeline preferences, **proposed** offers within delegated band | Legal indemnity/usage carve-outs, unallocated budget increases, PO/ERP exceptions, AP payment acceleration | **"Ghosting upward"** — unable to admit legal/finance vetoed the creator; leaves job mid-thread |
| **Brand Creative / Product Team** | Visual/messaging alignment, product accuracy, brand voice | Creative notes, product talking points, concept/draft feedback (within brief) | Extra deliverables for free, changing usage/exclusivity, overriding budget | Late subjective revisions beyond cap; scope creep disguised as "small tweak" |
| **Brand Legal / Compliance** | IP protection, broad reuse rights, FTC/ASA/HFSS/FDA risk shielding, morals protection, liability cap | Final contract language, redline acceptance, regulatory disclosure wording, AI/likeness carve-outs, COI risk waivers | Campaign creative direction, creator availability, marketing budget trade-offs | Boilerplate perpetual/work-for-hire demands; 2–4 week redline queue; regulated claim freezes |
| **Brand Finance / Procurement / AP** | Cost control, audit compliance, ERP integrity, cash-flow optimization (longer Net terms) | Vendor onboarding approval, W-9/W-8BEN verification, PO issuance, approved budget ceiling release, payment run dates | Creative approvals, usage-rights pricing rationale | ERP holds (W-9 mismatch, missing PO, automated COI rule); Q4 budget freeze; Net-60/90 lock |
| **Third-Party Media / Paid-Social / PR Agency** *(intermediary)* | Deliver client KPIs, preserve agency markup, manage multi-creator flighting | Brief relay, campaign logistics, sometimes client-funded PO relay | Ultimate client legal concessions or client payment timing (when pay-when-paid!) | Game of telephone; hidden markups; pay-when-paid delays (`S10`, `S19`, `S29`) |
| **ADI System** *(AI teammate)* | Surface truth, flag risks, save manager time, preserve evidence & human authority | Objective timestamp/inactivity observations, schema validation, deterministic policy check outcomes, ranked *recommendations* | **Zero external authority**: cannot accept terms, send comms, grant waivers, or override creator/legal authority (`D5`, `S53`) | Over-confident hallucinated diagnosis if guardrails fail |

> **W0 contract gap (`[PROPOSED]`):** `PartyRole` currently has only 4 values (`creator`, `brand`, `manager`, `system`). Distinguishing *which* brand sub-role (`brand_marketing`, `brand_legal`, `brand_finance_procurement`, `brand_creative`, `third_party_agency`) and `agency_leadership` sent/owns a claim or dependency is **essential** for escalation routing and evidence authority. Preserve `PartyRole` for backwards compatibility and add an optional `actor_subrole` / `owner_subrole` field (or encode in `Event.metadata` / `Contact.role` for v1).

---

## 5. Dependency Catalog

Every stalled deal has **one or more open or blocked dependencies**. Mapping these directly to W0's `DependencyKind` highlights exact coverage:

| Dependency | Typical Owner (Sub-role) | Blocking Effect | W0 `DependencyKind` |
|---|---|---|---|
| Usage rights & duration/territory confirmation | `brand_legal` + `creator` | Blocks contract execution & paid flight | `usage_rights` |
| Whitelisting / Spark Ad permission & access scope | `creator` + `brand_marketing` | Blocks paid amplification launch | `usage_rights` *(note sub-type)* |
| Exclusivity conflict check (active/pending roster deals) | `manager` + `creator` | Blocks signing (hard breach risk!) | `contract_review` *(recommend `exclusivity_check`)* |
| Contract redline / indemnity / AI-likeness / morals review | `brand_legal` + `agency_legal` | Blocks signature | `legal_review` / `contract_review` |
| Budget / incremental fee approval | `brand_finance` / exec sponsor | Blocks counteroffer acceptance | `budget_approval` |
| Creator explicit campaign approval & availability check | `creator` | Blocks committing dates/terms | `scheduling` *(recommend `creator_approval`)* |
| Brief / deliverable / revision-cap clarity | `brand_marketing` / `brand_creative` | Blocks accurate quoting & production | `other` *(recommend `brief_scope`)* |
| Vendor onboarding (W-9/W-8BEN, PO, COI waiver) | `brand_finance_procurement` + `manager` | Blocks signature or payment release | `payment` *(recommend `vendor_onboarding`)* |
| Product shipment / sample / tracking / promo code | `brand_marketing` | Blocks content production | `content_delivery` *(recommend `asset_logistics`)* |
| Creative concept / draft / caption approval | `brand_creative` + `brand_legal` | Blocks publication | `creative_approval` |
| Regulatory / disclosure compliance review (FTC/ASA) | `brand_legal` + `manager` | Blocks publication or triggers emergency fix | `legal_review` |
| Invoice submission, PO match & payment disbursement | `manager` + `brand_finance` (AP) | Blocks deal closure & cash flow | `payment` |
| **Missing external answer / uncontacted decision-maker** | Specific owner | Blocks diagnosis / state certainty | `other` *(recommend `information`)* |
