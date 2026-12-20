// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi, type Mock } from 'vitest';
import type { DealDetailResponse, Decision, Event } from '../src/api/contracts.gen';
import { RescueSimulator, buildChanges, type SimulationResultView } from '../src/features/rescue-simulator';

const detail: DealDetailResponse = {
  brand: { id: 'brand_1', name: 'Northwind Athletics' },
  creator: { id: 'creator_1', name: 'Riley Vale' },
  deal: {
    id: 'deal_1',
    creator_id: 'creator_1',
    brand_id: 'brand_1',
    opened_at: '2026-12-01T10:00:00Z',
    updated_at: '2026-12-18T10:00:00Z',
    value_cents: 1_100_000,
    currency: 'USD',
    stage: 'negotiation',
    status: 'stalled',
  },
  state: {
    deal_id: 'deal_1',
    reconstructed_at: '2026-12-18T12:00:00Z',
    stage: 'negotiation',
    status: 'stalled',
    confidence: 0.7,
    state_hash: 'state_abc',
  },
};

const decision: Decision = {
  id: 'dec_1',
  deal_id: 'deal_1',
  created_at: '2026-12-18T12:05:00Z',
  confidence: 0.6,
  candidates: [
    {
      id: 'cand_accept',
      type: 'accept_terms',
      description: 'Accept the brand terms',
      expected_effect: 'Closes quickly',
      params: { execution: 'simulated_proposal_only' },
    },
  ],
  checks: [
    {
      candidate_id: 'cand_accept',
      policy_id: 'policy_creator_consent_required',
      severity: 'block',
      passed: false,
      reason: 'Creator consent is not verified.',
    },
  ],
  diagnosis: {
    deal_id: 'deal_1',
    status: 'diagnosed',
    primary_code: 'terms_exclusivity',
    hypotheses: [
      { code: 'terms_exclusivity', confidence: 0.6, rationale: 'Rival overlap.' },
    ],
  },
  explanation: { summary: 'A carve-out is the next move.' },
  ranking: {
    weights: {
      expected_progress: 0.3,
      revenue_impact: 0.2,
      relationship_risk: 0.15,
      time_to_effect: 0.1,
      evidence_confidence: 0.15,
      preference_fit: 0.1,
    },
    weights_version: 'weights_v1',
  },
};

const events: Event[] = [
  {
    id: 'evt_1',
    deal_id: 'deal_1',
    occurred_at: '2026-12-18T11:00:00Z',
    kind: 'email_inbound',
    source: 'email:brand@example.test',
    raw_text: 'We need 60 days of exclusivity.',
  },
];

function makeResult(overrides: Partial<SimulationResultView> = {}): SimulationResultView {
  const blockedCondition = {
    id: 'exclusivity_overlap',
    label: 'Exclusivity overlap',
    status: 'blocked' as const,
    detail: '60-day exclusivity overlaps the Nike obligation.',
    hypothetical: false,
    affects: [],
    evidence: [],
  };
  return {
    mode: 'isolated_policy_replay',
    delivery_tier: 'B',
    stage_scope: 'W2 stage 4 policy validation on a frozen snapshot',
    original_state_id: 'state_abc',
    original_state_hash: 'state_abc',
    snapshot_fingerprint: 'fingerprint_1',
    evaluated_at: '2026-12-18T12:10:00Z',
    stale: false,
    stale_reasons: [],
    changes_requested: ['brand_budget_cents'],
    changes_applied: [
      {
        field: 'brand_budget_cents',
        label: 'Brand budget ceiling',
        before: 1_000_000,
        after: 1_300_000,
        unit: 'USD cents',
        hypothetical: true,
        affects: ['brand_budget'],
      },
    ],
    conditions_before: [{ ...blockedCondition, id: 'brand_budget', label: 'Brand budget', status: 'blocked' }],
    conditions: [
      {
        id: 'brand_budget',
        label: 'Brand budget',
        status: 'satisfied',
        detail: 'The budget covers the offer.',
        hypothetical: true,
        affects: [],
        evidence: [],
      },
      blockedCondition,
    ],
    conditions_affected: [
      {
        condition: 'brand_budget',
        label: 'Brand budget',
        before: 'blocked',
        after: 'satisfied',
        direction: 'resolved',
      },
    ],
    conditions_unresolved: [blockedCondition],
    evidence: [],
    assumptions: ['Nothing is written to the deal.'],
    engine_result: {
      engine_name: 'tempo-w2-policy-sandbox',
      stage_scope: 'policy_validation',
      policy_version: 'policies_v1',
      rule_ids: ['policy_brand_budget_limit'],
      checks_after: [
        {
          candidate_id: 'sim_accept_hypothetical',
          candidate_label: 'Hypothetical: accept the current package',
          policy_id: 'policy_brand_budget_limit',
          severity: 'block',
          passed: false,
          reason: 'Asking $13,000 against a verified $10,000 budget.',
        },
      ],
      blocked_before: ['sim_accept_hypothetical'],
      blocked_after: ['sim_accept_hypothetical'],
      newly_blocked: [],
      newly_unblocked: [],
      baseline_matches_submitted: true,
      llm_attached: false,
      store_attached: false,
    },
    guards: {
      original_state_hash: 'state_abc',
      canonical_state_hash_before: 'hash_a',
      canonical_state_hash_after: 'hash_a',
      state_preserved: true,
      snapshot_context_preserved: true,
      preference_state_unchanged: true,
      llm_attached: false,
      database_attached: false,
      decision_recorded: false,
      external_action_taken: false,
      paid_calls: 0,
    },
    warnings: ['No commercial condition changed under these assumptions.'],
    limitations: ['Policy-stage replay only.'],
    ...overrides,
  };
}

interface Props {
  stale?: boolean;
  decision?: Decision;
  simulate?: Mock;
}

function element({ stale = false, decision: current = decision, simulate }: Props = {}) {
  const simulateFn = simulate ?? vi.fn().mockResolvedValue(makeResult());
  return {
    simulate: simulateFn,
    node: (
      <RescueSimulator
        detail={detail}
        decision={current}
        events={events}
        stale={stale}
        provenance="contract-fixture"
        simulate={simulateFn as never}
      />
    ),
  };
}

function setup(props: Props = {}) {
  const { simulate, node } = element(props);
  const view = render(node);
  return { simulate, ...view };
}

async function submit() {
  fireEvent.click(screen.getByRole('button', { name: /Preview this package/ }));
}

afterEach(cleanup);

describe('rescue simulator', () => {
  it('shows the current record, the hypothetical form and an empty state', () => {
    setup();
    expect(screen.getByRole('heading', { name: 'What if the terms changed?' })).toBeTruthy();
    expect(screen.getByText('$11,000')).toBeTruthy();
    expect(screen.getByText('Demo data')).toBeTruthy();
    expect(screen.getByText(/Nothing previewed yet/)).toBeTruthy();
    expect(screen.getByText('Hypothetical inputs')).toBeTruthy();
  });

  it('sends only the typed allowlist with exact cents and trimmed values', async () => {
    const { simulate } = setup();
    fireEvent.change(screen.getByLabelText('Brand budget (USD)'), {
      target: { value: '13000' },
    });
    fireEvent.change(screen.getByLabelText('Usage duration (days)'), {
      target: { value: '90' },
    });
    fireEvent.change(screen.getByLabelText('Paid-media usage'), {
      target: { value: 'removed' },
    });
    fireEvent.change(screen.getByLabelText('Existing-partner carve-out'), {
      target: { value: ' Nike ' },
    });
    await submit();
    await waitFor(() => expect(simulate).toHaveBeenCalledTimes(1));
    expect(simulate.mock.calls[0][0]).toEqual({
      changes: {
        brand_budget_cents: 1_300_000,
        usage_duration_days: 90,
        paid_usage: 'removed',
        existing_partner_carveout: 'Nike',
      },
      snapshot: {
        deal_id: 'deal_1',
        decision_id: 'dec_1',
        state_hash: 'state_abc',
        captured_at: '2026-12-18T12:00:00Z',
      },
    });
  });

  it('renders the result and marks hypothetical conditions', async () => {
    setup();
    await submit();
    expect(await screen.findByText('Hypothetical result')).toBeTruthy();
    expect(screen.getByText('Engine-backed policy replay')).toBeTruthy();
    expect(screen.getByText('Resolved')).toBeTruthy();
    expect(screen.getAllByText('Hypothetical').length).toBeGreaterThan(0);
    expect(screen.getByText('policy_brand_budget_limit')).toBeTruthy();
  });

  it('resets the inputs and hides the previous result', async () => {
    setup();
    fireEvent.change(screen.getByLabelText('Brand budget (USD)'), {
      target: { value: '13000' },
    });
    await submit();
    await screen.findByText('Hypothetical result');
    fireEvent.click(screen.getByRole('button', { name: /Reset/ }));
    expect((screen.getByLabelText('Brand budget (USD)') as HTMLInputElement).value).toBe('');
    expect(screen.queryByText('Hypothetical result')).toBeNull();
    expect(screen.getByText(/Nothing previewed yet/)).toBeTruthy();
  });

  it('rejects an invalid amount without calling the injected simulator', async () => {
    const { simulate } = setup();
    fireEvent.change(screen.getByLabelText('Brand budget (USD)'), {
      target: { value: '-5' },
    });
    // Submit the form directly: native constraint validation is bypassed, so the
    // component's own validation is what must reject the value.
    fireEvent.submit(
      screen.getByRole('button', { name: /Preview this package/ }).closest('form') as HTMLFormElement,
    );
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('non-negative');
    expect(simulate).not.toHaveBeenCalled();
  });

  it('shows an injected failure as an alert', async () => {
    const simulate = vi.fn().mockRejectedValue(new Error('Sandbox unavailable'));
    setup({ simulate: simulate as never });
    await submit();
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('Sandbox unavailable');
  });

  it('disables the preview when the decision is stale', () => {
    setup({ stale: true });
    expect(screen.getByText('This decision is out of date')).toBeTruthy();
    expect(
      (screen.getByRole('button', { name: /Preview this package/ }) as HTMLButtonElement).disabled,
    ).toBe(true);
  });

  it('invalidates a preview when the decision changes underneath it', async () => {
    const simulate = vi.fn().mockResolvedValue(makeResult());
    const { rerender } = render(element({ simulate }).node);
    await submit();
    await screen.findByText('Hypothetical result');
    rerender(element({ decision: { ...decision, id: 'dec_2' }, simulate }).node);
    expect(screen.getByText('This preview is outdated')).toBeTruthy();
    expect(screen.queryByText('Hypothetical result')).toBeNull();
  });

  it('labels a commercial-only preview and never claims an engine replay', async () => {
    setup({
      simulate: vi.fn().mockResolvedValue(
        makeResult({
          mode: 'commercial_preview',
          engine_result: null,
          stage_scope: 'commercial condition summary only',
        }),
      ) as never,
    });
    await submit();
    expect(await screen.findByText('Commercial preview only')).toBeTruthy();
    expect(screen.getByText(/No engine replay ran/)).toBeTruthy();
    expect(screen.queryByText('Hard-policy replay')).toBeNull();
  });

  it('notes when the inputs changed after a preview ran', async () => {
    setup();
    await submit();
    await screen.findByText('Hypothetical result');
    fireEvent.change(screen.getByLabelText('Brand budget (USD)'), {
      target: { value: '14000' },
    });
    expect(screen.getByText(/The inputs changed since this preview ran/)).toBeTruthy();
  });
});

describe('buildChanges', () => {
  it('omits blank fields and keeps zero as an explicit value', () => {
    const { changes, errors } = buildChanges({
      brandBudget: '0',
      brandOffer: '',
      usageCompensation: '',
      usageDuration: '',
      paidUsage: 'unchanged',
      exclusivityDuration: '0',
      carveout: '   ',
    });
    expect(errors).toEqual([]);
    expect(changes).toEqual({ brand_budget_cents: 0, exclusivity_duration_days: 0 });
  });

  it('rejects fractional days and negative money', () => {
    const { errors } = buildChanges({
      brandBudget: '-1',
      brandOffer: '',
      usageCompensation: '',
      usageDuration: '1.5',
      paidUsage: 'included',
      exclusivityDuration: '',
      carveout: '',
    });
    expect(errors).toHaveLength(2);
  });
});
