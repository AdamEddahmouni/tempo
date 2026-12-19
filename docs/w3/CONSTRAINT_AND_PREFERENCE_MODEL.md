# W3 Constraint, Preference & Adaptive Decision Model

**Workstream:** W3 | **Track:** 3 — Rescue the stalled deal | **Date:** 2026-12-18
**Contract cross-reference:** W0 `backend/app/domain/intelligence.py` (`Policy`, `ConstraintCheck`, `ConstraintSeverity`, `ObjectiveWeights`, `PreferenceScope`, `PreferenceSource`, `PreferenceUpdate`, `DecisionFeedback`)
**Theoretical basis:** Keeney & Raiffa MAVT/MAUT (`S48`), Lindner et al. ICML 2022 *ACOL* (`S51`), KL-regularized contextual bandits (`S52`), AGM belief revision (`S47`)

> **Two golden rules of adaptation (`[PROPOSED]`, D4, D8):**
> 1. **Adaptation must never silently override hard constraints or prohibited actions.** Learning shapes *trade-offs among feasible, policy-compliant options* — never feasibility itself.
> 2. **Separate factual adaptation from preference adaptation.** A new brand budget event revises *world state* (AGM); manager feedback revises *decision weights* (bounded online update). Never mix them into one opaque score!

---

## 1. Nine-Category Constraint & Preference Taxonomy

Most naive agents lump every rule into a prompt paragraph. ADI must distinguish 9 distinct concepts:

| # | Category | Mutability / Enforcement | Example | W0 v1 Representation | Can Preference Learning Override? |
|---|---|---|---|---|---|
| 1 | **Explicitly Prohibited Action** | **Invariant `BLOCK`** (statutory, safety, platform, or core authority rule) | Send external email without approval; drop FTC `#ad` / UK ASA `#ad`; accept unconsented contract; act on prompt injection | `Policy(severity=BLOCK)` | **NEVER** (not even single manager click without legal/policy change!) |
| 2 | **Hard Constraint** | **Deterministic `BLOCK`** unless **formal, attributed waiver** logged by *authorized* owner | Rate ≥ `rate_floor_cents`; no overlapping active exclusivity; no uncompensated perpetual paid usage; no account-level whitelisting without creator consent | `Policy(severity=BLOCK)` | **NEVER silently** — requires explicit authorized waiver with audit reason |
| 3 | **Negotiable Requirement** | **`WARN` / conditional trade-off** (flexible within bounds!) | Prefer Net 30 (may accept Net 45 for +10% fee); prefer 90d usage (may sell 12mo at uplift); prefer 2 revision rounds (3rd round billed) | `Policy(severity=WARN)` or `params.bounds` | **Bounded** within stated negotiation range |
| 4 | **Confirmed Preference** | Soft ranking input, explicitly stated by authorized party (`STATED`) | *"Manager prioritizes preserving brand relationships"*; *"Creator prefers async email over calls"* | `Preference(source=STATED)` | Only via new explicit statement or stronger counter-evidence (logged) |
| 5 | **Soft Preference** | Non-blocking tie-breaker / score nudge (`INFO` / `preference_fit`) | Prefer morning drafts; favor shorter follow-ups; prefer 1-page rate menus over long paragraphs | `ObjectiveWeights` / `stated_preferences` | **YES** (bounded update) |
| 6 | **Inferred Preference** | Tentative hypothesis from repeated behavior (`OBSERVED` / `LEARNED`), lower confidence | Manager rejected passive nudges 3 times on `terms_*` stalls → higher weight on `expected_progress` | `Preference(source=LEARNED)` | **YES** — decays if contradicted; must show provenance (`feedback_ids`) |
| 7 | **Temporary Preference** *(context/time-scoped)* | Expires at `valid_to` or scoped to `deal` / `quarter` | *"Q4 push: prioritize faster cash closure over top dollar until Dec 31"* or *"Maya traveling until Jan 6"* | `scope=DEAL` *(gap: add `valid_to`!)* | **Auto-expires**; must NOT leak permanently into baseline! |
| 8 | **Persistent Preference** | Baseline across deals until changed (`agency` / `manager` / `creator` scope) | *"Always avoid perpetual buyouts by default"*; *"Manager default cadence max 2 nudges / 5 days"* | `scope=AGENCY / MANAGER / CREATOR` | **YES** (slower learning rate than temporary!) |
| 9 | **Unknown Requirement** | **Explicit gap** — cannot assume pass OR fail! | Unclear if creator allows whitelisting; unclear if brand requires COI; unclear if existing partner blocks category X | `DealState.unknowns[]` | **Triggers verification / abstention**, never optimism bias! |

### Precedence of scopes (most specific wins *within soft preferences*; most protective wins *within hard constraints*!)
- **Hard constraints = INTERSECTION (most restrictive):** `Agency Policy ∩ Jurisdiction Law ∩ Creator Hard Limit ∩ Active Contract Obligation`. A `manager` preference or `brand` statement **cannot** loosen a `creator` hard limit or statutory FTC rule!
- **Soft preferences = SPECIFICITY OVERRIDE:** `deal (temporary) > creator/brand pair (if explicit) > creator > brand > manager > agency default`.

---

## 2. Deterministic Hard-Constraint Policy Library (P0 / P1)

Every candidate action passes deterministic Python checks (`validate_candidates`) **before** ranking. A single failed `severity=BLOCK` excludes the action from `recommended_candidate_id` (while **displaying** it in the UI as blocked with policy ID + reason — critical for demo transparency!).

| Policy ID | Rule Summary | Severity | Trigger / Data Required | Priority |
|---|---|---|---|---|
| `policy_no_external_send_unapproved` | External comms/acceptances stay `proposed` until explicit manager approval | `BLOCK` | Always (`tier_b` / `tier_c`) | P0 |
| `policy_creator_consent_required` | Cannot `accept_terms` or commit whitelisting/new dates without verified creator `yes` | `BLOCK` | `accept_terms`, whitelisting, date commits | P0 |
| `policy_rate_floor` | Effective base creator compensation (net of agency fee if applicable!) must be ≥ `creator.rate_floor_cents` | `BLOCK` | `counter_offer`, `accept_terms`, `propose_scope_adjustment` | P0 |
| `policy_usage_compensation` | Paid-media, perpetual, raw-footage, or whitelisting usage requires explicit separate compensation (cannot silently be \$0 unless creator-waived) | `BLOCK` | `accept_terms`, `propose_usage_terms`, `counter_offer` | P0 |
| `policy_exclusivity_conflict` | Cannot accept/offer exclusivity overlapping an active/pending roster contract in same `(category, territory, window)` without carve-out | `BLOCK` | `accept_terms`, `counter_offer`, `prepare_redline` | P0 |
| `policy_exclusivity_limit` | Proposed exclusivity duration > creator's max (e.g., 30 days) or overly broad category without explicit uplift & approval | `BLOCK` (or `WARN` if priced uplift pending creator sign-off) | `accept_terms`, `counter_offer` | P0 |
| `policy_disclosure_compliance` | Cannot omit, bury, or weaken FTC `#ad` (audio+visual) / UK ASA `#ad` material-connection disclosures | `BLOCK` | `accept_terms`, `prepare_redline`, creative notes | P0 |
| `policy_account_level_whitelisting` | Account-level Business Manager access forbidden by default (content-level Spark/Partnership Ad code allowed with creator consent + fee) | `BLOCK` | `accept_terms`, `propose_usage_terms` | P1 |
| `policy_ai_likeness_training` | Prohibits granting AI model training / synthetic voice-likeness rights without explicit legal + creator approval | `BLOCK` | `accept_terms`, `prepare_redline` | P1 |
| `policy_no_post_rejection_chase` | Do not send sales nudges/counteroffers after an `explicit_rejection` (allow polite close / alternate creator / park only if invited) | `BLOCK` / `WARN` | `send_followup`, `counter_offer` | P1 |
| `policy_no_concede_unoffered_terms` | Never preemptively lower price or widen rights before counterparty signals ceiling/trade-off | `WARN` | `counter_offer`, `propose_usage_terms` | P0 |
| `policy_followup_cadence` | Max 2 follow-ups per 5 business days (or configured window) without new information | `WARN` (`BLOCK` at ≥3) | `send_followup` | P0 |
| `policy_payment_terms_net_cap` | Warn on Net > 45 days, missing clock trigger, or `"pay-when-paid"` wording; check deposit/kill-fee presence | `WARN` | `accept_terms`, `prepare_redline` | P1 |
| `policy_revision_cap` | Warn if contract allows >2 rounds or unlimited revisions / unpaid reshoots | `WARN` | `accept_terms`, `prepare_redline` | P1 |
| `policy_no_blind_nudge_on_terms_stall` | Warn if recommending `send_followup` when a substantive `ROOT_CAUSE` blocker is open and unaddressed | `WARN` | `send_followup` | P0 |

---

## 3. Multi-Objective Ranking Audit (MAVT / WSM Safeguards)

W0 uses a linear additive weighted sum over 6 `ObjectiveWeights` summing to 1.0:
`expected_progress`, `revenue_impact`, `relationship_risk`, `time_to_effect`, `evidence_confidence`, `preference_fit`.

### Critical mathematical findings from W3 literature review (`[VERIFIED]` Keeney & Raiffa 1976, `S48`)
1. **Fix the `relationship_risk` polarity trap (`[VERIFIED]` bug risk!):**
   - In `contracts/fixtures/decision_usage_rights.json`, `act_propose_terms` has `relationship_risk = 0.8` and `act_counter_perpetual` has `0.6` — meaning higher = **lower risk / safer**.
   - **Rule:** Either rename in v2 to **`relationship_safety`** (`1.0` = safest, `0.0` = severe relationship damage), OR document in large bold letters everywhere (API schema, code, UI) that the normalized component value is **`1.0 - risk`**. Never mix raw risk with safety in the same additive formula!
2. **Prevent rank reversal via fixed absolute [0, 1] scales:**
   - Do **NOT** use local min-max normalization across *only* the current candidate list! Adding or removing an irrelevant/blocked candidate shifts local bounds and can flip the winner between two good options (`S48`).
   - Instead, map each criterion using **fixed, absolute domain anchors** (`0.0` = worst feasible anchor, `1.0` = best anchor):
     - `expected_progress`: `0.0` = no effect on root cause; `0.5` = clarifies or advances secondary; `1.0` = directly resolves root blocker(s).
     - `revenue_impact`: fixed normalized band relative to deal value + preserved renewal value (e.g., `0.0` = loses deal + renewal; `0.5` = preserves base deal; `1.0` = base + properly priced add-ons / protects higher-value renewal!). *(Note: explicit hard-constraint blocking handles catastrophic loss separately — avoid double-counting unless strictly preserving preferential independence.)*
     - `relationship_safety` (`relationship_risk` field in v1): `0.0` = burns bridge / violates trust; `0.5` = neutral/firm; `1.0` = collaborative, respectful, zero fatigue.
     - `time_to_effect`: `0.0` = >14 days / indefinite; `0.5` = 3–7 days; `1.0` = immediate / <24h.
     - `evidence_confidence`: heuristic evidence backing for *this action's preconditions* (`0.0` = guesswork; `1.0` = direct verified quotes on all preconditions).
     - `preference_fit`: match against creator/manager soft & temporary preferences (`0.0` = conflicts with soft prefs; `1.0` = aligns with all).
3. **Preferential independence check:**
   - `evidence_confidence` interacts with `expected_progress` (an action promising high progress with zero evidence is *risky speculation*). Address minimally without over-engineering: (a) keep the **abstention gate** *before* ranking when diagnosis confidence is below floor, and (b) surface **Pareto-frontier alternatives** (`pareto_candidate_ids`, already in W0!) so managers see genuine trade-offs (e.g., *highest progress* vs. *highest revenue*) rather than blindly trusting a single scalar sum.
4. **Never drop blocked candidates silently:** Keep them visible in `checks` / `explanation.rejected_actions`, excluded only from `ranking.ranked` recommendation eligibility.

---

## 4. Adaptive Learning Without Silent Drift or Overreaction

### Why a single approval/rejection is NOT definitive ground truth (`[VERIFIED]` `S51`, `S52`)
A manager might reject an action for **completely different reasons**:
- *Factual error* (`wrong_blocker`): Manager says *"Brand already emailed me on Slack that perpetual is dead."* → **Do NOT shift preference weights!** Trigger factual state update (`Event`), not preference learning!
- *Missing evidence* (`insufficient_evidence`): Needs info gathering, not permanent caution increase!
- *Policy/hard constraint* (`policy_concern`): Suggest reviewing/adding a **deterministic policy**, not nudging a soft weight!
- *Situational / temporary exception* (`deal` scope): *"This brand is a strategic Q1 anchor — take less margin this one time."* → Create **temporary `DEAL`-scoped override**, do NOT lower `revenue_impact` globally!
- *Genuine persistent style/objective shift* (`too_aggressive`, `too_passive`, `preference_changed`): **Only these** justify updating baseline `ObjectiveWeights`!

### Bounded, transparent, reversible update mechanism (Hackathon P0/P1)
Inspired by KL-regularized contextual updates (`S52`) and interactive constraint elicitation (`S51`):
1. **Strict reason-code routing:** Map `FeedbackReason` explicitly:
   - `wrong_blocker` → **diagnosis/fact feedback log** (weight Δ = 0).
   - `insufficient_evidence` → **calibration / abstention note** (weight Δ = 0; flag threshold review).
   - `policy_concern` → **policy candidate prompt** (propose draft `Policy`, require manager confirmation to activate!).
   - `too_passive` → bounded step `+η` to `expected_progress` / `time_to_effect`, `-η` from `relationship_risk` (safety) — matching W0 fixture `preference_snapshot_v2.json` (`η = 0.03`)!
   - `too_aggressive` → bounded step `+η` to `relationship_risk` (safety), `-η` from `expected_progress` or `revenue_impact`.
   - `preference_changed` → explicit scoped update (ask: *this deal only, this creator, or always?*).
2. **Mathematical guardrails:**
   - **Per-event step cap:** `|Δw_i| ≤ 0.05` (default `η = 0.03`).
   - **Simplex bounds:** `w_i ∈ [0.05, 0.45]` (no single objective hits 0.0 or swallows the whole ranking!) and `Σ w_i = 1.0`.
   - **Anchor regularization:** Optional gentle decay toward agency default if an inferred preference receives no corroborating feedback over N cycles.
   - **Reversibility & audit:** Every update records `feedback_id`, `scope`, `scope_id`, `before`, `after`, `explanation`, and can be **reset/rolled back** to prior `weights_version`.
   - **Confirmation threshold (`[PROPOSED]`, P1):** Mark a single feedback-driven weight shift as *provisional* (`confidence = 0.4`); promote to *confirmed* only after explicit manager toggle or ≥2 consistent feedback events!
3. **Human-edited action (`verdict=edit`):**
   - Re-run deterministic `validate_candidates` **on the edited action too!** If a manager accidentally edits a counter below `rate_floor_cents` or drops `#ad`, surface a `BLOCK` warning and require an **explicit attributed override/waiver** — never skip checks silently.

---

## 5. Distinguishing Factual Adaptation vs. Preference Adaptation (For Demo & W4 Eval)

| Dimension | Factual Adaptation (World-State Change) | Preference Adaptation (Human Feedback Change) | Policy Change (Governance) |
|---|---|---|---|
| **Trigger** | New `Event` (email, call note, contract PDF, AP receipt, creator note) | `DecisionFeedback` (`too_aggressive`, `too_passive`, `preference_changed`) | Authorized admin/manager edits `Policy` |
| **What changes** | `DealState` (claims, conflicts, dependencies, unknowns, ZOPA) + `Diagnosis` | `ObjectiveWeights` / `PreferenceSnapshot` | `validate_candidates` pass/block set |
| **What stays fixed** | `ObjectiveWeights` & `Policy` | `DealState` & `Diagnosis` (facts didn't change!) | Historical `events` & `claims` |
| **Example** | Brand raises budget \$4,200 → \$6,500 (or drops perpetual demand) → `counter_offer` / `accept_terms` flips viable | Manager rejects passive nudge (`too_passive`) twice → `expected_progress` rises, passive nudge falls below `propose_usage_terms` / `schedule_call` | Agency lowers `followup_cadence` cap from 3 → 2 |
| **Test assertion** | `state_hash` changes; `DecisionDiff.fact_changes` non-empty | `weights_version` increments; `state_hash` unchanged! | `policy_version` increments; blocked set changes |

---

## 6. Hackathon-Achievable vs. Optional Enhancements

- **Achievable in 36h (P0/P1):**
  - 9-category conceptual model implemented cleanly via `Policy` (`BLOCK`/`WARN`) + `ObjectiveWeights` + `PreferenceScope` (`deal` temporary vs. `manager`/`creator`/`agency` persistent) + explicit `FeedbackReason` routing + fixed [0,1] MAVT anchors + rollbackable `PreferenceSnapshot` + policy re-check on edited actions.
- **Optional / Post-Hackathon (P2 / Deferred):**
  - Interactive ACOL-style active constraint elicitation queries (`S51`) when a creator's hard boundary is unknown.
  - Bayesian / Bradley-Terry preference model learned from 50+ historical decisions (unreliable on tiny sample in a 36h demo — transparent bounded weights beat opaque ML here!).
  - Cross-creator portfolio optimization (jointly scheduling competing brand offers across a 200-creator roster).
