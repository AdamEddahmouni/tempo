/**
 * Tempo's signature view: both sides of each open commercial term on one calibrated axis,
 * with the gap drawn clearly. Brand is a violet square, creator an ice-cyan circle.
 */
import { ChevronDown } from 'lucide-react';
import type { Event } from '../../api/contracts.gen';
import { EvidenceQuote, type Parties } from '../../components/EvidenceQuote';
import { StatusTag, type Tone } from '../../components/StatusTag';
import { money } from '../../lib/format';
import type { Position, Term, TermStatus } from '../../lib/positions';

const tones: Record<TermStatus, Tone> = {
  apart: 'block',
  within: 'pass',
  needs_answer: 'inferred',
  unknown: 'unknown',
};

const bands: Record<TermStatus, string> = {
  apart: 'band-apart',
  within: 'band-within',
  needs_answer: 'band-open',
  unknown: 'band-open',
};

interface Props {
  terms: Term[];
  parties: Parties;
  events: Event[];
  dealId: string;
  /** The preview on Operations shows the graphic without quotes. */
  compact?: boolean;
}

export function TermGap({ terms, parties, events, dealId, compact }: Props) {
  if (!terms.length) {
    return (
      <p className="text-meta text-muted">
        No usage, exclusivity or fee terms are recorded for this deal.
      </p>
    );
  }
  return (
    <div>
      <p className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-meta">
        <span className="inline-flex items-center gap-2 font-semibold text-brand">
          <span className="marker-inline marker-brand" aria-hidden="true" />
          <span>{parties.brandName}</span>
        </span>
        <span className="inline-flex items-center gap-2 font-semibold text-creator-text">
          <span className="marker-inline marker-creator" aria-hidden="true" />
          <span>{parties.creatorName}</span>
        </span>
      </p>
      <ul className="m-0 mt-3 list-none divide-y divide-line p-0">
        {terms.map((term) => (
          <li key={term.id} className="py-4 first:pt-3 last:pb-0">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-body font-semibold text-ink">{term.name}</h3>
              <StatusTag tone={tones[term.status]}>{term.statusLabel}</StatusTag>
            </div>
            <div role="img" aria-label={term.summary} className="mt-1">
              {term.kind === 'scale' && term.domain ? (
                <Scale term={term} />
              ) : (
                <Choice term={term} />
              )}
            </div>
            {term.scope && <p className="mt-2 text-meta text-muted">{term.scope}</p>}
            {!compact && (
              <Sources term={term} parties={parties} events={events} dealId={dealId} />
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Scale({ term }: { term: Term }) {
  const [min, max] = term.domain!;
  const span = max - min || 1;
  const at = (value: number) => Math.min(100, Math.max(0, ((value - min) / span) * 100));
  const format = (value: number) => (term.unit === 'cents' ? money(value) : `${value} days`);
  const brand = term.brand.value;
  const creator = term.creator.value;
  const both = brand !== null && creator !== null;
  const align = (x: number) => (x > 74 ? 'axis-label-end' : x < 26 ? 'axis-label-start' : '');

  return (
    <div className="axis mx-2">
      <span className="axis-line" />
      {both && brand !== creator && (
        <span
          className={`band ${bands[term.status]}`}
          style={{
            left: `${Math.min(at(brand), at(creator))}%`,
            width: `${Math.abs(at(brand) - at(creator))}%`,
          }}
        />
      )}
      {brand === null ? (
        <span className="axis-label axis-label-brand axis-label-start" style={{ left: 0 }}>
          {term.brand.label}
        </span>
      ) : (
        <>
          <span className="marker marker-brand" style={{ left: `${at(brand)}%` }} />
          <span
            className={`axis-label axis-label-brand ${align(at(brand))}`}
            style={{ left: `${at(brand)}%` }}
          >
            {term.brand.label}
          </span>
        </>
      )}
      {creator === null ? (
        <span className="axis-label axis-label-creator axis-label-start" style={{ left: 0 }}>
          {term.creator.label}
        </span>
      ) : (
        <>
          <span className="marker marker-creator" style={{ left: `${at(creator)}%` }} />
          <span
            className={`axis-label axis-label-creator ${align(at(creator))}`}
            style={{ left: `${at(creator)}%` }}
          >
            {term.creator.label}
          </span>
        </>
      )}
      <span className="sr-only">
        Scale from {format(min)} to {format(max)}
      </span>
    </div>
  );
}

/** Yes-or-no terms have no scale: two labelled positions and the relation between them. */
function Choice({ term }: { term: Term }) {
  const side = (position: Position) => (
    <span
      className={`flex min-w-0 items-center gap-2 text-meta font-semibold ${
        position.party === 'brand'
          ? 'text-brand'
          : 'text-creator-text sm:flex-row-reverse sm:text-right'
      }`}
    >
      <span
        aria-hidden="true"
        className={
          position.basis === 'unknown'
            ? `size-3 shrink-0 border border-dashed border-line-strong ${position.party === 'creator' ? 'rounded-full' : 'rounded-[2px]'}`
            : `marker-inline ${position.party === 'brand' ? 'marker-brand' : 'marker-creator'}`
        }
      />
      <span>{position.label}</span>
    </span>
  );
  return (
    <div className="grid items-center gap-2.5 py-3 sm:grid-cols-[minmax(0,1fr)_minmax(2rem,6rem)_minmax(0,1fr)] sm:gap-3 sm:py-4">
      {side(term.brand)}
      <span className={`h-3 rounded ${bands[term.status]}`} />
      <div className="flex sm:justify-end">{side(term.creator)}</div>
    </div>
  );
}

function Sources({
  term,
  parties,
  events,
  dealId,
}: { term: Term } & Omit<Props, 'terms' | 'compact'>) {
  const column = (position: Position) => {
    const ref = position.evidence.at(-1);
    if (ref) {
      return <EvidenceQuote dealId={dealId} reference={ref} events={events} parties={parties} />;
    }
    return (
      <p className="rounded-lg border border-dashed border-line bg-sunk/50 px-3 py-2 text-meta text-muted">
        {position.basis === 'profile' ? 'From the creator profile.' : 'Nothing on record.'}
      </p>
    );
  };
  return (
    <details className="group mt-1">
      <summary className="link inline-flex cursor-pointer list-none items-center gap-1 text-meta">
        <ChevronDown
          className="size-3.5 transition-transform group-open:rotate-180"
          aria-hidden="true"
        />
        <span className="group-open:hidden">Show the words behind it</span>
        <span className="hidden group-open:inline">Hide the words</span>
      </summary>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        {column(term.brand)}
        {column(term.creator)}
      </div>
    </details>
  );
}
