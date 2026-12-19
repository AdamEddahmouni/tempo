/** Someone's own words, set in editorial serif, linked to where they said them. */
import { ArrowUpRight } from 'lucide-react';
import type { DealDetailResponse, Event, EvidenceRef } from '../api/contracts.gen';
import { paths } from '../app/router';
import { quoteIsVerified } from '../lib/evidence';
import { day } from '../lib/format';
import { StatusTag } from './StatusTag';

export interface Parties {
  creatorName: string;
  brandName: string;
  contactName?: string;
}

export const partiesOf = (detail: DealDetailResponse): Parties => ({
  creatorName: detail.creator.name,
  brandName: detail.brand.name,
  contactName: detail.brand.contacts?.[0]?.name,
});

export function speaker(event: Event | undefined, parties: Parties): string {
  switch (event?.actor) {
    case 'brand':
      return parties.contactName ? `${parties.contactName}, ${parties.brandName}` : parties.brandName;
    case 'creator':
      return parties.creatorName;
    case 'manager':
      return 'You';
    case 'system':
      return 'System';
    default:
      return 'Unknown sender';
  }
}

export const partyMarker = (actor: Event['actor']) =>
  actor === 'brand' ? 'marker-inline marker-brand' : actor === 'creator' ? 'marker-inline marker-creator' : null;

const partyRail = (actor: Event['actor'] | undefined) => {
  if (actor === 'brand') return 'border-l-brand';
  if (actor === 'creator') return 'border-l-creator';
  return 'border-l-line-strong';
};

interface Props {
  dealId: string;
  reference: EvidenceRef;
  events: Event[];
  parties: Parties;
  fromDecision?: boolean;
  /** Says when a quote argues against the statement it sits under. */
  showStance?: boolean;
}

export function EvidenceQuote({ dealId, reference, events, parties, fromDecision, showStance }: Props) {
  const event = events.find((e) => e.id === reference.event_id);
  const marker = partyMarker(event?.actor);
  const href = paths.deal(dealId, { event: reference.event_id, fromDecision });
  // Following the same link twice changes no URL, so move focus to the event by hand.
  const refocus = () => {
    if (window.location.hash === href) {
      document.getElementById(`event-${reference.event_id}`)?.focus();
    }
  };
  return (
    <figure className={`m-0 rounded-r-lg border-l-2 bg-sunk/65 py-2 pr-3 pl-3.5 ${partyRail(event?.actor)}`}>
      <blockquote className="m-0">
        <a
          className="said group inline text-ink underline decoration-line-strong/80 underline-offset-4 transition-colors hover:text-white hover:decoration-accent-soft"
          href={href}
          onClick={refocus}
        >
          “{reference.quote}”
          <ArrowUpRight
            className="ml-1 inline-block size-3.5 align-baseline text-accent-soft opacity-70 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:opacity-100"
            aria-hidden="true"
          />
        </a>
      </blockquote>
      <figcaption className="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-meta text-muted">
        <span className="inline-flex items-center gap-2">
          {marker && <span className={marker} aria-hidden="true" />}
          <span>
            {speaker(event, parties)}
            {event ? ` · ${day(event.occurred_at)}` : ''}
          </span>
        </span>
        {showStance && reference.supports === false && <StatusTag tone="warn">Argues against</StatusTag>}
        {!quoteIsVerified(reference, events) && (
          <StatusTag tone="warn">Quote not found in source</StatusTag>
        )}
      </figcaption>
    </figure>
  );
}
