// @vitest-environment jsdom
/**
 * W8-R8 integration regressions: the W16 viability panel and W19 intervention plan as mounted
 * in the real pages, and the single staleness rule they share. Fixture data only.
 */
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { StrictMode } from 'react';
import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import type { Decision, Event } from '../src/api/contracts.gen';
import { createFixtureSource } from '../src/api/fixtureSource';
import type { DataSource } from '../src/api/source';
import { App } from '../src/app/App';
import { staleness } from '../src/lib/staleness';

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function () {
    this.setAttribute('open', '');
  };
  HTMLDialogElement.prototype.close = function () {
    this.removeAttribute('open');
  };
  Element.prototype.scrollIntoView = () => {};
  window.scrollTo = () => {};
});

afterEach(() => {
  cleanup();
  window.location.hash = '';
});

function open(hash: string, source: DataSource = createFixtureSource()) {
  window.location.hash = hash;
  return render(
    <StrictMode>
      <App source={source} />
    </StrictMode>,
  );
}

/** The fixture source with some members replaced; the fixture itself is untouched. */
function withOverrides(make: (base: DataSource) => Partial<DataSource>): DataSource {
  const base = createFixtureSource();
  return { ...base, ...make(base) };
}

const withStatus = (status: Decision['status']) =>
  withOverrides((base) => ({
    getLatestDecision: async (dealId: string) => ({
      ...(await base.getLatestDecision(dealId))!,
      status,
    }),
    getDecision: async (id: string) => ({ ...(await base.getDecision(id)), status }),
  }));

const deal = '#/deals/deal_001';
const decisionPage = '#/deals/deal_001/decision';

const decision = (over: Partial<Decision> = {}): Decision =>
  ({
    id: 'dec_a',
    deal_id: 'deal_x',
    created_at: '2026-12-10T12:00:00Z',
    status: 'proposed',
    ...over,
  }) as Decision;
const event = (occurred_at: string): Event =>
  ({ id: 'evt', deal_id: 'deal_x', kind: 'email_inbound', occurred_at }) as Event;

describe('one staleness rule', () => {
  it('is current when nothing newer is known', () => {
    const result = staleness({ shown: decision(), latest: decision(), events: [] });
    expect(result).toMatchObject({ stale: false, reasons: [], refreshing: false });
  });

  it('counts a newer decision, a superseded status and a later event separately', () => {
    const shown = decision({ status: 'superseded' });
    const result = staleness({
      shown,
      latest: decision({ id: 'dec_b' }),
      events: [event('2026-12-11T09:00:00Z')],
    });
    expect(result.reasons).toEqual(['newer_decision', 'superseded', 'new_event']);
  });

  it('counts the server flag only for the newest decision', () => {
    const forLatest = staleness({ shown: decision(), latest: decision(), events: [], serverFlag: true });
    expect(forLatest.reasons).toEqual(['server']);
    expect(forLatest.serverStale).toBe(true);
    const forOlder = staleness({
      shown: decision(),
      latest: decision({ id: 'dec_b' }),
      events: [],
      serverFlag: true,
    });
    expect(forOlder.serverStale).toBe(false);
    expect(forOlder.reasons).toEqual(['newer_decision']);
  });

  it('does not let a lagging deal detail mark a fresh decision stale', () => {
    const result = staleness({
      shown: decision({ id: 'dec_b' }),
      latest: decision({ id: 'dec_b' }),
      events: [],
      detail: { latest_decision_id: 'dec_a' },
    });
    expect(result.stale).toBe(false);
  });

  it('uses the detail only when no latest decision is known', () => {
    const result = staleness({
      shown: decision(),
      latest: null,
      events: [],
      detail: { latest_decision_id: 'dec_b' },
    });
    expect(result.reasons).toEqual(['newer_decision']);
  });

  it('reports a pending refresh without calling the decision stale', () => {
    const result = staleness({ shown: decision(), latest: decision(), events: [], pinnedId: 'dec_b' });
    expect(result).toMatchObject({ stale: false, refreshing: true });
  });

  it('ignores an unknown server flag', () => {
    expect(staleness({ shown: decision(), latest: decision(), events: [] }).serverStale).toBe(false);
  });
});

describe('W16 viability on the Deal page', () => {
  it('is mounted after the lenses and states that a gap is not consent', async () => {
    open(deal);
    const heading = await screen.findByRole('heading', { name: 'Viability' });
    const panel = heading.closest('section')!;
    expect(within(panel).getAllByText(/not consent or commercial permission/i).length).toBeGreaterThan(0);
    expect(screen.queryByText('Recommendation out of date')).toBeNull();
  });

  it('shows policy-only invalidation on the Deal page and keeps the figures current', async () => {
    open(deal, withOverrides(() => ({ isDealDecisionStale: () => true })));
    expect(await screen.findByText('Policies or deal state changed since this decision')).toBeTruthy();
    expect(screen.getByText('Recommendation out of date')).toBeTruthy();
    expect(screen.getByText(/These figures come from the current record/)).toBeTruthy();
  });

  it('shows the commercial figures before any recommendation has been run', async () => {
    open(deal, withOverrides(() => ({ getLatestDecision: async () => null })));
    const heading = await screen.findByRole('heading', { name: 'Viability' });
    expect(within(heading.closest('section')!).queryByText('Recommendation out of date')).toBeNull();
  });

  it('labels the fee row as a profile-floor comparison only', async () => {
    open(deal);
    await screen.findByRole('heading', { name: 'Viability' });
    const notes = screen.getAllByText(/profile rate floor only/);
    expect(notes.length).toBeGreaterThan(0);
  });
});

describe('W19 intervention plan on the Decision page', () => {
  it('plans the recommended action and does not repeat the engine triggers', async () => {
    open(decisionPage);
    expect(await screen.findByText('What would change this')).toBeTruthy();
    expect(screen.getAllByText('Intervention plan').length).toBe(1);
    expect(screen.getByText(/listed under .What would change/)).toBeTruthy();
    expect(screen.getAllByText('Brand raises the total offer')).toHaveLength(1);
  });

  it('never borrows the plan for an inspected alternative', async () => {
    open(decisionPage);
    await screen.findByText('What would change this');
    fireEvent.click(screen.getByRole('button', { name: /Send a follow-up/ }));
    expect(await screen.findByText(/has no plan for this option/)).toBeTruthy();
    // Options can share an action type, so the note names them by their list number.
    expect(screen.getByRole('heading', { name: /This plan covers option 1 \(.+\), not option \d/ })).toBeTruthy();
    const back = screen.getByRole('button', { name: /^Back to / });
    fireEvent.click(back);
    await waitFor(() => expect(screen.queryByText(/has no plan for this option/)).toBeNull());
  });

  it('shows an approved recommendation as approved, not as a dead deal', async () => {
    open(decisionPage, withStatus('approved'));
    expect(await screen.findByText('Recommendation approved (simulated)')).toBeTruthy();
    expect(screen.queryByText('Stop pursuing')).toBeNull();
  });

  it('shows a rejected recommendation as rejected, not as a dead deal', async () => {
    open(decisionPage, withStatus('rejected'));
    expect((await screen.findAllByText('Recommendation rejected')).length).toBeGreaterThan(0);
    expect(screen.queryByText('Stop pursuing')).toBeNull();
  });

  it('turns to reassessment and turns approval off when the server says policies changed', async () => {
    open(decisionPage, withOverrides(() => ({ isDealDecisionStale: () => true })));
    expect((await screen.findAllByText('Reassess before acting')).length).toBeGreaterThan(0);
    expect(screen.getByText(/from an out-of-date recommendation/)).toBeTruthy();
    const approve = screen.getByRole('button', { name: 'Approve' }) as HTMLButtonElement;
    expect(approve.disabled).toBe(true);
  });
});
