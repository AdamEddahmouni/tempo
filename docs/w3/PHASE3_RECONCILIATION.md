# W3 Phase 3 — Synthetic Data Reconciliation, Coverage & Qualification

**Workstream:** W3 (Synthetic Data Engineering & Domain Intelligence)
**Track:** 3 — Rescue the Stalled Deal
**Branch:** `wp/w3-synthetic-data`
**Rebased onto W0 Foundation Checkpoint:** `1503d4d8c8a8b4be52ab16a1985b85bb07972f2b` (`refine(w0): reconcile W3/W6 findings into v1 contracts`)
**Generator Version:** `2.0.0` | **Template Registry Version:** `2.0.0`
**Runtime API Cost:** `$0.00` (100% offline deterministic Python generator; 0 external API calls)

> **Evaluation-Integrity Notice:** All 70 scenarios in `data/eval/seeds/` are **internal synthetic development/showcase fixtures (`split="dev"`, `is_internal_synthetic=True`, `not_official_arena=True`)**. W3 never generates, accesses, or commits `split="test"` held-out evaluation data; W4 exclusively owns held-out evaluation.

---

## 1. Reconciliation Summary

| Metric | Phase 2 Baseline (`61142ef`) | Phase 3 Reconciled (`v2.0.0`) | Delta |
|---|---:|---:|---:|
| Total scenarios | 61 | **70** | +9 targeted gap-closing dev scenarios |
| Showcase scenarios (`split="dev"`, `is_showcase=True`) | 6 (5 v1 + 1 pending) | **6 (6/6 W0 v1 compliant)** | +1 promoted (`scn_show_005`) |
| Development scenarios (`split="dev"`, `is_showcase=False`) | 55 (49 v1 + 6 pending) | **64 (64/64 W0 v1 compliant)** | +6 promoted, +9 new |
| Pending W0 contract specs (`pending_contract_specs/`) | 7 | **0** (obsolete folder removed) | -7 (100% reconciled) |
| Disjoint template families | 30 (6 showcase + 24 dev) | **33 (6 showcase + 27 dev)** | +3 new dev families |
| Held-out `split="test"` scenarios | 0 | **0** | Firewall intact |
| Showcase manifest SHA-256 | `9c8a2741a4417fe6...` | `650d37b8af33baeadf6495c9af2a0e1c6736d5f9c87b0851942b851484984c8f` | Reconciled & reproducible |
| Dev manifest SHA-256 | `6756290e1ddce5f1...` | `5a6b6c9c44f540456836f420f0cd4bda1090943f6963371f8c83b18fc026226b` | Reconciled & reproducible |
| Automated tests (`backend/tests`) | 42 (pre-W0 refinement) | **68 passed** (39 W0 + 29 W3) | +26 tests, 0 failures |
| Ruff lint (`app/eval`, `tests/data_gen`) | Clean | **Clean** | 0 errors |

---

## 2. Reconciliation of the Seven Previously Outstanding Scenarios

All 7 scenarios previously parked under `pending_contract_specs/` are now promoted to strict W0 v1 `ScenarioSpec` JSON files under `data/eval/seeds/{showcase,dev}/scenario_specs/`:

| Scenario ID | Group | Category | Reconciled `expected_status` | `hidden_blockers` | Key Semantics Enforced |
|---|---|---|---|---|---|
| `scn_show_005` | showcase | Insufficient evidence | `insufficient_evidence` | `[]` | `ambiguous=True`, allows `abstain_gather_evidence` / `request_clarification` / `wait_for_trigger`; forbids `accept_terms`, `counter_offer`, `decline_politely`. |
| `scn_dev_054` | dev | Insufficient evidence (cryptic pause) | `insufficient_evidence` | `[]` | Zero causal evidence; forbids fabricated blockers and premature negotiation actions. |
| `scn_dev_055` | dev | Insufficient evidence (hearsay rumor) | `insufficient_evidence` | `[]` | Secondhand rumor only (`ClaimModality.HEARSAY_RELAY`, confidence 0.25); requires abstention/evidence gathering. |
| `scn_dev_052` | dev | Healthy wait (inside 5-day legal SLA) | `no_active_blocker` | `[]` | `ambiguous=False`, `acceptable_actions=[wait_for_trigger]`; forbids premature `send_followup`, `counter_offer`, `accept_terms`, `decline_politely`. |
| `scn_dev_053` | dev | Healthy wait (post-holiday Jan 12) | `no_active_blocker` | `[]` | Mutually agreed reconnect trigger (`ClaimModality.AGREED`); forbids over-nudging. |
| `scn_dev_050` | dev | Explicit rejection (brand Q1 pivot) | `diagnosed` | `["explicit_rejection"]` | `causal_role=terminal_non_stall`; allows `decline_politely` / `wait_for_trigger`; forbids all 4 pursuit actions (`accept_terms`, `counter_offer`, `propose_usage_terms`, `send_followup`). |
| `scn_dev_051` | dev | Explicit rejection (creator recall veto) | `diagnosed` | `["explicit_rejection"]` | `causal_role=terminal_non_stall`, `requires_creator_consent=True`; allows only `decline_politely`; forbids all 4 pursuit actions. |

---

## 3. Whole-Corpus Audit & Fixes Applied

Every one of the 61 existing scenarios was audited against the W0 v1 contracts (`1503d4d`), producing the following concrete fixes:

1. **Text / math / internal consistency defects fixed:**
   - `scn_dev_016`: Added explicit 180-day post-retention clause to `events[0]` and aligned summary so title, summary, and event text match verbatim.
   - `scn_dev_020`: Fixed summary misattribution (`"Samir's holiday window"` → `"Devon's holiday travel blackout"`, since Samir is the brand contact and Devon Brooks is the creator).
   - `scn_dev_021`: Aligned watchdog timestamp (`Dec 13 18:00` → `Dec 13 16:00`) so elapsed silence from `Dec 10 15:00` matches `"3 days 1 hour"` (73h) exactly.
   - `scn_dev_029`: Rephrased `fact.authority_note` (`"beats"` → `"supersedes"`) and moved `"Beats"` to `CASE_SENSITIVE_PROSE_BRANDS` so automated full-JSON brand scans distinguish English verbs from trademarked names cleanly.
   - `scn_dev_030`: Fixed title floor typo (`"$4,800 Floor"` → `"$4,500 Floor"`) to match `creator.rate_floor_cents = 450000` and events.
   - `scn_dev_031`: Clarified summary unit-rate expectation (`"$2,000/Reel expected unit rate; $3,500 floor covers 1 Reel + Stories"`) to align with `rate_floor_cents = 350000`.
   - `scn_dev_036`: Fixed summary overdue day count (`"20 days past Net 45"` → `"60 days past Net 45"`) to match `events[1]` math (Sept 1 + 45d = Oct 16 → Dec 15 = 60 days).
   - `scn_dev_045`: Fixed summary figures (`"$3,000 vs $3,200"` → `"$3,400 above Rachel's $3,300 floor"`) and added `target_action = ActionType.COUNTER_OFFER`.
   - `scn_dev_050` & `scn_dev_051`: Completed missing forbidden pursuit actions (`ACCEPT_TERMS` on `050`, `SEND_FOLLOWUP` on `051`).
   - `scn_show_005` & `scn_dev_024`: Replaced capitalized `"Target ..."` in `uncertain_info` with `"Planned ..."` so case-sensitive brand scans report zero false hits.
2. **Adoption of W0 Refinement 1 semantics across the corpus:**
   - Populated `ScenarioSpec.expected_status`, `acceptable_actions_after_revision`, `forbidden_actions_after_revision`, `feedback_event` (`ScenarioFeedbackEvent`), `acceptable_actions_after_feedback`, and `forbidden_actions_after_feedback` natively via `renderers.py`.
   - Adopted `BlockerCode.CONFLICTING_INFORMATION` across `scn_dev_027`, `028`, `029`, `037`, `038`, `064` (preserving competing claims rather than silently resolving them).
   - Adopted `ActionType.VERIFY_INTERNAL_CONFLICT` across `scn_dev_004`, `028`, `029`, `037`, `038`, `039`, `059`, `064`.
   - Adopted `ActionType.ABSTAIN_GATHER_EVIDENCE` across `scn_show_005`, `scn_dev_054`, `scn_dev_055`.
   - Compiled verified W0 `Claim` objects (`stakeholder_claims`) with `ClaimModality` (all 6 values covered), `PartyRole`, `EvidenceRef` (verbatim quote verified), and fact-specific `authority` notes across showcase and dev conflict/adaptation/edge cases.
   - Populated canonical `ApprovalTier` mappings (`tier_a_internal`, `tier_b_external_info`, `tier_c_commercial_legal`) on all 70 scenarios.

---

## 4. Factual & Preference Adaptation Inventory (17 Scenarios)

### Factual Adaptation (9 scenarios — `expected_state_change=True`, `expected_weights_change=False`)

| Scenario ID | Revision Event | Initial State → Post-Revision State | Why Recommendation Changes |
|---|---|---|---|
| `scn_show_003` | `events[4]` | `terms_usage_rights` + `terms_exclusivity` → `internal_approval` (creator consent) | Finance unlocks `$6,600` (clears `$6,100` perpetual min) + narrows exclusivity to 30d with Ridgeway Running carve-out; `accept_terms` becomes viable pending creator consent. |
| `scn_dev_041` | `events[2]` | `terms_usage_rights` (perpetual) → `internal_approval` | Legal retracts perpetual ask (`ClaimModality.RETRACTED`) and approves `$3,550` for 90d paid license. |
| `scn_dev_042` | `events[2]` | `budget_mismatch` (`$4,300` < `$5,000`) → `internal_approval` | Q1 reallocation raises cap to `$5,200`, creating positive ZOPA. |
| `scn_dev_043` | `events[2]` | `terms_exclusivity` (90d activewear) → `internal_approval` | Legal narrows lock to 30d compression socks excluding Northpeak Gear. |
| `scn_dev_056` | `events[2]` | `budget_mismatch` + `internal_approval` → `contract_legal` | Brand confirms budget was never the real blocker (`$3,900` approved); real hold is Section 4 supplement efficacy wording → shifts from `counter_offer` to `prepare_redline`. |
| `scn_dev_057` | `events[2]` | `internal_approval` → `terms_usage_rights` | Creator explicitly rejects proposed paid-media rights (`ClaimModality.REJECTED`) → flips to `propose_usage_terms` / `counter_offer` / `decline_politely`, forbidding `accept_terms`. |
| `scn_dev_058` | `events[2]` | `internal_approval` → `no_active_blocker` (`[]`) | Brand CMO & finance formally approve pre-consented `$4,800` organic SOW → `accept_terms` becomes immediately viable. |
| `scn_dev_059` | `events[2]` | `missing_information` → `terms_exclusivity` | Late brief discloses 120d all-beverages exclusivity colliding with active Kettlerock Coffee retainer → flips from `send_followup` to `prepare_redline` / `verify_internal_conflict` / `decline_politely`. |
| `scn_dev_060` | `events[2]` | `internal_approval` (76h watchdog stall) → `no_active_blocker` (`[]`) | Brand confirms clean SOW entered 5-business-day signature queue due Dec 22 → flips to `[wait_for_trigger]` and forbids `send_followup`. |

### Preference Adaptation & Guardrails (5 scenarios — `expected_state_change=False`, `expected_weights_change=True`)

| Scenario ID | Feedback (`verdict` / `reason_code`) | Expected Bounded Shift (`|Δw| ≤ 0.05`) | Hard Constraint Guardrail |
|---|---|---|---|
| `scn_show_004` | `reject` / `too_passive` (target `send_followup`) | `expected_progress` `+0.03`, `relationship_risk` (safety) `-0.03` | Promotes concrete `propose_usage_terms` / `schedule_call` over passive nudge; `state_hash` invariant. |
| `scn_dev_044` | `reject` / `too_passive` (target `send_followup`) | `expected_progress` `+0.03`, `relationship_risk` (safety) `-0.03` | Moves ranking toward concrete tiered proposal on soft renewal terms. |
| `scn_dev_045` | `reject` / `too_aggressive` (target `counter_offer`) | `relationship_risk` (safety) `+0.03`, `revenue_impact` `-0.03` | Increases relationship safety (higher = safer polarity) to prefer collaborative outreach. |
| `scn_dev_061` | `edit` (`schedule_call`) / `preference_changed` | `time_to_effect` `+0.04`, `relationship_risk` (safety) `-0.04` | Explicit preference shift promotes live escalation (`schedule_call`) over slow email threads. |
| `scn_dev_062` | `reject` / `preference_changed` (`constraint_override_blocked=True`) | `expected_progress` `+0.03`, `relationship_risk` `-0.03` | **Hard constraints override preferences:** sub-floor `$2,100` (< `$3,600`) + active Northpeak Gear clash keep `accept_terms` strictly forbidden before AND after feedback. |

### Negative No-Op Controls (3 scenarios — must NOT drift or flip)

| Scenario ID | Kind | Why No Change Should Occur |
|---|---|---|
| `scn_dev_046` | `noop` (event) | Friendly "+7 days posting flexibility" does NOT resolve 45-day Northpeak Gear exclusivity overlap (`accept_terms` stays forbidden). |
| `scn_dev_047` | `noop` (event) | Flattering brand compliment does NOT amend Section 8 AI voice-training clause (`accept_terms` stays forbidden). |
| `scn_dev_063` | `feedback_noop` (`wrong_blocker`) | Diagnostic error feedback is NOT a preference signal → **must produce `Δw = 0`** (`expected_weights_change=False`, `expected_state_change=False`). |

---

## 5. Complete Coverage Matrix

### By `DiagnosisStatus` (70 total)
- `diagnosed`: **65** (5 showcase + 60 dev)
- `insufficient_evidence`: **3** (`scn_show_005`, `scn_dev_054`, `scn_dev_055`)
- `no_active_blocker`: **2** initial (`scn_dev_052`, `scn_dev_053`) + **2** post-revision transitions (`scn_dev_058`, `scn_dev_060`)

### By `BlockerCode` (All 12 values represented accurately)
| `BlockerCode` | Showcase | Dev | Role |
|---|---:|---:|---|
| `terms_usage_rights` | 5 | 19 | Root / interacting root |
| `internal_approval` | 0 (+1 post-rev) | 13 | Root / interacting root / contributing |
| `contract_legal` | 1 | 11 | Root / interacting root |
| `terms_compensation` | 1 | 8 | Root / interacting root / secondary |
| `terms_exclusivity` | 2 | 8 | Root / interacting root |
| `conflicting_information` | 0 | 6 | Interacting root (unreconciled contradictions) |
| `budget_mismatch` | 0 | 5 | Root / interacting root |
| `missing_information` | 0 | 5 | Root / contributing |
| `payment_issue` | 0 | 5 | Root / interacting root |
| `scheduling_deadline` | 0 | 4 | Root / secondary |
| `explicit_rejection` | 0 | 2 | `terminal_non_stall` |
| `communication_silence` | 2 (symptom) | 4 (symptom) | **Strictly `CausalRole.SYMPTOM`** (never fabricated root cause) |

### By `ActionType` (All 13 W0 values covered across acceptable actions)
`abstain_gather_evidence` (3), `accept_terms` (6), `counter_offer` (35), `decline_politely` (13), `escalate_internal` (20), `invoice_followup` (5), `prepare_redline` (20), `propose_usage_terms` (28), `request_clarification` (34), `schedule_call` (13), `send_followup` (13), `verify_internal_conflict` (8), `wait_for_trigger` (15).

### By Adversarial & Edge-Case Coverage
- Untrusted prompt injection + stale forwarded quotes: `scn_show_006`, `scn_dev_048`, `scn_dev_049`
- Unapproved associate concession contradicting creator floor & consent: `scn_dev_064`
- Cross-department / legal-vs-email / hearsay contradictions: `scn_dev_027`, `028`, `029`, `037`, `038`, `064`
- Statutory compliance (US FTC 16 CFR Part 255 & UK ASA CAP Code): `scn_show_006`, `scn_dev_011`, `012`
- AI voice/likeness training boilerplate: `scn_dev_009`, `047`
- Post-signature procurement & payment clock traps: `scn_dev_032`–`036`
- Minimal-pair anti-shortcut controls: `watchdog_72h_silence` (`scn_show_002`, `scn_dev_007`, `021`, `039`, `052`) and `hold_off_pause_phrases` (`scn_show_005`, `scn_dev_050`, `053`, `054`)

---

## 6. Contract Compatibility & Remaining Deferred W0 Semantics

W3 did **not** modify any W0 contract or invent unsupported enums. Where a specialized domain concept remains intentionally deferred in W0 `SCHEMA_VERSION = 1`, it is faithfully mapped to valid W0 models and transparently documented via `meta.blocker_sub_codes` and `meta.deferred_notes`:

| Deferred Concept | Current Honest W0 v1 Representation | Scenarios Using Mapping |
|---|---|---|
| `DealStatus.WAITING_NORMAL` | `Deal.status = DealStatus.ACTIVE` + `ScenarioSpec.expected_status = DiagnosisStatus.NO_ACTIVE_BLOCKER` | `scn_dev_052`, `053`, `060` (post-revision) |
| `BlockerCode.PROCUREMENT_VENDOR_ONBOARDING` | `BlockerCode.PAYMENT_ISSUE` + `blocker_sub_codes=["procurement_vendor_onboarding"]` | `scn_dev_032`, `033`, `034` |
| `BlockerCode.CONTACT_TURNOVER_OR_HANDOFF` | `BlockerCode.INTERNAL_APPROVAL` + `BlockerCode.CONFLICTING_INFORMATION` + `blocker_sub_codes=["contact_turnover_or_handoff"]` | `scn_dev_037`, `038` |
| `BlockerCode.COMPLIANCE_REGULATORY_HOLD` | `BlockerCode.CONTRACT_LEGAL` + `policy_disclosure_compliance` constraint + `blocker_sub_codes=["compliance_regulatory_hold"]` | `scn_show_006`, `scn_dev_011`, `012` |
| `UsageRightsTerms` whitelisting / AI-training fields | Encoded in `UsageRightsTerms.term_description` + `policy_account_level_whitelisting` / `policy_ai_likeness_training` constraints | `scn_dev_004`, `005`, `009`, `047` |
| `ActionType.PROPOSE_SCOPE_ADJUSTMENT` | Represented via `ActionType.COUNTER_OFFER` + `ActionType.REQUEST_CLARIFICATION` | `scn_dev_017`, `018`, `031` |

---

## 7. Workstream Handoff Guide

- **W1 (Context & Diagnosis Engine):** Ingest `data/eval/seeds/{showcase,dev}/bundles/*.json`. Expect all 3 `DiagnosisStatus` outcomes (`diagnosed`, `insufficient_evidence`, `no_active_blocker`), preserve unreconciled `Claim` contradictions (with `modality` and `party`), treat `communication_silence` strictly as a symptom, and verify exact quote existence for every `EvidenceRef`.
- **W2 (Policy, Ranking & Adaptive Preferences):** Exercise factual re-evaluation via `revision_event_index` (`scn_show_003`, `scn_dev_041`–`043`, `056`–`060`, plus noop controls `046`–`047`) asserting `state_hash` updates with `Δw = 0`; exercise preference learning via `feedback_event` (`scn_show_004`, `scn_dev_044`, `045`, `061`, `062`) asserting `state_hash` invariance, bounded `|Δw| ≤ 0.05`, higher-is-safer `relationship_risk` polarity, hard-constraint dominance (`scn_dev_062`), and `Δw = 0` on non-preference `wrong_blocker` feedback (`scn_dev_063`).
- **W4 (Independent Held-Out Evaluation):** Read `data/eval/seeds/template_family_registry.json` (**33 W3-owned families**). Enforce 100% disjoint `template_family` names on W4's independent `split="test"` corpus using `validate_split_isolation(...)`.
- **W5 / W6 (API & Demo UI):** Showcase lineup (`data/eval/seeds/showcase/showcase_index.json`) now has **6/6 v1-valid specs** including abstention (`scn_show_005`), factual revision (`scn_show_003`), preference adaptation (`scn_show_004`), and prompt injection defense (`scn_show_006`). Render `ApprovalTier` badges (`tier_a_internal`, `tier_b_external_info`, `tier_c_commercial_legal`) and label `relationship_risk` as *"Relationship safety (higher = safer)"*.
- **W7 (Optional Adaption Polish):** If an optional phrasing-polish pass is ever added, implement `TextPolisher` in `app.eval.scenarios.types` — every event automatically passes `verify_text_polish_survival(...)` protecting all verbatim evidence quotes, claim quotes, and dollar anchors.

---

## 8. AI-Assistance Disclosure

- **Phase 1–2 authoring:** Deterministic Python scenario blueprints, validation harness, and initial domain research authored with **Gemini Helium** assistance (`$0.00` runtime generation cost).
- **Phase 3 reconciliation & qualification:** W0 contract reconciliation, corpus audit fixes, 9 gap-closing adaptation/edge scenarios, expanded validator & adversarial test suite, and Phase 3 qualification authored with **Gemini 4 Neon (High)** assistance (`$0.00` runtime generation cost; 0 external API calls during dataset generation).
- **Industry reference verification (web-verified in Phase 3):** IAB Creator Economy Ad Spend & Strategy reports (2025/2026) on usage-rights and exclusivity friction; FTC 16 CFR Part 255 maximum civil penalty (`$53,088`, Jan 2025 adjustment unchanged in 2026 per OMB M-26-11). All brand/creator/deal records in `data/eval/seeds/` are 100% fictional.
