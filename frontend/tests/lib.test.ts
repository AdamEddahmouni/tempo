import { describe, expect, it } from 'vitest';
import dealBundle from '@contracts/fixtures/deal_usage_rights_stall.json';
import dealState from '@contracts/fixtures/deal_state_usage_rights.json';
import decisionJson from '@contracts/fixtures/decision_usage_rights.json';
import type { DealBundle, DealState, Decision } from '../src/api/contracts.gen';
import { leadLens } from '../src/features/deal/Lenses';
import { diagnosisHeadline } from '../src/features/deal/summary';
import { groupCandidates, isBlocked, newerEvent, recommendedAction } from '../src/lib/decision';
import { locate, markQuotes } from '../src/lib/evidence';
import { money, strength } from '../src/lib/format';
import { authorityLabel, engineText, factValue } from '../src/lib/labels';
import { termPositions } from '../src/lib/positions';
import { objectiveKeys, rankingChanges, rebalance, rerank } from '../src/lib/ranking';

const bundle = dealBundle as unknown as DealBundle;
const state = dealState as unknown as DealState;
const decision = decisionJson as unknown as Decision;
const sum = (weights: object) => Object.values(weights as Record<string, number>).reduce((a, b) => a + b, 0);

describe('term positions', () => {
  const terms = termPositions({
    deal: bundle.deal,
    creator: bundle.creator,
    claims: state.claims!,
    events: bundle.events!,
  });
  const byId = Object.fromEntries(terms.map((t) => [t.id, t]));

  it('draws the three open terms of the fixture deal', () => {
    expect(byId.usage.status).toBe('apart');
    expect(byId.exclusivity).toMatchObject({ status: 'apart', statusLabel: '60 days apart' });
    expect(byId.fee).toMatchObject({ status: 'within', statusLabel: 'Above floor' });
  });

  it('reads only claims still in force that a side stated first-hand (W8)', () => {
    const base = state.claims!.find((c) => c.subject === 'budget' && c.predicate === 'cents')!;
    const others = state.claims!.filter((c) => !(c.subject === 'budget' && c.predicate === 'cents'));
    const offer = (value: number, extra: Partial<typeof base>) => ({ ...base, value, ...extra });
    const fee = termPositions({
      deal: bundle.deal,
      creator: bundle.creator,
      claims: [
        offer(100_000, { party: 'brand', valid_to: '2026-01-01T00:00:00Z' }),
        offer(999_999, { party: 'creator', modality: 'rejected' }),
        offer(777_777, { party: 'creator', modality: 'proposed' }),
        offer(550_000, { party: 'brand', valid_to: null, modality: 'proposed' }),
        ...others,
      ],
      events: bundle.events!,
    }).find((t) => t.id === 'fee')!;
    expect(fee.brand.value).toBe(550_000);
  });

  it('never gives a side a position it has no source for', () => {
    const bare = termPositions({
      deal: bundle.deal,
      creator: { ...bundle.creator, stated_preferences: {}, rate_floor_cents: null },
      claims: [],
      events: [],
    });
    for (const term of bare) {
      expect(term.brand.basis, term.id).toBe('unknown');
      expect(term.creator.basis, term.id).toBe('unknown');
      expect(term.status, term.id).toBe('unknown');
    }
  });
});

describe('decisions', () => {
  it('keeps a blocked action out of the ranking even if the payload ranks it', () => {
    const tampered: Decision = {
      ...decision,
      ranking: {
        ...decision.ranking,
        recommended_candidate_id: 'act_accept_brand',
        ranked: [{ candidate_id: 'act_accept_brand', total: 0.99, heuristic_confidence: 0.9 }],
      },
    };
    expect(isBlocked(tampered, 'act_accept_brand')).toBe(true);
    expect(groupCandidates(tampered).ranked).toEqual([]);
    expect(groupCandidates(tampered).blocked.map((c) => c.id)).toContain('act_accept_brand');
    expect(recommendedAction(tampered)).toBeNull();
  });

  it('spots an event newer than the decision', () => {
    const later = { ...bundle.events![0], id: 'late', occurred_at: '2026-12-19T09:00:00-05:00' };
    expect(newerEvent(decision, bundle.events!)).toBeUndefined();
    expect(newerEvent(decision, [...bundle.events!, later])?.id).toBe('late');
  });
});

describe('ranking arithmetic', () => {
  it('keeps the six weights summing to 1 while one moves', () => {
    for (const key of objectiveKeys) {
      for (const value of [0, 0.35, 1]) {
        const next = rebalance(decision.ranking.weights, key, value);
        expect(next[key]).toBeCloseTo(value, 6);
        expect(sum(next)).toBeCloseTo(1, 6);
      }
    }
  });

  it('can genuinely swap the order when revenue dominates', () => {
    const heavy = rebalance(decision.ranking.weights, 'revenue_impact', 0.8);
    const next = rerank(decision.ranking, heavy, 'what-if');
    expect(next.recommended_candidate_id).toBe('act_counter_perpetual');
    expect(rankingChanges(decision.ranking, next).find((c) => c.candidate_id === 'act_counter_perpetual')).toMatchObject(
      { before_rank: 2, after_rank: 1 },
    );
  });
});

describe('evidence and words', () => {
  it('finds a quote across line breaks and reports offsets in the original', () => {
    const text = 'the usage\nhas to stay perpetual.';
    expect(locate('usage has to stay', text)).toEqual([4, 21]);
    expect(locate('usage must end', text)).toBeNull();
  });

  it('marks overlapping quotes once', () => {
    const parts = markQuotes('one two three four', ['one two', 'two three']);
    expect(parts).toEqual([
      { text: 'one two three', marked: true },
      { text: ' four', marked: false },
    ]);
  });

  it('formats money, strength and fact values', () => {
    expect(money(420000)).toBe('$4,200');
    expect(strength(0.82)).toBe('Strong, 0.82 heuristic');
    expect(factValue('duration_days', 90)).toBe('90 days');
    expect(factValue('cents', '650000')).toBe('$6,500');
    expect(factValue('perpetual', null)).toBe('Unknown');
  });
});

describe('a healthy wait', () => {
  const waiting: Decision = {
    ...decision,
    diagnosis: { deal_id: 'deal_001', status: 'no_active_blocker', hypotheses: [] },
  };

  it('is not worded as missing evidence', () => {
    expect(diagnosisHeadline(waiting)).toBe('Nothing is blocking this deal');
    expect(leadLens(waiting)).toBe('waiting');
  });
});

describe('engine parameter display (W8)', () => {
  it('reads list values as lists and keeps units out of labels', async () => {
    expect(factValue('channels', ['organic_social', 'paid_media'])).toBe('Organic social, Paid media');
    expect(factValue('exclusivity_carveouts', [])).toBe('None');
    const { terms } = await import('../src/features/decision/ActionDetail');
    const rows = Object.fromEntries(
      terms({ ...decision.candidates[0], params: { base_fee_cents: 660000, exclusivity_days: 30 } }),
    );
    expect(rows['Base fee']).toBe('$6,600');
    expect(rows.Exclusivity).toBe('30 days');
  });
});

describe('authority label display (W8)', () => {
  it('turns the stored compact label into words', () => {
    expect(
      authorityLabel('governing|brand_marketing|email: brand finance authorized the revision'),
    ).toBe('Governing source from Brand marketing via email: brand finance authorized the revision');
    expect(authorityLabel('record|record|record: from the signed contract')).toBe(
      'Structured record: from the signed contract',
    );
    expect(authorityLabel('hearsay|brand_sales|call_note: relayed by the brand')).toBe(
      'Hearsay from Brand sales via call note: relayed by the brand',
    );
  });
});

describe('engine prose wording', () => {
  it('names blockers, actions, approval tiers and policies in product words', () => {
    expect(
      engineText(
        'Diagnosis: terms usage rights (heuristic confidence 0.90, not a probability). Brand wants perpetual use. Recommended next step: counter offer - Counter at $4,200.',
      ),
    ).toBe(
      'Diagnosis: Usage rights (heuristic confidence 0.90, not a probability). Brand wants perpetual use. Recommended next step: Counter the offer - Counter at $4,200.',
    );
    expect(engineText('Stays a proposal requiring tier_c_commercial_legal human approval; nothing is sent.')).toBe(
      'Stays a proposal requiring commercial or legal human approval; nothing is sent.',
    );
    expect(engineText('policy_rate_floor: Offer is below the floor.; policy_usage_compensation: Paid media is unpaid.')).toBe(
      'Creator rate floor: Offer is below the floor.; Usage must be paid: Paid media is unpaid.',
    );
  });

  it('names the diagnosed blocker and separates the next-step sentence', () => {
    expect(
      engineText(
        "offer of 950 USD is below the creator's rate floor of 3,800 USD Recommended next step: counter offer - Counter at $3,800. It targets the diagnosed terms compensation blocker.",
      ),
    ).toBe(
      "offer of 950 USD is below the creator's rate floor of 3,800 USD. Recommended next step: Counter the offer - Counter at $3,800. It targets the diagnosed compensation blocker.",
    );
  });

  it('rewrites attention reasons and leaves unknown wording alone', () => {
    expect(engineText('No decision yet - analyze this deal')).toBe('No recommendation yet - open the deal to get one');
    expect(engineText('Terms exclusivity')).toBe('Exclusivity');
    expect(engineText('Diagnosis: something new (heuristic confidence 0.40, not a probability).')).toBe(
      'Diagnosis: something new (heuristic confidence 0.40, not a probability).',
    );
    expect(engineText('New evidence arrived after the last decision')).toBe('New evidence arrived after the last decision');
    expect(engineText(undefined)).toBe('');
  });
});
