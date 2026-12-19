import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
// @ts-expect-error plain Node script without type declarations
import { generate, outputPath } from '../scripts/gen-types.mjs';
import dealBundle from '@contracts/fixtures/deal_usage_rights_stall.json';
import dealState from '@contracts/fixtures/deal_state_usage_rights.json';
import sharedDiff from '@contracts/fixtures/decision_diff_example.json';
import decision from '@contracts/fixtures/decision_usage_rights.json';
import evalReport from '@contracts/fixtures/eval_report_example.json';
import feedback from '@contracts/fixtures/feedback_usage_rights.json';
import queue from '@contracts/fixtures/operations_queue_response.json';
import preferences from '@contracts/fixtures/preference_snapshot_v2.json';
import { createFixtureSource } from '../src/api/fixtureSource';
import type { DealState, Decision, DecisionDiff, Event } from '../src/api/contracts.gen';
import { fixtureCaveats } from '../src/fixtures/notes';
import { expectCoherentDecision, expectQuotesVerbatim, expectValid } from './support/schema';

const lf = (text: string) => text.replaceAll('\r\n', '\n');

const stateQuotes = (state: DealState) => [
  ...(state.claims ?? []).flatMap((c) => c.evidence ?? []),
  ...(state.dependencies ?? []).flatMap((d) => d.evidence ?? []),
  ...(state.commitments ?? []).flatMap((c) => c.evidence ?? []),
];

const decisionQuotes = (d: Decision) => [
  ...(d.diagnosis.hypotheses ?? []).flatMap((h) => h.evidence ?? []),
  ...d.candidates.flatMap((c) => c.evidence ?? []),
  ...(d.explanation.evidence_highlights ?? []),
];

describe('contracts', () => {
  it('keeps the generated types in step with the schemas', async () => {
    expect(lf(readFileSync(outputPath, 'utf8'))).toBe(lf(await generate()));
  });

  it.each([
    ['deal_bundle', dealBundle],
    ['deal_state', dealState],
    ['decision', decision],
    ['decision_feedback', feedback],
    ['operations_queue_response', queue],
    ['preference_snapshot', preferences],
    ['decision_diff', sharedDiff],
    ['eval_report', evalReport],
  ])('accepts the shared %s fixture', (schema, payload) => {
    expectValid(schema, payload);
  });

  it('serves only valid payloads before the brand reply', async () => {
    const source = createFixtureSource();
    expectValid('operations_queue_response', await source.getQueue());
    expectValid('deal_detail_response', await source.getDeal('deal_001'));
    expectValid('timeline_response', await source.getTimeline('deal_001'));
    expectValid('preference_response', await source.getPreferences());
    expectValid('eval_summary_response', await source.getEvalSummary());
    const current = (await source.getLatestDecision('deal_001'))!;
    expectValid('decision', current);
    expectCoherentDecision(current);
  });

  it('serves only valid, coherent payloads in the illustrative reply', async () => {
    const source = createFixtureSource();
    const request = source.demo!.scriptedEvent;
    expectValid('create_event_request', request);

    const response = await source.createEvent('deal_001', request);
    expectValid('create_event_response', response);
    expectValid('operations_queue_response', await source.getQueue());
    const detail = await source.getDeal('deal_001');
    expectValid('deal_detail_response', detail);
    const timeline = await source.getTimeline('deal_001');
    expectValid('timeline_response', timeline);

    const next = await source.getDecision((response.diff as DecisionDiff).new_decision_id);
    expectValid('decision', next);
    expectCoherentDecision(next);
    expectQuotesVerbatim([...stateQuotes(detail.state), ...decisionQuotes(next)], timeline.events);
  });

  it('serves a valid feedback response after the sample feedback', async () => {
    const source = createFixtureSource();
    const { request, candidateId } = source.demo!.sampleFeedback;
    expectValid('feedback_request', request);
    const response = await source.submitFeedback('dec_demo_001', request, candidateId);
    expectValid('feedback_response', response);
    expectCoherentDecision(response.next_decision!);
  });

  it('finds every shared fixture quote word for word', () => {
    const events = dealBundle.events as unknown as Event[];
    expectQuotesVerbatim(
      [...stateQuotes(dealState as unknown as DealState), ...decisionQuotes(decision as unknown as Decision)],
      events,
    );
  });

  // When W0 fixes a fixture, this fails so the stale warning is removed.
  it.each(fixtureCaveats)('still needs the caveat on "$match"', ({ match }) => {
    expect(JSON.stringify([decision, dealState, queue])).toContain(match);
  });

  // The record the caveats rest on. If W0 adds your reply, they have to be revisited.
  it('holds no message from the manager after the brand last wrote', () => {
    const events = dealBundle.events as unknown as Event[];
    const last = (actor: string) =>
      Math.max(...events.filter((e) => e.actor === actor).map((e) => Date.parse(e.occurred_at)));
    expect(last('brand')).toBeGreaterThan(last('manager'));
  });
});
