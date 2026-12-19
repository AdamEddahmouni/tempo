/**
 * Four ways to read one deal. The primary blocker decides which one leads;
 * all four stay one click away and are built only from structured fields.
 */
import { Clock, HelpCircle, Link2, Scale } from 'lucide-react';
import { useState, type KeyboardEvent } from 'react';
import type {
  BlockerCode,
  DealDetailResponse,
  Decision,
  Dependency,
  Event,
} from '../../api/contracts.gen';
import { CaveatNotes } from '../../components/Caveats';
import {
  EvidenceQuote,
  partiesOf,
  partyMarker,
  speaker,
  type Parties,
} from '../../components/EvidenceQuote';
import { StatusTag, type Tone } from '../../components/StatusTag';
import { day, dayTime, sentenceCase } from '../../lib/format';
import { blockerLabel } from '../../lib/labels';
import { termPositions } from '../../lib/positions';
import { TermGap } from './TermGap';

export type Lens = 'terms' | 'waiting' | 'questions' | 'dependencies';

const titles: Record<Lens, string> = {
  terms: 'Terms',
  waiting: 'Waiting',
  questions: 'Open questions',
  dependencies: 'Dependencies',
};

const lensIcons = {
  terms: Scale,
  waiting: Clock,
  questions: HelpCircle,
  dependencies: Link2,
};

const leadFor: Record<BlockerCode, Lens> = {
  terms_usage_rights: 'terms',
  terms_exclusivity: 'terms',
  terms_compensation: 'terms',
  budget_mismatch: 'terms',
  communication_silence: 'waiting',
  scheduling_deadline: 'waiting',
  missing_information: 'questions',
  contract_legal: 'dependencies',
  internal_approval: 'dependencies',
  payment_issue: 'dependencies',
  explicit_rejection: 'terms',
  conflicting_information: 'questions',
};

export function leadLens(decision: Decision | null): Lens {
  const diagnosis = decision?.diagnosis;
  // A healthy wait has no blocker to explain, only someone to wait for.
  if (diagnosis?.status === 'no_active_blocker') return 'waiting';
  if (!diagnosis || diagnosis.status === 'insufficient_evidence' || !diagnosis.primary_code) {
    return 'questions';
  }
  return leadFor[diagnosis.primary_code] ?? 'terms';
}

interface Props {
  detail: DealDetailResponse;
  events: Event[];
  decision: Decision | null;
}

export function Lenses({ detail, events, decision }: Props) {
  const [chosen, setChosen] = useState<Lens | null>(null);
  const lead = leadLens(decision);
  const active = chosen ?? lead;
  const lenses = Object.keys(titles) as Lens[];
  const code = decision?.diagnosis.primary_code;

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const next = lenses[(lenses.indexOf(active) + step + lenses.length) % lenses.length];
    setChosen(next);
    event.currentTarget.querySelector<HTMLButtonElement>(`#tab-${next}`)?.focus();
  };

  return (
    <section className="sheet p-5 sm:p-6" aria-label="Views of this deal">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="tablist"
          aria-label="View"
          onKeyDown={onKeyDown}
          className="pill-group"
        >
          {lenses.map((lens) => {
            const Icon = lensIcons[lens];
            return (
              <button
                key={lens}
                id={`tab-${lens}`}
                type="button"
                role="tab"
                aria-selected={lens === active}
                aria-controls="lens-panel"
                tabIndex={lens === active ? 0 : -1}
                onClick={() => setChosen(lens)}
                className="pill"
              >
                <Icon className="size-3.5" aria-hidden="true" />
                <span>{titles[lens]}</span>
              </button>
            );
          })}
        </div>
      </div>

      <p className="mt-2.5 text-meta text-muted">
        {active === lead
          ? code
            ? `Shown first because the primary blocker is ${blockerLabel(code).toLowerCase()}.`
            : decision?.diagnosis.status === 'no_active_blocker'
              ? 'Shown first because nothing is blocking this deal.'
              : 'Shown first because no blocker is established yet.'
          : `${titles[lead]} is the suggested view for this deal.`}
      </p>

      <div id="lens-panel" role="tabpanel" aria-labelledby={`tab-${active}`} className="mt-4">
        {active === 'terms' && <Terms detail={detail} events={events} />}
        {active === 'waiting' && <Waiting detail={detail} events={events} />}
        {active === 'questions' && <Questions detail={detail} decision={decision} />}
        {active === 'dependencies' && <Dependencies detail={detail} events={events} />}
      </div>
    </section>
  );
}

function Terms({ detail, events }: Omit<Props, 'decision'>) {
  const terms = termPositions({
    deal: detail.deal,
    creator: detail.creator,
    claims: detail.state.claims ?? [],
    events,
  });
  return <TermGap terms={terms} parties={partiesOf(detail)} events={events} dealId={detail.deal.id} />;
}

const who = (party: Event['actor'], parties: Parties) =>
  party === 'brand'
    ? parties.brandName
    : party === 'creator'
      ? parties.creatorName
      : party === 'manager'
        ? 'you'
        : 'the system';

function elapsed(from: string, to: string) {
  const hours = Math.floor((Date.parse(to) - Date.parse(from)) / 3_600_000);
  if (hours < 1) return 'under an hour';
  const days = Math.floor(hours / 24);
  const rest = hours % 24;
  const d = days ? `${days} ${days === 1 ? 'day' : 'days'}` : '';
  const h = rest ? `${rest} ${rest === 1 ? 'hour' : 'hours'}` : '';
  return [d, h].filter(Boolean).join(' ');
}

function Waiting({ detail, events }: Omit<Props, 'decision'>) {
  const parties = partiesOf(detail);
  const waiting = detail.state.waiting_on ?? [];
  // Measured to the newest event on record, so it does not depend on today's date.
  const newest = events.at(-1)?.occurred_at;
  const lastBy = (['brand', 'creator', 'manager'] as const)
    .map((actor) => ({ actor, event: events.filter((e) => e.actor === actor).at(-1) }))
    .filter((r) => r.event);

  return (
    <div className="space-y-4">
      {waiting.length === 0 && (
        <p className="rounded-lg border border-pass-border/60 bg-pass-bg/35 px-3.5 py-2.5 text-meta text-ink">
          Nobody is recorded as owing a reply.
        </p>
      )}
      {waiting.map((w) => (
        <div
          key={`${w.party}${w.reason}`}
          className="rounded-lg border border-line bg-sunk/75 p-4"
        >
          <h3 className="text-lead font-semibold text-ink">Waiting on {who(w.party, parties)}</h3>
          <p className="mt-1 text-body text-ink">{w.reason}.</p>
          <CaveatNotes text={w.reason} />
          {w.since && newest && (
            <p className="mt-2 text-meta text-muted tabular-nums">
              Since {dayTime(w.since)}: {elapsed(w.since, newest)} as of the latest event.
            </p>
          )}
        </div>
      ))}
      {lastBy.length > 0 && (
        <div className="overflow-x-auto">
          <table className="table">
            <caption className="sr-only">Last message from each side</caption>
            <thead>
              <tr>
                <th scope="col">Who</th>
                <th scope="col">Last heard</th>
              </tr>
            </thead>
            <tbody>
              {lastBy.map(({ actor, event }) => (
                <tr key={actor}>
                  <th scope="row">
                    <span className="inline-flex items-center gap-2">
                      {partyMarker(actor) && (
                        <span className={partyMarker(actor)!} aria-hidden="true" />
                      )}
                      {speaker(event, parties)}
                    </span>
                  </th>
                  <td className="tabular-nums">
                    <a className="link" href={`#/deals/${detail.deal.id}?event=${event!.id}`}>
                      {day(event!.occurred_at)}
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function Questions({ detail, decision }: Omit<Props, 'events'>) {
  const unknownClaims = (detail.state.claims ?? []).filter((c) => c.status === 'unknown');
  const questions = [
    ...new Set([
      ...(detail.state.unknowns ?? []),
      ...(decision?.diagnosis.unknowns ?? []),
      ...(decision?.explanation.unknowns ?? []),
    ]),
  ];
  if (!questions.length && !unknownClaims.length) {
    return <p className="text-meta text-muted">No open question is recorded for this deal.</p>;
  }
  return (
    <div>
      <h3 className="text-lead font-semibold">Not known yet</h3>
      <ul className="m-0 mt-3 list-none space-y-2.5 p-0">
        {questions.map((q) => (
          <li
            key={q}
            className="flex items-start gap-2.5 rounded-lg border border-line bg-sunk/65 px-3.5 py-2.5"
          >
            <StatusTag tone="unknown">Unknown</StatusTag>
            <span className="text-body text-ink">{q}</span>
          </li>
        ))}
        {unknownClaims.map((c) => (
          <li
            key={c.id}
            className="flex items-start gap-2.5 rounded-lg border border-line bg-sunk/65 px-3.5 py-2.5"
          >
            <StatusTag tone="unknown">Unknown</StatusTag>
            <span className="text-body text-ink">
              {sentenceCase(`${c.subject} ${c.predicate}`)}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

const dependencyTone: Record<NonNullable<Dependency['status']>, Tone> = {
  blocked: 'block',
  open: 'warn',
  in_progress: 'info',
  resolved: 'pass',
};

function Dependencies({ detail, events }: Omit<Props, 'decision'>) {
  const parties = partiesOf(detail);
  const dependencies = detail.state.dependencies ?? [];
  const commitments = detail.state.commitments ?? [];
  return (
    <div>
      {dependencies.length === 0 && (
        <p className="text-meta text-muted">Nothing else is recorded as waiting on anything.</p>
      )}
      <ul className="m-0 list-none space-y-3.5 p-0">
        {dependencies.map((d) => (
          <li
            key={d.id}
            className="rounded-lg border border-line border-l-4 border-l-accent-soft bg-sunk/65 p-3.5"
          >
            <p className="flex flex-wrap items-center gap-2">
              <StatusTag tone={dependencyTone[d.status ?? 'open']}>
                {sentenceCase(d.status ?? 'open')}
              </StatusTag>
              <span className="font-semibold text-ink">{d.summary}</span>
            </p>
            <p className="mt-1 text-meta text-muted tabular-nums">
              Owner: {who(d.owner, parties)}
              {d.due_at ? ` · Due ${dayTime(d.due_at)}` : ''}.
            </p>
            {d.evidence?.[0] && (
              <div className="mt-2.5">
                <EvidenceQuote
                  reference={d.evidence[0]}
                  events={events}
                  parties={parties}
                  dealId={detail.deal.id}
                />
              </div>
            )}
          </li>
        ))}
      </ul>
      {commitments.length > 0 && (
        <div className="mt-5 border-t border-line pt-4">
          <h3>Promised</h3>
          <ul className="m-0 mt-2.5 list-none space-y-2 p-0">
            {commitments.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center gap-2 text-body">
                <StatusTag tone={c.status === 'met' ? 'pass' : c.status === 'missed' ? 'block' : 'plain'}>
                  {sentenceCase(c.status ?? 'open')}
                </StatusTag>
                <span>{c.description}</span>
                <span className="text-meta text-muted">({who(c.party, parties)})</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
