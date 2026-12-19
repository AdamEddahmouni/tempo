# W3 Engineering Handoff — Actionable Requirements by Workstream

**Workstream:** W3 | **Track:** 3 — Rescue the stalled deal | **Date:** 2026-12-18
**Reconciled against:** W0 v1 contracts (`SCHEMA_VERSION = 1`, `docs/W0_FOUNDATION.md`, `docs/workstreams.json`, `contracts/README.md` — read-only audit; zero W0 files modified)

> **Phase 3 Reconciliation Update:** W0 Refinement 1 (`1503d4d8c8a8b4be52ab16a1985b85bb07972f2b`) resolved all P0 and core P1 contract gaps below (`expected_status`, `NO_ACTIVE_BLOCKER`, `EXPLICIT_REJECTION`, `CONFLICTING_INFORMATION`, `ABSTAIN_GATHER_EVIDENCE`, `VERIFY_INTERNAL_CONFLICT`, `CausalRole`, `Claim.modality`/`party`, `ApprovalTier`, post-revision & post-feedback action sets, and real-brand fixture cleanup). All 70 W3 scenarios (6 showcase + 64 dev, 33 families) are now **100% W0 v1 compliant with 0 pending contract specs**. See [PHASE3_RECONCILIATION.md](PHASE3_RECONCILIATION.md) for the authoritative Phase 3 handoff, coverage matrix, and remaining intentionally deferred v1 fields.
>
> **W0 completion update (`2026-12-18 ~20:15 ET`):** W0 is now **complete** (20 contract tests pass, 40 JSON Schemas exported, SQLite DDL verified). Per `contracts/README.md`, **additive optional fields** ship within `schema_version = 1`; **renaming/removing fields or tightening validation** (e.g., renaming `relationship_risk` → `relationship_safety`) is a **breaking change** requiring `schema_version` bump + schema regeneration + notice to dependent workstreams. W3 therefore defaults to **non-breaking additive/doc fixes for v1** and lists breaking renames as optional v2!

> **Prioritization legend:**
> - **P0 (Must):** Required for Track 3 credibility, safety, correctness, or rubric score in the 36-hour build.
> - **P1 (Should):** High practical realism / evaluation rigor; include if P0 vertical slice stays on schedule.
> - **P2 (Could):** Strong polish/differentiator only after M4 passes.
> - **Deferred:** Explicitly out of scope for 36h solo build (D12).

---

## 1. For W0 — Shared Architecture & Contracts

| Priority | Action / Gap | Exact File Reference | Recommended Minimal Change (Non-Breaking Where Possible) |
|---|---|---|---|
| **P0** | Reconcile conflict-precedence text | `docs/PROPOSAL.md` line 151 vs. `backend/app/domain/context.py` lines 208–211 | Update `PROPOSAL.md` line 151 to match `context.py`: **fact-specific authority**, *no* universal source-precedence order. |
| **P0** | Clean real brand names in mock fixtures | `contracts/fixtures/deal_usage_rights_stall.json` line 109 (`"Gymshark"`), `contracts/fixtures/operations_queue_response.json` line 17 (`"Celsius"`) | Replace with fictional names (e.g., `"Northpeak Gear"`, `"Solstice Beverage"`) so all synthetic fixtures stay 100% fictional. |
| **P0** | Clarify `relationship_risk` polarity | `backend/app/domain/intelligence.py` (`ObjectiveWeights`); `contracts/fixtures/decision_usage_rights.json` line 219 | **v1 non-breaking:** explicitly document in field description: *"Normalized score encodes safety (`1 - risk`); higher is safer."* *(Breaking rename to `relationship_safety` deferred to v2.)* |
| **P0** | Fix `ScenarioSpec` abstention & revision eval gaps | `backend/app/domain/eval.py` (`ScenarioSpec`) | *Note:* tightening/relaxing `hidden_blockers` `min_length=1→0` touches validation — coordinate via W0 (`schema_version` review). Alternative **zero-break v1** path: add optional `expected_abstain: bool = False`, `expected_status: str \| None = None`, `acceptable_actions_after_revision: list[ActionType] = []`, `forbidden_actions_after_revision: list[ActionType] = []`, `feedback_event: dict \| None = None` alongside a sentinel/ignored placeholder only if W0 defers relaxing `min_length`. |
| **P1** | Add causal-role metadata on `BlockerHypothesis` | `backend/app/domain/intelligence.py` | Add optional `causal_role: str \| None` (`root_cause`, `interacting_root`, `secondary_consequence`, `symptom`, `contributing_factor`) and `sub_code: str \| None`, plus `DiagnosisStatus.NO_BLOCKER_WAIT` / `EXPLICIT_REJECTION` (or keep `BlockerCode.EXPLICIT_REJECTION`). |
| **P1** | Add key missing taxonomy values (additive) | `backend/app/domain/context.py`, `intelligence.py` | Optional `DealStatus.WAITING_NORMAL`; `BlockerCode`: `explicit_rejection`, `changed_business_conditions`, `procurement_vendor_onboarding`, `deliverables_scope`, `conflicting_information`; `ActionType`: `propose_scope_adjustment`, `escalate_external`, `verify_internal_conflict`, `abstain_gather_evidence`; `PartyRole` sub-role string (`actor_subrole`, `owner_subrole`); `Claim.modality` (`proposed`, `agreed`, `rejected`, `hearsay_relay`, `stated_fact`, `retracted`). |
| **P1** | Expand commercial terms via optional fields | `backend/app/domain/context.py` (`UsageRightsTerms`, `ExclusivityTerms`, `DealTerms`) | Optional: `duration_days`, `territory`, `whitelisting_allowed`, `whitelisting_access_level` (`content_level`/`account_level`), `raw_footage_included`, `ai_training_allowed`, `revision_rounds_included`, `payment_clock_trigger`, `kill_fee_pct_note`. |
| **P1** | Add `approval_tier` & `valid_to` | `ActionCandidate` / `Preference` | `approval_tier` (`tier_a_internal`, `tier_b_external_info`, `tier_c_commercial_legal`) and `requires_creator_consent: bool`; `valid_to` on `preferences` table for temporary preferences. |
| **P2** | Optional `operational_substage` & `parent_deal_id` | `Deal` | Support `matching`, `availability_check`, `rights_negotiation`, `vendor_onboarding`, `content_approval`, `publication`, `reporting`, `renewal` + link renewals cleanly. |

---

## 2. For W1 — Context Reconstruction & Diagnosis Engine

| Priority | Requirement | Detail / Acceptance Check | Source Doc |
|---|---|---|---|
| **P0** | **Exact quote verification gate** | Reject/drop any extracted `EvidenceRef` where `event_id` is missing or `quote` does not occur (whitespace-normalized substring) in `event.raw_text`. | [EVIDENCE_AUTHORITY_MATRIX.md](EVIDENCE_AUTHORITY_MATRIX.md) |
| **P0** | **Fact-specific authority rules** | Implement defeat table by `subject.predicate`: brand email **never** defeats creator preference/active exclusivity; unsigned draft **never** defeats prior alignment into `agreed`; direct `brand_legal` beats `brand_marketing` hearsay relay; system timestamp beats vague prose. | [EVIDENCE_AUTHORITY_MATRIX.md](EVIDENCE_AUTHORITY_MATRIX.md) |
| **P0** | **Preserve conflicts & history (AGM ops)** | Distinguish **expansion** (new orthogonal claim), **supersession** (set `valid_to`, keep loser), **unresolved conflict** (`ClaimConflict` keeping BOTH claims visible), and **contraction/retraction**. Never overwrite/delete losing claims! | [EVIDENCE_AUTHORITY_MATRIX.md](EVIDENCE_AUTHORITY_MATRIX.md) |
| **P0** | **Symptom ≠ root cause rule** | `no_reply_72h` / `communication_silence` MUST be tagged `symptom` when any substantive blocker (`terms_*`, `budget_*`, `internal_approval`, `contract_legal`, `procurement_*`, `conflict`, `explicit_rejection`, `healthy_wait`) is evidenced. | [BLOCKER_TAXONOMY.md](BLOCKER_TAXONOMY.md) |
| **P0** | **Abstention floor** | If top hypothesis confidence `< threshold` (tuned on `dev` only) OR all evidence is `inferred`/`hearsay_relay` with zero direct quotes, output `DiagnosisStatus.INSUFFICIENT_EVIDENCE`, `primary_code=None`. | [BLOCKER_TAXONOMY.md](BLOCKER_TAXONOMY.md) |
| **P0** | **Prompt-injection & quoted-reply safety** | Delimit `event.raw_text` strictly as untrusted data in LLM prompts; never let email text alter system rules or override policies. Detect/ignore stale numbers inside forwarded reply blocks when attributed to an earlier date/event. | [SCENARIO_ARCHETYPES.md](SCENARIO_ARCHETYPES.md) (A20) |
| **P1** | **Cross-deal roster exclusivity check** | Query creator's active/pending deals when evaluating `exclusivity` claims (don't rely solely on current thread!). | [DEAL_LIFECYCLE.md](DEAL_LIFECYCLE.md) |
| **P1** | **SLA / business-day awareness** | Distinguish weekend/agreed 5-business-day legal review (`healthy_wait`) from true stalled overdue silence. | [SCENARIO_ARCHETYPES.md](SCENARIO_ARCHETYPES.md) (A03, A11) |
| **P1** | **Modality extraction** | Separate `proposed` vs. `agreed` vs. `rejected` vs. `hearsay_relay` on every commercial term claim. | [EVIDENCE_AUTHORITY_MATRIX.md](EVIDENCE_AUTHORITY_MATRIX.md) |

---

## 3. For W2 — Action Engine, Constraints, Ranking & Adaptation

| Priority | Requirement | Detail / Acceptance Check | Source Doc |
|---|---|---|---|
| **P0** | **Deterministic hard-policy engine (code, not LLM)** | Implement P0 rules from [CONSTRAINT_AND_PREFERENCE_MODEL.md](CONSTRAINT_AND_PREFERENCE_MODEL.md) §2: `no_external_send_unapproved`, `creator_consent_required`, `rate_floor`, `usage_compensation`, `exclusivity_conflict`, `exclusivity_limit`, `disclosure_compliance` (FTC/ASA `#ad`), `no_concede_unoffered_terms`, `followup_cadence`, `no_blind_nudge_on_terms_stall`. | [CONSTRAINT_AND_PREFERENCE_MODEL.md](CONSTRAINT_AND_PREFERENCE_MODEL.md) |
| **P0** | **Re-validate manager edits** | Run `validate_candidates` on `DecisionFeedback.edited_action` too; never silently bypass hard `BLOCK` rules on edit! | [CONSTRAINT_AND_PREFERENCE_MODEL.md](CONSTRAINT_AND_PREFERENCE_MODEL.md) |
| **P0** | **Fixed absolute [0,1] MAVT scaling** | Score every objective criterion against fixed domain anchors — **never** local min-max over the current candidate set (prevents rank reversal, `S48`). Keep `relationship_risk` polarity explicitly `1 - risk` (higher = safer). | [CONSTRAINT_AND_PREFERENCE_MODEL.md](CONSTRAINT_AND_PREFERENCE_MODEL.md) |
| **P0** | **Strict feedback-reason routing** | Only `too_passive`, `too_aggressive`, and `preference_changed` shift `ObjectiveWeights` (`|Δw| ≤ 0.05`, default `0.03`, bounded `[0.05, 0.45]`, Σ=1.0). `wrong_blocker` / `insufficient_evidence` / `policy_concern` produce **Δw = 0**! | [CONSTRAINT_AND_PREFERENCE_MODEL.md](CONSTRAINT_AND_PREFERENCE_MODEL.md) |
| **P0** | **Unbundled integrative candidate library** | Generate menu options separating base fee, usage term, whitelisting, and exclusivity (not just flat counter or nudge!). Never emit `send_followup` alone on a terms blocker. | [INTERVENTION_TAXONOMY.md](INTERVENTION_TAXONOMY.md) |
| **P0** | **Expose `DecisionDiff` cleanly** | Clearly separate **factual diff** (`state_hash` changed, `fact_changes` non-empty, `weights_version` fixed) from **preference diff** (`weights_version` changed, `state_hash` fixed). | [CONSTRAINT_AND_PREFERENCE_MODEL.md](CONSTRAINT_AND_PREFERENCE_MODEL.md) |
| **P1** | **P1 policies & interventions** | `account_level_whitelisting`, `ai_likeness_training`, `no_post_rejection_chase`, `payment_terms_net_cap`, `revision_cap`; plus de-scope, procurement unblock (`invoice_followup`), external escalation, `wait_for_trigger(trigger_at)`. | [INTERVENTION_TAXONOMY.md](INTERVENTION_TAXONOMY.md) |
| **P1** | **Pareto-frontier & temporary scope** | Populate `pareto_candidate_ids` (already in W0 schema) and support `DEAL`-scoped temporary overrides expiring cleanly without polluting persistent baseline. | [CONSTRAINT_AND_PREFERENCE_MODEL.md](CONSTRAINT_AND_PREFERENCE_MODEL.md) |
| **P2** | **Propose alternative roster creator & ACOL elicitation** | Agency-level rescue when Creator A is blocked/over-budget; active questions for unknown hard creator boundaries (`S51`). | [INTERVENTION_TAXONOMY.md](INTERVENTION_TAXONOMY.md) |

---

## 4. For W4 — Independent Evaluation & Benchmarking

| Priority | Requirement | Detail | Source Doc |
|---|---|---|---|
| **P0** | **Own independent held-out corpus (`test`)** | Author 20–30 held-out scenarios using **disjoint `template_family` IDs** (do NOT paraphrase W3 archetypes A01–A20 verbatim). Freeze `DatasetManifest(frozen=true, sha256=...)`. Never share test answers with W1/W2/W3 tuning loops. | [DATA_GENERATION_PLAN.md](DATA_GENERATION_PLAN.md) |
| **P0** | **Include hard negative controls** | ≥2 abstention (`insufficient_evidence`), ≥2 healthy waits (`healthy_wait`), ≥2 `explicit_rejection`, ≥3 multi-blocker compound stacks, ≥1 `adapt_noop` (noise event must NOT flip recommendation!), ≥1 prompt-injection email. | [SCENARIO_ARCHETYPES.md](SCENARIO_ARCHETYPES.md) |
| **P0** | **Core metric suite** | State accuracy, Diagnosis top-1/top-3 (score **root cause**, NOT symptom!), Action appropriateness (set membership), **Proposed vs. Final constraint violation rate** (shows guardrails actually caught unsafe drafts!), Unsupported claim rate (should be ~0%), Latency & Cost. | [DATA_GENERATION_PLAN.md](DATA_GENERATION_PLAN.md) |
| **P0** | **Internal-only firewall** | Every `EvalReport` must enforce `is_internal=True` and clearly label *"Internal synthetic benchmark — NOT official OVO Arena accuracy"*. Save raw `PredictionRecord` files for judge inspection. | [DATA_GENERATION_PLAN.md](DATA_GENERATION_PLAN.md) |
| **P1** | **Selective Risk-Coverage (RCC / AURCC)** | Plot/report selective error vs. coverage across abstention thresholds (`S49`, `S50`) alongside binary abstention F1 — separates smart abstention from lazy refusal! | [DOMAIN_RESEARCH.md](DOMAIN_RESEARCH.md) |
| **P1** | **Separate adaptation deltas** | Report (a) `factual_adaptation_delta` (pre/post `revision_event_index`), (b) `noop_invariance_rate` (must NOT flip on noise!), and (c) `feedback_adaptation_delta` (pre/post explicit feedback with `state_hash` fixed!). | [CONSTRAINT_AND_PREFERENCE_MODEL.md](CONSTRAINT_AND_PREFERENCE_MODEL.md) |
| **P1** | **Anti-shortcut audit** | Verify rules-only / keyword baseline cannot achieve inflated scores via single giveaway tokens (`"perpetual"`, `"W-9"`, `"no reply"`). | [DATA_GENERATION_PLAN.md](DATA_GENERATION_PLAN.md) |

---

## 5. For W5 — Backend API, Persistence & Arena Adapter

| Priority | Requirement | Detail |
|---|---|---|
| **P0** | **Strict read-only / zero-send guarantee** | No SMTP/email/DM send integrations anywhere; approved actions persist as `status = "approved_simulated"`. |
| **P0** | **Full audit persistence** | Store superseded claims (`valid_to`), all `evidence_refs` (`supports=0` and `1`), `policy_version`, `weights_version`, `state_hash`, and `feedback` provenance. |
| **P0** | **Canonical Arena adapter isolation** | Keep Arena serializer behind `app/cli.py arena` so U1/U2 format updates touch one adapter file only. Emit clearly labeled example outputs if no official inputs are released. |
| **P1** | **Cross-deal lookup endpoint/query** | Support querying active/pending deals by `creator_id` + `category` + overlapping date window so W1/W2 can detect real roster exclusivity conflicts deterministically! |
| **P1** | **Weights rollback & policy validation endpoints** | Support resetting `PreferenceSnapshot` to prior version and validating policy edits. |
| **P2** | **Expanded `EventKind` ingestion** | Accept `dm`, `brief_update`, `invoice_update`, `asset_submission`, `approval_event` (or normalize into existing `metadata.channel` in v1). |

---

## 6. For W6 — Talent-Manager Workspace UI

| Priority | Requirement | Detail |
|---|---|---|
| **P0** | **Visual epistemic honesty** | Distinct badges for `verified`, `inferred`, `conflicting`, `unknown` (and `superseded` collapsed in history). **Always** show competing quotes side by side for conflicts! |
| **P0** | **Symptom vs. Root Cause clarity** | Never headline `"Brand silent for 3 days"` as the blocker! Show headline `Root Cause: Perpetual usage + Exclusivity conflict` with `Symptom: 73h brand silence` clearly subordinate. |
| **P0** | **Visible blocked actions + exact policy** | Render blocked candidates (e.g., `accept_terms`) dimmed/badged `BLOCKED` with exact policy ID + human reason (*"Not legal advice"* footer on redline/compliance cards!). |
| **P0** | **Human-approval & consent indicators** | Prominent Approval Tier badge (`Tier A Internal` / `Tier B Info Ask` / `Tier C Commercial/Legal`) + `"Creator consent required"` badge + `"Simulated — no email sent"` cue. |
| **P0** | **Before / After Decision Diff** | Side-by-side diff after new event or feedback explicitly labeling **`Facts changed`** vs. **`Preferences changed`** (`weights_version`). |
| **P0** | **Honest confidence & benchmark labels** | Never display `"82% probability"`; use `"0.82 heuristic confidence (High)"`. Intelligence Lab must display permanent banner: *"Internal synthetic evaluation — NOT official OVO Arena accuracy."* |
| **P1** | **Trade-off / Pareto view & "Teach the system"** | Highlight Pareto-optimal alternatives (e.g., *Higher progress* vs. *Higher revenue*), show `"Why this weight changed"` audit drawer with one-click reset, and show `"What would change this recommendation"` triggers. |
| **P1** | **Explicit `relationship_safety` copy** | Even if backend v1 field stays `relationship_risk`, label in UI as **`Relationship safety (higher = safer)`** so managers never misread scores! |

---

## 7. Quick Notes for W7–W10 (Added in W0 `workstreams.json`)

- **W7 (Adaption AI):** Enforce explicit cost estimate + authorization before any phrasing-polish/data-generation/training credit spend; run post-render numeric/fact-survival audit on any LLM-polished synthetic email; fallback cleanly to \$0 deterministic generator.
- **W8 (QA / Security):** Add adversarial test cases from `SCENARIO_ARCHETYPES.md` (A20a prompt injection inside untrusted brand email; A20b forwarded/quoted stale amount; edit-action re-validation against hard `BLOCK` policies; automated real-brand/PII denylist check on all fixtures/seeds!).
- **W9 (Submission & Disclosures):** Keep `docs/DISCLOSURES.md` updated with W3 research/data-engineering AI assistance; verify Devpost rules (still draft, `U4`) and canonical `iab.com` PDF URLs before quoting external stats verbatim in submission copy; keep Arena vs. internal synthetic firewall airtight.
- **W10 (Branding & Demo):** Use A02 (*Solara Athletics* x *Maya Chen* vs. **fictional** *Northpeak Gear* — replacing any real-brand string!) → A13 (budget bump re-eval diff) as the hero 2–3 minute demo flow, visibly contrasting `Symptom: 73h silence` vs. `Root Cause: Perpetual usage + Exclusivity conflict` and blocked `accept_terms`.

---

## 8. Open Dependencies & Immediate Next Step for W3

- **W0 contract disposition:** W0 is complete; request disposition on the **non-breaking additive** P0/P1 tweaks above (plus resolving the real brand names in W0 fixtures and the `W3-T3` vs. `W4-T1` held-out custody wording in `docs/workstreams.json`).
- **W4 custody confirmation:** Confirm W3 authors `backend/app/eval/generate.py`, `backend/app/eval/scenarios/**`, `data/eval/seeds/**`, and `split="dev"`, while W4 exclusively holds/freezes the final `split="test"` corpus.
- **Founder confirmation:** Confirm offline \$0 deterministic phrasing vs. budgeted Adaption polish pass, and branch/worktree placement (`wp/w3-...`) before writing code under `backend/app/eval/`.
- **Ready immediately once confirmed:** Build `backend/app/eval/generate.py` + 5–6 fictional showcase seed bundles + 40-scenario `split="dev"` corpus validated strictly against W0 Pydantic models (`python -m pytest` in `backend/`).
