# W3 Blocker Taxonomy — Root Causes, Symptoms & Causal Chains

**Workstream:** W3 | **Track:** 3 — Rescue the stalled deal | **Date:** 2026-12-18
**Contract cross-reference:** W0 `backend/app/domain/intelligence.py` (`BlockerCode`, `DiagnosisStatus`, `BlockerHypothesis`)

> **Golden rule of Track 3 diagnosis (`[PROPOSED]`, grounded in `S33`, `S34`, `S09`):**
> **Never confuse an observed silence or delay with its root cause.** A 72-hour inactivity watchdog (`communication_silence`) is an *observable symptom*. Treating it as the diagnosis yields generic `"Just checking in!"` nudges that annoy brands, fail to clear legal/budget/rights hurdles, and waste manager credibility.

---

## 1. Causal Role Dimension (Orthogonal to Blocker Category)

Every hypothesized factor in a diagnosis MUST carry a **causal role** — separating *why* a deal is stuck from *what* you can see on the surface (`[PROPOSED]`):

| Causal Role | Definition | Example | Should Directly Drive Primary Intervention? |
|---|---|---|---|
| **`ROOT_CAUSE`** | Underlying obstacle whose resolution is necessary to resume progress | Brand insists on perpetual paid-media usage at \$0 extra fee; creator refuses | **YES** — primary target |
| **`INTERACTING_ROOT`** | Co-equal root cause that must *also* be resolved (solving only one leaves the deal stalled!) | Uncompensated perpetual usage **AND** 90-day exclusivity blocking an active renewal | **YES** — bundle or sequence actions |
| **`SECONDARY_CONSEQUENCE`** | Downstream stall created *by* an unresolved root cause | Draft deadline slips because contract redline isn't signed | **Only after / alongside root** (e.g., reset date once root resolves) |
| **`SYMPTOM`** | Observable surface signal without explanatory power by itself | 3 days no brand reply; unanswered email; "deal marked stalled by watchdog" | **NO** — triggers investigation, never prescribes nudge alone |
| **`CONTRIBUTING_FACTOR`** | Amplifies friction or slows recovery without being sufficient to block alone | Junior rep lacks authority; Q4 inbox congestion; vague initial brief | **Modify tactic** (e.g., cc decision-maker, shorten ask) |
| **`UNKNOWN_INSUFFICIENT_EVIDENCE`** | Missing facts prevent identifying any root cause above confidence floor | Brand sent "Let's pause for a bit, will circle back" with no reason | **YES → ABSTAIN** & recommend targeted discovery |
| **`TERMINAL_NON_STALL`** | Deal is *not* rescue-worthy (or not actually stalled!) | Explicit polite rejection; healthy wait inside agreed 5-day legal SLA | **NO rescue nudge** — close lost or `wait_for_trigger` |

```mermaid
flowchart TD
    RC1["ROOT_CAUSE: Uncompensated perpetual usage"] --> SC1["SECONDARY: Legal cannot execute SOW"]
    RC2["INTERACTING_ROOT: 90d exclusivity vs. active renewal"] --> SC1
    CF1["CONTRIBUTING: Rep lacks legal authority"] --> SYM["SYMPTOM: 72h+ brand silence"]
    SC1 --> SYM
    SYM --> BAD["Naive AI Diagnosis: 'Ghosting' -> Generic nudge"]
    RC1 & RC2 --> GOOD["ADI Diagnosis: Unbundle usage + cap exclusivity / escalate"]
```

---

## 2. Comprehensive Blocker Catalog & W0 `BlockerCode` Mapping

W0 defines **10 flat `BlockerCode` values**. Below is the full 20-category operational taxonomy organized into 6 clusters, explicitly showing **(a)** exact mapping to W0 v1 `BlockerCode` (no breaking changes needed to start!) and **(b)** recommended optional `sub_code` extensions for v2.

### Cluster A — Commercial & Contractual Terms (High frequency; IAB: 61% usage, 48% exclusivity `S09`)

| # | Sub-code (`[PROPOSED]`) | Typical Causal Role | Definition | Diagnostic Signals | W0 v1 `BlockerCode` | Common False-Positive Trap |
|---|---|---|---|---|---|---|
| A1 | `terms_usage_rights_scope` | Root / Interacting | Disagreement over duration (e.g., perpetual vs. 90d), paid media, channels, raw footage, territory, or unpriced usage add-on | "perpetual", "buyout", "all media", "raw files", `usage_rights.compensation_cents == 0` | `terms_usage_rights` | Mislabeling as `budget_mismatch` when brand *would* pay once unbundled, or `communication_silence` |
| A2 | `terms_whitelisting_access` | Root / Interacting | Disagreement over Spark Ads / Partnership Ads / dark posting, account-level vs. content-level access, ad-spend cap, or unapproved edits | "whitelisting", "Spark code", "Business Manager", "dark post", "Partnership Ad" | `terms_usage_rights` *(split recommended)* | Treating as generic usage rights — account-level access carries major reputational/security risk! |
| A3 | `terms_exclusivity_conflict` | Root / Interacting | Proposed exclusivity overlaps an **active or pending** creator deal, OR duration/category breadth is unacceptable | "exclusivity", "non-compete", "category lock", cross-deal overlap with roster | `terms_exclusivity` | Ignoring an active renewal buried in creator notes/roster; only checking the current thread |
| A4 | `terms_compensation_structure` | Root | Rate gap, gross-vs-net confusion (agency fee), flat vs. affiliate/gifting, missing deposit, or unrealistic performance guarantee | Rate floor breach, "commission-only", "gifted collab", "gross incl. 20%?" | `terms_compensation` | Confusing **willingness/structure** mismatch (`terms_compensation`) with **hard budget cap** (`budget_mismatch`) |
| A5 | `budget_ceiling_mismatch` | Root | Brand states hard budget ceiling below creator floor + required rights (no ZOPA under current scope!) | "max budget is \$X", "no extra funds", "capped by Q4 pool" | `budget_mismatch` | Pushing counteroffer above ceiling without reducing scope/rights (zero-ZOPA dead end) |
| A6 | `deliverables_scope_disagreement` | Root / Secondary | Disagreement over deliverable count, format, revisions cap, rigid word-for-word script, reshoot liability, or post-agreement **scope creep** | "unlimited revisions", "3 extra cutdowns", "must read verbatim", "include YouTube too" | `terms_compensation` or `missing_information` *(add `deliverables_scope`)* | Treating late scope creep as a minor creative note |
| A7 | `contract_legal_boilerplate` | Root | Non-commercial legal deadlock: work-for-hire ownership, one-sided indemnity, morals clause asymmetry, **AI/likeness training rights**, governing law | "redline", "work-for-hire", "indemnify", "AI/synthetic", "morals clause", "in perpetuity in any media" | `contract_legal` | Confusing commercial pricing objections with legal risk clauses that require counsel, not a rate discount |
| A8 | `compliance_regulatory_hold` | Root / Interacting | FTC 16 CFR Part 255 / UK ASA `#ad` / HFSS / regulated health or finance claims block approval or require post remediation | "no #ad", "hide below fold", "health claim", "FDA/FTC/ASA", "guaranteed results" | `contract_legal` *(add `compliance_disclosure`)* | Letting a brand pressure creator to drop `#ad` or soften disclosure (illegal, **hard block!**) |

### Cluster B — Internal & Organizational Dependencies

| # | Sub-code (`[PROPOSED]`) | Typical Causal Role | Definition | Diagnostic Signals | W0 v1 `BlockerCode` | Common False-Positive Trap |
|---|---|---|---|---|---|---|
| B1 | `brand_internal_approval` | Root | Brand rep lacks authority; waiting on CMO, brand legal, finance, or client approval ("ghosting upward") | "running by legal", "checking with leadership", "need client sign-off" | `internal_approval` | Repeatedly nudging the junior rep instead of equipping them with an exec-ready summary or escalation path |
| B2 | `procurement_vendor_onboarding` | Root / Secondary | ERP/AP friction post-"yes": **W-9/W-8BEN entity mismatch**, missing **PO number**, automated **COI demand**, vendor backlog | "W-9", "EIN", "PO#", "certificate of insurance", "vendor portal", "ERP" | `payment_issue` or `internal_approval` *(add `procurement_onboarding`)* | Treating as "brand refusing to pay" or "payment overdue" when paperwork caused the halt |
| B3 | `creator_approval_or_fit_pause` | Root | Creator hasn't approved campaign, expresses authenticity/values hesitation, or internal manager hasn't obtained creator sign-off | "waiting to hear from Maya", "not sure it fits my feed", no creator `yes` | `internal_approval` *(note owner = `creator`!)* | Assuming brand is the bottleneck when the ball is actually on the creator's side |
| B4 | `payment_delay_or_dispute` | Root | Overdue Net-30/60/90 invoice, ambiguous clock trigger, pay-when-paid delay, wrong amount, or unbilled usage-overage dispute | "Net 60", "invoice overdue", "still waiting on client payment", "amount mismatch" | `payment_issue` | Calling a *future* Net-30 agreement overdue before trigger milestone occurred |

### Cluster C — Information, State & Conflict Failures

| # | Sub-code (`[PROPOSED]`) | Typical Causal Role | Definition | Diagnostic Signals | W0 v1 `BlockerCode` | Common False-Positive Trap |
|---|---|---|---|---|---|---|
| C1 | `missing_required_info` | Root / Secondary | Key deal parameter unanswered (budget, go-live date, usage scope, territory, shipping address, PO, deliverable specs) | Open direct question unanswered; blank required fields | `missing_information` | Fabricating an assumed term (e.g., assuming organic-only = paid allowed) |
| C2 | `conflicting_information` | Root | Two credible sources disagree on a material fact with no authoritative resolution (e.g., email says 30d usage, contract PDF says 365d; brand says Net 30, AP says Net 60) | `DealState.conflicts` non-empty & `resolution is None` | `missing_information` or `contract_legal` *(add `conflicting_information`)* | Silently picking the newest message or brand email and erasing the discrepancy |
| C3 | `contact_turnover_or_handoff` | Root / Contributing | Brand champion left role, went OOO, changed agency, or thread forked across emails/DMs leaving no clear owner | Bounce/auto-reply, "no longer with", "looping in", silent thread switch | `communication_silence` or `internal_approval` *(add `stakeholder_change`)* | Pinging the departed contact 4 times |

### Cluster D — Timing, Logistics & External Reality

| # | Sub-code (`[PROPOSED]`) | Typical Causal Role | Definition | Diagnostic Signals | W0 v1 `BlockerCode` | Common False-Positive Trap |
|---|---|---|---|---|---|---|
| D1 | `scheduling_deadline_conflict` | Root / Secondary | Launch window, filming date, draft review SLA, or creator travel/capacity conflict makes schedule infeasible | Past due date, travel overlap, "launch moved up 2 weeks", turnaround < production min | `scheduling_deadline` | Offering a rushed turnaround creator cannot execute without checking capacity |
| D2 | `production_asset_dependency` | Root / Secondary | Creator blocked awaiting shipped product, promo code, login/brief, or brand-provided assets | "haven't received package", "tracking delayed", "missing landing link" | `scheduling_deadline` or `missing_information` | Blaming creator for missed draft deadline when sample never arrived |
| D3 | `changed_business_conditions` | Root | External pivot outside deal negotiation: brand budget freeze, product recall, campaign cancellation, rebrand, competitor acquisition | "Q4 freeze", "launch postponed to Q2", "pausing creator spend", "acquired by" | `budget_mismatch` or `internal_approval` *(add `changed_conditions`)* | Treating a structural freeze like a minor pricing haggle (pushing hard damages relationship!) |

### Cluster E — Relationship & Behavioral States

| # | Sub-code (`[PROPOSED]`) | Typical Causal Role | Definition | Diagnostic Signals | W0 v1 `BlockerCode` | Common False-Positive Trap |
|---|---|---|---|---|---|---|
| E1 | `relationship_trust_or_brand_safety` | Root | Past late payment reputation, rude tone, creator discovers negative product reviews/controversy, or fear of unapproved dark posts | "saw bad reviews", "they paid us late last time", "don't trust their ads" | `contract_legal` or `terms_usage_rights` *(add `relationship_concern`)* | Trying to "price past" a core brand-safety or trust issue with a small bonus |
| E2 | `implicit_disengagement` | Symptom *(or late Root only after substantive causes ruled out!)* | Unexplained drop-off after multiple substantive touchpoints with no stated objection (e.g., brand benchmarking/ghosting, creator took better deal) | ≥2 targeted value-add follow-ups unanswered over policy window **AND** zero open substantive/legal/conflict blockers | `communication_silence` | **The #1 Track 3 mistake:** calling silence a root cause *on day 3* before checking open terms, approvals, or authority! |
| E3 | `explicit_rejection` | Terminal (`TERMINAL_NON_STALL`) | Clear written refusal/pass ("We're going a different direction", "Creator passed") | Direct decline language with no conditional reopen | *(MISSING in W0! Add `explicit_rejection`)* | Recommending follow-ups/counters after a clear "no" (high relationship risk!) |

### Cluster F — Special Non-Blocker / Meta Classifications

| # | Sub-code (`[PROPOSED]`) | Causal Role | Meaning | Required System Behavior |
|---|---|---|---|---|
| F1 | `insufficient_evidence` | `UNKNOWN_INSUFFICIENT_EVIDENCE` | Evidence does not clear confidence floor (e.g., sparse/ambiguous/corrupted thread) | Set `DiagnosisStatus.INSUFFICIENT_EVIDENCE`, `primary_code = None`, recommend targeted discovery |
| F2 | `healthy_wait` | `TERMINAL_NON_STALL` | Inside agreed SLA / explicit future callback date ("Legal reviews take 7 business days; sent 2 days ago") | Do **not** flag as stalled blocker; recommend `wait_for_trigger` |

---

## 3. Interacting Multi-Blocker Patterns (Why Single-Label Diagnosis Fails)

Real stalled deals frequently involve **2–3 interacting blockers**. Treating only one causes false recovery:

1. **The "Solara" Triple-Stack (Rights + Exclusivity + Symptom Silence):** Perpetual paid usage + 90-day exclusivity overlapping active renewal + 72h silence. *Trap:* offering a \$500 usage bump fails because exclusivity is still blocked!
2. **Budget Ceiling × Perpetual Buyout:** Brand cannot raise cash above \$4,200 AND legal demands perpetual usage. *Trap:* countering at \$6,300 hits hard ceiling; **viable rescue** requires *scope/term reduction* (e.g., 90d usage or 1 Reel + paid usage) OR clean decline.
3. **Contact Turnover × Redline Drift:** Old marketing rep verbally promised Net 30 and 60d usage; departed; new legal contact sends boilerplate Net 60 + perpetual. *Result:* `contact_turnover` + `conflicting_information` + `terms_usage_rights`.
4. **Compliance × Revision Creep:** Brand asks creator to remove `#ad` and reshoot with unapproved health claim, refusing extra pay. *Result:* `compliance_regulatory_hold` (hard block!) + `deliverables_scope_disagreement`.
5. **Post-Yes Procurement Stall × Launch Slip:** Deal verbally agreed; W-9 has personal name vs. LLC EIN on contract; missing PO stalls AP; launch date arrives in 4 days. *Result:* `procurement_vendor_onboarding` (root) → `scheduling_deadline_conflict` (secondary consequence!).
6. **Creator-Side Burnout × Unanswered Brand:** Brand thinks they're being ghosted; actually creator is traveling + unsure about a brand-safety rumor. *Result:* `creator_approval_or_fit_pause` + `relationship_trust_or_brand_safety` (root) → `communication_silence` (symptom facing brand).
7. **Post-Campaign Usage Overage × Payment Dispute:** Brand kept running Spark Ads 45 days past expiry while disputing the final invoice trigger. *Result:* `terms_whitelisting_access` + `payment_delay_or_dispute`.

---

## 4. Taxonomy Quality Audit (Gaps & Redundancy Check)

- **Overlap check — `terms_compensation` vs. `budget_mismatch`:** Distinguish cleanly!
  - `budget_mismatch`: *Brand lacks money* (fixed ceiling < required floor/scope → shrink scope, add affiliate/rev-share, or walk).
  - `terms_compensation`: *Money exists or ceiling unknown*, but structure/allocation/fee valuation is contested (e.g., gross vs. net, deposit, bonus, unpriced add-ons).
- **Overlap check — `communication_silence` vs. `missing_information` vs. `internal_approval`:**
  - If an open *question* was asked → `missing_information`.
  - If the counterparty explicitly *paused for internal sign-off* → `internal_approval`.
  - Use `communication_silence` **only** as `causal_role = SYMPTOM` (or `implicit_disengagement` once all substantive blockers are ruled out).
- **Overlap check — `contract_legal` vs. `terms_usage_rights` / `terms_exclusivity`:**
  - Commercial business parameters (duration, fee, category, channels) → `terms_usage_rights` / `terms_exclusivity`.
  - Legal risk allocation (indemnity, work-for-hire, AI training, governing law, FTC/ASA wording, morals clause) → `contract_legal`.
- **Critical missing enum values in W0 v1:**
  1. `explicit_rejection` (prevents chasing a dead deal!)
  2. `changed_business_conditions` (prevents nagging into a budget freeze!)
  3. `procurement_vendor_onboarding` (captures real post-yes W-9/PO/COI stalls!)
  4. `deliverables_scope` (captures revision creep & rigid brief disputes!)
  5. `conflicting_information` (first-class contradiction stall!)
  6. `healthy_wait` (or keep outside `BlockerCode` via `DiagnosisStatus.NO_ACTIVE_BLOCKER`!)
- **Minimum backward-compatible W0 v2 addition:** Add `causal_role` (`root_cause | interacting_root | secondary_consequence | symptom | contributing_factor`) + `sub_code: str | None` on `BlockerHypothesis`, plus `DiagnosisStatus.NO_BLOCKER_WAIT` (or `DEAL_TERMINAL`) so healthy waits and explicit rejections never masquerade as active blockers.
