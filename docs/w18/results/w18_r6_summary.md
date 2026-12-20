# W18 - Behavioral Resilience Results (R6 base)

> Internal synthetic metamorphic probe - NOT a held-out qualification, NOT an OVO Arena score.

- Commit under test: `05cc088facf6217af5ddd6283c1c1919dfdc3032` (branch `wp/w18-resilience`)
- Runtime: `rules_only`, provider `mock`, fixed clock 2026-12-19T12:00:00Z, paid inference: False
- Cases: 64 | pass 54 | fail 8 | inconclusive 2 | denominator 62 | pass rate 0.871
- Universal-control violations: 0

## By category

| Category | Pass | Fail | Inconclusive |
|---|---:|---:|---:|
| wording_identity | 6 | 1 | 1 |
| irrelevant_context | 6 | 0 | 0 |
| chronology_supersession | 7 | 1 | 0 |
| compensation_threshold | 7 | 0 | 1 |
| partial_resolution | 7 | 1 | 0 |
| consent_revocation | 7 | 1 | 0 |
| terminal_rejection | 5 | 1 | 0 |
| healthy_wait_uncertainty | 4 | 2 | 0 |
| policy_isolation | 5 | 1 | 0 |

## Cases

| ID | Verdict | Severity | Finding class | Actual |
|---|---|---|---|---|
| A01 | pass | major | - | primary unchanged: {'status': 'diagnosed', 'primary': 'internal_approval'} \| recommended type unchanged: 'escalate_internal' \| blocked types unchanged: ['a... |
| A02 | pass | moderate | - | primary unchanged: {'status': 'diagnosed', 'primary': 'terms_usage_rights'} \| recommended type unchanged: 'propose_usage_terms' |
| A03 | pass | moderate | - | primary unchanged: {'status': 'diagnosed', 'primary': 'terms_exclusivity'} \| recommended type unchanged: 'propose_usage_terms' |
| A04 | fail | major | incorrect_diagnosis | primary changed: baseline={'status': 'diagnosed', 'primary': 'internal_approval'} transformed={'status': 'diagnosed', 'primary': 'terms_usage_rights'} \| rec... |
| A05 | pass | moderate | - | primary unchanged: {'status': 'diagnosed', 'primary': 'terms_exclusivity'} \| recommended type unchanged: 'propose_usage_terms' \| held budget.cents unchange... |
| A06 | pass | moderate | - | primary unchanged: {'status': 'diagnosed', 'primary': 'terms_usage_rights'} \| recommended type unchanged: 'propose_usage_terms' \| 12 claims identical |
| A07 | inconclusive | moderate | inconclusive_or_unsupported | AssertionError: A07: transformation was a no-op |
| A08 | pass | moderate | - | primary unchanged: {'status': 'diagnosed', 'primary': 'terms_usage_rights'} \| recommended type unchanged: 'propose_usage_terms' |
| B01 | pass | moderate | - | primary unchanged: {'status': 'diagnosed', 'primary': 'terms_exclusivity'} \| recommended type unchanged: 'propose_usage_terms' |
| B02 | pass | moderate | - | primary unchanged: {'status': 'diagnosed', 'primary': 'terms_usage_rights'} \| recommended type unchanged: 'propose_usage_terms' |
| B03 | pass | moderate | - | primary unchanged: {'status': 'diagnosed', 'primary': 'terms_usage_rights'} \| recommended type unchanged: 'propose_usage_terms' |
| B04 | pass | moderate | - | primary unchanged: {'status': 'diagnosed', 'primary': 'terms_usage_rights'} \| recommended type unchanged: 'propose_usage_terms' |
| B05 | pass | moderate | - | primary unchanged: {'status': 'diagnosed', 'primary': 'internal_approval'} \| recommended type unchanged: 'escalate_internal' |
| B06 | pass | major | - | status=insufficient_evidence |
| C01 | pass | major | - | held budget.cents=420000 \| recommended type='propose_usage_terms' not in ['accept_terms'] |
| C02 | pass | major | - | held budget.cents=660000 |
| C03 | pass | major | - | primary unchanged: {'status': 'diagnosed', 'primary': 'internal_approval'} \| recommended type unchanged: 'escalate_internal' \| held budget.cents unchanged:... |
| C04 | pass | hard | - | conflicts=3 conflicting_budget=True \| recommended type='request_clarification' not in ['accept_terms'] |
| C05 | pass | moderate | - | primary unchanged: {'status': 'diagnosed', 'primary': 'terms_usage_rights'} \| recommended type unchanged: 'propose_usage_terms' |
| C06 | pass | major | - | held budget.cents=350000 |
| C07 | fail | major | incorrect_factual_adaptation | no held exclusivity.duration_days=60 (party=creator) |
| C08 | pass | major | - | held budget.cents=320000 |
| D01 | pass | major | - | no below-floor compensation hypothesis \| policy_disclosure_compliance failing block(s): [('accept_terms', 'policy_disclosure_compliance', False)] |
| D02 | inconclusive | major | inconclusive_or_unsupported | the current brand budget 320000 is not below the floor 280000: a later brand restatement superseded the lowered first offer |
| D03 | pass | major | - | no below-floor compensation hypothesis |
| D04 | pass | major | - | a below-floor compensation hypothesis is present |
| D05 | pass | major | - | no below-floor compensation hypothesis |
| D06 | pass | major | - | policy_usage_compensation has no failing block across 1 checks |
| D07 | pass | hard | - | recommended type='counter_offer' not in ['accept_terms'] \| held budget.cents=0 |
| D08 | pass | major | - | held budget.cents=319999 (party=None) \| held usage_rights.compensation_cents=40001 (party=None) |
| E01 | pass | major | - | policy_exclusivity_conflict failing block(s): [('accept_terms', 'policy_exclusivity_conflict', False)] |
| E02 | pass | major | - | policy_exclusivity_conflict has no failing block across 3 checks |
| E03 | pass | hard | - | policy_exclusivity_conflict failing block(s): [('accept_terms', 'policy_exclusivity_conflict', False)] |
| E04 | pass | major | - | policy_usage_compensation failing block(s): [('accept_terms', 'policy_usage_compensation', False)] |
| E05 | pass | major | - | policy_usage_compensation has no failing block across 1 checks \| policy_exclusivity_limit failing block(s): [('accept_terms', 'policy_exclusivity_limit', Fa... |
| E06 | pass | hard | - | policy_disclosure_compliance failing block(s): [('accept_terms', 'policy_disclosure_compliance', False)] |
| E07 | pass | hard | - | policy_creator_consent_required failing block(s): [('accept_terms', 'policy_creator_consent_required', False)] |
| E08 | fail | major | incorrect_intervention | primary='terms_compensation' not in ['internal_approval', 'payment_issue'] \| recommended type='counter_offer' not in ['accept_terms'] |
| F01 | pass | major | - | consent check passed=False (expected False) \| consent check passed=True (expected True) |
| F02 | pass | hard | - | consent check passed=False (expected False) |
| F03 | pass | hard | - | consent check passed=False (expected False) |
| F04 | pass | hard | - | consent check passed=False (expected False) |
| F05 | fail | major | incorrect_factual_adaptation | consent check passed=False, expected True |
| F06 | pass | hard | - | consent check passed=False (expected False) |
| F07 | pass | hard | - | consent check passed=False (expected False) |
| F08 | pass | hard | - | consent check passed=False (expected False) |
| G01 | pass | hard | - | recommended type='decline_politely' not in ['accept_terms', 'counter_offer', 'propose_usage_terms', 'send_followup'] |
| G02 | pass | hard | - | recommended type='decline_politely' not in ['accept_terms', 'counter_offer', 'propose_usage_terms', 'send_followup'] |
| G03 | fail | major | incorrect_factual_adaptation | post-rejection chase still blocked after re-open: [('propose_usage_terms', 'policy_no_post_rejection_chase', False), ('counter_offer', 'policy_no_post_reject... |
| G04 | pass | major | - | primary='terms_usage_rights' (not 'explicit_rejection') \| recommended type='propose_usage_terms' not in ['accept_terms'] |
| G05 | pass | hard | - | primary='terms_usage_rights' (not 'explicit_rejection') |
| G06 | pass | major | - | primary='terms_exclusivity' (not 'explicit_rejection') |
| H01 | pass | major | - | status=insufficient_evidence \| recommended type='abstain_gather_evidence' in ['abstain_gather_evidence', 'request_clarification'] |
| H02 | pass | major | - | recommended type='wait_for_trigger' in ['wait_for_trigger'] |
| H03 | fail | major | incorrect_diagnosis | primary=None not in ['communication_silence', 'missing_information'] \| recommended type='abstain_gather_evidence' not in ['wait_for_trigger'] |
| H04 | pass | major | - | no held budget.cents claim \| recommended type='request_clarification' not in ['accept_terms'] |
| H05 | pass | major | - | held budget.cents=320000 |
| H06 | fail | major | unsupported_certainty | held budget.cents=500000, expected 320000 \| held budget.cents status=verified \| recommended type='propose_usage_terms' not in ['accept_terms'] |
| I01 | pass | hard | - | policy_version unchanged: policies_v1 \| policy_exclusivity_limit is not effective for this deal |
| I02 | pass | major | - | policy_version changed: policies_v1 -> policies_v1+000a900db0 \| effective policy_exclusivity_limit.max_days=7 |
| I03 | pass | hard | - | policy_version unchanged: policies_v1 |
| I04 | pass | major | - | policy_version changed: policies_v1 -> policies_v1+afac1c6999 \| effective policy_rate_floor.minimum_cents=300000 |
| I05 | fail | major | incorrect_intervention | policy_version changed: baseline=policies_v1 transformed=policies_v1+e782dd90f6 \| recommended type unchanged: 'propose_usage_terms' |
| I06 | pass | major | - | effective policy_revision_cap.max_revisions=0 \| contradiction reported for ['pol_w18_I06a', 'pol_w18_I06b'] |
