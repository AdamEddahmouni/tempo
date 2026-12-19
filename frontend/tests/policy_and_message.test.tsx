// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { CreateEventResponse } from '../src/api/contracts.gen';
import type { DataSource, EffectivePoliciesResponse } from '../src/api/source';
import { SourceError } from '../src/api/source';
import { DeskProvider } from '../src/app/store';
import { Policies } from '../src/features/deal/Policies';
import { RecordMessage } from '../src/features/deal/RecordMessage';

afterEach(cleanup);

const notUsed = async (): Promise<never> => {
  throw new SourceError('unsupported', 'not used in this test');
};

function liveSource(overrides: Partial<DataSource>): DataSource {
  return {
    kind: 'http',
    getQueue: notUsed,
    getDeal: notUsed,
    getTimeline: notUsed,
    getLatestDecision: notUsed,
    getDecision: notUsed,
    runDecision: notUsed,
    createEvent: notUsed,
    getPolicies: notUsed,
    getEffectivePolicies: notUsed,
    updatePolicy: notUsed,
    submitFeedback: notUsed,
    getPreferences: notUsed,
    getEvalSummary: notUsed,
    notesFor: () => ({ provenance: 'live', illustrativeDrafts: {} }),
    ...overrides,
  };
}

const effective: EffectivePoliciesResponse = {
  deal_id: 'deal_001',
  engine: 'tempo-integrated-w1w2',
  enforced_by_engine: true,
  policy_version: 'policies_v1',
  catalog: [
    {
      rule_key: 'policy_revision_cap',
      title: 'Revision rounds cap',
      description: 'Cap included revision rounds and bill extras.',
      hard: false,
      default_severity: 'warn',
      can_disable: true,
      params: [
        {
          name: 'max_revisions',
          description: 'Included revision rounds',
          minimum: 0,
          maximum: 10,
          default: 2,
          unit: '',
          kind: 'int',
          stricter: 'lower',
        },
      ],
    },
    {
      rule_key: 'policy_creator_consent_required',
      title: 'Creator consent',
      description: 'Accepting terms requires verified creator consent.',
      hard: true,
      default_severity: 'block',
      can_disable: false,
      params: [],
    },
  ],
  effective: [],
  statuses: [
    {
      policy_id: 'pol_old',
      rule_key: 'territory',
      status: 'ignored',
      note: "'territory' is not a supported policy type.",
    },
  ],
};

describe('policy panel', () => {
  it('shows the catalog, locks hard rules and names unenforced rows', async () => {
    render(
      <DeskProvider source={liveSource({ getEffectivePolicies: async () => effective })}>
        <Policies dealId="deal_001" />
      </DeskProvider>,
    );

    expect(await screen.findByText('Revision rounds cap')).toBeTruthy();
    expect(screen.getByText('Creator consent')).toBeTruthy();
    expect(screen.getByText('Stored but not enforced')).toBeTruthy();
    expect(screen.getAllByText(/territory/).length).toBeGreaterThan(0);

    const advisory = screen.getByRole('group', { name: /Revision rounds cap/ });
    expect(within(advisory).getByLabelText('Enabled')).toBeTruthy();
    const mandatory = screen.getByRole('group', { name: /Creator consent/ });
    expect(within(mandatory).queryByLabelText('Enabled')).toBeNull();
    expect(
      within(mandatory).getByText(/Mandatory safety policy: it cannot be disabled/),
    ).toBeTruthy();
  });

  it('saves a tuned advisory rule through the source and announces staleness', async () => {
    const updatePolicy = vi.fn(async () => ({ policies: [] }));
    render(
      <DeskProvider
        source={liveSource({ getEffectivePolicies: async () => effective, updatePolicy })}
      >
        <Policies dealId="deal_001" />
      </DeskProvider>,
    );

    const advisory = await screen.findByRole('group', { name: /Revision rounds cap/ });
    fireEvent.change(within(advisory).getByLabelText(/Included revision rounds/), {
      target: { value: '1' },
    });
    fireEvent.click(within(advisory).getByRole('button', { name: 'Save Revision rounds cap' }));

    await waitFor(() =>
      expect(updatePolicy).toHaveBeenCalledWith(
        expect.objectContaining({
          rule_key: 'policy_revision_cap',
          scope: 'deal',
          scope_id: 'deal_001',
          params: { max_revisions: 1 },
          severity: 'warn',
          enabled: true,
        }),
      ),
    );
    expect(await screen.findByText(/Recommendations made before this change are now out of date/)).toBeTruthy();
  });
});

describe('record message form', () => {
  const response = {
    event: {
      id: 'evt_new',
      deal_id: 'deal_001',
      occurred_at: new Date().toISOString(),
      kind: 'email_inbound',
      source: 'simulated:brand-email',
      actor: 'brand',
      raw_text: 'The brand approved the revised usage package.',
      metadata: {},
    },
    state: {},
    diff: {
      deal_id: 'deal_001',
      previous_decision_id: 'dec_1',
      new_decision_id: 'dec_2',
      change_kind: 'factual',
      fact_changes: [],
      blocker_changes: ['terms_usage_rights'],
      ranking_changes: [],
      summary: 'The budget fact changed.',
    },
  } as unknown as CreateEventResponse;

  it('validates the text, records through the source and reports the result', async () => {
    const createEvent = vi.fn(async () => response);
    render(
      <DeskProvider source={liveSource({ createEvent })}>
        <RecordMessage dealId="deal_001" />
      </DeskProvider>,
    );

    const submit = screen.getByRole('button', { name: 'Record message' }) as HTMLButtonElement;
    const text = screen.getByLabelText('Message');
    fireEvent.change(text, { target: { value: 'short' } });
    expect(submit.disabled).toBe(true);

    fireEvent.change(text, {
      target: { value: 'The brand approved the revised usage package.' },
    });
    expect(submit.disabled).toBe(false);
    fireEvent.click(submit);

    await waitFor(() =>
      expect(createEvent).toHaveBeenCalledWith(
        'deal_001',
        expect.objectContaining({
          kind: 'email_inbound',
          actor: 'brand',
          raw_text: 'The brand approved the revised usage package.',
          metadata: expect.objectContaining({ simulated: true }),
        }),
      ),
    );
    expect(await screen.findByText(/Recorded. The timeline and decision state were updated/)).toBeTruthy();
    expect(screen.getByText(/1 blocker change/)).toBeTruthy();
  });
});
