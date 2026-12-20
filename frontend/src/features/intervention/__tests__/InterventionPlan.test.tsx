// @vitest-environment jsdom
/**
 * W19 component tests: the rendered plan speaks plainly, preserves absence,
 * and never turns an unknown into a yes.
 */
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';
import type { DealDetailResponse, Decision, Dependency } from '../../../api/contracts.gen';
import { InterventionPlan } from '../InterventionPlan';
import {
  defaultDependency,
  eventList,
  makeCandidate,
  makeContext,
  makeDecision,
  makeDetail,
} from './fixtures';
import type { RescueContext } from '../types';

afterEach(cleanup);

const renderPlan = (context: RescueContext = makeContext()) =>
  render(<InterventionPlan {...context} />);

const baseDecision = makeDecision();
const baseDetail = makeDetail();

const withState = (
  patch: Partial<DealDetailResponse['state']>,
  detail: DealDetailResponse = baseDetail,
): DealDetailResponse => ({ ...detail, state: { ...detail.state, ...patch } });

describe('InterventionPlan', () => {
  it('names the region after the plan and shows the operative step', () => {
    renderPlan();

    expect(
      screen.getByRole('region', { name: 'Next move: Propose new usage terms' }),
    ).toBeTruthy();
    expect(screen.getByText('Propose a compensated, time-limited usage package.')).toBeTruthy();
    expect(screen.getByText('Expected effect:')).toBeTruthy();
    expect(screen.getByText('Why it matters')).toBeTruthy();
  });

  it('shows reassessment guidance instead of an intervention when stale', () => {
    const { container } = renderPlan(makeContext({ stale: true }));

    expect(container.querySelector('section')?.getAttribute('data-plan-mode')).toBe('reassess');
    expect(screen.getAllByText('Reassess before acting').length).toBeGreaterThan(0);
    expect(screen.getByText('Out of date')).toBeTruthy();
    expect(
      screen.getByText('No stop condition applies while the decision is being reassessed.'),
    ).toBeTruthy();
    expect(screen.queryByText('Next move: Propose new usage terms')).toBeNull();
  });

  it('preserves missing ownership and missing deadlines in words', () => {
    const unowned = {
      ...defaultDependency,
      due_at: null,
      owner: undefined,
      evidence: [{ event_id: 'evt_4', quote: 'a quote that is not there', supports: true }],
    } as unknown as Dependency;
    const detail = withState({
      dependencies: [
        unowned,
        { ...defaultDependency, id: 'dep_2', owner: 'creator', evidence: [] },
      ],
    });
    renderPlan(makeContext({ detail }));

    expect(screen.getByText('Unassigned')).toBeTruthy();
    expect(screen.getAllByText(/No deadline recorded/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Evidence quote not verified')).toBeTruthy();
    expect(screen.getByText('No evidence attached')).toBeTruthy();
  });

  it('says consent is not stated instead of implying it is not required', () => {
    const candidate = makeCandidate({
      id: 'act_usage',
      type: 'propose_usage_terms',
      requires_creator_consent: undefined,
    });
    const decision = makeDecision({
      candidates: [candidate],
      ranking: {
        ...baseDecision.ranking,
        ranked: [{ candidate_id: 'act_usage', total: 0.7, heuristic_confidence: 0.7 }],
        recommended_candidate_id: 'act_usage',
      },
    });
    renderPlan(makeContext({ decision }));

    expect(screen.getByText('Creator consent: not stated')).toBeTruthy();
    expect(screen.queryByText('Creator consent: not required')).toBeNull();
  });

  it('says the approval level is not stated when the option omits it', () => {
    const candidate = makeCandidate({
      id: 'act_usage',
      type: 'propose_usage_terms',
      approval_tier: undefined,
    });
    const decision = makeDecision({
      candidates: [candidate],
      ranking: {
        ...baseDecision.ranking,
        ranked: [{ candidate_id: 'act_usage', total: 0.7, heuristic_confidence: 0.7 }],
        recommended_candidate_id: 'act_usage',
      },
    });
    renderPlan(makeContext({ decision }));

    expect(screen.getByText('Approval level: not stated')).toBeTruthy();
  });

  it('shows the one clarification question with its basis', () => {
    renderPlan();

    expect(screen.getByText('Ask this first')).toBeTruthy();
    expect(
      screen.getByText(
        'Can you confirm whether the brand will pay separately for perpetual usage?',
      ),
    ).toBeTruthy();
    expect(screen.getByText('Recorded unknown')).toBeTruthy();
  });

  it('shows a blocked plan with the failing policy and no approval prompt', () => {
    const blocked = makeCandidate({ id: 'act_blocked', type: 'accept_terms' });
    const decision = makeDecision({
      candidates: [blocked],
      checks: [
        {
          candidate_id: 'act_blocked',
          policy_id: 'policy_usage_compensation',
          severity: 'block',
          passed: false,
          reason: 'Perpetual paid-media usage with no compensation.',
        },
      ],
      ranking: {
        ...baseDecision.ranking,
        ranked: [{ candidate_id: 'act_blocked', total: 0.3, heuristic_confidence: 0.3 }],
        recommended_candidate_id: 'act_blocked',
      },
    });
    renderPlan(makeContext({ decision }));

    expect(screen.getAllByText('Blocked').length).toBeGreaterThan(0);
    expect(screen.getAllByText('No admissible action').length).toBeGreaterThan(0);
    expect(screen.getByText('Usage must be paid')).toBeTruthy();
    expect(
      screen.getByText('Perpetual paid-media usage with no compensation.'),
    ).toBeTruthy();
  });

  it('renders a terminal rejection as a stop with no question to ask', () => {
    const decision = makeDecision({
      diagnosis: {
        deal_id: 'deal_1',
        status: 'diagnosed',
        primary_code: 'explicit_rejection',
        hypotheses: [
          {
            code: 'explicit_rejection',
            confidence: 0.9,
            causal_role: 'terminal_non_stall',
            rationale: 'The brand declined the deal in writing.',
          },
        ],
        unknowns: [],
      },
    });
    renderPlan(makeContext({ decision }));

    expect(screen.getAllByText('Stop pursuing').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Stop').length).toBeGreaterThan(0);
    expect(screen.queryByText('Ask this first')).toBeNull();
  });

  it('has a meaningful empty state for evidence', () => {
    const detail = withState({ claims: [], dependencies: [] });
    const decision: Decision = {
      ...baseDecision,
      candidates: [makeCandidate({ id: 'act_usage', type: 'propose_usage_terms', evidence: [] })],
      diagnosis: {
        ...baseDecision.diagnosis,
        hypotheses: [{ ...baseDecision.diagnosis.hypotheses![0]!, evidence: [] }],
      },
      explanation: { ...baseDecision.explanation, evidence_highlights: [] },
    };
    renderPlan(makeContext({ detail, decision }));

    expect(screen.getByText('No evidence is attached to this decision.')).toBeTruthy();
  });

  it('marks a quote that is not in its source and leaves a verified quote unmarked', () => {
    const decision = makeDecision({
      candidates: [
        makeCandidate({
          id: 'act_usage',
          type: 'propose_usage_terms',
          evidence: [
            { event_id: 'evt_4', quote: 'a quote that is not there', supports: true },
            { event_id: 'evt_4', quote: 'not comfortable with perpetual usage', supports: true },
          ],
        }),
      ],
      ranking: {
        ...baseDecision.ranking,
        ranked: [{ candidate_id: 'act_usage', total: 0.7, heuristic_confidence: 0.7 }],
        recommended_candidate_id: 'act_usage',
      },
    });
    renderPlan(makeContext({ decision, events: eventList }));

    expect(screen.getByText('Quote not found in source')).toBeTruthy();
    expect(screen.getByText(/not comfortable with perpetual usage/)).toBeTruthy();
  });

  it('lists a promise with its party and an unspecified deadline', () => {
    const detail = withState({
      commitments: [
        {
          id: 'com_1',
          deal_id: 'deal_1',
          party: 'manager',
          description: 'Push back on perpetual usage',
          due_at: null,
          status: 'open',
          evidence: [],
        },
      ],
    });
    renderPlan(makeContext({ detail }));

    expect(screen.getByText('Promised in the thread')).toBeTruthy();
    expect(screen.getByText('Push back on perpetual usage')).toBeTruthy();
    expect(screen.getByText(/You \(manager\) · no deadline recorded/)).toBeTruthy();
  });

  it('keeps ids unique when two plans render together', () => {
    render(
      <>
        <InterventionPlan {...makeContext()} />
        <InterventionPlan {...makeContext()} />
      </>,
    );
    const ids = [...document.querySelectorAll('[id]')].map((element) => element.id);

    expect(ids.length).toBeGreaterThan(0);
    expect(new Set(ids).size).toBe(ids.length);
  });
});
