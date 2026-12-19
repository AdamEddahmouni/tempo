import { describe, expect, it, vi } from 'vitest';
import sharedDiffJson from '@contracts/fixtures/decision_diff_example.json';
import decisionJson from '@contracts/fixtures/decision_usage_rights.json';
import type { DecisionDiff, FeedbackRequest } from '../src/api/contracts.gen';
import { createFixtureSource } from '../src/api/fixtureSource';
import { createHttpSource } from '../src/api/httpSource';

const approve: FeedbackRequest = { verdict: 'approve', reason_code: 'other' };

describe('fixture source', () => {
  it('refuses to approve a blocked action', async () => {
    const source = createFixtureSource();
    await expect(source.submitFeedback('dec_demo_001', approve, 'act_accept_brand')).rejects.toMatchObject({
      code: 'blocked',
    });
  });

  it('approves only the recommendation', async () => {
    const source = createFixtureSource();
    await expect(source.submitFeedback('dec_demo_001', approve, 'act_send_followup')).rejects.toMatchObject({
      code: 'not_recommended',
    });
    await source.submitFeedback('dec_demo_001', approve, 'act_propose_terms');
    expect((await source.getDecision('dec_demo_001')).status).toBe('approved');
    await expect(source.submitFeedback('dec_demo_001', approve, 'act_propose_terms')).rejects.toMatchObject({
      code: 'closed',
    });
  });

  it('refuses feedback on a decision that new information replaced', async () => {
    const source = createFixtureSource();
    await source.createEvent('deal_001', source.demo!.scriptedEvent);
    await expect(source.submitFeedback('dec_demo_001', approve, 'act_propose_terms')).rejects.toMatchObject({
      code: 'stale',
    });
  });

  it('leaves the recommendation open when an alternative is rejected', async () => {
    const source = createFixtureSource();
    const request: FeedbackRequest = { verdict: 'reject', reason_code: 'other' };
    const response = await source.submitFeedback('dec_demo_001', request, 'act_counter_perpetual');
    expect(response.next_decision).toBeNull();
    expect((await source.getDecision('dec_demo_001')).status).toBe('proposed');
  });

  it('ranks the sample feedback the way the shared diff records it', async () => {
    const source = createFixtureSource();
    const { decisionId, request, candidateId } = source.demo!.sampleFeedback;
    const response = await source.submitFeedback(decisionId, request, candidateId);
    const shared = sharedDiffJson as unknown as DecisionDiff;
    expect(response.preferences.version).toBe(shared.weights_version_after);
    expect(response.diff).toMatchObject({ change_kind: 'preference', summary: shared.summary });
    for (const expected of shared.ranking_changes!) {
      const got = response.diff!.ranking_changes!.find((c) => c.candidate_id === expected.candidate_id)!;
      expect([got.before_rank, got.after_rank]).toEqual([expected.before_rank, expected.after_rank]);
      expect(got.after_score).toBeCloseTo(expected.after_score!, 3);
    }
    expect(response.next_decision!.ranking.recommended_candidate_id).toBe('act_counter_perpetual');
    // The old summary argued for the other option.
    expect(response.next_decision!.explanation.summary).toBe(shared.summary);
  });

  it('learns from the sample feedback only on the decision it was given on', async () => {
    const source = createFixtureSource();
    const { request, candidateId } = source.demo!.sampleFeedback;
    await source.createEvent('deal_001', source.demo!.scriptedEvent);
    const response = await source.submitFeedback('dec_demo_002', request, candidateId);
    expect(response.next_decision).toBeNull();
    expect(response.preferences.version).toBe('weights_v1');
  });

  it('accepts only the scripted event and returns to the start on reset', async () => {
    const source = createFixtureSource();
    await expect(
      source.createEvent('deal_001', { ...source.demo!.scriptedEvent, raw_text: 'Anything else' }),
    ).rejects.toBeTruthy();
    await source.createEvent('deal_001', source.demo!.scriptedEvent);
    source.demo!.reset();
    expect((await source.getLatestDecision('deal_001'))!.id).toBe('dec_demo_001');
    expect((await source.getTimeline('deal_001')).events).toHaveLength(5);
  });

  it('says plainly that the second queue deal has no record', async () => {
    await expect(createFixtureSource().getDeal('deal_002')).rejects.toMatchObject({ code: 'not_in_fixtures' });
  });
});

const memory = () => {
  const values = new Map<string, string>();
  return {
    getItem: (k: string) => values.get(k) ?? null,
    setItem: (k: string, v: string) => void values.set(k, v),
    removeItem: (k: string) => void values.delete(k),
  };
};

const reply = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });

describe('http source', () => {
  it('calls the documented routes and remembers the decision it ran', async () => {
    const fetchImpl = vi.fn(async (url: string | URL | Request) =>
      String(url).endsWith('/decisions') ? reply({ decision: decisionJson }) : reply(decisionJson),
    );
    const source = createHttpSource({ fetchImpl, storage: memory() });
    expect(await source.getLatestDecision('deal_001')).toBeNull();

    await source.runDecision('deal_001');
    expect(fetchImpl).toHaveBeenLastCalledWith(
      '/api/deals/deal_001/decisions',
      expect.objectContaining({ method: 'POST', body: JSON.stringify({ use_llm: true }) }),
    );
    await source.getLatestDecision('deal_001');
    expect(fetchImpl).toHaveBeenLastCalledWith('/api/decisions/dec_demo_001', expect.anything());
  });

  it('reads the current decision named on the deal', async () => {
    const storage = memory();
    storage.setItem('decision:deal_001', 'dec_old');
    const fetchImpl = vi.fn(async (url: string | URL | Request) =>
      String(url).endsWith('/deals/deal_001')
        ? reply({ latest_decision_id: 'dec_new' })
        : reply({ decision: decisionJson }),
    );
    await createHttpSource({ fetchImpl, storage }).getLatestDecision('deal_001');
    expect(fetchImpl).toHaveBeenLastCalledWith('/api/decisions/dec_new', expect.anything());
  });

  it('forgets a remembered decision the API no longer has, e.g. after a reseed', async () => {
    const storage = memory();
    storage.setItem('decision:deal_001', 'dec_from_old_db');
    const fetchImpl = vi.fn(async (url: string | URL | Request) =>
      String(url).endsWith('/deals/deal_001')
        ? reply({ latest_decision_id: null })
        : reply({ code: 'decision_not_found', message: "Decision 'dec_from_old_db' was not found." }, 404),
    );
    const source = createHttpSource({ fetchImpl, storage });
    await expect(source.getLatestDecision('deal_001')).resolves.toBeNull();
    expect(storage.getItem('decision:deal_001')).toBeNull();
  });

  it('keeps a remembered decision when the API fails for another reason', async () => {
    const storage = memory();
    storage.setItem('decision:deal_001', 'dec_kept');
    const fetchImpl = vi.fn(async (url: string | URL | Request) =>
      String(url).endsWith('/deals/deal_001')
        ? reply({ latest_decision_id: null })
        : reply({ code: 'internal_error', message: 'boom' }, 500),
    );
    await expect(createHttpSource({ fetchImpl, storage }).getLatestDecision('deal_001')).rejects.toMatchObject({
      code: 'internal_error',
    });
    expect(storage.getItem('decision:deal_001')).toBe('dec_kept');
  });

  it('sends only the contract fields as feedback', async () => {
    const fetchImpl = vi.fn(async () => reply({ feedback: {}, preferences: {}, next_decision: null }));
    const source = createHttpSource({ fetchImpl, storage: memory() });
    await source.submitFeedback('dec_demo_001', approve, 'act_propose_terms');
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('/api/decisions/dec_demo_001/feedback');
    expect(JSON.parse(String(init.body))).toEqual(approve);
  });

  it('turns API errors and outages into readable failures', async () => {
    const failing = createHttpSource({
      fetchImpl: async () => reply({ code: 'not_found', message: 'No such deal' }, 404),
      storage: memory(),
    });
    await expect(failing.getDeal('x')).rejects.toMatchObject({ message: expect.stringContaining('No such deal') });

    const offline = createHttpSource({
      fetchImpl: async () => Promise.reject(new TypeError('fetch failed')),
      storage: memory(),
    });
    await expect(offline.getQueue()).rejects.toMatchObject({ code: 'unreachable' });
  });

  it('keeps the API error details so a saved event is not reported as lost', async () => {
    const source = createHttpSource({
      fetchImpl: async () =>
        reply(
          {
            code: 'engine_unavailable',
            message: 'The decision engine failed to complete the request.',
            details: { event_persisted: true, event_id: 'evt_1' },
          },
          503,
        ),
      storage: memory(),
    });
    await expect(
      source.createEvent('deal_001', {
        occurred_at: new Date().toISOString(),
        kind: 'email_inbound',
        source: 'simulated:test',
        raw_text: 'A message long enough to be valid.',
      }),
    ).rejects.toMatchObject({
      code: 'engine_unavailable',
      details: expect.objectContaining({ event_persisted: true }),
    });
  });

  it('reads and writes policies through the documented routes', async () => {
    const fetchImpl = vi.fn(async (url: string | URL | Request) =>
      String(url).includes('/policies/effective')
        ? reply({ policy_version: 'policies_v1', catalog: [], effective: [], statuses: [] })
        : reply({ policies: [] }),
    );
    const source = createHttpSource({ fetchImpl, storage: memory() });

    await source.getPolicies();
    expect(fetchImpl).toHaveBeenLastCalledWith('/api/policies', expect.anything());

    await source.getEffectivePolicies('deal_001');
    expect(fetchImpl).toHaveBeenLastCalledWith(
      '/api/policies/effective?deal_id=deal_001',
      expect.anything(),
    );

    const policy = {
      id: 'pol_1',
      scope: 'deal' as const,
      scope_id: 'deal_001',
      rule_key: 'policy_revision_cap',
      params: { max_revisions: 1 },
      severity: 'warn' as const,
      enabled: true,
    };
    await source.updatePolicy(policy);
    expect(fetchImpl).toHaveBeenLastCalledWith(
      '/api/policies',
      expect.objectContaining({ method: 'PUT', body: JSON.stringify({ policy }) }),
    );
  });
});
