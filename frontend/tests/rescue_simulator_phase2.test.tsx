// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi, type Mock } from 'vitest';
import type { DealDetailResponse, Decision, Event } from '../src/api/contracts.gen';
import {
  RescueSimulator,
  type SimulationResultView,
} from '../src/features/rescue-simulator';

const detail: DealDetailResponse = {
  brand: { id: 'brand_9', name: 'Lumen Audio' },
  creator: { id: 'creator_9', name: 'Mara Okafor' },
  deal: {
    id: 'deal_9',
    creator_id: 'creator_9',
    brand_id: 'brand_9',
    opened_at: '2026-12-02T09:00:00Z',
    updated_at: '2026-12-17T09:00:00Z',
    value_cents: 2_000_000,
    currency: 'USD',
    stage: 'negotiation',
    status: 'stalled',
  },
  state: {
    deal_id: 'deal_9',
    reconstructed_at: '2026-12-17T10:00:00Z',
    stage: 'negotiation',
    status: 'stalled',
    confidence: 0.66,
    state_hash: 'state_phase2',
  },
};

const decision: Decision = {
  id: 'dec_9',
  deal_id: 'deal_9',
  created_at: '2026-12-17T10:05:00Z',
  confidence: 0.64,
  policy_version: 'policies_v7',
  weights_version: 'weights_v4',
  candidates: [
    {
      id: 'cand_counter',
      type: 'counter_offer',
      description: 'Counter at the creator floor',
      expected_effect: 'Keeps the deal alive',
      params: { execution: 'simulated_proposal_only' },
    },
  ],
  checks: [
    {
      candidate_id: 'cand_counter',
      policy_id: 'policy_exclusivity_conflict',
      severity: 'block',
      passed: false,
      reason: 'Rival exclusivity overlaps.',
    },
  ],
  diagnosis: {
    deal_id: 'deal_9',
    status: 'diagnosed',
    primary_code: 'terms_exclusivity',
    hypotheses: [{ code: 'terms_exclusivity', confidence: 0.64, rationale: 'Overlap.' }],
  },
  explanation: { summary: 'Narrow the exclusivity.' },
  ranking: {
    weights: {
      expected_progress: 0.3,
      revenue_impact: 0.2,
      relationship_risk: 0.15,
      time_to_effect: 0.1,
      evidence_confidence: 0.15,
      preference_fit: 0.1,
    },
    weights_version: 'weights_v4',
  },
};

const events: Event[] = [
  {
    id: 'evt_9',
    deal_id: 'deal_9',
    occurred_at: '2026-12-17T09:30:00Z',
    kind: 'email_inbound',
    source: 'email:legal@example.test',
    raw_text: 'We need a 45-day exclusivity.',
  },
];

function makeResult(overrides: Partial<SimulationResultView> = {}): SimulationResultView {
  return {
    mode: 'isolated_policy_replay',
    delivery_tier: 'B',
    stage_scope: 'W2 stages 3-5 on a frozen snapshot',
    original_state_id: 'state_phase2',
    original_state_hash: 'state_phase2',
    snapshot_fingerprint: 'fp_phase2',
    evaluated_at: '2026-12-17T10:10:00Z',
    stale: false,
    stale_reasons: [],
    changes_requested: ['brand_offer_cents'],
    changes_applied: [],
    conditions_before: [],
    conditions: [],
    conditions_affected: [
      {
        condition: 'creator_rate_floor',
        label: 'Creator rate floor',
        before: 'blocked',
        after: 'satisfied',
        direction: 'resolved',
      },
    ],
    conditions_unresolved: [],
    evidence: [],
    assumptions: [],
    policy_parity: {
      status: 'exact',
      policy_version: 'policies_v7',
      configured_policies: 2,
      active_obligations: [],
      unverifiable_rule_keys: [],
      state_policy_constraints: [],
      restricted: false,
      detail: 'The sandbox runs the supplied effective policy set.',
    },
    compensation: {
      currency: 'USD',
      creator_base_rate_cents: 1_800_000,
      additional_usage_compensation_cents: 200_000,
      creator_package_minimum_cents: 2_000_000,
      creator_package_minimum_basis: 'derived_base_plus_usage',
      manager_target_cents: 2_100_000,
      brand_offer_cents: 2_000_000,
      brand_budget_ceiling_cents: 2_200_000,
      brand_rights_compensation_cents: 200_000,
      current_offer_cents: 2_000_000,
      missing: [],
      notes: ['The manager target is at or above the creator base rate.'],
    },
    ranked_replay: {
      engine_name: 'tempo-w2-policy-sandbox',
      stage_scope: 'candidate_generation+policy_validation+ranking',
      candidates_generated: 3,
      admissible: ['cand_counter'],
      blocked: [],
      ranked: [
        {
          candidate_id: 'cand_counter',
          candidate_type: 'counter_offer',
          label: 'Counter at the creator floor',
          blocked: false,
          rank: 1,
          total: 0.71,
          top_components: ['expected progress 0.21'],
        },
      ],
      recommended_candidate_id: 'cand_counter',
      weights_version: 'weights_v4',
      weights_source: 'snapshot',
      original_recommended_candidate_id: 'cand_counter',
      original_candidate_ids: ['cand_counter'],
      candidate_set_matches_original: true,
      recommended_matches_original: true,
      unchanged_inputs: false,
    },
    recommendation_comparison: {
      original_recommended_candidate_id: 'cand_counter',
      baseline_recommended_candidate_id: 'cand_counter',
      hypothetical_recommended_candidate_id: 'cand_counter',
      recommendation_changed: false,
      original_primary_blocker: 'terms_exclusivity',
      hypothetical_primary_blocker: null,
      blocker_basis: 'not_recomputed: recorded state unchanged',
      newly_admissible: ['cand_counter'],
      newly_blocked: [],
      unchanged_hard_constraints: ['policy_creator_consent_required'],
      reasons: ['Acceptance is no longer blocked by policy_exclusivity_conflict.'],
    },
    agreement: {
      examined: 40,
      generated: 40,
      bounded_by: 192,
      truncated: false,
      alternatives: [
        {
          changes: { brand_offer_cents: 1_800_000, existing_partner_carveout: 'Adidas' },
          changed_fields: ['brand_offer_cents', 'existing_partner_carveout'],
          outcome: 'commercially_feasible',
          blocked_policies: [],
          unresolved_conditions: ['creator_consent'],
          detail: 'No hard block remains on the hypothetical acceptance.',
        },
      ],
      infeasible_examples: [],
      recommendation: 'pursue_minimal_package',
      no_solution_reason: null,
      search_basis: ['offer values: [2000000, 1800000]'],
      notes: ['The grid is bounded and finite.'],
    },
    sensitivity: {
      baseline_recommended: 'cand_counter',
      baseline_blocked: [],
      one_at_a_time: [
        {
          label: 'Set the offer to 1800000 cents',
          changes: { brand_offer_cents: 1_800_000 },
          changed_fields: ['brand_offer_cents'],
          derived_from: [],
          resolved: ['creator_rate_floor'],
          worsened: [],
          newly_admissible: [],
          newly_blocked: [],
          material: true,
        },
      ],
      interactions: [],
      notes: ['One-at-a-time effects are not additive.'],
    },
    engine_result: {
      engine_name: 'tempo-w2-policy-sandbox',
      stage_scope: 'policy_validation',
      policy_version: 'policies_v7',
      rule_ids: ['policy_creator_consent_required'],
      checks_after: [
        {
          candidate_id: 'sim_accept_hypothetical',
          candidate_label: 'Hypothetical: accept the current package',
          policy_id: 'policy_creator_consent_required',
          severity: 'block',
          passed: false,
          reason: 'Creator consent is not verified.',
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
      original_state_hash: 'state_phase2',
      canonical_state_hash_before: 'a',
      canonical_state_hash_after: 'a',
      state_preserved: true,
      snapshot_context_preserved: true,
      preference_state_unchanged: true,
      llm_attached: false,
      database_attached: false,
      decision_recorded: false,
      external_action_taken: false,
      paid_calls: 0,
    },
    warnings: [],
    limitations: ['Policy-stage replay only.'],
    simulation_tier: 'isolated_ranked_replay',
    capabilities: ['isolated_policy_replay', 'isolated_candidate_replay', 'isolated_ranked_replay'],
    ...overrides,
  };
}

function renderWith(props: {
  simulate?: Mock;
  decision?: Decision;
  stale?: boolean;
}) {
  const simulate = props.simulate ?? vi.fn().mockResolvedValue(makeResult());
  const view = render(
    <RescueSimulator
      detail={detail}
      decision={props.decision ?? decision}
      events={events}
      stale={props.stale ?? false}
      provenance="contract-fixture"
      simulate={simulate as never}
    />,
  );
  return { simulate, ...view };
}

const submit = () =>
  fireEvent.click(screen.getByRole('button', { name: /Preview this package/ }));

afterEach(cleanup);

describe('counterfactual workspace', () => {
  it('sends budget, offer and usage compensation independently', async () => {
    const { simulate } = renderWith({});
    fireEvent.change(screen.getByLabelText('Brand budget (USD)'), {
      target: { value: '22000' },
    });
    fireEvent.change(screen.getByLabelText('Brand offer (USD)'), {
      target: { value: '20000' },
    });
    fireEvent.change(screen.getByLabelText('Additional usage compensation (USD)'), {
      target: { value: '2000' },
    });
    submit();
    await waitFor(() => expect(simulate).toHaveBeenCalledTimes(1));
    expect(simulate.mock.calls[0][0].changes).toEqual({
      brand_budget_cents: 2_200_000,
      brand_offer_cents: 2_000_000,
      usage_compensation_cents: 200_000,
    });
  });

  it('renders the compensation positions without collapsing them', async () => {
    renderWith({});
    submit();
    await screen.findByText('Compensation, kept apart');
    expect(screen.getByText('$18,000')).toBeTruthy();
    expect(screen.getAllByText('$20,000').length).toBeGreaterThan(0);
    expect(screen.getByText('$21,000')).toBeTruthy();
    expect(screen.getByText(/derived base plus usage/)).toBeTruthy();
  });

  it('renders the recommendation comparison and policy parity', async () => {
    renderWith({});
    submit();
    await screen.findByText('Recommendation comparison');
    expect(screen.getByText('Policies: exact')).toBeTruthy();
    expect(screen.getAllByText('Counter at the creator floor').length).toBeGreaterThan(0);
    expect(screen.getByText(/not_recomputed/)).toBeTruthy();
  });

  it('applies an agreement alternative to the inputs', async () => {
    renderWith({});
    submit();
    await screen.findByText('Minimum viable agreement');
    fireEvent.click(screen.getByRole('button', { name: 'Apply to inputs' }));
    expect((screen.getByLabelText('Brand offer (USD)') as HTMLInputElement).value).toBe(
      '18000',
    );
    expect(
      (screen.getByLabelText('Existing-partner carve-out') as HTMLInputElement).value,
    ).toBe('Adidas');
  });

  it('compares scenarios in memory and clears them on reset', async () => {
    renderWith({});
    submit();
    await screen.findByText('Scenario comparison');
    fireEvent.change(screen.getByLabelText('Brand offer (USD)'), {
      target: { value: '19000' },
    });
    submit();
    const table = await screen.findByRole('table', {
      name: /Hypothetical scenarios previewed/,
    });
    await waitFor(() => expect(within(table).getAllByRole('row')).toHaveLength(3));
    fireEvent.click(screen.getByRole('button', { name: /Reset/ }));
    expect(screen.queryByText('Scenario comparison')).toBeNull();
  });

  it('ignores a late response after the scenario was reset', async () => {
    let resolve!: (value: SimulationResultView) => void;
    const simulate = vi.fn().mockImplementationOnce(
      () =>
        new Promise<SimulationResultView>((done) => {
          resolve = done;
        }),
    );
    renderWith({ simulate });
    submit();
    fireEvent.click(screen.getByRole('button', { name: /Reset/ }));
    await act(async () => {
      resolve(makeResult({ original_state_id: 'late_response' }));
    });
    expect(screen.queryByText('Hypothetical result')).toBeNull();
    expect(screen.queryByText(/late_response/)).toBeNull();
  });

  it('invalidates the preview when the policy version changes', async () => {
    const { rerender } = renderWith({});
    submit();
    await screen.findByText('Hypothetical result');
    rerender(
      <RescueSimulator
        detail={detail}
        decision={{ ...decision, policy_version: 'policies_v8' }}
        events={events}
        stale={false}
        provenance="contract-fixture"
        simulate={vi.fn().mockResolvedValue(makeResult()) as never}
      />,
    );
    expect(screen.getByText('This preview is outdated')).toBeTruthy();
    expect(screen.queryByText('Hypothetical result')).toBeNull();
  });

  it('shows sensitivity moves that can be applied', async () => {
    renderWith({});
    submit();
    await screen.findByText('What actually matters');
    expect(screen.getByText('Set the offer to 1800000 cents')).toBeTruthy();
    expect(screen.getAllByRole('button', { name: 'Apply' }).length).toBeGreaterThan(0);
  });

  it('adds no animation classes, so reduced motion needs no special case', () => {
    const { container } = renderWith({});
    expect(container.innerHTML).not.toMatch(/\banimate-/);
  });
});
