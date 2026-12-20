/**
 * One concise commercial read for the deal workspace.
 *
 * The manager should see, in under ten seconds: what the brand offers, what
 * the package needs, and the gap. Everything else (sources, assumptions,
 * missing information) stays one disclosure away.
 */
import { AlertTriangle, ChevronDown, Scale, ShieldQuestion } from 'lucide-react';
import type { DealDetailResponse, Decision, Event } from '../../api/contracts.gen';
import { EvidenceQuote, partiesOf } from '../../components/EvidenceQuote';
import { StatusTag, type Tone } from '../../components/StatusTag';
import type {
  MoneyFact,
  ViabilityAssessment,
  ViabilityProvenance,
  ViabilityStatus,
} from './types';
import { deriveViability } from './deriveViability';

export interface ViabilityPanelProps {
  detail: DealDetailResponse;
  /** Optional: the figures come from `detail`; the decision only informs staleness. */
  decision?: Decision | null;
  events: readonly Event[];
  stale: boolean;
  provenance: ViabilityProvenance;
}

const statusTone: Record<ViabilityStatus, Tone> = {
  shortfall: 'block',
  'meets-minimum': 'info',
  surplus: 'info',
  unknown: 'unknown',
};

const statusWord: Record<ViabilityStatus, string> = {
  shortfall: 'Shortfall',
  'meets-minimum': 'At minimum - not consent',
  surplus: 'Above minimum - not consent',
  unknown: 'Not established',
};

const provenanceWord: Record<ViabilityProvenance, string> = {
  live: 'Live data',
  'contract-fixture': 'Contract fixture',
  illustrative: 'Illustrative',
  recomputed: 'Recomputed',
};

const money = (cents: number, currency: string) => {
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency,
      maximumFractionDigits: cents % 100 === 0 ? 0 : 2,
    }).format(cents / 100);
  } catch {
    return `${currency} ${(cents / 100).toFixed(2)}`;
  }
};

const gapText = (assessment: ViabilityAssessment): { label: string; value: string; tone: string } => {
  if (assessment.shortfallCents !== null) {
    return {
      label: 'Shortfall',
      value: money(assessment.shortfallCents, assessment.currency),
      tone: 'text-block',
    };
  }
  if (assessment.surplusCents !== null) {
    return {
      label: 'Surplus',
      value: money(assessment.surplusCents, assessment.currency),
      tone: 'text-info',
    };
  }
  if (assessment.status === 'meets-minimum') {
    return { label: 'Gap', value: 'At the minimum', tone: 'text-info' };
  }
  return { label: 'Gap', value: 'Unknown', tone: 'text-muted' };
};

export function ViabilityPanel({
  detail,
  decision,
  events,
  stale,
  provenance,
}: ViabilityPanelProps) {
  const assessment = deriveViability({
    detail,
    decision,
    events,
    stale,
    provenance,
  });
  const parties = partiesOf(detail);
  const eventList = [...events];
  const gap = gapText(assessment);

  return (
    <section className="sheet view-enter p-5 sm:p-6" aria-labelledby="viability-heading">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="eyebrow flex items-center gap-1.5">
            <Scale className="size-3.5" aria-hidden="true" />
            <span>Commercial</span>
          </p>
          <h2 id="viability-heading" className="mt-1">
            Viability
          </h2>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusTag tone="plain">{provenanceWord[assessment.provenance]}</StatusTag>
          <StatusTag tone={statusTone[assessment.status]}>{statusWord[assessment.status]}</StatusTag>
        </div>
      </div>

      {(stale || assessment.stale) && (
        <div
          role="status"
          className="mt-4 flex items-start gap-2.5 rounded-lg border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/70 px-3.5 py-2.5"
        >
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warn" aria-hidden="true" />
          <div className="min-w-0">
            <p className="text-meta font-semibold text-warn">Recommendation out of date</p>
            <p className="mt-0.5 break-words text-meta text-ink">
              These figures come from the current record.{' '}
              {assessment.staleReasons.join(' ') || 'Newer information exists.'} Re-run the
              recommendation before acting on it.
            </p>
          </div>
        </div>
      )}

      <p className="mt-4 max-w-[68ch] text-lead text-ink">{assessment.headline}</p>

      <dl className="mt-4 grid gap-2.5 sm:grid-cols-3">
        <Figure
          label="Brand offer"
          value={assessment.brandOffer ? money(assessment.brandOffer.cents, assessment.currency) : 'Unknown'}
          tone={assessment.brandOffer ? 'text-brand' : 'text-muted'}
          note={assessment.brandOffer?.caveat}
        />
        <Figure
          label={assessment.packageMinimumIsDerived ? 'Minimum (computed)' : 'Minimum (stated)'}
          value={
            assessment.packageMinimum
              ? money(assessment.packageMinimum.cents, assessment.currency)
              : 'Unknown'
          }
          tone={assessment.packageMinimum ? 'text-ink' : 'text-muted'}
          note={assessment.packageMinimum?.caveat}
        />
        <Figure label={gap.label} value={gap.value} tone={gap.tone} />
      </dl>

      <dl className="mt-3 grid gap-2.5 sm:grid-cols-3">
        <Figure
          label="Creator base rate"
          value={
            assessment.creatorBaseRate
              ? money(assessment.creatorBaseRate.cents, assessment.currency)
              : 'Unknown'
          }
          tone="text-creator-text"
          note={assessment.creatorBaseRate?.caveat}
        />
        <Figure
          label="Rights compensation"
          value={
            assessment.applicableRightsTotal !== null
              ? money(assessment.applicableRightsTotal, assessment.currency)
              : 'Not summed'
          }
          tone="text-ink"
          note={
            assessment.rights.length === 0
              ? assessment.applicableRightsTotal === 0
                ? 'No rights line is recorded.'
                : undefined
              : assessment.rights[0].options.length === 1
                ? assessment.rights[0].options[0].caveat
                : 'Alternatives are listed separately; they are never added.'
          }
        />
        <Figure
          label="Manager target"
          value={
            assessment.managerTarget
              ? money(assessment.managerTarget.cents, assessment.currency)
              : 'None'
          }
          tone="text-muted"
          note={assessment.managerTarget?.caveat ?? 'Not a creator floor.'}
        />
      </dl>

      <Exclusivity assessment={assessment} />

      {(assessment.missing.length > 0 ||
        assessment.assumptions.length > 0 ||
        assessment.sources.length > 0) && (
        <details className="group mt-4 border-t border-line pt-3">
          <summary className="link inline-flex cursor-pointer list-none items-center gap-1 text-meta">
            <ChevronDown
              className="size-3.5 transition-transform group-open:rotate-180"
              aria-hidden="true"
            />
            <span className="group-open:hidden">Sources, assumptions and gaps</span>
            <span className="hidden group-open:inline">Hide the working</span>
          </summary>

          <div className="mt-4 space-y-5">
            {assessment.missing.length > 0 && (
              <section aria-labelledby="viability-missing">
                <h3 id="viability-missing" className="eyebrow">
                  Missing or unresolved
                </h3>
                <ul className="m-0 mt-2 list-none space-y-1.5 p-0">
                  {assessment.missing.map((item) => (
                    <li
                      key={`${item.code}:${item.message}`}
                      className="flex items-start gap-2 break-words rounded-lg border border-line bg-sunk/65 px-3 py-2 text-meta text-ink"
                    >
                      <StatusTag tone="unknown">Unknown</StatusTag>
                      <span>{item.message}</span>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {assessment.rights.map((group) => (
              <section key={group.id} aria-labelledby={`rights-${group.id}`}>
                <h3 id={`rights-${group.id}`} className="eyebrow">
                  {group.label}
                </h3>
                <p className="mt-1 text-micro text-subtle">{group.reason}</p>
                <ul className="m-0 mt-2 list-none space-y-1.5 p-0">
                  {group.options.map((option) => (
                    <li
                      key={option.id}
                      className="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-sunk/65 px-3 py-2 text-meta"
                    >
                      <span className="font-semibold text-ink tabular-nums">
                        {option.cents !== null
                          ? money(option.cents, assessment.currency)
                          : 'Price not stated'}
                      </span>
                      <span className="text-muted">{option.label}</span>
                      {option.termDays !== null && (
                        <span className="text-muted tabular-nums">{option.termDays} days</span>
                      )}
                      <StatusTag
                        tone={
                          option.applicable === 'yes'
                            ? 'info'
                            : option.applicable === 'no'
                              ? 'plain'
                              : 'unknown'
                        }
                      >
                        {option.applicable === 'yes'
                          ? 'Covers the request'
                          : option.applicable === 'no'
                            ? 'Other term'
                            : 'Coverage unclear'}
                      </StatusTag>
                    </li>
                  ))}
                </ul>
              </section>
            ))}

            {assessment.assumptions.length > 0 && (
              <section aria-labelledby="viability-assumptions">
                <h3 id="viability-assumptions" className="eyebrow">
                  Assumptions
                </h3>
                <ul className="m-0 mt-2 list-none space-y-1.5 p-0">
                  {assessment.assumptions.map((item) => (
                    <li key={`${item.code}:${item.message}`} className="break-words text-meta text-muted">
                      {item.message}
                    </li>
                  ))}
                </ul>
              </section>
            )}

            <section aria-labelledby="viability-sources">
              <h3 id="viability-sources" className="eyebrow">
                Where each number comes from
              </h3>
              <div className="mt-2 space-y-3">
                {[
                  assessment.brandOffer,
                  assessment.creatorBaseRate,
                  assessment.creatorFloor,
                  assessment.brandRightsCompensation,
                  assessment.managerTarget,
                  assessment.packageMinimum,
                ]
                  .filter((item): item is MoneyFact => item !== null)
                  .map((item) => (
                    <figure key={`${item.label}:${item.cents}`} className="m-0">
                      <figcaption className="flex flex-wrap items-baseline gap-2 text-meta">
                        <span className="font-semibold text-ink">{item.label}</span>
                        <span className="text-muted tabular-nums">
                          {money(item.cents, assessment.currency)}
                        </span>
                        <StatusTag tone="plain">{item.basis.replaceAll('-', ' ')}</StatusTag>
                      </figcaption>
                      {item.caveat && <p className="mt-1 text-micro text-subtle">{item.caveat}</p>}
                      {item.evidence.length > 0 ? (
                        <div className="mt-2 space-y-2">
                          {item.evidence.slice(0, 3).map((reference) => (
                            <EvidenceQuote
                              key={`${reference.event_id}:${reference.quote}`}
                              dealId={detail.deal.id}
                              reference={reference}
                              events={eventList}
                              parties={parties}
                            />
                          ))}
                        </div>
                      ) : (
                        <p className="mt-1.5 text-micro text-subtle">
                          {item.claimIds.length
                            ? 'From the creator profile or a structured record, with no event quote.'
                            : 'No source claim is attached.'}
                        </p>
                      )}
                    </figure>
                  ))}
              </div>

              <details className="mt-3">
                <summary className="link cursor-pointer text-meta">
                  Every claim considered ({assessment.sources.length})
                </summary>
                <div className="mt-2 overflow-x-auto">
                  <table className="table">
                    <caption className="pb-2 text-left text-meta text-muted">
                      Used means the claim feeds a number above. Everything else is kept, with the
                      reason it was not used.
                    </caption>
                    <thead>
                      <tr>
                        <th scope="col">Claim</th>
                        <th scope="col">Value</th>
                        <th scope="col">Why</th>
                      </tr>
                    </thead>
                    <tbody>
                      {assessment.sources.map((source) => (
                        <tr key={source.claimId}>
                          <th scope="row" className="font-normal">
                            <span className="break-words">
                              {source.subject}.{source.predicate}
                            </span>
                            <span className="mt-0.5 block text-micro text-muted">
                              {source.party ?? 'unknown party'} · {source.modality ?? source.status}
                            </span>
                          </th>
                          <td className="break-words tabular-nums">{source.value}</td>
                          <td>
                            <span className={source.used ? 'text-pass' : 'text-muted'}>
                              {source.reason}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            </section>
          </div>
        </details>
      )}

      <p className="mt-4 flex items-start gap-2 border-t border-line pt-3 text-micro text-subtle">
        <ShieldQuestion className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
        <span>{assessment.consent.note} Not legal advice.</span>
      </p>
    </section>
  );
}

function Figure({
  label,
  value,
  tone,
  note,
}: {
  label: string;
  value: string;
  tone: string;
  note?: string;
}) {
  return (
    <div className="min-w-0 rounded-lg border border-line bg-sunk/70 px-3.5 py-2.5">
      <dt className="text-micro font-medium text-muted">{label}</dt>
      <dd className={`m-0 mt-1 text-lead font-semibold tabular-nums ${tone}`}>
        {value}
        {note && <span className="mt-1 block text-micro font-normal text-subtle">{note}</span>}
      </dd>
    </div>
  );
}

function Exclusivity({ assessment }: { assessment: ViabilityAssessment }) {
  const compare = assessment.exclusivity;
  const tone: Tone =
    compare.status === 'over'
      ? 'block'
      : compare.status === 'unknown'
        ? 'unknown'
        : compare.outstandingCarveOuts.length
          ? 'warn'
          : 'info';
  const word =
    compare.status === 'over'
      ? `${compare.overByDays} days over`
      : compare.status === 'within'
        ? 'Within the cap'
        : 'Not established';
  return (
    <div className="mt-3 rounded-lg border border-line bg-sunk/70 px-3.5 py-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-micro font-medium text-muted">Exclusivity</p>
        <StatusTag tone={tone}>{word}</StatusTag>
      </div>
      <p className="mt-1 flex flex-wrap gap-x-2 text-meta text-ink">
        <span>
          Asked: {compare.requestedDays !== null ? `${compare.requestedDays} days` : 'unknown'}
        </span>
        <span className="text-muted">·</span>
        <span>Creator cap: {compare.capDays !== null ? `${compare.capDays} days` : 'unknown'}</span>
      </p>
      <p className="mt-1 text-meta text-muted">
        {compare.carveOuts.length
          ? `Carve-outs: ${[
              ...new Set(
                compare.carveOuts.map((carveOut) => `${carveOut.name} (${carveOut.status})`),
              ),
            ].join(', ')}.`
          : 'No carve-out is recorded.'}
      </p>
      {compare.caveat && <p className="mt-1 text-micro text-warn">{compare.caveat}</p>}
    </div>
  );
}
