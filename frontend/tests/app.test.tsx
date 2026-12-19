// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { StrictMode } from 'react';
import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import type { Decision } from '../src/api/contracts.gen';
import { createFixtureSource, type FixtureOptions } from '../src/api/fixtureSource';
import { App } from '../src/app/App';

beforeAll(() => {
  // jsdom implements neither modal dialogs nor scrolling.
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

function open(hash: string, options?: FixtureOptions) {
  window.location.hash = hash;
  return render(
    <StrictMode>
      <App source={createFixtureSource(options)} />
    </StrictMode>,
  );
}

const click = (name: string | RegExp) => fireEvent.click(screen.getByRole('button', { name }));
const go = (hash: string) =>
  act(async () => {
    window.location.hash = hash;
    window.dispatchEvent(new HashChangeEvent('hashchange'));
  });
const decisionPage = '#/deals/deal_001/decision';

describe('operations', () => {
  it('leads with the most urgent deal and its actual blocker', async () => {
    open('#/');
    expect(await screen.findByRole('heading', { level: 1 })).toHaveProperty(
      'textContent',
      'Start with Maya Chen and Solara Athletics',
    );
    expect(screen.getAllByText('Usage rights are blocking this deal').length).toBeGreaterThan(0);
    expect(screen.queryByRole('heading', { name: /quiet|silence/i })).toBeNull();
  });

  it('shows only the queue entry for a deal the data does not describe', async () => {
    open('#/');
    const row = await screen.findByRole('button', { name: /Priya Nair/ });
    expect(row.textContent).toContain('The contract is blocking this deal');
    expect(row.textContent).toContain('Next: Prepare a redline');
    fireEvent.focus(row);
    expect(screen.getByText(/Only the queue entry is known/)).toBeTruthy();
  });

  it('does not offer a next step written before the newest message', async () => {
    // Opening the deal holds its decision on screen until the manager asks for a newer one.
    open('#/deals/deal_001');
    await screen.findByRole('heading', { level: 1, name: 'Usage rights are blocking this deal' });
    await go('#/');
    await screen.findByText('Next: Propose new usage terms');
    click('Play brand reply');
    expect((await screen.findAllByText(/written before the newest message/)).length).toBeGreaterThan(0);
    expect(screen.queryByText('Next: Propose new usage terms')).toBeNull();
    expect(screen.queryByText('Proposed next step')).toBeNull();
    expect(screen.queryByRole('heading', { name: 'Usage rights are blocking this deal' })).toBeNull();
  });

  it('has an empty state and an error state with a retry', async () => {
    open('#/', { simulate: 'empty' });
    expect(await screen.findByText('No deal needs you')).toBeTruthy();
    cleanup();

    open('#/', { simulate: 'error' });
    expect((await screen.findByRole('alert')).textContent).toContain('Could not load the queue');
    click('Try again');
    expect(await screen.findByText(/Start with/)).toBeTruthy();
  });
});

describe('deal', () => {
  it('moves focus to the event behind a quote', async () => {
    open('#/deals/deal_001?event=evt_004');
    await screen.findByRole('heading', { name: 'What was said' });
    // Focus moves in an effect, just after the record is on screen.
    await waitFor(() => expect(document.activeElement?.id).toBe('event-evt_004'));
    expect(document.activeElement?.querySelector('mark')).toBeTruthy();
  });
});

describe('decision', () => {
  it('records an approval through a confirmation that says nothing is sent', async () => {
    open(decisionPage);
    fireEvent.click(await screen.findByRole('button', { name: 'Approve' }));
    const dialog = screen.getByRole('dialog');
    expect(dialog.textContent).toContain('No message goes to Solara Athletics');
    expect(dialog.textContent).toContain('Approval level: commercial or legal');
    fireEvent.click(within(dialog).getByRole('button', { name: 'Approve without sending' }));
    expect(screen.queryByText(/Recorded: you approved/)).toBeNull();
    fireEvent.click(within(dialog).getByRole('checkbox', { name: /Maya Chen has to agree/ }));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Approve without sending' }));
    expect(await screen.findByText(/Recorded: you approved/)).toBeTruthy();
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Approve' })).toBeNull());
  });

  it('offers no way to approve a blocked option', async () => {
    open(decisionPage);
    fireEvent.click(await screen.findByRole('button', { name: /Accept the terms/ }));
    const bar = screen.getByRole('group', { name: 'Your decision' });
    expect(within(bar).queryAllByRole('button')).toEqual([]);
    fireEvent.keyDown(bar, { key: 'a' });
    fireEvent.keyDown(bar, { key: 'e' });
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('opens a dialog from the keyboard only while the bar has focus', async () => {
    open(decisionPage);
    const bar = await screen.findByRole('group', { name: 'Your decision' });
    fireEvent.keyDown(document.body, { key: 'r' });
    expect(screen.queryByRole('dialog')).toBeNull();
    fireEvent.keyDown(bar, { key: 'r' });
    expect(screen.getByRole('dialog', { name: 'Reject this option' })).toBeTruthy();
  });

  it('flags the unsupported statements in the shared fixtures', async () => {
    open(decisionPage);
    // Once under the summary, then once more beside the policy check that repeats the claim.
    expect(await screen.findAllByText(/the brand wrote last/)).toHaveLength(1);
    fireEvent.click(screen.getByRole('button', { name: /Send a follow-up/ }));
    expect(screen.getAllByText(/the brand wrote last/)).toHaveLength(2);
  });

  const reject = async (option: RegExp | null, reason: string) => {
    open(decisionPage);
    await screen.findByRole('button', { name: 'Approve' });
    if (option) fireEvent.click(screen.getByRole('button', { name: option }));
    fireEvent.click(within(screen.getByRole('group', { name: 'Your decision' })).getByRole('button', { name: 'Reject' }));
    const dialog = screen.getByRole('dialog');
    fireEvent.change(within(dialog).getByLabelText('Reason'), { target: { value: reason } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Record the rejection' }));
  };

  it('re-ranks when the recorded preference change is given', async () => {
    await reject(null, 'preference_changed');
    expect(await screen.findByText(/weights moved from weights_v1 to weights_v2/)).toBeTruthy();
    expect(screen.getByText(/order of options changed/)).toBeTruthy();
    expect(await screen.findByRole('heading', { level: 1, name: 'Counter the offer next' })).toBeTruthy();
  });

  it('learns nothing the demo data does not record', async () => {
    await reject(/Send a follow-up/, 'too_passive');
    expect(await screen.findByText(/No weights changed here/)).toBeTruthy();
  });

  it('says when the engine did not fully run', async () => {
    const base = createFixtureSource();
    const degrade = <T extends Decision | null>(d: T): T =>
      d && { ...d, engine_mode: 'rules_only', degraded_reasons: ['Model unavailable.'] };
    window.location.hash = decisionPage;
    render(
      <App
        source={{
          ...base,
          getLatestDecision: async (id) => degrade(await base.getLatestDecision(id)),
          getDecision: async (id) => degrade(await base.getDecision(id)),
        }}
      />,
    );
    expect(await screen.findByText('Not a full analysis.')).toBeTruthy();
    expect(screen.getByText(/Model unavailable/)).toBeTruthy();
    await go('#/deals/deal_001');
    expect(await screen.findByText('Not a full analysis.')).toBeTruthy();
    await go('#/');
    expect((await screen.findAllByText('Rules-based')).length).toBeGreaterThan(0);
  });

  it('holds the old recommendation, unapprovable, until the update is asked for', async () => {
    open(decisionPage);
    await screen.findByRole('button', { name: 'Approve' });
    click('Play brand reply');
    expect(await screen.findByText(/New information arrived/)).toBeTruthy();
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Propose new usage terms next');
    expect((screen.getByRole('button', { name: 'Approve' }) as HTMLButtonElement).disabled).toBe(true);

    click('Show the updated recommendation');
    expect(await screen.findByRole('heading', { level: 1, name: 'Ask for an internal decision next' })).toBeTruthy();
    // The accept option is now held back by the consent policy.
    expect(screen.getAllByText('Creator consent').length).toBeGreaterThan(0);
  });
});

describe('intelligence lab', () => {
  it('labels itself and shows no benchmark it does not have', async () => {
    open('#/lab');
    expect(screen.getByText('Internal evaluation on synthetic data. These are not official OVO Arena scores.')).toBeTruthy();
    expect(await screen.findByText(/No internal evaluation has been run/)).toBeTruthy();
  });

  it('keeps factual change and preference change apart', async () => {
    open('#/lab');
    fireEvent.click(await screen.findByRole('button', { name: 'Play the scripted brand reply' }));
    expect(await screen.findByText('Hard rules held')).toBeTruthy();
    expect(screen.getByText(/No feedback has moved the weights yet/)).toBeTruthy();
    await go('#/');
  });
});
