/**
 * In-memory stand-in for the API, built from the shared W0 fixtures (imported, not
 * copied) plus clearly separated illustrative data for the scripted demo.
 */
import dealBundle from '@contracts/fixtures/deal_usage_rights_stall.json';
import dealStateJson from '@contracts/fixtures/deal_state_usage_rights.json';
import decisionJson from '@contracts/fixtures/decision_usage_rights.json';
import feedbackJson from '@contracts/fixtures/feedback_usage_rights.json';
import queueJson from '@contracts/fixtures/operations_queue_response.json';
import preferenceV2Json from '@contracts/fixtures/preference_snapshot_v2.json';
import * as demo from '../fixtures/illustrative';
import sharedDiffJson from '@contracts/fixtures/decision_diff_example.json';
import { fixtureCaveats, fixtureDataNotes, illustrativeDrafts } from '../fixtures/notes';
import { isBlocked } from '../lib/decision';
import { rankingChanges, rerank } from '../lib/ranking';
import type {
  DecisionDiff,
  DealBundle,
  DealState,
  Decision,
  DecisionFeedback,
  DecisionStatus,
  Event,
  FeedbackVerdict,
  OperationsQueueResponse,
  PreferenceSnapshot,
} from './contracts.gen';
import { SourceError, type DataSource, type Provenance } from './source';

export type SimulatedState = 'error' | 'empty' | 'slow';

export interface FixtureOptions {
  delayMs?: number;
  simulate?: SimulatedState;
}

const bundle = dealBundle as unknown as DealBundle;
const baseState = dealStateJson as unknown as DealState;
const baseDecision = decisionJson as unknown as Decision;
const baseQueue = queueJson as unknown as OperationsQueueResponse;
const sampleFeedback = feedbackJson as unknown as DecisionFeedback;
const learnedSnapshot = preferenceV2Json as unknown as PreferenceSnapshot;
const sharedDiff = sharedDiffJson as unknown as DecisionDiff;

const initialPreferences = (): PreferenceSnapshot => ({
  version: baseDecision.ranking.weights_version,
  weights: baseDecision.ranking.weights,
  updates: [],
  updated_at: baseDecision.created_at,
});

const verdictStatus: Record<FeedbackVerdict, DecisionStatus> = {
  approve: 'approved',
  reject: 'rejected',
  edit: 'edited',
};

export function createFixtureSource(options: FixtureOptions = {}): DataSource {
  const { delayMs = 0, simulate } = options;
  let replied = false;
  let preferences = initialPreferences();
  let feedbackCount = 0;
  let failing = simulate === 'error';
  const decisions = new Map<string, { decision: Decision; provenance: Provenance }>();
  let latestId = '';

  const store = (decision: Decision, provenance: Provenance) => {
    decisions.set(decision.id, { decision, provenance });
    latestId = decision.id;
  };

  const reset = () => {
    replied = false;
    preferences = initialPreferences();
    feedbackCount = 0;
    decisions.clear();
    store(baseDecision, 'contract-fixture');
  };
  reset();

  async function settle<T>(value: () => T): Promise<T> {
    const wait = simulate === 'slow' ? 2500 : delayMs;
    if (wait) await new Promise((resolve) => setTimeout(resolve, wait));
    if (failing) {
      // Requests that fail together stay failed together: React asks twice in development, and
      // counting calls would let the second one succeed. A later retry goes through.
      setTimeout(() => (failing = false), 0);
      throw new SourceError('simulated_failure', 'Simulated failure, requested with ?demoState=error.');
    }
    return structuredClone(value());
  }

  const requireDeal = (dealId: string) => {
    if (dealId === bundle.deal.id) return;
    if (baseQueue.deals.some((d) => d.id === dealId)) {
      throw new SourceError(
        'not_in_fixtures',
        'The fixture set has a queue summary for this deal, but no record or decision.',
      );
    }
    throw new SourceError('not_found', 'No deal with that id.');
  };

  const events = (): Event[] => (replied ? [...bundle.events!, demo.scriptedEvent] : bundle.events!);
  const state = () => (replied ? demo.stateAfterReply(baseState) : baseState);

  const find = (decisionId: string) => {
    const entry = decisions.get(decisionId);
    if (!entry) throw new SourceError('not_found', 'No decision with that id.');
    return entry;
  };

  /** Never earlier than the newest event, so a fresh decision is not born stale. */
  const now = () => {
    const newest = Math.max(...events().map((e) => Date.parse(e.occurred_at)));
    return new Date(Math.max(Date.now(), newest + 60_000)).toISOString();
  };

  return {
    kind: 'fixtures',
    demo: {
      dealId: bundle.deal.id,
      scriptedEvent: demo.scriptedRequest,
      sampleFeedback: {
        decisionId: sampleFeedback.decision_id,
        request: {
          verdict: sampleFeedback.verdict,
          reason_code: sampleFeedback.reason_code,
          note: sampleFeedback.note,
        },
        candidateId: String(sampleFeedback.context?.candidate_id),
      },
      caveats: fixtureCaveats,
      dataNotes: fixtureDataNotes,
      reset,
    },

    getQueue: () =>
      settle(() => ({
        ...baseQueue,
        deals:
          simulate === 'empty'
            ? []
            : baseQueue.deals
                .map((d) => (replied && d.id === bundle.deal.id ? demo.queueRowAfterReply(d) : d))
                .sort((a, b) => b.urgency - a.urgency),
      })),

    getDeal: (dealId) =>
      settle(() => {
        requireDeal(dealId);
        return {
          deal: replied ? demo.dealAfterReply(bundle.deal) : bundle.deal,
          creator: bundle.creator,
          brand: bundle.brand,
          state: state(),
          latest_decision_id: latestId,
        };
      }),

    getTimeline: (dealId) =>
      settle(() => {
        requireDeal(dealId);
        return { deal_id: dealId, events: events(), claims: state().claims ?? [] };
      }),

    getLatestDecision: (dealId) =>
      settle(() => {
        requireDeal(dealId);
        return find(latestId).decision;
      }),

    getDecision: (decisionId) => settle(() => find(decisionId).decision),

    runDecision: (dealId) =>
      settle(() => {
        requireDeal(dealId);
        return find(latestId).decision;
      }),

    createEvent: (dealId, request) =>
      settle(() => {
        requireDeal(dealId);
        if (request.raw_text !== demo.scriptedRequest.raw_text) {
          throw new SourceError('unsupported', 'Fixtures can only replay the scripted brand reply.');
        }
        const previous = find(latestId).decision;
        if (!replied) {
          replied = true;
          store(demo.decisionAfterReply(preferences.weights, preferences.version), 'illustrative');
        }
        const next = find(latestId).decision;
        return {
          event: demo.scriptedEvent,
          state: state(),
          diff: {
            deal_id: dealId,
            previous_decision_id: previous.id,
            new_decision_id: next.id,
            change_kind: 'factual' as const,
            fact_changes: demo.factChanges,
            blocker_changes: demo.blockerChanges,
            ranking_changes: rankingChanges(previous.ranking, next.ranking),
            summary: demo.diffSummary,
          },
        };
      }),

    submitFeedback: (decisionId, request, candidateId) =>
      settle(() => {
        const { decision, provenance } = find(decisionId);
        if (decisionId !== latestId) {
          throw new SourceError('stale', 'A newer decision exists. Review it before giving feedback.');
        }
        if ((decision.status ?? 'proposed') !== 'proposed') {
          throw new SourceError('closed', 'This decision has already been recorded.');
        }
        if (!decision.candidates.some((c) => c.id === candidateId)) {
          throw new SourceError('not_found', 'That option is not part of this decision.');
        }
        if (request.verdict === 'approve') {
          if (isBlocked(decision, candidateId)) {
            throw new SourceError('blocked', 'This action fails a hard policy and cannot be approved.');
          }
          if (candidateId !== decision.ranking.recommended_candidate_id) {
            throw new SourceError('not_recommended', 'Only the recommendation can be approved as is.');
          }
        }
        if (request.verdict === 'edit') {
          if (!request.edited_action) {
            throw new SourceError('invalid', 'An edit needs the edited action.');
          }
          if (isBlocked(decision, request.edited_action.id)) {
            throw new SourceError('blocked', 'The chosen action fails a hard policy.');
          }
        }

        feedbackCount += 1;
        const feedback: DecisionFeedback = {
          id: `fb_demo_${feedbackCount}`,
          decision_id: decisionId,
          verdict: request.verdict,
          reason_code: request.reason_code,
          note: request.note ?? null,
          edited_action: request.edited_action ?? null,
          created_at: now(),
          context: { candidate_id: candidateId },
        };

        // The shared fixtures hold exactly one learned update; no other weights are invented.
        const isSampleCase =
          preferences.version !== learnedSnapshot.version &&
          decisionId === sampleFeedback.decision_id &&
          request.verdict === sampleFeedback.verdict &&
          request.reason_code === sampleFeedback.reason_code &&
          candidateId === sampleFeedback.context?.candidate_id;

        let next: Decision | null = null;
        let diff: DecisionDiff | null = null;
        // Turning down a lower-ranked option leaves the recommendation open.
        const aboutAlternative =
          request.verdict === 'reject' && candidateId !== decision.ranking.recommended_candidate_id;
        if (!aboutAlternative) {
          decisions.set(decisionId, {
            provenance,
            decision: { ...decision, status: verdictStatus[request.verdict] },
          });
        }
        if (isSampleCase) {
          preferences = learnedSnapshot;
          const ranking = rerank(decision.ranking, learnedSnapshot.weights, learnedSnapshot.version);
          next = {
            ...decision,
            id: `${decision.id}_${learnedSnapshot.version}`,
            created_at: now(),
            status: 'proposed',
            weights_version: learnedSnapshot.version,
            ranking,
            explanation: {
              ...decision.explanation,
              // The summary and triggers argued for the old order, and nothing here recomputes them.
              summary: sharedDiff.summary,
              rejected_actions: decision.explanation.rejected_actions?.filter(
                (r) => r.candidate_id !== ranking.recommended_candidate_id,
              ),
              what_would_change: [],
            },
          };
          diff = {
            ...sharedDiff,
            previous_decision_id: decision.id,
            new_decision_id: next.id,
            ranking_changes: rankingChanges(decision.ranking, ranking),
          };
          store(next, 'recomputed');
        }
        return { feedback, preferences, next_decision: next, diff };
      }),

    getPreferences: () => settle(() => ({ snapshot: preferences })),
    getEvalSummary: () => settle(() => ({ report: null })),

    // Policies are enforced by the running engine; the fixture set has no engine.
    getPolicies: async () => {
      throw new SourceError('unsupported', 'Policy management needs the live API.');
    },
    getEffectivePolicies: async () => {
      throw new SourceError('unsupported', 'Policy management needs the live API.');
    },
    updatePolicy: async () => {
      throw new SourceError('unsupported', 'Policy management needs the live API.');
    },

    notesFor: (decision) => ({
      provenance: decisions.get(decision.id)?.provenance ?? 'contract-fixture',
      illustrativeDrafts,
    }),
  };
}
