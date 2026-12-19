// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { StrictMode } from 'react';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import dealBundle from '@contracts/fixtures/deal_usage_rights_stall.json';
import dealStateJson from '@contracts/fixtures/deal_state_usage_rights.json';
import decisionJson from '@contracts/fixtures/decision_usage_rights.json';
import queueJson from '@contracts/fixtures/operations_queue_response.json';
import type {
  DealBundle,
  DealDetailResponse,
  DealState,
  Decision,
  FeedbackRequest,
  FeedbackResponse,
  OperationsQueueResponse,
  PreferenceSnapshot,
} from '../src/api/contracts.gen';
import { createHttpSource } from '../src/api/httpSource';
import { SourceError, type DataSource } from '../src/api/source';
import { App } from '../src/app/App';
import { brand } from '../src/brand';
import {
  blockerChangeLabel,
  degradedReasonLabel,
  fieldLabel,
  objectiveLabel,
  policyTitle,
} from '../src/lib/labels';
import { expectValid } from './support/schema';

const bundle = dealBundle as unknown as DealBundle;
const baseState = dealStateJson as unknown as DealState;
const baseDecision = decisionJson as unknown as Decision;
const baseQueue = queueJson as unknown as OperationsQueueResponse;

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

const basePreferences: PreferenceSnapshot = {
  version: baseDecision.ranking.weights_version,
  weights: baseDecision.ranking.weights,
  updates: [],
  updated_at: baseDecision.created_at,
};

function makeLiveSource(overrides: Partial<DataSource> = {}): DataSource {
  let currentDecision: Decision = structuredClone(baseDecision);
  const detail: DealDetailResponse = {
    deal: bundle.deal,
    creator: bundle.creator,
    brand: bundle.brand,
    state: baseState,
    latest_decision_id: currentDecision.id,
  };

  return {
    kind: 'http',
    getQueue: async () => structuredClone(baseQueue),
    getDeal: async (dealId) => {
      if (dealId !== bundle.deal.id) throw new SourceError('not_found', 'Unknown deal');
      return structuredClone({ ...detail, latest_decision_id: currentDecision.id });
    },
    getTimeline: async () => ({
      deal_id: bundle.deal.id,
      events: structuredClone(bundle.events ?? []),
      claims: structuredClone(baseState.claims ?? []),
    }),
    getLatestDecision: async () => structuredClone(currentDecision),
    getDecision: async (id) => {
      if (id === currentDecision.id) return structuredClone(currentDecision);
      throw new SourceError('not_found', 'Unknown decision');
    },
    runDecision: async () => structuredClone(currentDecision),
    createEvent: async () => {
      throw new SourceError('unsupported', 'not used');
    },
    getPolicies: async () => ({ policies: [] }),
    getEffectivePolicies: async () => ({
      deal_id: bundle.deal.id,
      engine: 'tempo-integrated-w1w2',
      enforced_by_engine: true,
      policy_version: 'policies_v1',
      catalog: [],
      effective: [],
      statuses: [],
    }),
    updatePolicy: async () => ({ policies: [] }),
    submitFeedback: async (_decisionId, request) => {
      const nextStatus =
        request.verdict === 'approve'
          ? 'approved'
          : request.verdict === 'edit'
            ? 'edited'
            : 'rejected';
      currentDecision = { ...currentDecision, status: nextStatus };
      return {
        feedback: {
          id: 'fb_live_1',
          decision_id: currentDecision.id,
          verdict: request.verdict,
          reason_code: request.reason_code,
          note: request.note ?? null,
          edited_action: request.edited_action ?? null,
          created_at: new Date().toISOString(),
          context: {},
        },
        preferences: structuredClone(basePreferences),
        next_decision: null,
        diff: null,
      };
    },
    getPreferences: async () => ({ snapshot: structuredClone(basePreferences) }),
    getEvalSummary: async () => ({ report: null }),
    notesFor: () => ({ provenance: 'live', illustrativeDrafts: {} }),
    ...overrides,
  };
}

describe('W6-R1 remediation: branding, AUD-018 polish, and HTTP source compatibility', () => {
  it('displays Tempo branding and tagline from W10 and avoids 1+3N queue fan-out in HTTP mode', async () => {
    expect(brand.name).toBe('Tempo');
    expect(brand.tagline).toBe('The right move, at the right time.');

    const getDeal = vi.fn(async (dealId: string) => ({
      deal: { ...bundle.deal, id: dealId },
      creator: bundle.creator,
      brand: bundle.brand,
      state: baseState,
      latest_decision_id: baseDecision.id,
    }));
    const getTimeline = vi.fn(async (dealId: string) => ({
      deal_id: dealId,
      events: bundle.events ?? [],
      claims: baseState.claims ?? [],
    }));
    const getLatestDecision = vi.fn(async () => structuredClone(baseDecision));

    const source = makeLiveSource({ getDeal, getTimeline, getLatestDecision });
    window.location.hash = '#/';
    render(<App source={source} />);

    expect(await screen.findByText('Tempo')).toBeTruthy();
    expect(screen.getByText('The right move, at the right time.')).toBeTruthy();
    expect(await screen.findByRole('button', { name: /Priya Nair/ })).toBeTruthy();
    await waitFor(() => expect(getDeal).toHaveBeenCalledTimes(1));
    // Only the selected top deal (deal_001) is hydrated; unselected deal_002 is rendered from DealSummary.
    expect(getDeal).toHaveBeenCalledWith('deal_001');
    expect(getDeal).not.toHaveBeenCalledWith('deal_002');
    expect(getTimeline).toHaveBeenCalledTimes(1);
    expect(getLatestDecision).toHaveBeenCalledTimes(1);
  });

  it('humanizes raw snake_case claims, policies, blocker diffs, and routine rules-only reasons', () => {
    expect(fieldLabel('creator_profile.rate_floor_cents')).toBe('Creator rate floor');
    expect(fieldLabel('disclosure.omit_ad_disclosure')).toBe('Request to omit ad disclosure');
    expect(policyTitle('policy_creator_consent_required')).toBe('Creator consent');
    expect(policyTitle('policy_rate_floor')).toBe('Creator rate floor');
    expect(blockerChangeLabel('terms_usage_rights')).toBe('Usage rights');
    expect(objectiveLabel('relationship_risk')).toBe('Relationship safety (higher = safer)');
    expect(
      degradedReasonLabel('llm_disabled_by_options: deterministic rules-only cycle'),
    ).toContain('model assistance is turned off');
  });

  it('renders routine rules_only mode calmly without raw llm_disabled_by_options warning noise', async () => {
    const routineRulesDecision: Decision = {
      ...baseDecision,
      engine_mode: 'rules_only',
      degraded_reasons: ['llm_disabled_by_options: deterministic rules-only cycle'],
    };
    const source = makeLiveSource({
      getLatestDecision: async () => routineRulesDecision,
      getDecision: async () => routineRulesDecision,
    });
    window.location.hash = '#/deals/deal_001/decision';
    render(<App source={source} />);

    expect(await screen.findByText(/Produced by Tempo’s rules-based analysis/)).toBeTruthy();
    expect(screen.queryByText(/llm_disabled_by_options/)).toBeNull();
    expect(screen.queryByText('Not a full analysis.')).toBeNull();
  });

  it('sends use_llm=false when /api/meta reports mock/rules-only mode, tracks staleness headers, and passes scoped preference queries', async () => {
    const storage = {
      map: new Map<string, string>(),
      getItem(k: string) {
        return this.map.get(k) ?? null;
      },
      setItem(k: string, v: string) {
        this.map.set(k, v);
      },
    };
    const fetchImpl = vi.fn(async (input: string | URL | Request) => {
      const url = String(input);
      if (url.endsWith('/meta')) {
        return new Response(
          JSON.stringify({
            provider: { name: 'mock', requested: 'none', available: false, mock_mode: true },
          }),
          { status: 200, headers: { 'content-type': 'application/json' } },
        );
      }
      if (url.includes('/preferences')) {
        return new Response(JSON.stringify({ snapshot: basePreferences }), {
          status: 200,
          headers: { 'content-type': 'application/json' },
        });
      }
      if (url.endsWith('/deals/deal_001')) {
        return new Response(
          JSON.stringify({
            deal: bundle.deal,
            creator: bundle.creator,
            brand: bundle.brand,
            state: baseState,
            latest_decision_id: baseDecision.id,
          }),
          {
            status: 200,
            headers: {
              'content-type': 'application/json',
              'x-adi-decision-stale': 'true',
            },
          },
        );
      }
      return new Response(JSON.stringify({ decision: baseDecision }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    });

    const source = createHttpSource({ fetchImpl, storage });
    await source.getDeal('deal_001');
    expect(source.isDealDecisionStale?.('deal_001')).toBe(true);

    await source.runDecision('deal_001');
    expect(fetchImpl).toHaveBeenCalledWith(
      '/api/deals/deal_001/decisions',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ use_llm: false }),
      }),
    );
    expect(source.isDealDecisionStale?.('deal_001')).toBe(false);

    await source.getPreferences({ dealId: 'deal_001', creatorId: 'cr_1', brandId: 'br_1' });
    expect(fetchImpl).toHaveBeenLastCalledWith(
      '/api/preferences?deal_id=deal_001&creator_id=cr_1&brand_id=br_1',
      expect.anything(),
    );
  });
});

describe('W6-R1 remediation: consent, terminal states, structured errors, proposals, and scoped preferences', () => {
  it('handles 422 creator_consent_required when unchecked, then transmits creator_consent_confirmed=true and finalizes terminal approved state with next_decision=null', async () => {
    const sentPayloads: FeedbackRequest[] = [];
    let currentDecision: Decision = structuredClone(baseDecision);
    const runDecision = vi.fn(async () => currentDecision);

    const source = makeLiveSource({
      runDecision,
      getLatestDecision: async () => structuredClone(currentDecision),
      getDecision: async () => structuredClone(currentDecision),
      submitFeedback: async (_id, request) => {
        expectValid('feedback_request', request);
        sentPayloads.push(request);
        if (!request.creator_consent_confirmed) {
          throw new SourceError(
            'creator_consent_required',
            'Creator consent confirmation is required before approving this action.',
            { decision_id: currentDecision.id, requires_creator_consent: true },
          );
        }
        currentDecision = { ...currentDecision, status: 'approved' };
        return {
          feedback: {
            id: 'fb_approved_1',
            decision_id: currentDecision.id,
            verdict: 'approve',
            reason_code: 'other',
            note: null,
            edited_action: null,
            created_at: new Date().toISOString(),
            context: {},
          },
          preferences: basePreferences,
          next_decision: null,
          diff: null,
        };
      },
    });

    window.location.hash = '#/deals/deal_001/decision';
    render(
      <StrictMode>
        <App source={source} />
      </StrictMode>,
    );

    fireEvent.click(await screen.findByRole('button', { name: 'Approve' }));
    const dialog = screen.getByRole('dialog', { name: 'Approve this option' });

    // 1. Submit without checking consent -> hits 422 creator_consent_required
    fireEvent.click(within(dialog).getByRole('button', { name: 'Approve without sending' }));
    const alert = await within(dialog).findByRole('alert');
    expect(alert.textContent).toContain('Creator consent confirmation required');
    expect(sentPayloads[0]?.creator_consent_confirmed).toBe(false);

    // 2. Check consent and re-submit -> sends creator_consent_confirmed: true
    fireEvent.click(within(dialog).getByRole('checkbox', { name: /Maya Chen has to agree/ }));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Approve without sending' }));

    await waitFor(() => expect(sentPayloads).toHaveLength(2));
    expect(sentPayloads[1]?.creator_consent_confirmed).toBe(true);

    // 3. Decision transitions to terminal approved state without calling runDecision
    expect(await screen.findByText(/approval is recorded as a simulated decision/)).toBeTruthy();
    expect(screen.getAllByText('Approved (simulated)').length).toBeGreaterThan(0);
    expect(screen.queryByRole('button', { name: 'Approve' })).toBeNull();
    expect(runDecision).not.toHaveBeenCalled();
  });

  it('frames edited actions as proposals pending server validation, surfaces 422 policy_violation details, and handles terminal edited disposition', async () => {
    let currentDecision: Decision = structuredClone(baseDecision);
    const sentPayloads: FeedbackRequest[] = [];

    const source = makeLiveSource({
      getLatestDecision: async () => structuredClone(currentDecision),
      getDecision: async () => structuredClone(currentDecision),
      submitFeedback: async (_id, request) => {
        expectValid('feedback_request', request);
        sentPayloads.push(request);
        const fee = request.edited_action?.params?.compensation_cents;
        if (typeof fee === 'number' && fee < 100_000) {
          throw new SourceError(
            'policy_violation',
            'Edited proposal failed hard policy validation.',
            {
              violations: [
                {
                  policy_id: 'policy_rate_floor',
                  severity: 'block',
                  reason: 'Effective compensation $500 is below the creator floor $3,800.',
                },
              ],
            },
          );
        }
        currentDecision = { ...currentDecision, status: 'edited' };
        return {
          feedback: {
            id: 'fb_edit_1',
            decision_id: currentDecision.id,
            verdict: 'edit',
            reason_code: request.reason_code,
            note: request.note ?? null,
            edited_action: request.edited_action ?? null,
            created_at: new Date().toISOString(),
            context: {},
          },
          preferences: basePreferences,
          next_decision: null,
          diff: null,
        };
      },
    });

    window.location.hash = '#/deals/deal_001/decision';
    render(<App source={source} />);

    fireEvent.click(await screen.findByRole('button', { name: 'Edit proposal' }));
    const dialog = screen.getByRole('dialog', { name: 'Propose an edited action' });
    expect(dialog.textContent).toContain('Tempo will check this proposal first.');

    // Propose an uncompensated / under-floor usage fee ($500) + confirm consent
    fireEvent.change(within(dialog).getByLabelText('Usage fee (USD)'), {
      target: { value: '500' },
    });
    fireEvent.click(within(dialog).getByRole('checkbox', { name: /Maya Chen has to agree/ }));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Submit proposal for validation' }));

    const alert = await within(dialog).findByRole('alert');
    expect(alert.textContent).toContain('Blocked by a hard policy');
    expect(alert.textContent).toContain('Creator rate floor');
    expect(alert.textContent).toContain('Effective compensation $500 is below the creator floor $3,800.');

    // Correct the proposed usage fee to $1,800 and resubmit -> passes server validation into terminal edited state
    fireEvent.change(within(dialog).getByLabelText('Usage fee (USD)'), {
      target: { value: '1800' },
    });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Submit proposal for validation' }));

    expect(await screen.findByText(/passed every hard policy check and is recorded as a simulated decision/)).toBeTruthy();
    expect(await screen.findByText('Edited proposal recorded')).toBeTruthy();
    expect(sentPayloads.at(-1)?.edited_action?.params?.compensation_cents).toBe(180_000);
  });

  it('sends explicit directional and scoped preference_changed payloads validated against OpenAPI', async () => {
    const sentPayloads: FeedbackRequest[] = [];
    const updatedSnapshot: PreferenceSnapshot = {
      version: 'weights_v2',
      weights: {
        ...baseDecision.ranking.weights,
        time_to_effect: baseDecision.ranking.weights.time_to_effect + 0.05,
        revenue_impact: baseDecision.ranking.weights.revenue_impact - 0.05,
      },
      updates: [
        {
          id: 'pu_1',
          key: 'time_to_effect',
          before: baseDecision.ranking.weights.time_to_effect,
          after: baseDecision.ranking.weights.time_to_effect + 0.05,
          feedback_id: 'fb_pref_1',
          scope: 'creator',
          scope_id: bundle.creator.id,
          explanation: 'Increased speed weight for Maya Chen.',
        },
      ],
      updated_at: new Date().toISOString(),
    };
    const nextDecision: Decision = {
      ...baseDecision,
      id: 'dec_after_pref',
      status: 'proposed',
      weights_version: 'weights_v2',
    };
    let latestDecision: Decision = structuredClone(baseDecision);

    const source = makeLiveSource({
      getLatestDecision: async () => structuredClone(latestDecision),
      getDecision: async (id) =>
        id === nextDecision.id ? structuredClone(nextDecision) : structuredClone(baseDecision),
      submitFeedback: async (_id, request): Promise<FeedbackResponse> => {
        expectValid('feedback_request', request);
        sentPayloads.push(request);
        latestDecision = nextDecision;
        return {
          feedback: {
            id: 'fb_pref_1',
            decision_id: baseDecision.id,
            verdict: 'reject',
            reason_code: 'preference_changed',
            note: request.note ?? null,
            edited_action: null,
            created_at: new Date().toISOString(),
            context: {},
          },
          preferences: updatedSnapshot,
          next_decision: nextDecision,
          diff: {
            deal_id: bundle.deal.id,
            previous_decision_id: baseDecision.id,
            new_decision_id: nextDecision.id,
            change_kind: 'preference',
            fact_changes: [],
            blocker_changes: [],
            ranking_changes: [],
            weights_version_before: 'weights_v1',
            weights_version_after: 'weights_v2',
            summary: 'Updated creator-scoped weights.',
          },
        };
      },
    });

    window.location.hash = '#/deals/deal_001/decision';
    render(<App source={source} />);

    fireEvent.click(await screen.findByRole('button', { name: 'Reject' }));
    const dialog = screen.getByRole('dialog', { name: 'Reject this option' });

    fireEvent.change(within(dialog).getByLabelText('Reason'), {
      target: { value: 'preference_changed' },
    });
    fireEvent.change(within(dialog).getByLabelText('Prioritize objective'), {
      target: { value: 'time_to_effect' },
    });
    // Since overKey defaulted to time_to_effect, handlePreferChange auto-shifts overKey so prefer !== over!
    expect((within(dialog).getByLabelText('Trade off against') as HTMLSelectElement).value).not.toBe(
      'time_to_effect',
    );
    fireEvent.change(within(dialog).getByLabelText('Trade off against'), {
      target: { value: 'revenue_impact' },
    });
    fireEvent.change(within(dialog).getByLabelText('Adjustment step'), {
      target: { value: '0.05' },
    });
    fireEvent.change(within(dialog).getByLabelText('Preference scope'), {
      target: { value: 'creator' },
    });

    fireEvent.click(within(dialog).getByRole('button', { name: 'Record the rejection' }));

    await waitFor(() => expect(sentPayloads).toHaveLength(1));
    expect(sentPayloads[0]).toMatchObject({
      verdict: 'reject',
      reason_code: 'preference_changed',
      scope: 'creator',
      scope_id: bundle.creator.id,
      preference_direction: {
        prefer: 'time_to_effect',
        over: 'revenue_impact',
        step: 0.05,
      },
    });
    expect(await screen.findByText(/weights moved from weights_v1 to weights_v2 \(creator scope\)/)).toBeTruthy();
  });

  it('handles 409 decision_stale, 409 decision_already_finalized, and terminal rejected/superseded states', async () => {
    const freshDecision: Decision = {
      ...baseDecision,
      id: 'dec_fresh_2',
      status: 'proposed',
    };
    let latest: Decision = structuredClone(baseDecision);
    let callCount = 0;

    const source = makeLiveSource({
      getLatestDecision: async () => structuredClone(latest),
      getDecision: async (id) =>
        id === freshDecision.id ? structuredClone(freshDecision) : structuredClone(latest),
      runDecision: async () => {
        latest = freshDecision;
        return structuredClone(freshDecision);
      },
      submitFeedback: async () => {
        callCount += 1;
        if (callCount === 1) {
          throw new SourceError('decision_stale', 'Decision is stale after policy update.', {
            reason: 'policy_changed',
          });
        }
        latest = { ...freshDecision, status: 'approved' };
        throw new SourceError('decision_already_finalized', 'Decision was already finalized.', {
          status: 'approved',
        });
      },
    });

    window.location.hash = '#/deals/deal_001/decision';
    render(<App source={source} />);

    // 1. Trigger 409 decision_stale and recover via "Refresh recommendation"
    fireEvent.click(await screen.findByRole('button', { name: 'Approve' }));
    let dialog = screen.getByRole('dialog', { name: 'Approve this option' });
    fireEvent.click(within(dialog).getByRole('checkbox', { name: /Maya Chen has to agree/ }));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Approve without sending' }));

    let alert = await within(dialog).findByRole('alert');
    expect(alert.textContent).toContain('This recommendation is out of date');
    expect(alert.textContent).toContain('Active policy rules changed');
    fireEvent.click(within(alert).getByRole('button', { name: 'Refresh recommendation' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());

    // 2. Trigger 409 decision_already_finalized and recover via "View finalized state"
    await waitFor(() =>
      expect((screen.getByRole('button', { name: 'Approve' }) as HTMLButtonElement).disabled).toBe(false),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Approve' }));
    dialog = await screen.findByRole('dialog', { name: 'Approve this option' });
    fireEvent.click(within(dialog).getByRole('checkbox', { name: /Maya Chen has to agree/ }));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Approve without sending' }));

    alert = await within(dialog).findByRole('alert');
    expect(alert.textContent).toContain('Decision already finalized (approved)');
    fireEvent.click(within(alert).getByRole('button', { name: 'View finalized state' }));

    expect(await screen.findByText(/already approved\. The approval is simulated/)).toBeTruthy();
    cleanup();

    // 3. Render terminal superseded state directly
    const superseded: Decision = { ...baseDecision, id: 'dec_old', status: 'superseded' };
    const supersededSource = makeLiveSource({
      getLatestDecision: async () => freshDecision,
      getDecision: async (id) => (id === 'dec_old' ? superseded : freshDecision),
    });
    const { unmount } = render(
      <App
        source={{
          ...supersededSource,
          getLatestDecision: async () => superseded,
        }}
      />,
    );
    expect(await screen.findByText(/A newer recommendation replaced this one/)).toBeTruthy();
    unmount();
  });
});
