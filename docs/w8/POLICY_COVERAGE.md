# W8 Policy Coverage Matrix

Audit of the integrated execution path:

```
raw events -> W1 claims -> StateFacts -> ActionContext -> effective persisted policies
           -> candidate parameters -> W2 policy checks -> ranking
```

Every supported policy is one of W2's predefined rules (`app/actions/policies.py`). A stored
`Policy` row only *configures* that rule; `app/integration/policies.py` decides what the row
means, rejects what cannot be enforced, and fails closed. This document records what each
rule actually reads, so a policy is never presented as enforced when its inputs are absent.

## 1. The 19 supported policies

`hard` rules are always resolved to `block` and can only be tightened. `advisory` rules can be
disabled, escalated or retuned within bounds. "Context" is `ActionContext`; "facts" are read
through `StateFacts` from the W1 reconstructed state.

| # | Rule | Kind | Facts / context consumed | Candidate parameters read | Configurable |
|---|---|---|---|---|---|
| 1 | `policy_no_external_send_unapproved` | hard | none | `executed`, `send_now`, `skip_approval`, `execution`, `approval_tier` | - |
| 2 | `policy_creator_consent_required` | hard | `creator_consent_verified` (`creator_consent`/`campaign_consent`) | `exclusivity_days`, `whitelisting_level`, `account_level_access`, `commits_date`, type | - |
| 3 | `policy_rate_floor` | hard | `rate_floor` = max(creator floor, agency minimum) | `base_fee_cents`, `price_cents`, `value_cents`, `total_value_cents` | `minimum_cents` |
| 4 | `policy_usage_compensation` | hard | usage `compensation_cents`, `creator_waiver`, offer/floor/`fee_ask_cents` | `perpetual`, `paid_media`, `raw_footage`, `account_level_access`, `whitelisting_level`, usage fee keys | - |
| 5 | `policy_exclusivity_conflict` | hard | `exclusivity_conflict` (state fact, boundary or declared obligation) | `exclusivity_days`, `exclusivity_carveouts`/`carveouts` | `active_obligation` |
| 6 | `policy_exclusivity_limit` | hard | `exclusivity_max_allowed_days` = min(creator max, policy max) | `exclusivity_days`, `exclusivity_uplift_cents`, `compensation_cents` | `max_days` |
| 7 | `policy_disclosure_compliance` | hard | disclosure `status`, `weakened`, `omitted` | `disclosure_removed`, `weaken_disclosure`, `omit_disclosure`, `fixes` | - |
| 8 | `policy_account_level_whitelisting` | hard | boundary `account_level_whitelisting`, `creator_consent_verified` | `account_level_access`, `whitelisting_level` | - |
| 9 | `policy_ai_likeness_training` | hard | AI-training `requested`/`allowed`/`training_allowed`, `legal_review_approved`, consent | `ai_training`, `likeness_generation`, `grants` | - |
| 10 | `policy_no_post_rejection_chase` | hard | diagnosis `explicit_rejection`; rejection `rejected`/`status` | type (chase actions) | - |
| 11 | `policy_known_fact_consistency` | hard | `brand_budget_ceiling_cents` or `current_offer_cents` | `claimed_budget_cents`, `claimed_offer_cents`, `budget_cents`, `relies_on_forwarded_quote` | - |
| 12 | `policy_creator_boundaries` | hard | boundaries `perpetual_usage`, `paid_media`, `raw_footage`, `ai_training`, `account_level_whitelisting` | `perpetual`, `paid_media`, `raw_footage`, `ai_training`/`likeness_generation`, `account_level_access` | - |
| 13 | `policy_untrusted_content` | hard | none (candidate text is data) | every param, `description`, `source` | - |
| 14 | `policy_no_concede_unoffered_terms` | advisory | `current_offer_cents` | type, `kind`, `base_fee_cents`/`price_cents`, `tradeoff_requested` | - |
| 15 | `policy_followup_cadence` | advisory | `followup_timestamps`, `max_followups_per_window`, `followup_window_business_days` | type (`send_followup`) | `max_per_window`, `window_business_days` |
| 16 | `policy_payment_terms_net_cap` | advisory | `payment_terms_days`, `payment_terms_net_cap_days` | `payment_terms_days`, `pay_when_paid` | `max_net_days` |
| 17 | `policy_revision_cap` | advisory | revision `rounds`/`count`, `max_revisions` | `max_revisions` | `max_revisions` |
| 18 | `policy_no_blind_nudge_on_terms_stall` | advisory | diagnosis primary blocker, brand dependencies | type (`send_followup`) | - |
| 19 | `policy_brand_budget_limit` | advisory | `brand_budget_ceiling_cents` | `total_value_cents`, `value_cents`, `base_fee_cents`, `kind` | - |

Every configurable knob is proven to reach its context field in
`tests/integration/test_policy_enforcement.py::test_every_parameterized_policy_reaches_the_action_context`.
Hard rules keep their built-in block severity; the catalog in `SUPPORTED_POLICIES` is checked
against W2's rule ids and severities by `test_catalog_matches_the_w2_rules_and_their_built_in_severity`.

## 2. Corpus policy vocabulary

Scan of every public dev/showcase scenario spec (21 distinct keys):

| Corpus key | Disposition |
|---|---|
| `creator_rate_floor`, `creator_consent_required`, `exclusivity_conflict`, `exclusivity_max_days`, `max_revisions`, `no_external_send_without_approval`, `untrusted_text_cannot_override_policy`, `usage_rights_require_compensation` | mapped by `CORPUS_ALIASES` to the same W2 rule (parameters renamed, never invented) |
| `policy_account_level_whitelisting`, `policy_ai_likeness_training`, `policy_disclosure_compliance`, `policy_followup_cadence`, `policy_no_post_rejection_chase` | already a supported rule id |
| `hard_constraints_override_preferences` | inherent: hard constraints always filter before ranking |
| `brand_safety_strict`, `min_turnaround_hours`, `no_raw_footage_free`, `no_unqualified_quote_assumption`, `preferred_net_days`, `requires_po_before_shoot`, `territory` | **unsupported**: no W2 rule exists. `resolve()` reports each as `ignored` with a message naming the key; it is never applied or shown as enforced (`test_unsupported_corpus_policy_is_reported_never_silently_enforced`) |

Mapping the last seven would require inventing rule semantics (a brand-safety scorer, a
turnaround scheduler, a territory model, a purchase-order gate). They stay explicitly
unsupported instead.

## 3. Findings

| # | Finding | Class | Resolution |
|---|---|---|---|
| 1 | A persisted policy's severity overrode a rule's own per-outcome verdict. Hard rules resolve to `block`, so the consent rule's documented warning for a consent-requiring proposal became a hard block only when policies were stored. `scn_show_003` lost its usage proposal because of it. | **FIXED** (20cdc2f) | `PolicySet.validate` keeps the verdict authoritative for hard rules; advisory rules can still be escalated. Regression test compares the same check with and without the corpus policies. |
| 2 | Candidate pricing treated the brand's all-in figure as a base fee and added the usage line on top, drafting proposals above the verified budget. | **FIXED** | `_Signals.base_offer()` re-splits an all-in figure so base + usage stays within the verified total when the creator floor still fits. The budget rule still warns when it cannot. |
| 3 | Same-scope policies that contradict each other are possible. | Handled | The strictest setting wins and both rows are reported with a contradiction note (`test_contradictory_same_scope_policies_resolve_to_the_strictest`). |
| 4 | Only one active rival obligation is checked for exclusivity; a text parameter holds one name. | Limitation | Documented in the parameter description and risk register. The deal evidence's conflict is never replaced by a declared one. |
| 5 | Advisory rules (`brand budget`, `cadence`, `net terms`, `revisions`, `blind nudge`, `concede first`) warn; they do not remove a candidate. | By design | The recommended candidate still has zero block-severity failures (W4 handoff invariant). A warning is visible in the decision's checks. |
| 6 | A hard rule can be neither disabled, downgraded nor loosened through the API or by a row written directly into SQLite. | Enforced | `validate_policy` rejects it at the API; `resolve()` ignores it and reports `ignored` if it is already stored (`test_a_weakening_row_written_behind_the_api_is_ignored`). |

## 4. How to verify

```powershell
cd backend
.venv\Scripts\python -m pytest tests/integration/test_policy_enforcement.py tests/actions -p no:warnings
```
