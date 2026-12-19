// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import dealBundle from '@contracts/fixtures/deal_usage_rights_stall.json';
import dealStateJson from '@contracts/fixtures/deal_state_usage_rights.json';
import decisionJson from '@contracts/fixtures/decision_usage_rights.json';
import queueJson from '@contracts/fixtures/operations_queue_response.json';
import type {
  ActionCandidate,
  Claim,
  DealBundle,
  DealDetailResponse,
  DealState,
  Decision,
  OperationsQueueResponse,
} from '../src/api/contracts.gen';
import { createFixtureSource } from '../src/api/fixtureSource';
import { createHttpSource } from '../src/api/httpSource';
import { SourceError, type DataSource, type EffectivePoliciesResponse } from '../src/api/source';
import { App } from '../src/app/App';
import { DeskProvider } from '../src/app/store';
import { Facts, isHistoricalClaim } from '../src/features/deal/Facts';
import { Policies } from '../src/features/deal/Policies';
import { terms } from '../src/features/decision/ActionDetail';
import { ActionList } from '../src/features/decision/ActionList';
import { Tradeoff } from '../src/features/decision/Tradeoff';
import { groupCandidates } from '../src/lib/decision';
import { factValue, fieldLabel } from '../src/lib/labels';

const bundle = dealBundle as unknown as DealBundle;
const baseState = dealStateJson as unknown as DealState;
const baseDecision = decisionJson as unknown as Decision;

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

const notUsed = async (): Promise<never> => {
  throw new SourceError('unsupported', 'not used');
};

function makeMinimalSource(overrides: Partial<DataSource> = {}): DataSource {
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

describe('W6-V2 visual and UX regression safeguards', () => {
  it('supports search, status filtering, sorting, and reset on Operations without changing default urgency lead', async () => {
    window.location.hash = '#/';
    render(<App source={createFixtureSource()} />);

    expect(await screen.findByRole('heading', { level: 1 })).toHaveProperty(
      'textContent',
      'Start with Maya Chen and Solara Athletics',
    );

    const search = screen.getByLabelText('Search deals');
    fireEvent.change(search, { target: { value: 'Priya' } });
    const rowsAfterSearch = document.querySelectorAll('button[data-row]');
    expect(rowsAfterSearch).toHaveLength(1);
    expect(rowsAfterSearch[0]?.textContent).toContain('Priya Nair');

    fireEvent.change(search, { target: { value: 'nonexistent-brand-xyz' } });
    expect(screen.getByText('No deals match this filter')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }));
    expect(document.querySelectorAll('button[data-row]').length).toBeGreaterThan(1);

    const sort = screen.getByLabelText('Sort deals');
    fireEvent.change(sort, { target: { value: 'value' } });
    expect(screen.getByText(/Ordered by deal value/)).toBeTruthy();
  });

  it('separates active facts from historical/superseded claims in Deal Facts', () => {
    const activeClaim: Claim = {
      id: 'cl_active',
      deal_id: bundle.deal.id,
      subject: 'budget',
      predicate: 'cents',
      value: 440_000,
      status: 'verified',
      confidence: 0.92,
      party: 'brand',
      modality: 'proposed',
      valid_to: null,
    };
    const historicalClaim: Claim = {
      id: 'cl_old',
      deal_id: bundle.deal.id,
      subject: 'budget',
      predicate: 'cents',
      value: 240_000,
      status: 'verified',
      confidence: 0.9,
      party: 'brand',
      modality: 'proposed',
      valid_to: '2026-03-01T12:00:00Z',
      note: 'Superseded by revised offer',
    };

    expect(isHistoricalClaim(activeClaim)).toBe(false);
    expect(isHistoricalClaim(historicalClaim)).toBe(true);

    const detail: DealDetailResponse = {
      deal: bundle.deal,
      creator: bundle.creator,
      brand: bundle.brand,
      state: { ...baseState, claims: [activeClaim, historicalClaim] },
    };

    render(
      <DeskProvider source={makeMinimalSource()}>
        <Facts detail={detail} events={bundle.events ?? []} />
      </DeskProvider>,
    );

    // Defaults to Active facts so superseded historical numbers do not clutter active commercial state
    expect(screen.getByText('$4,400')).toBeTruthy();
    expect(screen.queryByText('$2,400')).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: /Historical/ }));
    expect(screen.getByText('$2,400')).toBeTruthy();
    expect(screen.queryByText('$4,400')).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: /All/ }));
    expect(screen.getByText('$4,400')).toBeTruthy();
    expect(screen.getByText('$2,400')).toBeTruthy();
  });

  it('exposes Pareto frontier pills & filters in ActionList and disambiguates duplicate action types in Tradeoff', () => {
    const decisionWithPareto: Decision = structuredClone(baseDecision);
    const firstId = decisionWithPareto.ranking.ranked?.[0]?.candidate_id;
    expect(firstId).toBeTruthy();
    decisionWithPareto.ranking.pareto_candidate_ids = firstId ? [firstId] : [];

    // Give first two ranked candidates the same ActionType to test disambiguation
    const rankedCandidates = decisionWithPareto.candidates.filter((c) =>
      (decisionWithPareto.ranking.ranked ?? []).some((r) => r.candidate_id === c.id),
    );
    if (rankedCandidates.length >= 2) {
      rankedCandidates[0].type = 'counter_offer';
      rankedCandidates[0].description = 'Counter at $4,400 with 90-day usage';
      rankedCandidates[1].type = 'counter_offer';
      rankedCandidates[1].description = 'Counter at $3,900 with 30-day usage';
    }

    render(
      <ActionList
        decision={decisionWithPareto}
        selectedId={rankedCandidates[0].id}
        onSelect={() => {}}
      />,
    );

    expect(screen.getAllByText('Pareto').length).toBeGreaterThan(0);
    const filterGroup = screen.getByRole('group', { name: 'Filter ranked options' });
    fireEvent.click(within(filterGroup).getByRole('button', { name: /Pareto/ }));
    expect(screen.getAllByRole('button', { name: /Counter the offer/ })).toHaveLength(1);

    cleanup();

    const { ranked } = groupCandidates(decisionWithPareto);
    render(<Tradeoff ranked={ranked} selectedId={ranked[0].candidate.id} open />);
    const select = screen.getByRole('combobox') as HTMLSelectElement;
    const optionTexts = [...select.options].map((o) => o.textContent ?? '');
    expect(optionTexts.some((t) => t.includes('#2 Counter the offer') && t.includes('$3,900'))).toBe(
      true,
    );
  });

  it('docks ApprovalBar in-flow without sticky positioning that could overlap terms', async () => {
    window.location.hash = '#/deals/deal_001/decision';
    render(<App source={createFixtureSource()} />);
    const bar = await screen.findByRole('group', { name: 'Your decision' });
    expect(bar.className).not.toContain('sticky');
    expect(bar.className).not.toContain('fixed');
  });

  it('groups Policies cleanly and omits disabled Save buttons on parameter-less hard invariants', async () => {
    const effective: EffectivePoliciesResponse = {
      deal_id: 'deal_001',
      engine: 'tempo-integrated-w1w2',
      enforced_by_engine: true,
      policy_version: 'policies_v1',
      catalog: [
        {
          rule_key: 'policy_revision_cap',
          title: 'Revision rounds cap',
          description: 'Cap included revision rounds.',
          hard: false,
          default_severity: 'warn',
          can_disable: true,
          params: [],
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
      statuses: [],
    };

    render(
      <DeskProvider source={makeMinimalSource({ getEffectivePolicies: async () => effective })}>
        <Policies dealId="deal_001" />
      </DeskProvider>,
    );

    const advisory = await screen.findByRole('group', { name: /Revision rounds cap/ });
    expect(within(advisory).getByRole('button', { name: 'Save Revision rounds cap' })).toBeTruthy();

    const invariant = screen.getByRole('group', { name: /Creator consent/ });
    expect(within(invariant).queryByRole('button', { name: /Save/ })).toBeNull();
    expect(
      within(invariant).getByText(/Mandatory safety policy: it cannot be disabled or downgraded/),
    ).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: /Hard safeguards/ }));
    expect(screen.queryByRole('group', { name: /Revision rounds cap/ })).toBeNull();
    expect(screen.getByRole('group', { name: /Creator consent/ })).toBeTruthy();
  });

  it('renders duplicate usage_rights.perpetual conflicts without React duplicate-key warnings', () => {
    const errorSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
    try {
      const detail: DealDetailResponse = {
        deal: bundle.deal,
        creator: bundle.creator,
        brand: bundle.brand,
        state: {
          ...baseState,
          conflicts: [
            {
              field: 'usage_rights.perpetual',
              claim_ids: ['clm_1', 'clm_2'],
              summary: 'earlier disagreement on usage_rights.perpetual',
              resolution: 'both sides now agree on usage rights perpetual (yes)',
            },
            {
              field: 'usage_rights.perpetual',
              claim_ids: ['clm_1', 'clm_2', 'clm_3'],
              summary: 'earlier creator-side condition on usage_rights.perpetual',
              resolution: 'requirement satisfied: priced perpetual usage covered',
            },
          ],
        },
      };

      render(
        <DeskProvider source={makeMinimalSource()}>
          <Facts detail={detail} events={bundle.events ?? []} />
        </DeskProvider>,
      );

      expect(screen.getByText('earlier disagreement on usage_rights.perpetual')).toBeTruthy();
      expect(
        screen.getByText('earlier creator-side condition on usage_rights.perpetual'),
      ).toBeTruthy();
      const duplicateKeyCalls = errorSpy.mock.calls
        .map((args) => args.join(' '))
        .filter((msg) => /same key|usage_rights\.perpetual/i.test(msg));
      expect(duplicateKeyCalls).toEqual([]);
    } finally {
      errorSpy.mockRestore();
    }
  });

  it('formats nested commercial breakdown objects without raw JSON braces or snake_case keys', () => {
    const candidate: ActionCandidate = {
      ...baseDecision.candidates[0],
      params: {
        term_days: 60,
        base_fee_cents: 320_000,
        compensation_cents: 40_000,
        total_value_cents: 360_000,
        unbundled_line_items: {
          base_fee_cents: 320_000,
          organic_usage_cents: 40_000,
          paid_media_cents: 0,
        },
        pricing_basis: 'stated_usage_fee',
      },
    };

    const rendered = Object.fromEntries(terms(candidate));
    expect(rendered['Fee breakdown']).toBe('Base fee: $3,200 · Organic usage: $400 · Paid media: $0');
    expect(rendered['Fee breakdown']).not.toContain('paid_media_cents');
    expect(rendered['Fee breakdown']).not.toContain('{');
    expect(rendered['Usage duration']).toBe('60 days');
    expect(rendered['Pricing basis']).toBe('Stated usage fee');
    expect(fieldLabel('usage_rights.perpetual[brand]')).toBe('Perpetual usage requested (brand)');
    expect(fieldLabel('budget.cents[brand]')).toBe('Brand offer');
    expect(factValue('cents[brand]', '660000')).toBe('$6,600');
  });

  it('distinguishes revised current commercial value ($6,600) from initial offer ($4,200) on Deal and Operations', async () => {
    const baseQueue = queueJson as unknown as OperationsQueueResponse;
    const storageMap = new Map<string, string>();
    const storage = {
      getItem: (k: string) => storageMap.get(k) ?? null,
      setItem: (k: string, v: string) => void storageMap.set(k, v),
    };
    const revisedState: DealState = {
      ...baseState,
      value_cents: 660_000,
    };
    const revisedDetail: DealDetailResponse = {
      deal: { ...bundle.deal, id: 'deal_002', value_cents: 420_000 },
      creator: { ...bundle.creator, name: 'Priya Nair' },
      brand: { ...bundle.brand, name: 'Solstice Beverage' },
      state: revisedState,
      latest_decision_id: baseDecision.id,
    };
    const topDetail: DealDetailResponse = {
      deal: { ...bundle.deal, id: 'deal_001', value_cents: 420_000 },
      creator: bundle.creator,
      brand: bundle.brand,
      state: { ...baseState, value_cents: 420_000 },
      latest_decision_id: baseDecision.id,
    };
    const queueWith4200: OperationsQueueResponse = {
      ...baseQueue,
      deals: baseQueue.deals.map((d) =>
        d.id === 'deal_002' ? { ...d, value_cents: 420_000 } : d,
      ),
    };

    const fetchImpl = vi.fn(async (input: string | URL | Request) => {
      const url = String(input);
      const json = (body: unknown) =>
        new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'content-type': 'application/json' },
        });
      if (url.includes('/deals?view=attention')) return json(queueWith4200);
      if (url.endsWith('/deals/deal_002')) return json(revisedDetail);
      if (url.endsWith('/deals/deal_001')) return json(topDetail);
      if (url.includes('/timeline')) {
        return json({ deal_id: 'deal_002', events: bundle.events ?? [], claims: [] });
      }
      if (url.includes('/policies/effective')) {
        return json({
          deal_id: 'deal_002',
          engine: 'tempo-integrated-w1w2',
          enforced_by_engine: true,
          policy_version: 'policies_v1',
          catalog: [],
          effective: [],
          statuses: [],
        });
      }
      return json({ decision: baseDecision });
    });

    const source = createHttpSource({ fetchImpl, storage });
    window.location.hash = '#/deals/deal_002';
    render(<App source={source} />);

    expect(await screen.findByText(/Current value:/)).toBeTruthy();
    expect(screen.getByText('$6,600')).toBeTruthy();
    expect(screen.getByText(/\(initial offer \$4,200\)/)).toBeTruthy();

    cleanup();
    window.location.hash = '#/';
    render(<App source={source} />);

    const row = await screen.findByRole('button', { name: /Priya Nair/ });
    expect(row.textContent).toContain('$6,600');
    expect(row.textContent).toContain('(initial $4,200)');
  });
});

// Keep unused type reference happy if needed
export type _CandidateCheck = ActionCandidate;
