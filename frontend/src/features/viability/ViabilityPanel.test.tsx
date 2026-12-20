// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import type { Event } from '../../api/contracts.gen';
import { claim, event, makeDecision, makeDetail, ref } from './testFixtures';
import { ViabilityPanel } from './ViabilityPanel';

afterEach(cleanup);

const events: Event[] = [
  event(
    'ev_creator',
    'creator',
    '2026-12-10T10:00:00-05:00',
    'My base is $4,000, perpetual rights need +$2,100.',
  ),
  event('ev_brand', 'brand', '2026-12-08T10:00:00-05:00', 'We have $4,200 for the package.'),
  event('ev_manager', 'manager', '2026-12-12T10:00:00-05:00', 'We need $6,300 all-in.'),
];

const detail = makeDetail({
  claims: [
    claim('f_base', 'compensation', 'floor_cents', 400_000, {
      party: 'creator',
      evidence: [ref('ev_creator', 'My base is $4,000')],
    }),
    claim('u_rights', 'usage_rights', 'fee_ask_cents', 210_000, {
      party: 'creator',
      evidence: [ref('ev_creator', 'perpetual rights need +$2,100')],
    }),
    claim('b_offer', 'budget', 'cents', 420_000, {
      party: 'brand',
      evidence: [ref('ev_brand', 'We have $4,200')],
    }),
    claim('brand_perpetual', 'usage_rights', 'perpetual', true, { party: 'brand' }),
    claim('a_target', 'compensation', 'ask_cents', 630_000, {
      party: 'manager',
      evidence: [ref('ev_manager', 'We need $6,300')],
    }),
  ],
});

const renderPanel = (
  overrides: Partial<Parameters<typeof ViabilityPanel>[0]> = {},
) =>
  render(
    <ViabilityPanel
      detail={detail}
      decision={makeDecision({ created_at: '2026-12-13T00:00:00-05:00' })}
      events={events}
      stale={false}
      provenance="contract-fixture"
      {...overrides}
    />,
  );

describe('ViabilityPanel', () => {
  it('shows the offer, minimum and shortfall in one read', () => {
    renderPanel();
    expect(screen.getByRole('heading', { name: 'Viability' })).toBeTruthy();
    expect(screen.getAllByText('$4,200').length).toBeGreaterThan(0);
    expect(screen.getAllByText('$6,100').length).toBeGreaterThan(0);
    expect(screen.getAllByText('$1,900').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Shortfall').length).toBeGreaterThan(0);
  });

  it('always says that meeting a number is not consent', () => {
    renderPanel();
    expect(screen.getByText(/not consent or commercial permission/i)).toBeTruthy();
  });

  it('shows an out-of-date banner when the view is stale', () => {
    renderPanel({ stale: true });
    // W8-R8 (R8-F1): the banner names the recommendation as out of date, not the figures.
    expect(screen.getByText('Recommendation out of date')).toBeTruthy();
    expect(screen.getByText(/These figures come from the current record/i)).toBeTruthy();
    expect(screen.getByText(/Re-run the recommendation before acting/i)).toBeTruthy();
  });

  it('shows missing information and no invented gap when the record is empty', () => {
    renderPanel({ detail: makeDetail(), events: [] });
    expect(screen.getAllByText('Not established').length).toBeGreaterThan(0);
    fireEvent.click(screen.getByText('Sources, assumptions and gaps'));
    expect(screen.getAllByText(/No live brand offer amount is on record/i).length).toBeGreaterThan(0);
    expect(screen.queryByText(/^\$/)).toBeNull();
  });

  it('never renders a bare “viable” verdict', () => {
    const { container } = renderPanel();
    expect(container.textContent).not.toMatch(/\bviable\b/i);
    expect(container.textContent).toMatch(/not consent/i);
  });

  it('links each number to its evidence quote and keeps the claim audit', () => {
    renderPanel();
    fireEvent.click(screen.getByText('Sources, assumptions and gaps'));
    expect(screen.getAllByText(/My base is \$4,000/).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByText(/Every claim considered/));
    expect(screen.getByText('compensation.floor_cents')).toBeTruthy();
  });

  it('formats a non-USD deal in its own currency', () => {
    const { container } = renderPanel({
      detail: makeDetail({
        deal: { ...detail.deal, currency: 'EUR' },
        claims: detail.state.claims,
      }),
    });
    const figures = container.querySelector('dl');
    expect(figures?.textContent).toContain('€4,200');
    expect(figures?.textContent).not.toContain('$');
  });
});
