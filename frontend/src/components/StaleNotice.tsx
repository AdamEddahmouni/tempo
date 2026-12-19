/** New information or policy changes arrived after what is on screen was written. It applies on request. */
import { RefreshCw, TriangleAlert } from 'lucide-react';
import { useState } from 'react';
import type { Event } from '../api/contracts.gen';
import type { DecisionView } from '../app/data';
import { useDesk } from '../app/store';
import { newerEvent } from '../lib/decision';
import { dayTime } from '../lib/format';

export const isStale = (
  view: DecisionView | undefined,
  events: Event[],
  serverStale = false,
) =>
  !!view?.shown &&
  (view.latest?.id !== view.shown.id || !!newerEvent(view.shown, events) || serverStale);

export function StaleNotice({
  dealId,
  view,
  events,
  serverStale = false,
}: {
  dealId: string;
  view: DecisionView;
  events: Event[];
  serverStale?: boolean;
}) {
  const { source, pin, refresh, announce } = useDesk();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const { shown, latest } = view;
  if (!shown || !isStale(view, events, serverStale)) return null;
  const hasUpdate = !!latest && latest.id !== shown.id;
  const newest = newerEvent(shown, events);
  const policyOrStateOnly = serverStale && !newest && !hasUpdate;

  const update = async () => {
    setBusy(true);
    setError(undefined);
    try {
      const next = hasUpdate ? latest : await source.runDecision(dealId);
      pin(dealId, next.id);
      refresh();
      announce('Showing the updated recommendation.');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'The recommendation could not be updated.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/80 p-4 text-ink">
      <div className="flex items-start gap-3">
        <TriangleAlert className="mt-0.5 size-5 shrink-0 text-warn" aria-hidden="true" />
        <div>
          <p className="font-semibold text-warn">
            {policyOrStateOnly
              ? 'Policies or deal state changed since this decision'
              : `New information arrived${newest ? ` on ${dayTime(newest.occurred_at)}` : ''}`}
          </p>
          <p className="mt-0.5 text-meta text-ink">
            {policyOrStateOnly
              ? 'The active policy rules or reconstructed facts changed after this recommendation was generated. Approval is off until you run it again.'
              : `The diagnosis and recommendation you are reading were written before it. Approval is off until you ${hasUpdate ? 'look at the update.' : 'run it again.'}`}
          </p>
          {error && (
            <p role="alert" className="mt-1.5 text-meta text-block">
              {error}
            </p>
          )}
        </div>
      </div>
      <button type="button" className="btn btn-primary shrink-0" onClick={update} disabled={busy}>
        <RefreshCw className={`size-4 ${busy ? 'animate-spin' : ''}`} aria-hidden="true" />
        {hasUpdate ? 'Show the updated recommendation' : 'Run the recommendation again'}
      </button>
    </div>
  );
}
