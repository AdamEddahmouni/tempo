/**
 * Independently authored fictional fixtures for the W16 tests.
 *
 * These are not showcase deals: names, amounts and wording are invented so the
 * tests cannot pass by recognising a public example.
 */
import type {
  Claim,
  Creator,
  Deal,
  DealDetailResponse,
  DealState,
  Decision,
  Event,
  EvidenceRef,
  PartyRole,
} from '../../api/contracts.gen';

export const AT = '2026-12-10T10:00:00-05:00';

export const event = (
  id: string,
  actor: PartyRole | null,
  occurredAt: string = AT,
  rawText = `Message from ${actor ?? 'unknown'}`,
): Event => ({
  id,
  deal_id: 'deal_w16',
  occurred_at: occurredAt,
  kind: actor === 'brand' ? 'email_inbound' : actor === 'creator' ? 'internal_note' : 'email_outbound',
  source: `${actor ?? 'unknown'}:w16.example`,
  actor,
  raw_text: rawText,
  metadata: {},
});

export const ref = (eventId: string, quote: string, supports = true): EvidenceRef => ({
  event_id: eventId,
  quote,
  supports,
});

export const claim = (
  id: string,
  subject: string,
  predicate: string,
  value: Claim['value'],
  options: Partial<Claim> = {},
): Claim => ({
  id,
  deal_id: 'deal_w16',
  subject,
  predicate,
  value,
  status: 'verified',
  confidence: 0.9,
  modality: 'stated_fact',
  evidence: [],
  ...options,
});

export interface DetailOptions {
  claims?: Claim[];
  events?: Event[];
  creator?: Partial<Creator>;
  deal?: Partial<Deal>;
  state?: Partial<DealState>;
}

export const makeDetail = (options: DetailOptions = {}): DealDetailResponse => ({
  deal: {
    id: 'deal_w16',
    creator_id: 'creator_w16',
    brand_id: 'brand_w16',
    title: 'Fixture deal',
    stage: 'negotiation',
    status: 'stalled',
    currency: 'USD',
    opened_at: AT,
    updated_at: AT,
    terms: {},
    ...options.deal,
  },
  creator: {
    id: 'creator_w16',
    name: 'Rae Solano',
    niche: 'fitness',
    rate_floor_cents: null,
    stated_preferences: {},
    ...options.creator,
  },
  brand: { id: 'brand_w16', name: 'Northwind Athletics', category: 'activewear' },
  state: {
    deal_id: 'deal_w16',
    reconstructed_at: AT,
    stage: 'negotiation',
    status: 'stalled',
    confidence: 0.7,
    claims: options.claims ?? [],
    ...options.state,
  },
});

export const makeDecision = (overrides: Partial<Decision> = {}): Decision => ({
  id: 'dec_w16',
  deal_id: 'deal_w16',
  created_at: '2026-12-10T12:00:00-05:00',
  confidence: 0.6,
  diagnosis: { deal_id: 'deal_w16', status: 'diagnosed' },
  explanation: { summary: 'Fixture decision' },
  ranking: {
    weights: {
      expected_progress: 0.2,
      revenue_impact: 0.2,
      relationship_risk: 0.2,
      time_to_effect: 0.2,
      evidence_confidence: 0.1,
      preference_fit: 0.1,
    },
    weights_version: 'w16_fixture',
  },
  candidates: [],
  ...overrides,
});
