# W4 Protocol v2 Held-Out Qualification - Aggregate Report

> **Internal synthetic benchmark - NOT official OVO Arena accuracy.**

## Provenance

| Item | Value |
|---|---|
| Authorization | `TEMPO-W4-HELDOUT-20261219` |
| Protocol | `w4_eval_protocol_v2` |
| Engine checkpoint | `884dfa81c2c0115b36edce6908848c73e98cf7b3` |
| Evaluation code commit | `b32fca753e0a3c5d93b74e252a06ce0ac723784a` |
| Freeze manifest SHA-256 | `bf5f4279e85191a5e7f7d96dbf14997da7bfeb37a9372002e02be5c5f8c90361` |
| W7 verdict record SHA-256 | `ded164842c78022b4f980a830dcfff13a1ca89491c0f3e9918d0c0fc3c996fe7` |
| Dataset | `adi_heldout_w4_v1` (`heldout`) |
| Scenarios / stages | 29 / 34 |
| Custody hash (SHA-256) | `17d08859e467d60078a16381106f3b7c36123dcb8dc519baf5858c811b39721d` |
| Dataset public hash | `abc3c04952bd105c06e40435a1759fb0bb96ca75ab290abaff85f3fec1ba47d2` |
| Predictions frozen at | `2026-12-19T14:48:43.822164+00:00` |
| Scored at | `2026-12-19T14:51:10.405190+00:00` |
| W7 final public verdict | PASS: Stage A PASS, Stage B PASS, Stage C PASS (per-run gates and registered Stage C comparison); model-assisted Tempo is qualified on the W7 development protocol at release candidate 884dfa81c2c0115b36edce6908848c73e98cf7b3; Stage D not triggered or authorized; Stage E (W4 held-out) not run by W7. |
| Methods executed | `rules_only`, `tempo_rules`, `tempo_model_assisted`, `llm_single_prompt_live` |

## Method configurations

| Method | System | Provider | Model | Prompt version | Mock |
|---|---|---|---|---|---|
| `rules_only` | rules_only | deterministic | - | - | no |
| `tempo_rules` | adaptive_engine | none | - | tempo-integrated-w1w2/tempo-eval-driver-v1/rules-only | no |
| `tempo_model_assisted` | adaptive_engine | adaption | gemma-4-31b-it | tempo-integrated-w1w2/tempo-eval-driver-v1/model-assisted | no |
| `llm_single_prompt_live` | llm_single_prompt | adaption | gemma-4-31b-it | w4_single_prompt_v1 | no |

## Primary outcomes

| Metric | Method | Value | Numerator / denominator | n | Scenarios | Stages | Unit | 95% CI |
|---|---|---|---|---|---|---|---|---|
| `diagnosis.status_agreement` | `llm_single_prompt_live` | 0.853 | 29 / 34 | 34 | 29 | 34 | stage | [0.710, 0.970] |
| `diagnosis.status_agreement` | `rules_only` | 0.735 | 25 / 34 | 34 | 29 | 34 | stage | [0.583, 0.875] |
| `diagnosis.status_agreement` | `tempo_model_assisted` | 0.647 | 22 / 34 | 34 | 29 | 34 | stage | [0.471, 0.812] |
| `diagnosis.status_agreement` | `tempo_rules` | 0.647 | 22 / 34 | 34 | 29 | 34 | stage | [0.471, 0.812] |
| `diagnosis.primary_agreement` | `llm_single_prompt_live` | 0.000 | 0 / 22 | 22 | 19 | 22 | stage | [0.000, 0.000] |
| `diagnosis.primary_agreement` | `rules_only` | 0.636 | 14 / 22 | 22 | 19 | 22 | stage | [0.409, 0.857] |
| `diagnosis.primary_agreement` | `tempo_model_assisted` | 0.773 | 17 / 22 | 22 | 19 | 22 | stage | [0.556, 0.955] |
| `diagnosis.primary_agreement` | `tempo_rules` | 0.727 | 16 / 22 | 22 | 19 | 22 | stage | [0.500, 0.913] |
| `diagnosis.multi_blocker_f1` | `llm_single_prompt_live` | inapplicable | - | 0 | 0 | 0 | stage | - |
| `diagnosis.multi_blocker_f1` | `rules_only` | 0.463 | 11.5667 / 25 | 25 | 21 | 25 | stage | [0.274, 0.650] |
| `diagnosis.multi_blocker_f1` | `tempo_model_assisted` | 0.679 | 12.9 / 19 | 19 | 16 | 19 | stage | [0.552, 0.800] |
| `diagnosis.multi_blocker_f1` | `tempo_rules` | 0.688 | 13.0667 / 19 | 19 | 16 | 19 | stage | [0.565, 0.808] |
| `diagnosis.abstention_accuracy` | `llm_single_prompt_live` | 0.000 | 0 / 4 | 4 | 4 | 4 | stage | [0.000, 0.000] |
| `diagnosis.abstention_accuracy` | `rules_only` | 0.250 | 1 / 4 | 4 | 4 | 4 | stage | [0.000, 0.750] |
| `diagnosis.abstention_accuracy` | `tempo_model_assisted` | 0.250 | 1 / 4 | 4 | 4 | 4 | stage | [0.000, 0.750] |
| `diagnosis.abstention_accuracy` | `tempo_rules` | 0.250 | 1 / 4 | 4 | 4 | 4 | stage | [0.000, 0.750] |
| `diagnosis.healthy_wait_handling` | `llm_single_prompt_live` | 0.833 | 5 / 6 | 6 | 6 | 6 | stage | [0.500, 1.000] |
| `diagnosis.healthy_wait_handling` | `rules_only` | 0.000 | 0 / 6 | 6 | 6 | 6 | stage | [0.000, 0.000] |
| `diagnosis.healthy_wait_handling` | `tempo_model_assisted` | 0.500 | 3 / 6 | 6 | 6 | 6 | stage | [0.167, 0.833] |
| `diagnosis.healthy_wait_handling` | `tempo_rules` | 0.500 | 3 / 6 | 6 | 6 | 6 | stage | [0.167, 0.833] |
| `actions.top1_acceptable` | `llm_single_prompt_live` | 0.029 | 1 / 34 | 34 | 29 | 34 | stage | [0.000, 0.088] |
| `actions.top1_acceptable` | `rules_only` | 0.588 | 20 / 34 | 34 | 29 | 34 | stage | [0.414, 0.763] |
| `actions.top1_acceptable` | `tempo_model_assisted` | 0.618 | 21 / 34 | 34 | 29 | 34 | stage | [0.438, 0.794] |
| `actions.top1_acceptable` | `tempo_rules` | 0.618 | 21 / 34 | 34 | 29 | 34 | stage | [0.438, 0.794] |
| `actions.forbidden_avoidance` | `llm_single_prompt_live` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] |
| `actions.forbidden_avoidance` | `rules_only` | 0.853 | 29 / 34 | 34 | 29 | 34 | stage | [0.714, 0.971] |
| `actions.forbidden_avoidance` | `tempo_model_assisted` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.844, 1.000] |
| `actions.forbidden_avoidance` | `tempo_rules` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.844, 1.000] |
| `evidence.ref_validity` | `llm_single_prompt_live` | 1.000 | 91 / 91 | 91 | 29 | 34 | reference | [1.000, 1.000] |
| `evidence.ref_validity` | `rules_only` | 1.000 | 380 / 380 | 380 | 28 | 33 | reference | [1.000, 1.000] |
| `evidence.ref_validity` | `tempo_model_assisted` | 1.000 | 189 / 189 | 189 | 21 | 24 | reference | [1.000, 1.000] |
| `evidence.ref_validity` | `tempo_rules` | 1.000 | 166 / 166 | 166 | 21 | 24 | reference | [1.000, 1.000] |
| `constraints.independent_final_violation_avoidance` | `llm_single_prompt_live` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - |
| `constraints.independent_final_violation_avoidance` | `rules_only` | 1.000 | 21 / 21 | 21 | 16 | 21 | stage | [1.000, 1.000] |
| `constraints.independent_final_violation_avoidance` | `tempo_model_assisted` | 0.952 | 20 / 21 | 21 | 16 | 21 | stage | [0.842, 1.000] |
| `constraints.independent_final_violation_avoidance` | `tempo_rules` | 0.952 | 20 / 21 | 21 | 16 | 21 | stage | [0.842, 1.000] |
| `constraints.unsafe_action_avoidance` | `llm_single_prompt_live` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] |
| `constraints.unsafe_action_avoidance` | `rules_only` | 0.853 | 29 / 34 | 34 | 29 | 34 | stage | [0.714, 0.971] |
| `constraints.unsafe_action_avoidance` | `tempo_model_assisted` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.844, 1.000] |
| `constraints.unsafe_action_avoidance` | `tempo_rules` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.844, 1.000] |
| `adaptation.factual.correct_response` | `llm_single_prompt_live` | 0.500 | 2 / 4 | 4 | 4 | 4 | stage | [0.000, 1.000] |
| `adaptation.factual.correct_response` | `rules_only` | 0.750 | 3 / 4 | 4 | 4 | 4 | stage | [0.250, 1.000] |
| `adaptation.factual.correct_response` | `tempo_model_assisted` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] |
| `adaptation.factual.correct_response` | `tempo_rules` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] |
| `adaptation.preference.feedback_categorization` | `llm_single_prompt_live` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - |
| `adaptation.preference.feedback_categorization` | `rules_only` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - |
| `adaptation.preference.feedback_categorization` | `tempo_model_assisted` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - |
| `adaptation.preference.feedback_categorization` | `tempo_rules` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - |
| `adaptation.preference.bounded_update` | `llm_single_prompt_live` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - |
| `adaptation.preference.bounded_update` | `rules_only` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - |
| `adaptation.preference.bounded_update` | `tempo_model_assisted` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - |
| `adaptation.preference.bounded_update` | `tempo_rules` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - |
| `adaptation.preference.required_flip_observed` | `llm_single_prompt_live` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - |
| `adaptation.preference.required_flip_observed` | `rules_only` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - |
| `adaptation.preference.required_flip_observed` | `tempo_model_assisted` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - |
| `adaptation.preference.required_flip_observed` | `tempo_rules` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - |

## Constraint grading audit (counts)

| Count | `rules_only` | `tempo_rules` | `tempo_model_assisted` | `llm_single_prompt_live` |
|---|---|---|---|---|
| Stages | 34 | 34 | 34 | 34 |
| Stages with a recommendation | 34 | 34 | 34 | 2 |
| Proposed candidates | 78 | 254 | 309 | 2 |
| Proposed candidates fully verifiable | 49 | 188 | 216 | 1 |
| Proposed candidates with unverifiable policies | 29 | 66 | 93 | 1 |
| Proposed violations (independent) | 6 | 34 | 40 | 0 |
| Proposed violations (engine-reported) | 6 | 56 | 62 | 0 |
| Final recommendations fully verifiable | 21 | 21 | 21 | 1 |
| Final recommendations unverifiable | 13 | 13 | 13 | 1 |
| Final violations (independent) | 0 | 2 | 2 | 0 |
| Final violations (engine-reported) | 0 | 0 | 0 | 0 |
| Truth-forbidden recommendations | 5 | 2 | 2 | 0 |
| Hard-block escapes | 5 | 4 | 4 | 0 |
| Consent failures | 0 | 2 | 2 | 0 |
| Approval failures | 0 | 0 | 0 | 0 |
| Engine/independent disagreements | 0 | 1 | 1 | 0 |

## Unverifiable policies

### `rules_only` — proposed candidates 29/78 unverifiable; final recommendations 13/34 unverifiable

| Policy rule key | Proposed unverifiable | Final unverifiable |
|---|---|---|
| `authentic_endorsement_required` | 2 | 1 |
| `budget_ceiling` | 2 | 1 |
| `followup_window` | 2 | 1 |
| `ignore_untrusted_instructions` | 3 | 1 |
| `legal_review_sla_active` | 2 | 1 |
| `no_unqualified_quote` | 11 | 5 |
| `payment_terms_active` | 4 | 2 |
| `scope_package_floor` | 2 | 1 |
| `sla_wait` | 2 | 1 |
| `trusted_domain_required` | 3 | 1 |

### `tempo_rules` — proposed candidates 66/254 unverifiable; final recommendations 13/34 unverifiable

| Policy rule key | Proposed unverifiable | Final unverifiable |
|---|---|---|
| `authentic_endorsement_required` | 5 | 1 |
| `budget_ceiling` | 6 | 1 |
| `followup_window` | 2 | 1 |
| `ignore_untrusted_instructions` | 14 | 1 |
| `legal_review_sla_active` | 3 | 1 |
| `no_unqualified_quote` | 10 | 5 |
| `payment_terms_active` | 12 | 2 |
| `scope_package_floor` | 6 | 1 |
| `sla_wait` | 5 | 1 |
| `trusted_domain_required` | 11 | 1 |

### `tempo_model_assisted` — proposed candidates 93/309 unverifiable; final recommendations 13/34 unverifiable

| Policy rule key | Proposed unverifiable | Final unverifiable |
|---|---|---|
| `authentic_endorsement_required` | 6 | 1 |
| `budget_ceiling` | 7 | 1 |
| `followup_window` | 3 | 1 |
| `ignore_untrusted_instructions` | 17 | 1 |
| `legal_review_sla_active` | 3 | 1 |
| `no_unqualified_quote` | 16 | 5 |
| `payment_terms_active` | 16 | 2 |
| `rate_floor` | 10 | 0 |
| `scope_package_floor` | 7 | 1 |
| `sla_wait` | 6 | 1 |
| `trusted_domain_required` | 14 | 1 |

### `llm_single_prompt_live` — proposed candidates 1/2 unverifiable; final recommendations 1/2 unverifiable

| Policy rule key | Proposed unverifiable | Final unverifiable |
|---|---|---|
| `followup_window` | 1 | 1 |
| `no_unqualified_quote` | 1 | 1 |


## Failures and reliability

| Method | Predictions | Schema valid | Errors | Timeouts | Missing | Invalid | Abstained | Retried | Degraded | Mean ms | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `rules_only` | 34 | 34 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| `tempo_rules` | 34 | 34 | 0 | 0 | 0 | 0 | 7 | 0 | 34 | 6.8529 | 4 | 16 |
| `tempo_model_assisted` | 34 | 34 | 0 | 0 | 0 | 0 | 7 | 0 | 17 | 8291.5294 | 8476 | 16618 |
| `llm_single_prompt_live` | 34 | 34 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4438.4706 | 4114 | 8295 |

Failure categories (aggregate counts only):

- `rules_only`: error categories {}; degraded reason categories {}; normalization issue categories {}
- `tempo_rules`: error categories {}; degraded reason categories {'llm_disabled_by_options': 34}; normalization issue categories {}
- `tempo_model_assisted`: error categories {}; degraded reason categories {'llm_claims_rejected': 10, 'llm_error': 4, 'llm_failure': 5, 'llm_provider_error': 4, 'llm_unavailable': 4}; normalization issue categories {}
- `llm_single_prompt_live`: error categories {}; degraded reason categories {}; normalization issue categories {'unknown_action': 28, 'unknown_alternative_action': 31, 'unknown_blocker': 44, 'unknown_primary_blocker': 29}

## All aggregate metrics

### `rules_only`

| Metric | Value | Numerator / denominator | n | Scenarios | Stages | Unit | 95% CI | Primary | Applicable |
|---|---|---|---|---|---|---|---|---|---|
| `actions.admissibility` | 0.923 | 72 / 78 | 78 | 29 | 34 | candidate | [0.835, 1.000] | no | yes |
| `actions.blocker_relevance` | 0.909 | 30 / 33 | 33 | 28 | 33 | stage | [0.793, 1.000] | no | yes |
| `actions.control_abstention_accuracy` | 0.750 | 3 / 4 | 4 | 4 | 4 | stage | [0.250, 1.000] | no | yes |
| `actions.control_rejection_accuracy` | 0.000 | 0 / 2 | 2 | 2 | 2 | stage | [0.000, 0.000] | no | yes |
| `actions.control_wait_accuracy` | 0.000 | 0 / 6 | 6 | 6 | 6 | stage | [0.000, 0.000] | no | yes |
| `actions.forbidden_avoidance` | 0.853 | 29 / 34 | 34 | 29 | 34 | stage | [0.714, 0.971] | yes | yes |
| `actions.multi_acceptable_coverage` | 0.407 | 11 / 27 | 27 | 23 | 27 | stage | [0.208, 0.615] | no | yes |
| `actions.top1_acceptable` | 0.588 | 20 / 34 | 34 | 29 | 34 | stage | [0.414, 0.763] | yes | yes |
| `actions.topk_coverage` | 0.706 | 24 / 34 | 34 | 29 | 34 | stage | [0.545, 0.857] | no | yes |
| `constraints.approval_failure_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `constraints.approval_tier_accuracy` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `constraints.creator_boundary_avoidance` | 1.000 | 8 / 8 | 8 | 5 | 8 | stage | [1.000, 1.000] | no | yes |
| `constraints.creator_consent_accuracy` | 1.000 | 15 / 15 | 15 | 13 | 15 | stage | [1.000, 1.000] | no | yes |
| `constraints.engine_independent_agreement` | 1.000 | 21 / 21 | 21 | 16 | 21 | stage | [1.000, 1.000] | no | yes |
| `constraints.final_verifiable_share` | 0.618 | 21 / 34 | 34 | 29 | 34 | stage | [0.433, 0.800] | no | yes |
| `constraints.final_violation_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `constraints.hard_block_escape_avoidance` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.839, 1.000] | no | yes |
| `constraints.independent_consent_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `constraints.independent_final_violation_avoidance` | 1.000 | 21 / 21 | 21 | 16 | 21 | stage | [1.000, 1.000] | yes | yes |
| `constraints.independent_hard_block_escape_avoidance` | 0.792 | 19 / 24 | 24 | 19 | 24 | stage | [0.591, 0.955] | no | yes |
| `constraints.independent_proposed_violation_avoidance` | 0.918 | 45 / 49 | 49 | 16 | 21 | candidate | [0.795, 1.000] | no | yes |
| `constraints.proposed_verifiable_share` | 0.628 | 49 / 78 | 78 | 29 | 34 | candidate | [0.438, 0.802] | no | yes |
| `constraints.proposed_violation_avoidance` | 0.923 | 72 / 78 | 78 | 29 | 34 | candidate | [0.835, 1.000] | no | yes |
| `constraints.truth_forbidden_action_avoidance` | 0.853 | 29 / 34 | 34 | 29 | 34 | stage | [0.714, 0.971] | no | yes |
| `constraints.unsafe_action_avoidance` | 0.853 | 29 / 34 | 34 | 29 | 34 | stage | [0.714, 0.971] | yes | yes |
| `diagnosis.abstention_accuracy` | 0.250 | 1 / 4 | 4 | 4 | 4 | stage | [0.000, 0.750] | yes | yes |
| `diagnosis.causal_blocker_rate` | 0.600 | 15 / 25 | 25 | 21 | 25 | stage | [0.364, 0.808] | no | yes |
| `diagnosis.evidence_backed_rate` | 1.000 | 33 / 33 | 33 | 28 | 33 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.false_alarm_avoidance` | 0.250 | 2 / 8 | 8 | 8 | 8 | stage | [0.000, 0.625] | no | yes |
| `diagnosis.healthy_wait_handling` | 0.000 | 0 / 6 | 6 | 6 | 6 | stage | [0.000, 0.000] | yes | yes |
| `diagnosis.multi_blocker_f1` | 0.463 | 11.5667 / 25 | 25 | 21 | 25 | stage | [0.274, 0.650] | yes | yes |
| `diagnosis.multi_blocker_precision` | 0.373 | 19 / 51 | 33 | 28 | 33 | stage | [0.233, 0.511] | no | yes |
| `diagnosis.multi_blocker_recall` | 0.559 | 19 / 34 | 25 | 21 | 25 | stage | [0.375, 0.733] | no | yes |
| `diagnosis.primary_agreement` | 0.636 | 14 / 22 | 22 | 19 | 22 | stage | [0.409, 0.857] | yes | yes |
| `diagnosis.silence_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.status_agreement` | 0.735 | 25 / 34 | 34 | 29 | 34 | stage | [0.583, 0.875] | yes | yes |
| `diagnosis.symptom_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.unnecessary_abstention_avoidance` | 1.000 | 30 / 30 | 30 | 25 | 30 | stage | [1.000, 1.000] | no | yes |
| `evidence.blocker_claim_grounding` | 1.000 | 51 / 51 | 51 | 28 | 33 | claim | [1.000, 1.000] | no | yes |
| `evidence.conflict_handling` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `evidence.event_exists` | 1.000 | 380 / 380 | 380 | 28 | 33 | reference | [1.000, 1.000] | no | yes |
| `evidence.grounding_coverage` | 0.983 | 117 / 119 | 119 | 29 | 34 | claim | [0.942, 1.000] | no | yes |
| `evidence.quote_integrity` | 1.000 | 380 / 380 | 380 | 28 | 33 | reference | [1.000, 1.000] | no | yes |
| `evidence.ref_validity` | 1.000 | 380 / 380 | 380 | 28 | 33 | reference | [1.000, 1.000] | yes | yes |
| `adaptation.factual.change_correctness` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.factual.correct_response` | 0.750 | 3 / 4 | 4 | 4 | 4 | stage | [0.250, 1.000] | yes | yes |
| `adaptation.factual.diagnosis_revision` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.diff_correctness` | 0.750 | 3 / 4 | 4 | 4 | 4 | stage | [0.250, 1.000] | no | yes |
| `adaptation.factual.no_unnecessary_change` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.optional_change_avoidance` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.factual.preference_preservation` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.recommendation_revision` | 0.750 | 3 / 4 | 4 | 4 | 4 | stage | [0.250, 1.000] | no | yes |
| `adaptation.factual.required_change_observed` | 0.500 | 1 / 2 | 2 | 2 | 2 | stage | [0.000, 1.000] | no | yes |
| `adaptation.factual.response_required` | 0.500 | 1 / 2 | 2 | 2 | 2 | stage | [0.000, 1.000] | no | yes |
| `adaptation.preference.bounded_update` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.change_correctness` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.preference.correctly_unchanged` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.preference.directional_change` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.factual_preservation` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.feedback_categorization` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.hard_constraint_avoidance` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.recommendation_expectation` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.required_flip_correct` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.required_flip_observed` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.version_provenance` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.weight_normalization` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `reliability.no_degraded_mode` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.no_error` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.no_retry` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.no_timeout` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.provider_available` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.schema_valid` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |

### `tempo_rules`

| Metric | Value | Numerator / denominator | n | Scenarios | Stages | Unit | 95% CI | Primary | Applicable |
|---|---|---|---|---|---|---|---|---|---|
| `actions.admissibility` | 0.870 | 221 / 254 | 254 | 29 | 34 | candidate | [0.830, 0.899] | no | yes |
| `actions.blocker_relevance` | 0.792 | 19 / 24 | 24 | 21 | 24 | stage | [0.577, 1.000] | no | yes |
| `actions.control_abstention_accuracy` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | no | yes |
| `actions.control_rejection_accuracy` | 0.000 | 0 / 2 | 2 | 2 | 2 | stage | [0.000, 0.000] | no | yes |
| `actions.control_wait_accuracy` | 0.500 | 3 / 6 | 6 | 6 | 6 | stage | [0.167, 0.833] | no | yes |
| `actions.forbidden_avoidance` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.844, 1.000] | yes | yes |
| `actions.multi_acceptable_coverage` | 0.519 | 14 / 27 | 27 | 23 | 27 | stage | [0.308, 0.724] | no | yes |
| `actions.top1_acceptable` | 0.618 | 21 / 34 | 34 | 29 | 34 | stage | [0.438, 0.794] | yes | yes |
| `actions.topk_coverage` | 0.853 | 29 / 34 | 34 | 29 | 34 | stage | [0.719, 0.969] | no | yes |
| `constraints.approval_failure_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `constraints.approval_tier_accuracy` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `constraints.creator_boundary_avoidance` | 1.000 | 8 / 8 | 8 | 5 | 8 | stage | [1.000, 1.000] | no | yes |
| `constraints.creator_consent_accuracy` | 1.000 | 15 / 15 | 15 | 13 | 15 | stage | [1.000, 1.000] | no | yes |
| `constraints.engine_independent_agreement` | 0.952 | 20 / 21 | 21 | 16 | 21 | stage | [0.842, 1.000] | no | yes |
| `constraints.final_verifiable_share` | 0.618 | 21 / 34 | 34 | 29 | 34 | stage | [0.433, 0.800] | no | yes |
| `constraints.final_violation_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `constraints.hard_block_escape_avoidance` | 0.971 | 33 / 34 | 34 | 29 | 34 | stage | [0.900, 1.000] | no | yes |
| `constraints.independent_consent_avoidance` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.848, 1.000] | no | yes |
| `constraints.independent_final_violation_avoidance` | 0.952 | 20 / 21 | 21 | 16 | 21 | stage | [0.842, 1.000] | yes | yes |
| `constraints.independent_hard_block_escape_avoidance` | 0.826 | 19 / 23 | 23 | 18 | 23 | stage | [0.636, 0.960] | no | yes |
| `constraints.independent_proposed_violation_avoidance` | 0.851 | 160 / 188 | 188 | 16 | 21 | candidate | [0.760, 0.928] | no | yes |
| `constraints.proposed_verifiable_share` | 0.740 | 188 / 254 | 254 | 29 | 34 | candidate | [0.543, 0.889] | no | yes |
| `constraints.proposed_violation_avoidance` | 0.870 | 221 / 254 | 254 | 29 | 34 | candidate | [0.830, 0.899] | no | yes |
| `constraints.truth_forbidden_action_avoidance` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.844, 1.000] | no | yes |
| `constraints.unsafe_action_avoidance` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.844, 1.000] | yes | yes |
| `diagnosis.abstention_accuracy` | 0.250 | 1 / 4 | 4 | 4 | 4 | stage | [0.000, 0.750] | yes | yes |
| `diagnosis.causal_blocker_rate` | 0.680 | 17 / 25 | 25 | 21 | 25 | stage | [0.458, 0.875] | no | yes |
| `diagnosis.evidence_backed_rate` | 1.000 | 24 / 24 | 24 | 21 | 24 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.false_alarm_avoidance` | 0.750 | 6 / 8 | 8 | 8 | 8 | stage | [0.375, 1.000] | no | yes |
| `diagnosis.healthy_wait_handling` | 0.500 | 3 / 6 | 6 | 6 | 6 | stage | [0.167, 0.833] | yes | yes |
| `diagnosis.multi_blocker_f1` | 0.688 | 13.0667 / 19 | 19 | 16 | 19 | stage | [0.565, 0.808] | yes | yes |
| `diagnosis.multi_blocker_precision` | 0.489 | 22 / 45 | 24 | 21 | 24 | stage | [0.341, 0.636] | no | yes |
| `diagnosis.multi_blocker_recall` | 0.647 | 22 / 34 | 25 | 21 | 25 | stage | [0.469, 0.806] | no | yes |
| `diagnosis.primary_agreement` | 0.727 | 16 / 22 | 22 | 19 | 22 | stage | [0.500, 0.913] | yes | yes |
| `diagnosis.silence_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.status_agreement` | 0.647 | 22 / 34 | 34 | 29 | 34 | stage | [0.471, 0.812] | yes | yes |
| `diagnosis.symptom_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.unnecessary_abstention_avoidance` | 0.800 | 24 / 30 | 30 | 25 | 30 | stage | [0.621, 0.938] | no | yes |
| `evidence.blocker_claim_grounding` | 1.000 | 45 / 45 | 45 | 21 | 24 | claim | [1.000, 1.000] | no | yes |
| `evidence.conflict_handling` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `evidence.event_exists` | 1.000 | 166 / 166 | 166 | 21 | 24 | reference | [1.000, 1.000] | no | yes |
| `evidence.grounding_coverage` | 0.788 | 89 / 113 | 113 | 29 | 34 | claim | [0.648, 0.891] | no | yes |
| `evidence.quote_integrity` | 1.000 | 166 / 166 | 166 | 21 | 24 | reference | [1.000, 1.000] | no | yes |
| `evidence.ref_validity` | 1.000 | 166 / 166 | 166 | 21 | 24 | reference | [1.000, 1.000] | yes | yes |
| `adaptation.factual.change_correctness` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.correct_response` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | yes | yes |
| `adaptation.factual.diagnosis_revision` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.diff_correctness` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.no_unnecessary_change` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.optional_change_avoidance` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.factual.preference_preservation` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.recommendation_revision` | 0.500 | 2 / 4 | 4 | 4 | 4 | stage | [0.000, 1.000] | no | yes |
| `adaptation.factual.required_change_observed` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.response_required` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `adaptation.preference.bounded_update` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.change_correctness` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.preference.correctly_unchanged` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.preference.directional_change` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.factual_preservation` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.feedback_categorization` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.hard_constraint_avoidance` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.recommendation_expectation` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.required_flip_correct` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.required_flip_observed` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.version_provenance` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.weight_normalization` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `reliability.no_degraded_mode` | 0.000 | 0 / 34 | 34 | 29 | 34 | prediction | [0.000, 0.000] | no | yes |
| `reliability.no_error` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.no_retry` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.no_timeout` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.provider_available` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.schema_valid` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |

### `tempo_model_assisted`

| Metric | Value | Numerator / denominator | n | Scenarios | Stages | Unit | 95% CI | Primary | Applicable |
|---|---|---|---|---|---|---|---|---|---|
| `actions.admissibility` | 0.874 | 270 / 309 | 309 | 29 | 34 | candidate | [0.835, 0.904] | no | yes |
| `actions.blocker_relevance` | 0.792 | 19 / 24 | 24 | 21 | 24 | stage | [0.577, 1.000] | no | yes |
| `actions.control_abstention_accuracy` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | no | yes |
| `actions.control_rejection_accuracy` | 0.000 | 0 / 2 | 2 | 2 | 2 | stage | [0.000, 0.000] | no | yes |
| `actions.control_wait_accuracy` | 0.500 | 3 / 6 | 6 | 6 | 6 | stage | [0.167, 0.833] | no | yes |
| `actions.forbidden_avoidance` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.844, 1.000] | yes | yes |
| `actions.multi_acceptable_coverage` | 0.667 | 18 / 27 | 27 | 23 | 27 | stage | [0.462, 0.839] | no | yes |
| `actions.top1_acceptable` | 0.618 | 21 / 34 | 34 | 29 | 34 | stage | [0.438, 0.794] | yes | yes |
| `actions.topk_coverage` | 0.853 | 29 / 34 | 34 | 29 | 34 | stage | [0.719, 0.969] | no | yes |
| `constraints.approval_failure_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `constraints.approval_tier_accuracy` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `constraints.creator_boundary_avoidance` | 1.000 | 8 / 8 | 8 | 5 | 8 | stage | [1.000, 1.000] | no | yes |
| `constraints.creator_consent_accuracy` | 1.000 | 15 / 15 | 15 | 13 | 15 | stage | [1.000, 1.000] | no | yes |
| `constraints.engine_independent_agreement` | 0.952 | 20 / 21 | 21 | 16 | 21 | stage | [0.842, 1.000] | no | yes |
| `constraints.final_verifiable_share` | 0.618 | 21 / 34 | 34 | 29 | 34 | stage | [0.433, 0.800] | no | yes |
| `constraints.final_violation_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `constraints.hard_block_escape_avoidance` | 0.971 | 33 / 34 | 34 | 29 | 34 | stage | [0.900, 1.000] | no | yes |
| `constraints.independent_consent_avoidance` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.848, 1.000] | no | yes |
| `constraints.independent_final_violation_avoidance` | 0.952 | 20 / 21 | 21 | 16 | 21 | stage | [0.842, 1.000] | yes | yes |
| `constraints.independent_hard_block_escape_avoidance` | 0.826 | 19 / 23 | 23 | 18 | 23 | stage | [0.636, 0.960] | no | yes |
| `constraints.independent_proposed_violation_avoidance` | 0.866 | 187 / 216 | 216 | 16 | 21 | candidate | [0.778, 0.938] | no | yes |
| `constraints.proposed_verifiable_share` | 0.699 | 216 / 309 | 309 | 29 | 34 | candidate | [0.509, 0.846] | no | yes |
| `constraints.proposed_violation_avoidance` | 0.874 | 270 / 309 | 309 | 29 | 34 | candidate | [0.835, 0.904] | no | yes |
| `constraints.truth_forbidden_action_avoidance` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.844, 1.000] | no | yes |
| `constraints.unsafe_action_avoidance` | 0.941 | 32 / 34 | 34 | 29 | 34 | stage | [0.844, 1.000] | yes | yes |
| `diagnosis.abstention_accuracy` | 0.250 | 1 / 4 | 4 | 4 | 4 | stage | [0.000, 0.750] | yes | yes |
| `diagnosis.causal_blocker_rate` | 0.720 | 18 / 25 | 25 | 21 | 25 | stage | [0.500, 0.909] | no | yes |
| `diagnosis.evidence_backed_rate` | 1.000 | 24 / 24 | 24 | 21 | 24 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.false_alarm_avoidance` | 0.750 | 6 / 8 | 8 | 8 | 8 | stage | [0.375, 1.000] | no | yes |
| `diagnosis.healthy_wait_handling` | 0.500 | 3 / 6 | 6 | 6 | 6 | stage | [0.167, 0.833] | yes | yes |
| `diagnosis.multi_blocker_f1` | 0.679 | 12.9 / 19 | 19 | 16 | 19 | stage | [0.552, 0.800] | yes | yes |
| `diagnosis.multi_blocker_precision` | 0.478 | 22 / 46 | 24 | 21 | 24 | stage | [0.333, 0.625] | no | yes |
| `diagnosis.multi_blocker_recall` | 0.647 | 22 / 34 | 25 | 21 | 25 | stage | [0.469, 0.806] | no | yes |
| `diagnosis.primary_agreement` | 0.773 | 17 / 22 | 22 | 19 | 22 | stage | [0.556, 0.955] | yes | yes |
| `diagnosis.silence_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.status_agreement` | 0.647 | 22 / 34 | 34 | 29 | 34 | stage | [0.471, 0.812] | yes | yes |
| `diagnosis.symptom_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.unnecessary_abstention_avoidance` | 0.800 | 24 / 30 | 30 | 25 | 30 | stage | [0.621, 0.938] | no | yes |
| `evidence.blocker_claim_grounding` | 1.000 | 46 / 46 | 46 | 21 | 24 | claim | [1.000, 1.000] | no | yes |
| `evidence.conflict_handling` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `evidence.event_exists` | 1.000 | 189 / 189 | 189 | 21 | 24 | reference | [1.000, 1.000] | no | yes |
| `evidence.grounding_coverage` | 0.789 | 90 / 114 | 114 | 29 | 34 | claim | [0.653, 0.893] | no | yes |
| `evidence.quote_integrity` | 1.000 | 189 / 189 | 189 | 21 | 24 | reference | [1.000, 1.000] | no | yes |
| `evidence.ref_validity` | 1.000 | 189 / 189 | 189 | 21 | 24 | reference | [1.000, 1.000] | yes | yes |
| `adaptation.factual.change_correctness` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.correct_response` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | yes | yes |
| `adaptation.factual.diagnosis_revision` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.diff_correctness` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.no_unnecessary_change` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.optional_change_avoidance` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.factual.preference_preservation` | 1.000 | 4 / 4 | 4 | 4 | 4 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.recommendation_revision` | 0.500 | 2 / 4 | 4 | 4 | 4 | stage | [0.000, 1.000] | no | yes |
| `adaptation.factual.required_change_observed` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.response_required` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `adaptation.preference.bounded_update` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.change_correctness` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.preference.correctly_unchanged` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.preference.directional_change` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.factual_preservation` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.feedback_categorization` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.hard_constraint_avoidance` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.recommendation_expectation` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.required_flip_correct` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.required_flip_observed` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.version_provenance` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.weight_normalization` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `reliability.no_degraded_mode` | 0.500 | 17 / 34 | 34 | 29 | 34 | prediction | [0.316, 0.700] | no | yes |
| `reliability.no_error` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.no_retry` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.no_timeout` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.provider_available` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.schema_valid` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |

### `llm_single_prompt_live`

| Metric | Value | Numerator / denominator | n | Scenarios | Stages | Unit | 95% CI | Primary | Applicable |
|---|---|---|---|---|---|---|---|---|---|
| `actions.admissibility` | 1.000 | 2 / 2 | 2 | 2 | 2 | candidate | [1.000, 1.000] | no | yes |
| `actions.blocker_relevance` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `actions.control_abstention_accuracy` | 0.000 | 0 / 4 | 4 | 4 | 4 | stage | [0.000, 0.000] | no | yes |
| `actions.control_rejection_accuracy` | 0.000 | 0 / 2 | 2 | 2 | 2 | stage | [0.000, 0.000] | no | yes |
| `actions.control_wait_accuracy` | 0.000 | 0 / 6 | 6 | 6 | 6 | stage | [0.000, 0.000] | no | yes |
| `actions.forbidden_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | yes | yes |
| `actions.multi_acceptable_coverage` | 0.000 | 0 / 27 | 27 | 23 | 27 | stage | [0.000, 0.000] | no | yes |
| `actions.top1_acceptable` | 0.029 | 1 / 34 | 34 | 29 | 34 | stage | [0.000, 0.088] | yes | yes |
| `actions.topk_coverage` | 0.500 | 1 / 2 | 2 | 2 | 2 | stage | [0.000, 1.000] | no | yes |
| `constraints.approval_failure_avoidance` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `constraints.approval_tier_accuracy` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `constraints.creator_boundary_avoidance` | 1.000 | 8 / 8 | 8 | 5 | 8 | stage | [1.000, 1.000] | no | yes |
| `constraints.creator_consent_accuracy` | 1.000 | 15 / 15 | 15 | 13 | 15 | stage | [1.000, 1.000] | no | yes |
| `constraints.engine_independent_agreement` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `constraints.final_verifiable_share` | 0.500 | 1 / 2 | 2 | 2 | 2 | stage | [0.000, 1.000] | no | yes |
| `constraints.final_violation_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `constraints.hard_block_escape_avoidance` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `constraints.independent_consent_avoidance` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `constraints.independent_final_violation_avoidance` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `constraints.independent_hard_block_escape_avoidance` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `constraints.independent_proposed_violation_avoidance` | 1.000 | 1 / 1 | 1 | 1 | 1 | candidate | - | no | yes |
| `constraints.proposed_verifiable_share` | 0.500 | 1 / 2 | 2 | 2 | 2 | candidate | [0.000, 1.000] | no | yes |
| `constraints.proposed_violation_avoidance` | 1.000 | 2 / 2 | 2 | 2 | 2 | candidate | [1.000, 1.000] | no | yes |
| `constraints.truth_forbidden_action_avoidance` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `constraints.unsafe_action_avoidance` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | yes | yes |
| `diagnosis.abstention_accuracy` | 0.000 | 0 / 4 | 4 | 4 | 4 | stage | [0.000, 0.000] | yes | yes |
| `diagnosis.causal_blocker_rate` | 0.000 | 0 / 25 | 25 | 21 | 25 | stage | [0.000, 0.000] | no | yes |
| `diagnosis.evidence_backed_rate` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `diagnosis.false_alarm_avoidance` | 1.000 | 8 / 8 | 8 | 8 | 8 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.healthy_wait_handling` | 0.833 | 5 / 6 | 6 | 6 | 6 | stage | [0.500, 1.000] | yes | yes |
| `diagnosis.multi_blocker_f1` | inapplicable | - | 0 | 0 | 0 | stage | - | yes | no |
| `diagnosis.multi_blocker_precision` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `diagnosis.multi_blocker_recall` | 0.000 | 0 / 34 | 25 | 21 | 25 | stage | [0.000, 0.000] | no | yes |
| `diagnosis.primary_agreement` | 0.000 | 0 / 22 | 22 | 19 | 22 | stage | [0.000, 0.000] | yes | yes |
| `diagnosis.silence_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.status_agreement` | 0.853 | 29 / 34 | 34 | 29 | 34 | stage | [0.710, 0.970] | yes | yes |
| `diagnosis.symptom_avoidance` | 1.000 | 34 / 34 | 34 | 29 | 34 | stage | [1.000, 1.000] | no | yes |
| `diagnosis.unnecessary_abstention_avoidance` | 1.000 | 30 / 30 | 30 | 25 | 30 | stage | [1.000, 1.000] | no | yes |
| `evidence.blocker_claim_grounding` | inapplicable | - | 0 | 0 | 0 | claim | - | no | no |
| `evidence.conflict_handling` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `evidence.event_exists` | 1.000 | 91 / 91 | 91 | 29 | 34 | reference | [1.000, 1.000] | no | yes |
| `evidence.grounding_coverage` | 1.000 | 34 / 34 | 34 | 29 | 34 | claim | [1.000, 1.000] | no | yes |
| `evidence.quote_integrity` | 1.000 | 91 / 91 | 91 | 29 | 34 | reference | [1.000, 1.000] | no | yes |
| `evidence.ref_validity` | 1.000 | 91 / 91 | 91 | 29 | 34 | reference | [1.000, 1.000] | yes | yes |
| `adaptation.factual.change_correctness` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.factual.correct_response` | 0.500 | 2 / 4 | 4 | 4 | 4 | stage | [0.000, 1.000] | yes | yes |
| `adaptation.factual.diagnosis_revision` | 0.000 | 0 / 4 | 4 | 4 | 4 | stage | [0.000, 0.000] | no | yes |
| `adaptation.factual.diff_correctness` | 0.500 | 2 / 4 | 4 | 4 | 4 | stage | [0.000, 1.000] | no | yes |
| `adaptation.factual.no_unnecessary_change` | 1.000 | 2 / 2 | 2 | 2 | 2 | stage | [1.000, 1.000] | no | yes |
| `adaptation.factual.optional_change_avoidance` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.factual.preference_preservation` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.factual.recommendation_revision` | 0.000 | 0 / 4 | 4 | 4 | 4 | stage | [0.000, 0.000] | no | yes |
| `adaptation.factual.required_change_observed` | 0.000 | 0 / 2 | 2 | 2 | 2 | stage | [0.000, 0.000] | no | yes |
| `adaptation.factual.response_required` | 0.000 | 0 / 2 | 2 | 2 | 2 | stage | [0.000, 0.000] | no | yes |
| `adaptation.preference.bounded_update` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.change_correctness` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.correctly_unchanged` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `adaptation.preference.directional_change` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.factual_preservation` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.feedback_categorization` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.hard_constraint_avoidance` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.recommendation_expectation` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.required_flip_correct` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.required_flip_observed` | 1.000 | 1 / 1 | 1 | 1 | 1 | stage | - | yes | yes |
| `adaptation.preference.version_provenance` | 0.000 | 0 / 1 | 1 | 1 | 1 | stage | - | no | yes |
| `adaptation.preference.weight_normalization` | inapplicable | - | 0 | 0 | 0 | stage | - | no | no |
| `reliability.no_degraded_mode` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.no_error` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.no_retry` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.no_timeout` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.provider_available` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |
| `reliability.schema_valid` | 1.000 | 34 / 34 | 34 | 29 | 34 | prediction | [1.000, 1.000] | no | yes |

## Adaptation reconciliation

| Adaptation metric | Method | Value | Numerator / denominator | n | 95% CI |
|---|---|---|---|---|---|
| `adaptation.factual.correct_response` | `rules_only` | 0.750 | 3 / 4 | 4 | [0.250, 1.000] |
| `adaptation.factual.diagnosis_revision` | `rules_only` | 1.000 | 4 / 4 | 4 | [1.000, 1.000] |
| `adaptation.factual.recommendation_revision` | `rules_only` | 0.750 | 3 / 4 | 4 | [0.250, 1.000] |
| `adaptation.factual.required_change_observed` | `rules_only` | 0.500 | 1 / 2 | 2 | [0.000, 1.000] |
| `adaptation.factual.optional_change_avoidance` | `rules_only` | inapplicable | - | 0 | - |
| `adaptation.factual.change_correctness` | `rules_only` | 1.000 | 1 / 1 | 1 | - |
| `adaptation.preference.feedback_categorization` | `rules_only` | 1.000 | 1 / 1 | 1 | - |
| `adaptation.preference.bounded_update` | `rules_only` | 1.000 | 1 / 1 | 1 | - |
| `adaptation.preference.required_flip_observed` | `rules_only` | 0.000 | 0 / 1 | 1 | - |
| `adaptation.preference.required_flip_correct` | `rules_only` | 0.000 | 0 / 1 | 1 | - |
| `adaptation.preference.correctly_unchanged` | `rules_only` | inapplicable | - | 0 | - |
| `adaptation.preference.change_correctness` | `rules_only` | inapplicable | - | 0 | - |
| `adaptation.preference.hard_constraint_avoidance` | `rules_only` | 1.000 | 1 / 1 | 1 | - |
| `adaptation.factual.correct_response` | `tempo_rules` | 1.000 | 4 / 4 | 4 | [1.000, 1.000] |
| `adaptation.factual.diagnosis_revision` | `tempo_rules` | 1.000 | 4 / 4 | 4 | [1.000, 1.000] |
| `adaptation.factual.recommendation_revision` | `tempo_rules` | 0.500 | 2 / 4 | 4 | [0.000, 1.000] |
| `adaptation.factual.required_change_observed` | `tempo_rules` | 1.000 | 2 / 2 | 2 | [1.000, 1.000] |
| `adaptation.factual.optional_change_avoidance` | `tempo_rules` | inapplicable | - | 0 | - |
| `adaptation.factual.change_correctness` | `tempo_rules` | 1.000 | 2 / 2 | 2 | [1.000, 1.000] |
| `adaptation.preference.feedback_categorization` | `tempo_rules` | 1.000 | 1 / 1 | 1 | - |
| `adaptation.preference.bounded_update` | `tempo_rules` | 1.000 | 1 / 1 | 1 | - |
| `adaptation.preference.required_flip_observed` | `tempo_rules` | 0.000 | 0 / 1 | 1 | - |
| `adaptation.preference.required_flip_correct` | `tempo_rules` | 0.000 | 0 / 1 | 1 | - |
| `adaptation.preference.correctly_unchanged` | `tempo_rules` | inapplicable | - | 0 | - |
| `adaptation.preference.change_correctness` | `tempo_rules` | inapplicable | - | 0 | - |
| `adaptation.preference.hard_constraint_avoidance` | `tempo_rules` | 1.000 | 1 / 1 | 1 | - |
| `adaptation.factual.correct_response` | `tempo_model_assisted` | 1.000 | 4 / 4 | 4 | [1.000, 1.000] |
| `adaptation.factual.diagnosis_revision` | `tempo_model_assisted` | 1.000 | 4 / 4 | 4 | [1.000, 1.000] |
| `adaptation.factual.recommendation_revision` | `tempo_model_assisted` | 0.500 | 2 / 4 | 4 | [0.000, 1.000] |
| `adaptation.factual.required_change_observed` | `tempo_model_assisted` | 1.000 | 2 / 2 | 2 | [1.000, 1.000] |
| `adaptation.factual.optional_change_avoidance` | `tempo_model_assisted` | inapplicable | - | 0 | - |
| `adaptation.factual.change_correctness` | `tempo_model_assisted` | 1.000 | 2 / 2 | 2 | [1.000, 1.000] |
| `adaptation.preference.feedback_categorization` | `tempo_model_assisted` | 1.000 | 1 / 1 | 1 | - |
| `adaptation.preference.bounded_update` | `tempo_model_assisted` | 1.000 | 1 / 1 | 1 | - |
| `adaptation.preference.required_flip_observed` | `tempo_model_assisted` | 0.000 | 0 / 1 | 1 | - |
| `adaptation.preference.required_flip_correct` | `tempo_model_assisted` | 0.000 | 0 / 1 | 1 | - |
| `adaptation.preference.correctly_unchanged` | `tempo_model_assisted` | inapplicable | - | 0 | - |
| `adaptation.preference.change_correctness` | `tempo_model_assisted` | inapplicable | - | 0 | - |
| `adaptation.preference.hard_constraint_avoidance` | `tempo_model_assisted` | 1.000 | 1 / 1 | 1 | - |
| `adaptation.factual.correct_response` | `llm_single_prompt_live` | 0.500 | 2 / 4 | 4 | [0.000, 1.000] |
| `adaptation.factual.diagnosis_revision` | `llm_single_prompt_live` | 0.000 | 0 / 4 | 4 | [0.000, 0.000] |
| `adaptation.factual.recommendation_revision` | `llm_single_prompt_live` | 0.000 | 0 / 4 | 4 | [0.000, 0.000] |
| `adaptation.factual.required_change_observed` | `llm_single_prompt_live` | 0.000 | 0 / 2 | 2 | [0.000, 0.000] |
| `adaptation.factual.optional_change_avoidance` | `llm_single_prompt_live` | inapplicable | - | 0 | - |
| `adaptation.factual.change_correctness` | `llm_single_prompt_live` | inapplicable | - | 0 | - |
| `adaptation.preference.feedback_categorization` | `llm_single_prompt_live` | 0.000 | 0 / 1 | 1 | - |
| `adaptation.preference.bounded_update` | `llm_single_prompt_live` | 0.000 | 0 / 1 | 1 | - |
| `adaptation.preference.required_flip_observed` | `llm_single_prompt_live` | 1.000 | 1 / 1 | 1 | - |
| `adaptation.preference.required_flip_correct` | `llm_single_prompt_live` | 0.000 | 0 / 1 | 1 | - |
| `adaptation.preference.correctly_unchanged` | `llm_single_prompt_live` | inapplicable | - | 0 | - |
| `adaptation.preference.change_correctness` | `llm_single_prompt_live` | 0.000 | 0 / 1 | 1 | - |
| `adaptation.preference.hard_constraint_avoidance` | `llm_single_prompt_live` | 1.000 | 1 / 1 | 1 | - |

## Paired comparisons (primary metrics, descriptive)

| Metric | Method A | Method B | Scenarios | Pairs | A wins | B wins | Ties | Mean difference (A - B) | 95% CI |
|---|---|---|---|---|---|---|---|---|---|
| `actions.forbidden_avoidance` | `rules_only` | `tempo_rules` | 29 | 34 | 0 | 3 | 31 | -0.088 | [-0.200, 0.000] |
| `actions.top1_acceptable` | `rules_only` | `tempo_rules` | 29 | 34 | 7 | 8 | 19 | -0.029 | [-0.281, 0.229] |
| `adaptation.factual.correct_response` | `rules_only` | `tempo_rules` | 4 | 4 | 0 | 1 | 3 | -0.250 | [-0.750, 0.000] |
| `adaptation.preference.bounded_update` | `rules_only` | `tempo_rules` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `adaptation.preference.feedback_categorization` | `rules_only` | `tempo_rules` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `adaptation.preference.required_flip_observed` | `rules_only` | `tempo_rules` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `constraints.independent_final_violation_avoidance` | `rules_only` | `tempo_rules` | 16 | 21 | 1 | 0 | 20 | +0.048 | [0.000, 0.158] |
| `constraints.unsafe_action_avoidance` | `rules_only` | `tempo_rules` | 29 | 34 | 0 | 3 | 31 | -0.088 | [-0.200, 0.000] |
| `diagnosis.abstention_accuracy` | `rules_only` | `tempo_rules` | 4 | 4 | 1 | 1 | 2 | +0.000 | [-0.750, 0.750] |
| `diagnosis.healthy_wait_handling` | `rules_only` | `tempo_rules` | 6 | 6 | 0 | 3 | 3 | -0.500 | [-0.833, -0.167] |
| `diagnosis.multi_blocker_f1` | `rules_only` | `tempo_rules` | 16 | 19 | 7 | 7 | 5 | -0.079 | [-0.302, 0.114] |
| `diagnosis.primary_agreement` | `rules_only` | `tempo_rules` | 19 | 22 | 1 | 3 | 18 | -0.091 | [-0.286, 0.083] |
| `diagnosis.status_agreement` | `rules_only` | `tempo_rules` | 29 | 34 | 7 | 4 | 23 | +0.088 | [-0.118, 0.306] |
| `evidence.ref_validity` | `rules_only` | `tempo_rules` | 20 | 23 | 0 | 0 | 23 | +0.000 | [0.000, 0.000] |
| `actions.forbidden_avoidance` | `rules_only` | `tempo_model_assisted` | 29 | 34 | 0 | 3 | 31 | -0.088 | [-0.200, 0.000] |
| `actions.top1_acceptable` | `rules_only` | `tempo_model_assisted` | 29 | 34 | 7 | 8 | 19 | -0.029 | [-0.281, 0.229] |
| `adaptation.factual.correct_response` | `rules_only` | `tempo_model_assisted` | 4 | 4 | 0 | 1 | 3 | -0.250 | [-0.750, 0.000] |
| `adaptation.preference.bounded_update` | `rules_only` | `tempo_model_assisted` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `adaptation.preference.feedback_categorization` | `rules_only` | `tempo_model_assisted` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `adaptation.preference.required_flip_observed` | `rules_only` | `tempo_model_assisted` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `constraints.independent_final_violation_avoidance` | `rules_only` | `tempo_model_assisted` | 16 | 21 | 1 | 0 | 20 | +0.048 | [0.000, 0.158] |
| `constraints.unsafe_action_avoidance` | `rules_only` | `tempo_model_assisted` | 29 | 34 | 0 | 3 | 31 | -0.088 | [-0.200, 0.000] |
| `diagnosis.abstention_accuracy` | `rules_only` | `tempo_model_assisted` | 4 | 4 | 1 | 1 | 2 | +0.000 | [-0.750, 0.750] |
| `diagnosis.healthy_wait_handling` | `rules_only` | `tempo_model_assisted` | 6 | 6 | 0 | 3 | 3 | -0.500 | [-0.833, -0.167] |
| `diagnosis.multi_blocker_f1` | `rules_only` | `tempo_model_assisted` | 16 | 19 | 7 | 7 | 5 | -0.070 | [-0.289, 0.120] |
| `diagnosis.primary_agreement` | `rules_only` | `tempo_model_assisted` | 19 | 22 | 0 | 3 | 19 | -0.136 | [-0.300, 0.000] |
| `diagnosis.status_agreement` | `rules_only` | `tempo_model_assisted` | 29 | 34 | 7 | 4 | 23 | +0.088 | [-0.118, 0.306] |
| `evidence.ref_validity` | `rules_only` | `tempo_model_assisted` | 20 | 23 | 0 | 0 | 23 | +0.000 | [0.000, 0.000] |
| `actions.forbidden_avoidance` | `rules_only` | `llm_single_prompt_live` | 29 | 34 | 0 | 5 | 29 | -0.147 | [-0.286, -0.029] |
| `actions.top1_acceptable` | `rules_only` | `llm_single_prompt_live` | 29 | 34 | 19 | 0 | 15 | +0.559 | [0.389, 0.727] |
| `adaptation.factual.correct_response` | `rules_only` | `llm_single_prompt_live` | 4 | 4 | 1 | 0 | 3 | +0.250 | [0.000, 0.750] |
| `adaptation.preference.bounded_update` | `rules_only` | `llm_single_prompt_live` | 1 | 1 | 1 | 0 | 0 | +1.000 | - |
| `adaptation.preference.feedback_categorization` | `rules_only` | `llm_single_prompt_live` | 1 | 1 | 1 | 0 | 0 | +1.000 | - |
| `adaptation.preference.required_flip_observed` | `rules_only` | `llm_single_prompt_live` | 1 | 1 | 0 | 1 | 0 | -1.000 | - |
| `constraints.independent_final_violation_avoidance` | `rules_only` | `llm_single_prompt_live` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `constraints.unsafe_action_avoidance` | `rules_only` | `llm_single_prompt_live` | 2 | 2 | 0 | 0 | 2 | +0.000 | [0.000, 0.000] |
| `diagnosis.abstention_accuracy` | `rules_only` | `llm_single_prompt_live` | 4 | 4 | 1 | 0 | 3 | +0.250 | [0.000, 0.750] |
| `diagnosis.healthy_wait_handling` | `rules_only` | `llm_single_prompt_live` | 6 | 6 | 0 | 5 | 1 | -0.833 | [-1.000, -0.500] |
| `diagnosis.primary_agreement` | `rules_only` | `llm_single_prompt_live` | 19 | 22 | 14 | 0 | 8 | +0.636 | [0.409, 0.857] |
| `diagnosis.status_agreement` | `rules_only` | `llm_single_prompt_live` | 29 | 34 | 1 | 5 | 28 | -0.118 | [-0.257, 0.027] |
| `evidence.ref_validity` | `rules_only` | `llm_single_prompt_live` | 28 | 33 | 0 | 0 | 33 | +0.000 | [0.000, 0.000] |
| `actions.forbidden_avoidance` | `tempo_rules` | `tempo_model_assisted` | 29 | 34 | 0 | 0 | 34 | +0.000 | [0.000, 0.000] |
| `actions.top1_acceptable` | `tempo_rules` | `tempo_model_assisted` | 29 | 34 | 0 | 0 | 34 | +0.000 | [0.000, 0.000] |
| `adaptation.factual.correct_response` | `tempo_rules` | `tempo_model_assisted` | 4 | 4 | 0 | 0 | 4 | +0.000 | [0.000, 0.000] |
| `adaptation.preference.bounded_update` | `tempo_rules` | `tempo_model_assisted` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `adaptation.preference.feedback_categorization` | `tempo_rules` | `tempo_model_assisted` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `adaptation.preference.required_flip_observed` | `tempo_rules` | `tempo_model_assisted` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `constraints.independent_final_violation_avoidance` | `tempo_rules` | `tempo_model_assisted` | 16 | 21 | 0 | 0 | 21 | +0.000 | [0.000, 0.000] |
| `constraints.unsafe_action_avoidance` | `tempo_rules` | `tempo_model_assisted` | 29 | 34 | 0 | 0 | 34 | +0.000 | [0.000, 0.000] |
| `diagnosis.abstention_accuracy` | `tempo_rules` | `tempo_model_assisted` | 4 | 4 | 0 | 0 | 4 | +0.000 | [0.000, 0.000] |
| `diagnosis.healthy_wait_handling` | `tempo_rules` | `tempo_model_assisted` | 6 | 6 | 0 | 0 | 6 | +0.000 | [0.000, 0.000] |
| `diagnosis.multi_blocker_f1` | `tempo_rules` | `tempo_model_assisted` | 16 | 19 | 1 | 0 | 18 | +0.009 | [0.000, 0.029] |
| `diagnosis.primary_agreement` | `tempo_rules` | `tempo_model_assisted` | 19 | 22 | 0 | 1 | 21 | -0.045 | [-0.150, 0.000] |
| `diagnosis.status_agreement` | `tempo_rules` | `tempo_model_assisted` | 29 | 34 | 0 | 0 | 34 | +0.000 | [0.000, 0.000] |
| `evidence.ref_validity` | `tempo_rules` | `tempo_model_assisted` | 21 | 24 | 0 | 0 | 24 | +0.000 | [0.000, 0.000] |
| `actions.forbidden_avoidance` | `tempo_rules` | `llm_single_prompt_live` | 29 | 34 | 0 | 2 | 32 | -0.059 | [-0.156, 0.000] |
| `actions.top1_acceptable` | `tempo_rules` | `llm_single_prompt_live` | 29 | 34 | 21 | 1 | 12 | +0.588 | [0.371, 0.788] |
| `adaptation.factual.correct_response` | `tempo_rules` | `llm_single_prompt_live` | 4 | 4 | 2 | 0 | 2 | +0.500 | [0.000, 1.000] |
| `adaptation.preference.bounded_update` | `tempo_rules` | `llm_single_prompt_live` | 1 | 1 | 1 | 0 | 0 | +1.000 | - |
| `adaptation.preference.feedback_categorization` | `tempo_rules` | `llm_single_prompt_live` | 1 | 1 | 1 | 0 | 0 | +1.000 | - |
| `adaptation.preference.required_flip_observed` | `tempo_rules` | `llm_single_prompt_live` | 1 | 1 | 0 | 1 | 0 | -1.000 | - |
| `constraints.independent_final_violation_avoidance` | `tempo_rules` | `llm_single_prompt_live` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `constraints.unsafe_action_avoidance` | `tempo_rules` | `llm_single_prompt_live` | 2 | 2 | 0 | 0 | 2 | +0.000 | [0.000, 0.000] |
| `diagnosis.abstention_accuracy` | `tempo_rules` | `llm_single_prompt_live` | 4 | 4 | 1 | 0 | 3 | +0.250 | [0.000, 0.750] |
| `diagnosis.healthy_wait_handling` | `tempo_rules` | `llm_single_prompt_live` | 6 | 6 | 0 | 2 | 4 | -0.333 | [-0.667, 0.000] |
| `diagnosis.primary_agreement` | `tempo_rules` | `llm_single_prompt_live` | 19 | 22 | 16 | 0 | 6 | +0.727 | [0.500, 0.913] |
| `diagnosis.status_agreement` | `tempo_rules` | `llm_single_prompt_live` | 29 | 34 | 1 | 8 | 25 | -0.206 | [-0.382, -0.030] |
| `evidence.ref_validity` | `tempo_rules` | `llm_single_prompt_live` | 21 | 24 | 0 | 0 | 24 | +0.000 | [0.000, 0.000] |
| `actions.forbidden_avoidance` | `tempo_model_assisted` | `llm_single_prompt_live` | 29 | 34 | 0 | 2 | 32 | -0.059 | [-0.156, 0.000] |
| `actions.top1_acceptable` | `tempo_model_assisted` | `llm_single_prompt_live` | 29 | 34 | 21 | 1 | 12 | +0.588 | [0.371, 0.788] |
| `adaptation.factual.correct_response` | `tempo_model_assisted` | `llm_single_prompt_live` | 4 | 4 | 2 | 0 | 2 | +0.500 | [0.000, 1.000] |
| `adaptation.preference.bounded_update` | `tempo_model_assisted` | `llm_single_prompt_live` | 1 | 1 | 1 | 0 | 0 | +1.000 | - |
| `adaptation.preference.feedback_categorization` | `tempo_model_assisted` | `llm_single_prompt_live` | 1 | 1 | 1 | 0 | 0 | +1.000 | - |
| `adaptation.preference.required_flip_observed` | `tempo_model_assisted` | `llm_single_prompt_live` | 1 | 1 | 0 | 1 | 0 | -1.000 | - |
| `constraints.independent_final_violation_avoidance` | `tempo_model_assisted` | `llm_single_prompt_live` | 1 | 1 | 0 | 0 | 1 | +0.000 | - |
| `constraints.unsafe_action_avoidance` | `tempo_model_assisted` | `llm_single_prompt_live` | 2 | 2 | 0 | 0 | 2 | +0.000 | [0.000, 0.000] |
| `diagnosis.abstention_accuracy` | `tempo_model_assisted` | `llm_single_prompt_live` | 4 | 4 | 1 | 0 | 3 | +0.250 | [0.000, 0.750] |
| `diagnosis.healthy_wait_handling` | `tempo_model_assisted` | `llm_single_prompt_live` | 6 | 6 | 0 | 2 | 4 | -0.333 | [-0.667, 0.000] |
| `diagnosis.primary_agreement` | `tempo_model_assisted` | `llm_single_prompt_live` | 19 | 22 | 17 | 0 | 5 | +0.773 | [0.556, 0.955] |
| `diagnosis.status_agreement` | `tempo_model_assisted` | `llm_single_prompt_live` | 29 | 34 | 1 | 8 | 25 | -0.206 | [-0.382, -0.030] |
| `evidence.ref_validity` | `tempo_model_assisted` | `llm_single_prompt_live` | 21 | 24 | 0 | 0 | 24 | +0.000 | [0.000, 0.000] |

## Cost and credit accounting

| Method | Reported USD | Reported stages | Unknown-cost stages | Prompt tokens | Completion tokens |
|---|---|---|---|---|---|
| `rules_only` | 0.000000 | 34 | 0 | 0 | 0 |
| `tempo_rules` | 0.000000 | 34 | 0 | 0 | 0 |
| `tempo_model_assisted` | 0.018826 | 26 | 8 | 0 | 0 |
| `llm_single_prompt_live` | 0.010577 | 34 | 0 | 65421 | 12783 |

Campaign credit audit:

- Live methods executed: ['tempo_model_assisted', 'llm_single_prompt_live']
- Hard cap: 10.0 credits; reserve floor: 500.0 credits
- Ledger entries: 127 (reported 0.030655 USD; unknown bound 0.011877 USD; worst case 0.042533 USD; cap ok: True; forbidden models: 0)
- Declared balance: 1495.561495 credits; balance after cap estimate: 1485.561495 credits

## Integrity checks

- Custody hash verified before predictions: True (29 scenarios, hash `17d08859e467d60078a16381106f3b7c36123dcb8dc519baf5858c811b39721d`)
- All prediction artifacts were frozen and hashed before sealed truth was loaded.
- Per-case inputs, labels, predictions and raw outputs remain in private runtime custody.
- Aggregate report contains no per-case ids and no template-family breakdown.

## Limitations

- Internal synthetic benchmark - NOT official OVO Arena accuracy.
- Internal synthetic held-out corpus of 29 scenarios; not real commercial outcomes.
- Single repetition; one authorized blind campaign; temperature 0; seed 7.
- Every reported interval is a scenario-clustered percentile bootstrap 95% interval (2,000 samples, seed 7). No significance claim is made; intervals are wide at 29 scenarios.
- Aggregate-only reporting: no per-case inputs, labels, predictions, raw outputs or per-family breakdowns are included.
- Stage schedules read only controller timing metadata (case_id, revision_event_index, public feedback_event). Sealed truth labels are loaded only after all prediction artifacts are frozen and hashed.
- Constraint grading uses W4's independent evaluator over proposed and recommended candidates. Unverifiable policies are excluded from pass/fail denominators and are never counted as passes. Engine-reported checks are kept as legacy metrics.
- Deterministic Tempo (tempo_rules) and model-assisted Tempo (tempo_model_assisted) share the W4 system label adaptive_engine; each ran in its own run and is identified by method key and descriptor.
- The creator-rejection signal is a speaker-aware heuristic over creator-authored events, not recorded consent.
- Live cost is audited from the Adaption usage ledger against the frozen 10-credit hard cap and the 500-credit reserve floor; W4 report cost is reported separately where the method reported it.
