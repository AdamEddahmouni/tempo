/**
 * One answer to "is the recommendation on screen still current?", shared by the Deal page, the
 * Decision page, the viability panel, the intervention plan and the stale notice.
 *
 * Pure: it only reads what it is given. The server flag is passed in, never fetched here.
 */
import type { DealDetailResponse, Decision, Event } from '../api/contracts.gen';
import { newerEvent } from './decision';

export type StaleReason =
  /** The source knows a newer decision than the one on screen. */
  | 'newer_decision'
  /** The decision on screen is itself marked superseded. */
  | 'superseded'
  /** An event dated after the decision is on the record. */
  | 'new_event'
  /** The server reports that policies or the reconstructed state changed since this decision. */
  | 'server';

export interface Staleness {
  stale: boolean;
  reasons: StaleReason[];
  /** A newer recommendation was requested and has not replaced the one on screen yet. */
  refreshing: boolean;
  /** The server flag, counted only for the newest decision (it describes that one). */
  serverStale: boolean;
  /** The newest event dated after the decision, when there is one. */
  newestEvent?: Event;
}

export interface StalenessInput {
  shown: Decision | null | undefined;
  latest: Decision | null | undefined;
  events: readonly Event[];
  detail?: Pick<DealDetailResponse, 'latest_decision_id'> | null;
  /** `X-ADI-Decision-Stale` as last reported for this deal; only `true` counts. */
  serverFlag?: boolean;
  /** The decision id the user asked to see, if a refresh is pending. */
  pinnedId?: string;
}

export function staleness({
  shown,
  latest,
  events,
  detail,
  serverFlag,
  pinnedId,
}: StalenessInput): Staleness {
  if (!shown) return { stale: false, reasons: [], refreshing: false, serverStale: false };
  const reasons: StaleReason[] = [];
  // The decision view's `latest` is the authoritative recency signal. A deal detail can lag behind
  // it (fetched before a re-run), so its `latest_decision_id` only counts when no `latest` is known.
  const newerKnown =
    latest != null
      ? latest.id !== shown.id
      : detail?.latest_decision_id != null && detail.latest_decision_id !== shown.id;
  if (newerKnown) reasons.push('newer_decision');
  if (shown.status === 'superseded') reasons.push('superseded');
  const newestEvent = newerEvent(shown, [...events]);
  if (newestEvent) reasons.push('new_event');
  const serverStale = serverFlag === true && !newerKnown;
  if (serverStale) reasons.push('server');
  return {
    stale: reasons.length > 0,
    reasons,
    refreshing: Boolean(pinnedId && pinnedId !== shown.id),
    serverStale,
    newestEvent,
  };
}

/** Plain-language reasons for a notice; no internal ids. */
export const staleReasonText: Record<StaleReason, string> = {
  newer_decision: 'A newer recommendation exists for this deal.',
  superseded: 'This recommendation was superseded.',
  new_event: 'New information arrived after this recommendation was made.',
  server: 'Active policies or the reconstructed deal facts changed after this recommendation was made.',
};
