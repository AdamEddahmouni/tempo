import { describe, expect, it } from 'vitest';
import type { DealDetailResponse, Decision, Event } from '../../api/contracts.gen';
import { deriveViability } from './deriveViability';
import { claim, event, makeDecision, makeDetail, ref } from './testFixtures';
import type { ViabilityContext } from './types';

const run = (
  detail: DealDetailResponse,
  options: {
    events?: Event[];
    decision?: Decision | null;
    stale?: boolean;
    managerTargetCents?: number | null;
  } = {},
) =>
  deriveViability({
    detail,
    events: options.events ?? [],
    decision: options.decision ?? null,
    ...(options.stale !== undefined ? { stale: options.stale } : {}),
    ...(options.managerTargetCents !== undefined
      ? { managerTargetCents: options.managerTargetCents }
      : {}),
  } satisfies ViabilityContext);

const brand = (id: string, cents: number, extra = {}) =>
  claim(id, 'budget', 'cents', cents, { party: 'brand', ...extra });
const floor = (id: string, cents: number, extra = {}) =>
  claim(id, 'compensation', 'floor_cents', cents, { party: 'creator', ...extra });
const ask = (id: string, cents: number, party: 'creator' | 'manager' = 'manager', extra = {}) =>
  claim(id, 'compensation', 'ask_cents', cents, { party, ...extra });
const usageFee = (id: string, cents: number, extra = {}) =>
  claim(id, 'usage_rights', 'fee_ask_cents', cents, { party: 'creator', ...extra });

describe('deal 003-shaped package (all-in total stated)', () => {
  const detail = makeDetail({
    claims: [
      floor('f_base', 400_000),
      floor('f_total', 610_000),
      usageFee('u_rights', 210_000),
      ask('a_target', 630_000),
      brand('b_offer', 420_000),
      claim('x_brand_days', 'exclusivity', 'duration_days', 90, { party: 'brand' }),
      claim('x_cap', 'exclusivity', 'max_acceptable_days', 30, { party: 'creator' }),
      claim('x_rival', 'exclusivity', 'active_rival_conflict', 'Ridgeway Running', {
        party: 'creator',
      }),
      claim('x_request', 'exclusivity', 'carveout_requested', true, { party: 'manager' }),
    ],
  });

  it('shows the all-in minimum once, with the base and rights it contains', () => {
    const result = run(detail);
    expect(result.packageMinimum?.cents).toBe(610_000);
    expect(result.packageMinimumIsDerived).toBe(false);
    expect(result.creatorBaseRate?.cents).toBe(400_000);
    expect(result.applicableRightsTotal).toBe(210_000);
    expect(result.creatorFloor?.cents).toBe(400_000);
  });

  it('keeps the manager target out of the creator floor', () => {
    const result = run(detail);
    expect(result.managerTarget?.cents).toBe(630_000);
    expect(result.creatorFloor?.cents).not.toBe(630_000);
    expect(result.creatorBaseRate?.cents).not.toBe(630_000);
    expect(result.managerTarget?.caveat).toMatch(/not a mandatory creator floor/i);
  });

  it('reports the 1,900-dollar shortfall against the 4,200-dollar offer', () => {
    const result = run(detail);
    expect(result.status).toBe('shortfall');
    expect(result.shortfallCents).toBe(190_000);
    expect(result.surplusCents).toBeNull();
    expect(result.headline).toContain('$1,900');
    expect(result.headline).toContain('$6,100');
  });

  it('compares exclusivity duration and lists the uncovered rival', () => {
    const result = run(detail);
    expect(result.exclusivity.requestedDays).toBe(90);
    expect(result.exclusivity.capDays).toBe(30);
    expect(result.exclusivity.overByDays).toBe(60);
    expect(result.exclusivity.status).toBe('over');
    expect(result.exclusivity.outstandingCarveOuts).toEqual(['Ridgeway Running']);
    expect(result.exclusivity.clear).toBe(false);
  });

  it('never reports creator consent from a monetary comparison', () => {
    expect(run(detail).consent.established).toBe(false);
  });
});

describe('computed minimum when no all-in total is stated', () => {
  const detail = makeDetail({
    claims: [
      floor('f_base', 400_000),
      usageFee('u_rights', 210_000),
      claim('brand_perpetual', 'usage_rights', 'perpetual', true, { party: 'brand' }),
      ask('a_target', 630_000),
      brand('b_offer', 420_000),
    ],
  });

  it('computes base + rights and labels it as derived', () => {
    const result = run(detail);
    expect(result.packageMinimum?.cents).toBe(610_000);
    expect(result.packageMinimumIsDerived).toBe(true);
    expect(result.shortfallCents).toBe(190_000);
    expect(result.assumptions.map((a) => a.code)).toContain('base-plus-rights');
  });

  it('uses the profile base when the ask is above base + rights', () => {
    const result = run(
      makeDetail({
        creator: { rate_floor_cents: 400_000 },
        claims: [
          usageFee('u_rights', 210_000),
          claim('brand_perpetual', 'usage_rights', 'perpetual', true, { party: 'brand' }),
          ask('a_target', 630_000),
          brand('b_offer', 420_000),
        ],
      }),
    );
    expect(result.creatorBaseRate?.cents).toBe(400_000);
    expect(result.managerTarget?.cents).toBe(630_000);
    expect(result.assumptions.map((a) => a.code)).toContain('ask-above-requirement');
  });
});

describe('threshold outcomes are never green lights', () => {
  const baseClaims = [
    floor('f_base', 400_000),
    usageFee('u_rights', 210_000),
    claim('brand_perpetual', 'usage_rights', 'perpetual', true, { party: 'brand' }),
  ];

  it('says a meeting offer is still not consent', () => {
    const result = run(makeDetail({ claims: [...baseClaims, brand('b_offer', 610_000)] }));
    expect(result.status).toBe('meets-minimum');
    expect(result.shortfallCents).toBeNull();
    expect(result.headline).toMatch(/not creator consent/i);
  });

  it('reports a surplus without calling it viable', () => {
    const result = run(makeDetail({ claims: [...baseClaims, brand('b_offer', 650_000)] }));
    expect(result.status).toBe('surplus');
    expect(result.surplusCents).toBe(40_000);
    expect(result.headline).toMatch(/not creator consent/i);
  });
});

describe('missing and contradictory brand data', () => {
  it('returns unknown when no brand offer is recorded', () => {
    const result = run(makeDetail({ claims: [floor('f_base', 400_000)] }));
    expect(result.brandOffer).toBeNull();
    expect(result.status).toBe('unknown');
    expect(result.missing.map((m) => m.code)).toContain('brand-offer-missing');
  });

  it('refuses to pick between active brand figures that disagree', () => {
    const result = run(
      makeDetail({ claims: [brand('b1', 420_000), brand('b2', 500_000), floor('f', 400_000)] }),
    );
    expect(result.brandOffer).toBeNull();
    expect(result.status).toBe('unknown');
    expect(result.missing.map((m) => m.code)).toContain('brand-offer-conflict');
  });

  it('uses the agreed figure when other active brand figures are only proposals', () => {
    const result = run(
      makeDetail({
        claims: [
          brand('b1', 420_000),
          brand('b2', 500_000, { modality: 'agreed' }),
          floor('f', 400_000),
        ],
      }),
    );
    expect(result.brandOffer?.cents).toBe(500_000);
    expect(result.brandOffer?.caveat).toMatch(/\$4,200/);
  });

  it('ignores a superseded brand offer', () => {
    const result = run(
      makeDetail({
        claims: [
          brand('b_old', 320_000, { valid_to: '2026-12-09T00:00:00-05:00' }),
          brand('b_new', 500_000),
        ],
      }),
    );
    expect(result.brandOffer?.cents).toBe(500_000);
    expect(result.sources.find((s) => s.claimId === 'b_old')?.used).toBe(false);
    expect(result.sources.find((s) => s.claimId === 'b_old')?.reason).toMatch(/superseded/i);
  });

  it('does not accept a creator-quoted figure as the brand offer', () => {
    const result = run(
      makeDetail({
        claims: [claim('b_creator', 'budget', 'cents', 999_999, { party: 'creator' })],
      }),
    );
    expect(result.brandOffer).toBeNull();
  });

  it('ignores null and boolean budget values', () => {
    const result = run(
      makeDetail({
        claims: [
          brand('b_null', null as unknown as number),
          brand('b_bool', true as unknown as number),
          brand('b_ok', 420_000),
        ],
      }),
    );
    expect(result.brandOffer?.cents).toBe(420_000);
  });

  it('flags a live offer above the brand hard ceiling', () => {
    const result = run(
      makeDetail({
        claims: [
          brand('b_offer', 500_000),
          claim('b_ceiling', 'budget', 'hard_ceiling_cents', 420_000, { party: 'brand' }),
          floor('f', 400_000),
        ],
      }),
    );
    expect(result.brandCeiling?.cents).toBe(420_000);
    expect(result.status).toBe('unknown');
    expect(result.missing.map((m) => m.code)).toContain('brand-ceiling-below-offer');
  });
});

describe('base rate and floor authority', () => {
  it('prefers a deal-specific creator floor over the profile floor', () => {
    const result = run(
      makeDetail({
        creator: { rate_floor_cents: 350_000 },
        claims: [floor('f_deal', 450_000)],
      }),
    );
    expect(result.creatorBaseRate?.cents).toBe(450_000);
    expect(result.creatorFloor?.cents).toBe(450_000);
    expect(result.creatorBaseRate?.basis).toBe('creator-stated');
  });

  it('falls back to the profile floor with a caveat when the deal says nothing', () => {
    const result = run(makeDetail({ creator: { rate_floor_cents: 350_000 } }));
    expect(result.creatorBaseRate?.cents).toBe(350_000);
    expect(result.creatorBaseRate?.caveat).toMatch(/profile/i);
  });

  it('reports contradictory floors instead of inventing a base', () => {
    const result = run(
      makeDetail({ claims: [floor('f1', 400_000), floor('f2', 700_000)] }),
    );
    expect(result.creatorBaseRate).toBeNull();
    expect(result.missing.map((m) => m.code)).toContain('creator-floor-conflict');
  });

  it('ignores a negative amount and keeps the valid fallback', () => {
    const result = run(
      makeDetail({
        creator: { rate_floor_cents: 400_000 },
        claims: [floor('f_bad', -5)],
      }),
    );
    expect(result.creatorBaseRate?.cents).toBe(400_000);
    expect(result.missing.map((m) => m.code)).toContain('talent-amount-invalid');
  });
});

describe('usage alternatives', () => {
  const alternatives = [
    usageFee('u_900', 90_000),
    usageFee('u_450', 45_000),
    floor('f_base', 320_000),
    brand('b_offer', 320_000),
  ];

  it('never adds mutually exclusive usage quotes together', () => {
    const result = run(
      makeDetail({
        claims: alternatives,
        deal: { terms: { usage_rights: { paid_media_allowed: true } } },
      }),
    );
    expect(result.applicableRightsTotal).toBeNull();
    expect(result.packageMinimum).toBeNull();
    expect(result.rights[0].options.map((o) => o.cents).sort()).toEqual([45_000, 90_000]);
    expect(result.missing.map((m) => m.code)).toContain('package-minimum-unknown');
    expect(result.requirementOptions.map((o) => o.cents).sort()).toEqual([365_000, 410_000]);
  });

  it('picks the alternative that matches the requested term and keeps the other visible', () => {
    const result = run(
      makeDetail({
        claims: [
          usageFee('u_900', 90_000),
          usageFee('u_450', 45_000),
          claim('u_days_180', 'usage_rights', 'duration_days', 180, {
            party: 'manager',
            evidence: [ref('ev_quote', 'six months')],
          }),
          claim('u_days_90', 'usage_rights', 'duration_days', 90, {
            party: 'manager',
            evidence: [ref('ev_short', '90 days')],
          }),
          claim('brand_days', 'usage_rights', 'duration_days', 180, { party: 'brand' }),
          floor('f_base', 320_000),
          brand('b_offer', 320_000),
        ],
        events: [event('ev_quote', 'manager'), event('ev_short', 'manager')],
      }),
    );
    // Both prices sit in the same event as both durations, so neither is paired:
    // coverage stays unknown rather than guessed by order.
    expect(result.applicableRightsTotal).toBeNull();
    expect(result.rights[0].options.filter((option) => option.cents !== null)).toHaveLength(2);
  });

  it('uses a single quote paired with the matching term', () => {
    const result = run(
      makeDetail({
        claims: [
          usageFee('u_900', 90_000, { evidence: [ref('ev_six', 'six months')] }),
          claim('u_days_180', 'usage_rights', 'duration_days', 180, {
            party: 'creator',
            evidence: [ref('ev_six', 'six months')],
          }),
          claim('brand_days', 'usage_rights', 'duration_days', 180, { party: 'brand' }),
          floor('f_base', 320_000),
          brand('b_offer', 320_000),
        ],
        events: [event('ev_six', 'creator')],
      }),
    );
    expect(result.applicableRightsTotal).toBe(90_000);
    expect(result.packageMinimum?.cents).toBe(410_000);
    expect(result.shortfallCents).toBe(90_000);
  });

  it('lists an unpriced term alternative without borrowing the other price', () => {
    const result = run(
      makeDetail({
        claims: [
          usageFee('u_900', 90_000, { evidence: [ref('ev_six', 'six months')] }),
          claim('u_days_180', 'usage_rights', 'duration_days', 180, {
            party: 'creator',
            evidence: [ref('ev_six', 'six months')],
          }),
          claim('u_days_90', 'usage_rights', 'duration_days', 90, {
            party: 'creator',
            evidence: [ref('ev_short', '90 days')],
          }),
          claim('brand_days', 'usage_rights', 'duration_days', 180, { party: 'brand' }),
          floor('f_base', 320_000),
          brand('b_offer', 320_000),
        ],
        events: [event('ev_six', 'creator'), event('ev_short', 'creator')],
      }),
    );
    expect(result.applicableRightsTotal).toBe(90_000);
    const options = result.rights[0].options;
    expect(
      options.some((option) => option.cents === null && option.termDays === 90 && option.applicable === 'no'),
    ).toBe(true);
    expect(options.every((option) => option.cents !== 45_000)).toBe(true);
  });

  it('notes when a rights price has no recorded brand request', () => {
    const result = run(makeDetail({ claims: [usageFee('u_rights', 210_000)] }));
    expect(result.assumptions.map((a) => a.code)).toContain('rights-price-without-request');
    expect(result.applicableRightsTotal).toBe(210_000);
  });

  it('does not treat the brand’s zero rights valuation as the creator price', () => {
    const result = run(
      makeDetail({
        claims: [
          usageFee('u_rights', 210_000),
          claim('brand_perpetual', 'usage_rights', 'perpetual', true, { party: 'brand' }),
          claim('brand_zero', 'usage_rights', 'compensation_cents', 0, { party: 'brand' }),
        ],
      }),
    );
    expect(result.brandRightsCompensation?.cents).toBe(0);
    expect(result.applicableRightsTotal).toBe(210_000);
  });

  it('explains a missing rights price instead of assuming zero', () => {
    const result = run(
      makeDetail({
        claims: [
          floor('f_base', 400_000),
          claim('brand_perpetual', 'usage_rights', 'perpetual', true, { party: 'brand' }),
        ],
      }),
    );
    expect(result.applicableRightsTotal).toBeNull();
    expect(result.missing.map((m) => m.code)).toContain('rights-price-missing');
  });
});

describe('exclusivity', () => {
  it('prefers a creator deal statement over the profile cap', () => {
    const result = run(
      makeDetail({
        creator: { stated_preferences: { max_exclusivity_days: 30 } },
        claims: [
          claim('brand_days', 'exclusivity', 'duration_days', 90, { party: 'brand' }),
          claim('creator_cap', 'exclusivity', 'max_acceptable_days', 60, { party: 'creator' }),
        ],
      }),
    );
    expect(result.exclusivity.capDays).toBe(60);
    expect(result.exclusivity.capBasis).toBe('creator-stated');
    expect(result.exclusivity.overByDays).toBe(30);
  });

  it('keeps a within-cap duration visible but not clear when a rival is uncovered', () => {
    const result = run(
      makeDetail({
        claims: [
          claim('brand_days', 'exclusivity', 'duration_days', 30, { party: 'brand' }),
          claim('creator_cap', 'exclusivity', 'max_acceptable_days', 30, { party: 'creator' }),
          claim('rival', 'exclusivity', 'active_rival_conflict', 'Harbor Footwear', {
            party: 'creator',
          }),
        ],
      }),
    );
    expect(result.exclusivity.status).toBe('within');
    expect(result.exclusivity.outstandingCarveOuts).toEqual(['Harbor Footwear']);
    expect(result.exclusivity.clear).toBe(false);
    expect(result.exclusivity.caveat).toMatch(/carved out/i);
  });

  it('marks a named rival covered when the brand grants it', () => {
    const result = run(
      makeDetail({
        claims: [
          claim('brand_days', 'exclusivity', 'duration_days', 30, { party: 'brand' }),
          claim('rival', 'exclusivity', 'active_rival_conflict', 'Harbor Footwear', {
            party: 'creator',
          }),
          claim('grant', 'exclusivity', 'carveout_granted', true, { party: 'brand' }),
          claim('named', 'exclusivity', 'carveout_for', 'Harbor Footwear', { party: 'brand' }),
        ],
      }),
    );
    expect(result.exclusivity.outstandingCarveOuts).toEqual([]);
    expect(result.exclusivity.carveOuts.map((c) => c.status)).toContain('covered');
  });

  it('reports an unknown comparison when the creator cap is missing', () => {
    const result = run(
      makeDetail({
        claims: [claim('brand_days', 'exclusivity', 'duration_days', 90, { party: 'brand' })],
      }),
    );
    expect(result.exclusivity.status).toBe('unknown');
    expect(result.exclusivity.capDays).toBeNull();
    expect(result.missing.map((m) => m.code)).toContain('exclusivity-cap-missing');
  });

  it('reports contradictory brand durations rather than choosing one', () => {
    const result = run(
      makeDetail({
        claims: [
          claim('d1', 'exclusivity', 'duration_days', 90, { party: 'brand' }),
          claim('d2', 'exclusivity', 'duration_days', 180, { party: 'brand' }),
        ],
      }),
    );
    expect(result.exclusivity.requestedDays).toBeNull();
    expect(result.missing.map((m) => m.code)).toContain('exclusivity-request-conflict');
  });
});

describe('staleness, currency and host input', () => {
  it('marks a decision made from a different state as stale', () => {
    const detail = makeDetail({ state: { state_hash: 'sha256:new' } });
    const decision = makeDecision({ state_hash: 'sha256:old' });
    const result = run(detail, { decision });
    expect(result.stale).toBe(true);
    expect(result.staleReasons.join(' ')).toMatch(/different deal state/i);
    // W8-R8 (R8-F1): the figures come from the current state, so the headline is not marked
    // out of date; the staleness belongs to the recommendation and is reported separately.
    expect(result.headline.startsWith('Out of date')).toBe(false);
    expect(result.staleReasons.join(' ')).toMatch(/recommendation/i);
  });

  it('marks a view stale when an event is newer than the decision', () => {
    const detail = makeDetail({ claims: [brand('b', 420_000)] });
    const events = [event('late', 'brand', '2026-12-11T10:00:00-05:00')];
    const decision = makeDecision({ created_at: '2026-12-10T12:00:00-05:00' });
    const result = run(detail, { decision, events });
    expect(result.stale).toBe(true);
    // W8-R8 (R8-F2): reasons name the kind and date of the event, never its internal id.
    expect(result.staleReasons.join(' ')).toContain('2026-12-11');
    expect(result.staleReasons.join(' ')).not.toContain('(late)');
  });

  it('preserves a non-USD currency in facts and wording', () => {
    const result = run(
      makeDetail({
        deal: { currency: 'EUR' },
        claims: [floor('f', 400_000), usageFee('u', 210_000), brand('b', 420_000)],
      }),
    );
    expect(result.currency).toBe('EUR');
    expect(result.brandOffer?.currency).toBe('EUR');
    expect(result.headline).toContain('€');
  });

  it('shows a host-provided manager target as a target, never a floor', () => {
    const result = run(makeDetail({ claims: [floor('f', 400_000)] }), {
      managerTargetCents: 650_000,
    });
    expect(result.managerTarget?.cents).toBe(650_000);
    expect(result.managerTarget?.basis).toBe('host-provided');
    expect(result.creatorFloor?.cents).toBe(400_000);
  });
});
