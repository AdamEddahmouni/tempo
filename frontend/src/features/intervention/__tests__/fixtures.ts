/**
 * Independently authored fictional fixtures for the W19 tests.
 *
 * Every person, brand and message here is invented. The shapes follow the
 * generated contracts; the facts are local to this module's tests.
 */
import type {
  ActionCandidate,
  Claim,
  DealDetailResponse,
  Decision,
  Dependency,
  Event,
} from '../../../api/contracts.gen';
import type { RescueContext } from '../types';

export const CREATED_AT = '2026-12-18T19:35:00-05:00';

export const eventList: Event[] = [
  {
    id: 'evt_1',
    deal_id: 'deal_1',
    occurred_at: '2026-12-10T09:00:00-05:00',
    kind: 'email_inbound',
    source: 'email:jordan@solara.example',
    actor: 'brand',
    raw_text:
      'We have a $4,000 budget for two reels, and we would need perpetual usage rights across Instagram and paid media.',
    metadata: {},
  },
  {
    id: 'evt_2',
    deal_id: 'deal_1',
    occurred_at: '2026-12-12T11:15:00-05:00',
    kind: 'email_outbound',
    source: 'email:manager@ovo.example',
    actor: 'manager',
    raw_text:
      'Perpetual paid-media usage needs to be a paid line item, and her rate for this scope is $4,500 all-in.',
    metadata: {},
  },
  {
    id: 'evt_3',
    deal_id: 'deal_1',
    occurred_at: '2026-12-15T14:05:00-05:00',
    kind: 'email_inbound',
    source: 'email:jordan@solara.example',
    actor: 'brand',
    raw_text:
      'We can stretch to $4,200 but the usage has to stay perpetual - legal will not budge. Also we need 90 days of activewear exclusivity.',
    metadata: {},
  },
  {
    id: 'evt_4',
    deal_id: 'deal_1',
    occurred_at: '2026-12-17T10:20:00-05:00',
    kind: 'internal_note',
    source: 'note:creator',
    actor: 'creator',
    raw_text:
      'I am not comfortable with perpetual usage for no extra money, and 90 days exclusivity blocks the Northpeak Gear renewal. Please push back or walk.',
    metadata: {},
  },
];

export function makeEvent(overrides: Partial<Event> & Pick<Event, 'id'>): Event {
  return {
    deal_id: 'deal_1',
    occurred_at: '2026-12-15T14:05:00-05:00',
    kind: 'email_inbound',
    source: 'email:jordan@solara.example',
    actor: 'brand',
    raw_text: 'We can stretch to $4,200.',
    metadata: {},
    ...overrides,
  };
}

export function makeCandidate(
  overrides: Partial<ActionCandidate> & Pick<ActionCandidate, 'id' | 'type'>,
): ActionCandidate {
  return {
    description: 'Propose a compensated, time-limited usage package.',
    expected_effect: 'Resolves the usage term while staying within creator limits.',
    effort: 'medium',
    source: 'library',
    approval_tier: 'tier_c_commercial_legal',
    requires_creator_consent: true,
    rationale: 'The blocker is terms, so change the terms rather than nudge.',
    evidence: [
      { event_id: 'evt_4', quote: 'not comfortable with perpetual usage', supports: true },
    ],
    params: {},
    ...overrides,
  };
}

export const usageCandidate = makeCandidate({ id: 'act_usage', type: 'propose_usage_terms' });
export const counterCandidate = makeCandidate({
  id: 'act_counter',
  type: 'counter_offer',
  description: 'Counter at $6,300 if the brand insists on perpetual usage.',
  requires_creator_consent: true,
});
export const waitCandidate = makeCandidate({
  id: 'act_wait',
  type: 'wait_for_trigger',
  description: 'Wait for the brand to answer the revised scope.',
  approval_tier: 'tier_a_internal',
  requires_creator_consent: false,
  evidence: [],
});
export const abstainCandidate = makeCandidate({
  id: 'act_abstain',
  type: 'abstain_gather_evidence',
  description: 'Ask one question before choosing an intervention.',
  approval_tier: 'tier_a_internal',
  requires_creator_consent: false,
  evidence: [],
});
export const declineCandidate = makeCandidate({
  id: 'act_decline',
  type: 'decline_politely',
  description: 'Close the conversation politely.',
  approval_tier: 'tier_b_external_info',
  requires_creator_consent: false,
});

export const defaultClaims: Claim[] = [
  {
    id: 'claim_perpetual',
    deal_id: 'deal_1',
    subject: 'usage_rights',
    predicate: 'perpetual',
    value: true,
    status: 'conflicting',
    modality: 'proposed',
    party: 'brand',
    confidence: 0.6,
    evidence: [
      {
        event_id: 'evt_1',
        quote: 'perpetual usage rights across Instagram and paid media',
        supports: true,
      },
      { event_id: 'evt_4', quote: 'not comfortable with perpetual usage', supports: false },
    ],
    authority: 'Brand proposal vs creator refusal; no executed agreement.',
    valid_from: '2026-12-10T09:00:00-05:00',
    valid_to: null,
  },
  {
    id: 'claim_budget',
    deal_id: 'deal_1',
    subject: 'budget',
    predicate: 'cents',
    value: 420000,
    status: 'verified',
    modality: 'stated_fact',
    party: 'brand',
    confidence: 0.8,
    evidence: [{ event_id: 'evt_3', quote: 'We can stretch to $4,200', supports: true }],
    authority: 'Brand written offer; not a contract.',
    valid_from: '2026-12-15T14:05:00-05:00',
    valid_to: null,
  },
];

export const defaultDependency: Dependency = {
  id: 'dep_usage',
  deal_id: 'deal_1',
  kind: 'usage_rights',
  owner: 'brand',
  status: 'open',
  summary: 'Brand legal must confirm paid-media scope',
  due_at: '2026-12-19T12:00:00-05:00',
  evidence: [
    { event_id: 'evt_3', quote: 'usage has to stay perpetual', supports: true },
  ],
};

export function makeDecision(overrides: Partial<Decision> = {}): Decision {
  return {
    id: 'dec_1',
    deal_id: 'deal_1',
    created_at: CREATED_AT,
    confidence: 0.74,
    diagnosis: {
      deal_id: 'deal_1',
      status: 'diagnosed',
      primary_code: 'terms_usage_rights',
      hypotheses: [
        {
          code: 'terms_usage_rights',
          confidence: 0.82,
          causal_role: 'root_cause',
          rationale:
            'The brand requires perpetual paid-media usage with no separate compensation.',
          evidence: [
            { event_id: 'evt_3', quote: 'usage has to stay perpetual', supports: true },
            { event_id: 'evt_4', quote: 'not comfortable with perpetual usage', supports: true },
          ],
        },
      ],
      unknowns: ['Whether the brand will pay separately for perpetual usage'],
    },
    candidates: [usageCandidate, counterCandidate],
    checks: [
      {
        candidate_id: 'act_usage',
        policy_id: 'policy_usage_compensation',
        severity: 'block',
        passed: true,
        reason: 'Usage scope is paired with explicit compensation.',
      },
    ],
    ranking: {
      ranked: [
        {
          candidate_id: 'act_usage',
          total: 0.71,
          heuristic_confidence: 0.78,
          components: [],
        },
      ],
      recommended_candidate_id: 'act_usage',
      weights: {
        expected_progress: 0.3,
        revenue_impact: 0.2,
        relationship_risk: 0.15,
        time_to_effect: 0.1,
        evidence_confidence: 0.15,
        preference_fit: 0.1,
      },
      weights_version: 'weights_v1',
    },
    explanation: {
      summary: 'Propose a compensated, time-limited package rather than nudge.',
      evidence_highlights: [
        { event_id: 'evt_4', quote: 'not comfortable with perpetual usage', supports: true },
      ],
      rejected_actions: [],
      what_would_change: [
        {
          description: 'Brand agrees to a limited usage term',
          if_observed: 'Brand accepts three-month organic usage',
          effect: 'Acceptance becomes viable.',
        },
        {
          description: 'Brand raises the total offer',
          if_observed: 'A total of at least $6,300 for perpetual usage',
          effect: 'The perpetual counter becomes the top recommendation.',
        },
      ],
      unknowns: ['Whether a contract has been executed or only proposed'],
    },
    status: 'proposed',
    engine_mode: 'rules_only',
    policy_version: 'policies_v1',
    weights_version: 'weights_v1',
    ...overrides,
  };
}

export function makeDetail(overrides: Partial<DealDetailResponse> = {}): DealDetailResponse {
  return {
    deal: {
      id: 'deal_1',
      creator_id: 'creator_maya',
      brand_id: 'brand_solara',
      title: 'Solara Athletics x Maya Chen - two reels',
      stage: 'negotiation',
      status: 'stalled',
      value_cents: 420000,
      currency: 'USD',
      terms: {},
      opened_at: '2026-12-10T09:00:00-05:00',
      updated_at: '2026-12-18T15:30:00-05:00',
    },
    creator: {
      id: 'creator_maya',
      name: 'Maya Chen',
      niche: 'fitness',
      audience: [],
      rate_floor_cents: 400000,
      stated_preferences: {
        max_exclusivity_days: 30,
        requires_paid_media_compensation: true,
      },
    },
    brand: {
      id: 'brand_solara',
      name: 'Solara Athletics',
      category: 'activewear',
      contacts: [
        { name: 'Jordan Reyes', email: 'jordan@solara.example', role: 'partnerships' },
      ],
      notes: {},
    },
    state: {
      deal_id: 'deal_1',
      reconstructed_at: '2026-12-18T15:30:00-05:00',
      stage: 'negotiation',
      status: 'stalled',
      value_cents: 420000,
      confidence: 0.72,
      waiting_on: [
        {
          party: 'brand',
          reason: 'Reply to the revised scope',
          since: '2026-12-15T14:05:00-05:00',
        },
      ],
      claims: defaultClaims,
      conflicts: [],
      dependencies: [defaultDependency],
      commitments: [],
      unknowns: ['Whether a contract has been executed or only proposed'],
    },
    latest_decision_id: 'dec_1',
    ...overrides,
  };
}

export function makeContext(
  overrides: {
    detail?: DealDetailResponse;
    decision?: Decision;
    events?: Event[];
    stale?: boolean;
    provenance?: RescueContext['provenance'];
  } = {},
): RescueContext {
  return {
    detail: overrides.detail ?? makeDetail(),
    decision: overrides.decision ?? makeDecision(),
    events: overrides.events ?? eventList,
    stale: overrides.stale ?? false,
    provenance: overrides.provenance ?? 'contract-fixture',
  };
}
