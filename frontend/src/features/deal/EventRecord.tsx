/** The source communication timeline in chronological order, with every quoted phrase marked. */
import { useEffect } from 'react';
import type { Event, EvidenceRef } from '../../api/contracts.gen';
import { partyMarker, speaker, type Parties } from '../../components/EvidenceQuote';
import { markQuotes } from '../../lib/evidence';
import { dayTime } from '../../lib/format';

const kinds: Record<Event['kind'], string> = {
  email_inbound: 'Email received',
  email_outbound: 'Email sent',
  call_note: 'Call note',
  contract_update: 'Contract update',
  payment_update: 'Payment update',
  internal_note: 'Note',
  system: 'System',
};

const actorAccent = (actor: Event['actor']) => {
  if (actor === 'brand') return 'border-l-brand';
  if (actor === 'creator') return 'border-l-creator';
  if (actor === 'manager') return 'border-l-accent-soft';
  return 'border-l-line-strong';
};

export const eventDomId = (id: string) => `event-${id}`;

interface Props {
  events: Event[];
  quotes: EvidenceRef[];
  parties: Parties;
  highlight?: string;
}

export function EventRecord({ events, quotes, parties, highlight }: Props) {
  useEffect(() => {
    if (!highlight) return;
    const element = document.getElementById(eventDomId(highlight));
    element?.scrollIntoView({ block: 'center' });
    element?.focus({ preventScroll: true });
  }, [highlight, events.length]);

  return (
    <section aria-labelledby="record-title" className="sheet p-5 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <p className="eyebrow">Communication timeline</p>
          <h2 id="record-title" className="mt-0.5">
            What was said
          </h2>
        </div>
        <span className="text-meta text-muted tabular-nums">
          {events.length} {events.length === 1 ? 'event' : 'events'}
        </span>
      </div>

      <ol className="m-0 mt-4 list-none space-y-3 p-0">
        {events.map((event) => {
          const marker = partyMarker(event.actor);
          const said = event.kind !== 'system';
          const eventQuotes = quotes.filter((q) => q.event_id === event.id);
          const parts = markQuotes(
            event.raw_text,
            eventQuotes.map((q) => q.quote),
          );
          const isHighlighted = highlight === event.id;
          return (
            <li
              key={event.id}
              id={eventDomId(event.id)}
              tabIndex={-1}
              className={`scroll-mt-24 rounded-lg border border-line border-l-[3px] bg-sunk/65 p-3.5 transition-colors ${actorAccent(event.actor)} ${
                isHighlighted
                  ? 'border-accent-soft bg-accent-bg/45 ring-2 ring-accent-soft/60'
                  : ''
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-meta">
                <span className="inline-flex items-center gap-2 font-semibold text-ink">
                  {marker && <span className={marker} aria-hidden="true" />}
                  <span>{speaker(event, parties)}</span>
                </span>
                <span className="inline-flex items-center gap-2 text-micro text-muted tabular-nums">
                  <span className="rounded border border-line bg-surface px-1.5 py-0.5 text-muted">
                    {kinds[event.kind]}
                  </span>
                  <time dateTime={event.occurred_at}>{dayTime(event.occurred_at)}</time>
                </span>
              </div>
              <p className={said ? 'said mt-2 whitespace-pre-line' : 'mt-2 text-meta text-muted'}>
                {parts.map((part, i) =>
                  part.marked ? (
                    <mark key={i}>{part.text}</mark>
                  ) : (
                    <span key={i}>{part.text}</span>
                  ),
                )}
              </p>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
