/**
 * The context both rescue panels (viability, intervention plan) need, built once per page from
 * the same deal bundle, the same decision view and the same staleness answer.
 */
import type { DealDetailResponse, Decision, Event } from '../api/contracts.gen';
import { staleness, type Staleness } from '../lib/staleness';
import type { DecisionView } from './data';
import type { DataSource } from '../api/source';

export type RescueProvenance = 'live' | 'contract-fixture' | 'illustrative' | 'recomputed';

export interface RescueContext {
  detail: DealDetailResponse;
  decision: Decision;
  events: Event[];
  stale: boolean;
  provenance: RescueProvenance;
}

export interface RescueState extends Staleness {
  /** Null until there is a decision on screen. */
  context: RescueContext | null;
}

/** Not a hook: pages call it after their loading guards, with values they already hold. */
export function rescueState(
  desk: { source: Pick<DataSource, 'isDealDecisionStale' | 'notesFor'>; pins: Record<string, string> },
  dealId: string,
  detail: DealDetailResponse,
  events: Event[],
  view: DecisionView,
): RescueState {
  const { source, pins } = desk;
  const result = staleness({
    shown: view.shown,
    latest: view.latest,
    events,
    detail,
    serverFlag: source.isDealDecisionStale?.(dealId),
    pinnedId: pins[dealId],
  });
  const context = view.shown
    ? {
        detail,
        decision: view.shown,
        events,
        stale: result.stale,
        provenance: source.notesFor(view.shown).provenance,
      }
    : null;
  return { ...result, context };
}
