/** What is settled and what is not, separating active commercial state from superseded history. */
import { AlertTriangle, ChevronDown, History } from 'lucide-react';
import { useMemo, useState } from 'react';
import type { Claim, DealDetailResponse, Event } from '../../api/contracts.gen';
import { EvidenceQuote, partiesOf, partyMarker } from '../../components/EvidenceQuote';
import { ClaimTag, StatusTag } from '../../components/StatusTag';
import { day, sentenceCase } from '../../lib/format';
import { authorityLabel, claimLabel, factValue } from '../../lib/labels';

/** Terms and deliverables the payload marks as agreed. Nothing is inferred to be agreed. */
function agreed(detail: DealDetailResponse): string[] {
  const terms = detail.deal.terms;
  const items = (terms?.deliverables ?? [])
    .filter((d) => d.status && ['agreed', 'delivered', 'approved'].includes(d.status))
    .map((d) => d.description);
  if (terms?.usage_rights?.status === 'agreed') items.push('Usage rights');
  if (terms?.exclusivity?.status === 'agreed') items.push('Exclusivity');
  return items;
}

export function isHistoricalClaim(claim: Claim): boolean {
  if (claim.valid_to) return true;
  if (claim.modality === 'retracted' || claim.modality === 'rejected') return true;
  if (claim.note && /\bsupersed/i.test(claim.note)) return true;
  return false;
}

const modalityLabel: Record<string, string> = {
  agreed: 'Agreed',
  proposed: 'Proposed',
  rejected: 'Rejected',
  retracted: 'Retracted',
  hearsay_relay: 'Hearsay relay',
  stated_fact: 'Stated fact',
};

export function Facts({ detail, events }: { detail: DealDetailResponse; events: Event[] }) {
  const parties = partiesOf(detail);
  const claims = detail.state.claims ?? [];
  const conflicts = detail.state.conflicts ?? [];
  const settled = agreed(detail);
  const proposed = (detail.deal.terms?.deliverables ?? []).filter((d) => d.status === 'proposed');

  const { activeClaims, historicalClaims } = useMemo(() => {
    const active: Claim[] = [];
    const historical: Claim[] = [];
    for (const claim of claims) {
      if (isHistoricalClaim(claim)) historical.push(claim);
      else active.push(claim);
    }
    return { activeClaims: active, historicalClaims: historical };
  }, [claims]);

  const [scope, setScope] = useState<'active' | 'historical' | 'all'>('active');
  const effectiveScope = activeClaims.length === 0 ? 'all' : scope;
  const shownClaims =
    effectiveScope === 'active'
      ? activeClaims
      : effectiveScope === 'historical'
        ? historicalClaims
        : claims;

  return (
    <section aria-labelledby="facts-title" className="sheet p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow">Deal facts</p>
          <h2 id="facts-title" className="mt-0.5">
            Settled and unsettled
          </h2>
        </div>

        {historicalClaims.length > 0 && activeClaims.length > 0 && (
          <div className="pill-group" role="group" aria-label="Filter facts by recency">
            <button
              type="button"
              className="pill"
              aria-pressed={effectiveScope === 'active'}
              onClick={() => setScope('active')}
            >
              Active <span className="tabular-nums text-subtle">{activeClaims.length}</span>
            </button>
            <button
              type="button"
              className="pill"
              aria-pressed={effectiveScope === 'historical'}
              onClick={() => setScope('historical')}
            >
              <History className="size-3.5" aria-hidden="true" />
              Historical <span className="tabular-nums text-subtle">{historicalClaims.length}</span>
            </button>
            <button
              type="button"
              className="pill"
              aria-pressed={effectiveScope === 'all'}
              onClick={() => setScope('all')}
            >
              All <span className="tabular-nums text-subtle">{claims.length}</span>
            </button>
          </div>
        )}
      </div>

      {/* Settled vs Proposed commercial summary */}
      <div className="mt-3 rounded-lg border border-line bg-sunk/70 px-3.5 py-2.5 text-meta text-ink">
        <p>
          {settled.length ? (
            <>
              <strong className="font-semibold text-pass">Agreed:</strong> {settled.join(', ')}.
            </>
          ) : (
            <span className="text-muted">Nothing is recorded as agreed yet.</span>
          )}
          {proposed.length > 0 && (
            <>
              {' '}
              <strong className="font-semibold text-accent-bright">Proposed, not agreed:</strong>{' '}
              {proposed.map((d) => d.description).join(', ')}.
            </>
          )}
        </p>
      </div>

      {/* Conflicting Information Callouts */}
      {conflicts.length > 0 && (
        <ul className="m-0 mt-4 list-none space-y-2.5 p-0">
          {conflicts.map((c, index) => (
            <li
              key={`${c.field}:${(c.claim_ids ?? []).join(',')}:${index}`}
              className="rounded-lg border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/65 p-3.5"
            >
              <div className="flex items-start gap-2.5">
                <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warn" aria-hidden="true" />
                <div>
                  <p className="font-medium text-ink">{c.summary}</p>
                  {c.resolution && <p className="mt-1 text-meta text-muted">{c.resolution}</p>}
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}

      {/* Structured Facts Table */}
      {shownClaims.length > 0 ? (
        <div className="mt-4 overflow-x-auto">
          <table className="table">
            <caption className="sr-only">Facts on record and how well each is supported</caption>
            <thead>
              <tr>
                <th scope="col">Fact</th>
                <th scope="col">On record</th>
                <th scope="col">Standing</th>
              </tr>
            </thead>
            <tbody>
              {shownClaims.map((claim) => {
                const historical = isHistoricalClaim(claim);
                const marker = claim.party ? partyMarker(claim.party) : null;
                return (
                  <tr key={claim.id} className={historical ? 'opacity-75' : ''}>
                    <th scope="row">
                      <span className="flex flex-wrap items-center gap-2">
                        {marker && <span className={marker} aria-hidden="true" />}
                        <span className="font-medium text-ink">{claimLabel(claim)}</span>
                        {claim.modality && modalityLabel[claim.modality] && (
                          <span className="rounded border border-line bg-sunk px-1.5 py-0.25 text-micro font-normal text-muted">
                            {modalityLabel[claim.modality]}
                          </span>
                        )}
                        {historical && (
                          <StatusTag tone="plain">
                            Superseded{claim.valid_to ? ` ${day(claim.valid_to)}` : ''}
                          </StatusTag>
                        )}
                      </span>
                      {claim.authority && (
                        <span className="mt-0.5 block text-meta font-normal text-muted">
                          {authorityLabel(claim.authority)}
                        </span>
                      )}
                      {claim.note && (
                        <span className="mt-0.5 block text-micro font-normal text-subtle">
                          {claim.note}
                        </span>
                      )}
                    </th>
                    <td className="tabular-nums">
                      <span className={historical ? 'line-through decoration-line-strong' : 'font-medium text-ink'}>
                        {factValue(claim.predicate, claim.value)}
                      </span>
                      {claim.evidence?.[0] && (
                        <details className="group mt-1.5">
                          <summary className="link inline-flex cursor-pointer list-none items-center gap-1 text-meta">
                            <ChevronDown
                              className="size-3.5 transition-transform group-open:rotate-180"
                              aria-hidden="true"
                            />
                            <span>Source</span>
                          </summary>
                          <div className="mt-2 min-w-56 space-y-2">
                            {claim.evidence.map((ref, index) => (
                              <EvidenceQuote
                                key={`${ref.event_id}:${ref.quote}:${index}`}
                                reference={ref}
                                events={events}
                                parties={parties}
                                dealId={detail.deal.id}
                                showStance
                              />
                            ))}
                          </div>
                        </details>
                      )}
                    </td>
                    <td>
                      <ClaimTag status={claim.status} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="mt-3 text-meta text-muted">
          {claims.length === 0
            ? 'No facts have been extracted yet.'
            : `No ${sentenceCase(effectiveScope).toLowerCase()} facts recorded.`}
        </p>
      )}
    </section>
  );
}
