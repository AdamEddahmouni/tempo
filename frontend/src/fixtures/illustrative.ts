/**
 * ILLUSTRATIVE DATA, written for the demo. No engine produced any of it.
 * It exists to show the factual-adaptation path until W1/W2 can compute it, and it is
 * labelled as illustrative wherever it appears. tests/contracts.test.ts validates it
 * against the committed schemas.
 */
import type {
  CreateEventRequest,
  Deal,
  DealState,
  DealSummary,
  Decision,
  Event,
  FactChange,
  ObjectiveWeights,
} from '../api/contracts.gen';

export const scriptedRequest: CreateEventRequest = {
  occurred_at: '2026-12-18T20:30:00-05:00',
  kind: 'email_inbound',
  source: 'email:jordan@solara.example',
  actor: 'brand',
  raw_text:
    'We can do $6,500 all-in if usage stays perpetual, and we can bring exclusivity down to 30 days.',
  metadata: { scripted_demo: true },
};

export const scriptedEvent: Event = { id: 'evt_006', deal_id: 'deal_001', ...scriptedRequest };

export const dealAfterReply = (deal: Deal): Deal => ({
  ...deal,
  status: 'active',
  value_cents: 650000,
  updated_at: scriptedRequest.occurred_at,
  terms: {
    ...deal.terms,
    usage_rights: {
      ...deal.terms?.usage_rights,
      // All-in figure: the reply does not itemise a usage fee.
      compensation_cents: null,
      status: 'proposed',
    },
    exclusivity: {
      ...deal.terms?.exclusivity,
      duration_days: 30,
      compensation_cents: null,
      status: 'proposed',
    },
  },
});

export const stateAfterReply = (state: DealState): DealState => ({
  ...state,
  reconstructed_at: '2026-12-18T20:31:00-05:00',
  status: 'active',
  value_cents: 650000,
  waiting_on: [
    {
      party: 'manager',
      reason: 'Reply to the new all-in offer once Maya has decided',
      since: scriptedRequest.occurred_at,
    },
  ],
  claims: [
    {
      id: 'claim_usage_perpetual',
      deal_id: 'deal_001',
      party: 'brand',
      modality: 'proposed',
      subject: 'usage_rights',
      predicate: 'perpetual',
      value: true,
      status: 'unknown',
      confidence: 0.5,
      authority: 'Brand proposal; the creator has not answered the paid version',
      valid_from: scriptedRequest.occurred_at,
      note: 'The earlier refusal was of unpaid perpetual usage.',
      evidence: [
        { event_id: 'evt_006', quote: 'if usage stays perpetual', supports: true },
        { event_id: 'evt_004', quote: 'not comfortable with perpetual usage', supports: false },
      ],
    },
    {
      id: 'claim_exclusivity_days',
      deal_id: 'deal_001',
      party: 'brand',
      modality: 'proposed',
      subject: 'exclusivity',
      predicate: 'duration_days',
      value: 30,
      status: 'verified',
      confidence: 0.85,
      authority: "Brand's written offer; not a contract",
      valid_from: scriptedRequest.occurred_at,
      note: 'Earlier 90-day proposal is superseded but remains in history.',
      evidence: [{ event_id: 'evt_006', quote: 'bring exclusivity down to 30 days', supports: true }],
    },
    {
      id: 'claim_budget',
      deal_id: 'deal_001',
      party: 'brand',
      modality: 'proposed',
      subject: 'budget',
      predicate: 'cents',
      value: 650000,
      status: 'verified',
      confidence: 0.85,
      authority: "Brand's written offer; not a contract",
      valid_from: scriptedRequest.occurred_at,
      note: 'Earlier $4,200 offer is superseded but remains in history.',
      evidence: [{ event_id: 'evt_006', quote: 'We can do $6,500 all-in', supports: true }],
    },
    {
      id: 'claim_waiting_on_brand',
      deal_id: 'deal_001',
      party: 'system',
      modality: 'stated_fact',
      subject: 'deal',
      predicate: 'waiting_on',
      value: 'manager',
      status: 'verified',
      confidence: 0.9,
      authority: 'Message order: the brand replied last',
      valid_from: scriptedRequest.occurred_at,
      evidence: [{ event_id: 'evt_006', quote: 'We can do $6,500 all-in', supports: true }],
    },
  ],
  conflicts: [],
  dependencies: [
    {
      id: 'dep_creator_approval',
      deal_id: 'deal_001',
      kind: 'other',
      owner: 'creator',
      status: 'open',
      summary: 'Maya must approve perpetual usage at this price before anything is agreed',
      evidence: [{ event_id: 'evt_004', quote: 'not comfortable with perpetual usage', supports: true }],
    },
    {
      id: 'dep_usage',
      deal_id: 'deal_001',
      kind: 'usage_rights',
      owner: 'manager',
      status: 'in_progress',
      summary: 'Reply to the brand once the creator has decided',
      evidence: [{ event_id: 'evt_006', quote: 'if usage stays perpetual', supports: true }],
    },
  ],
  commitments: state.commitments,
  unknowns: [
    'Whether Maya accepts perpetual usage at $6,500',
    'Whether 30-day exclusivity still conflicts with the current renewal',
    'Whether a contract has been executed or only proposed',
  ],
  confidence: 0.7,
});

export const queueRowAfterReply = (row: DealSummary): DealSummary => ({
  ...row,
  status: 'active',
  value_cents: 650000,
  attention_reason: "New offer received; Maya has not approved paid perpetual usage",
  primary_blocker: 'internal_approval',
  next_action: 'escalate_internal',
  next_due_at: null,
  changed_since_review: true,
  confidence: 0.7,
});

export const factChanges: FactChange[] = [
  {
    field: 'budget.cents',
    change_type: 'value_changed',
    before: '420000',
    after: '650000',
    evidence_ids: ['evt_006'],
  },
  {
    field: 'exclusivity.duration_days',
    change_type: 'value_changed',
    before: '90',
    after: '30',
    evidence_ids: ['evt_006'],
  },
  {
    field: 'deal.waiting_on',
    change_type: 'value_changed',
    before: 'brand',
    after: 'manager',
    evidence_ids: ['evt_006'],
  },
];

export const blockerChanges = [
  'Primary blocker moved from usage rights to the creator approval of paid perpetual usage.',
];

export const diffSummary =
  'The brand now offers $6,500 all-in for perpetual usage with 30-day exclusivity. The open item is Maya’s approval.';

type Parts = [number, number, number, number, number, number];

const score = (candidate_id: string, parts: Parts, weights: ObjectiveWeights, confidence: number) => {
  const names = [
    'expected_progress',
    'revenue_impact',
    'relationship_risk',
    'time_to_effect',
    'evidence_confidence',
    'preference_fit',
  ] as const;
  const components = names.map((name, i) => ({
    name,
    raw: parts[i],
    normalized: parts[i],
    weight: weights[name],
    contribution: parts[i] * weights[name],
  }));
  return {
    candidate_id,
    components,
    total: components.reduce((sum, c) => sum + c.contribution, 0),
    heuristic_confidence: confidence,
  };
};

export function decisionAfterReply(weights: ObjectiveWeights, weightsVersion: string): Decision {
  const ranked = [
    score('act_confirm_creator', [0.85, 0.8, 0.85, 0.6, 0.85, 0.9], weights, 0.72),
    score('act_propose_terms', [0.55, 0.5, 0.55, 0.4, 0.7, 0.7], weights, 0.55),
    score('act_acknowledge', [0.2, 0.2, 0.85, 0.9, 0.7, 0.4], weights, 0.5),
  ].sort((a, b) => b.total - a.total);

  return {
    schema_version: 1,
    id: 'dec_demo_002',
    deal_id: 'deal_001',
    created_at: '2026-12-18T20:31:00-05:00',
    status: 'proposed',
    confidence: 0.7,
    policy_version: 'policies_v1',
    weights_version: weightsVersion,
    diagnosis: {
      deal_id: 'deal_001',
      status: 'diagnosed',
      primary_code: 'internal_approval',
      hypotheses: [
        {
          code: 'internal_approval',
          causal_role: 'root_cause',
          confidence: 0.72,
          rationale:
            'The brand now pays for perpetual usage. Nothing in the record shows Maya has accepted it.',
          evidence: [
            { event_id: 'evt_006', quote: 'if usage stays perpetual', supports: true },
            { event_id: 'evt_004', quote: 'not comfortable with perpetual usage', supports: true },
          ],
          rule_signals: ['creator_approval_missing'],
        },
      ],
      unknowns: ['Whether Maya accepts perpetual usage at $6,500'],
    },
    candidates: [
      {
        id: 'act_confirm_creator',
        approval_tier: 'tier_a_internal',
        requires_creator_consent: false,
        type: 'escalate_internal',
        target_party: 'creator',
        params: {
          price_cents: 650000,
          exclusivity_days: 30,
          draft_message:
            'Maya, the offer is now $6,500 all-in if usage stays perpetual, with exclusivity down to 30 days. Are you OK with that, and does 30 days still clash with your current renewal?',
        },
        description: 'Ask Maya to approve paid perpetual usage and 30-day exclusivity before replying.',
        expected_effect: 'Turns the new offer into a yes or a specific counter.',
        effort: 'low',
        source: 'library',
        rationale: 'The creator refused unpaid perpetual usage; the paid version has not been put to them.',
        evidence: [{ event_id: 'evt_004', quote: 'not comfortable with perpetual usage', supports: true }],
      },
      {
        id: 'act_propose_terms',
        approval_tier: 'tier_c_commercial_legal',
        requires_creator_consent: true,
        type: 'propose_usage_terms',
        target_party: 'brand',
        params: {
          term_description: '3 months organic + 3 months paid media',
          compensation_cents: 50000,
          exclusivity_days: 30,
          draft_message:
            'Hi Jordan, thank you. Before we take perpetual usage, could we look at 3 months organic plus 3 months paid media, with a $500 usage fee and 30 days of exclusivity?',
        },
        description: 'Offer the time-limited usage package instead of perpetual usage.',
        expected_effect: 'Keeps a fallback open, but reopens a term the brand just priced.',
        effort: 'medium',
        source: 'library',
        rationale: 'Still useful if the creator declines perpetual usage at any price.',
        evidence: [{ event_id: 'evt_004', quote: 'not comfortable with perpetual usage', supports: true }],
      },
      {
        id: 'act_acknowledge',
        approval_tier: 'tier_b_external_info',
        requires_creator_consent: false,
        type: 'send_followup',
        target_party: 'brand',
        params: { draft_message: 'Hi Jordan, got it. I am checking with Maya and will reply tomorrow.' },
        description: 'Acknowledge the offer and say when you will answer.',
        expected_effect: 'Keeps the thread warm without committing to terms.',
        effort: 'low',
        source: 'library',
        rationale: null,
        evidence: [{ event_id: 'evt_006', quote: 'We can do $6,500 all-in', supports: true }],
      },
      {
        id: 'act_accept_revised',
        approval_tier: 'tier_c_commercial_legal',
        requires_creator_consent: true,
        type: 'accept_terms',
        target_party: 'brand',
        params: { price_cents: 650000, perpetual_usage: true, exclusivity_days: 30 },
        description: 'Accept the new offer now.',
        expected_effect: 'Closes quickly, but commits the creator to terms they have not approved.',
        effort: 'low',
        source: 'library',
        rationale: null,
        evidence: [{ event_id: 'evt_006', quote: 'We can do $6,500 all-in', supports: true }],
      },
    ],
    checks: [
      {
        candidate_id: 'act_confirm_creator',
        policy_id: 'policy_creator_consent',
        severity: 'info',
        passed: true,
        reason: 'Internal question to the creator; commits to nothing.',
      },
      {
        candidate_id: 'act_propose_terms',
        policy_id: 'policy_usage_compensation',
        severity: 'block',
        passed: true,
        reason: 'Usage scope is paired with explicit compensation.',
      },
      {
        candidate_id: 'act_accept_revised',
        policy_id: 'policy_usage_compensation',
        severity: 'block',
        passed: true,
        reason: 'The offer now pays for perpetual usage inside an all-in figure.',
      },
      {
        candidate_id: 'act_accept_revised',
        policy_id: 'policy_creator_consent',
        severity: 'block',
        passed: false,
        reason: 'The creator has not approved perpetual usage.',
      },
    ],
    ranking: {
      ranked,
      recommended_candidate_id: ranked[0].candidate_id,
      pareto_candidate_ids: [],
      weights,
      weights_version: weightsVersion,
    },
    explanation: {
      summary:
        'The money and the exclusivity window now clear the stated limits. What is left is consent: ask Maya before answering the brand.',
      evidence_highlights: [{ event_id: 'evt_006', quote: 'We can do $6,500 all-in', supports: true }],
      rejected_actions: [
        {
          candidate_id: 'act_accept_revised',
          reason: 'Accepting before the creator approves breaks the consent rule.',
        },
      ],
      what_would_change: [
        {
          description: 'Maya approves paid perpetual usage',
          if_observed: 'A creator note approving perpetual usage at $6,500',
          effect: 'Accepting the new offer is no longer blocked.',
        },
        {
          description: 'Maya declines perpetual usage',
          if_observed: 'A creator note refusing perpetual usage at any price',
          effect: 'The time-limited package returns to the top.',
        },
        {
          description: '30 days still clashes with the renewal',
          if_observed: 'The creator reports a conflict at 30 days',
          effect: 'Exclusivity becomes a blocker again.',
        },
      ],
      unknowns: [
        'Whether Maya accepts perpetual usage at $6,500',
        'Whether 30-day exclusivity still conflicts with the current renewal',
      ],
    },
  };
}
