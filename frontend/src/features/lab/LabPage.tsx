/** "Does it adapt, and can I check it?" Factual and preference adaptation kept strictly apart. */
import { AlertTriangle, BarChart3, CheckCircle2, ShieldCheck } from 'lucide-react';
import { useEffect, useState } from 'react';
import type { DealState, Decision, EvalReport, Event, EvidenceRef } from '../../api/contracts.gen';
import { useAsync } from '../../app/data';
import { paths } from '../../app/router';
import { useDesk } from '../../app/store';
import { Empty, Failure, Loading } from '../../components/AsyncState';
import { StatusTag } from '../../components/StatusTag';
import { groupCandidates, isBlocked } from '../../lib/decision';
import { quoteIsVerified, uniqueRefs } from '../../lib/evidence';
import { sentenceCase } from '../../lib/format';
import { FactsChanged } from './FactsChanged';
import { PreferencesChanged } from './PreferencesChanged';
import { WhatIf } from './WhatIf';

export function LabPage() {
  const { source, revision, pins, currentDeal, feedback, setCurrentDeal } = useDesk();
  const [pickedDealId, setPickedDealId] = useState<string>();
  const preferredDealId = pickedDealId ?? feedback?.dealId ?? currentDeal;

  const lab = useAsync(async () => {
    const [queue, summary] = await Promise.all([source.getQueue(), source.getEvalSummary()]);
    // Prefer the deal the manager selected, gave feedback on, or was just working on, falling back to queue order.
    const orderedDeals = preferredDealId
      ? [
          ...queue.deals.filter((d) => d.id === preferredDealId),
          ...queue.deals.filter((d) => d.id !== preferredDealId),
        ]
      : queue.deals;

    for (const deal of orderedDeals) {
      try {
        const pinned = pins[deal.id];
        const decision = pinned
          ? await source.getDecision(pinned)
          : await source.getLatestDecision(deal.id);
        if (!decision) continue;
        const [detail, timeline] = await Promise.all([
          source.getDeal(deal.id),
          source.getTimeline(deal.id),
        ]);
        const preferences = await source.getPreferences({
          dealId: detail.deal.id,
          creatorId: detail.creator.id,
          brandId: detail.brand.id,
        });
        const subject = {
          dealId: deal.id,
          name: `${detail.creator.name} with ${detail.brand.name}`,
          state: detail.state,
          events: timeline.events,
          decision,
        };
        return {
          deals: queue.deals,
          subject,
          snapshot: preferences.snapshot,
          report: summary.report ?? null,
        };
      } catch {
        // This deal has no readable record; try the next one.
      }
    }
    const preferences = await source.getPreferences();
    return {
      deals: queue.deals,
      subject: null,
      snapshot: preferences.snapshot,
      report: summary.report ?? null,
    };
  }, `lab@${revision}:${preferredDealId ?? ''}:${Object.values(pins).join()}`);

  const examined = lab.data?.subject?.dealId;
  useEffect(() => {
    if (examined) setCurrentDeal(examined);
  }, [examined, setCurrentDeal]);

  return (
    <>
      {/* Mandatory synthetic-evaluation disclosure banner */}
      <div className="mb-5 flex items-center gap-3 rounded-xl border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/80 px-4 py-3 text-meta font-semibold text-warn">
        <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
        <p className="max-w-none">
          Internal evaluation on synthetic data. These are not official OVO Arena scores.
        </p>
      </div>

      {/* Editorial Lab Header */}
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Adaptation and audit</p>
          <h1 className="mt-1">Intelligence Lab</h1>
          {lab.data?.subject && (
            <p className="mt-2 text-lead text-muted">
              Two different kinds of change, shown apart, for{' '}
              <strong className="font-semibold text-ink">{lab.data.subject.name}</strong>.
            </p>
          )}
        </div>

        {lab.data?.subject && lab.data.deals.length > 1 && (
          <div className="flex max-w-full flex-wrap items-center gap-3">
            <label className="flex max-w-full items-center gap-2 text-meta text-muted">
              <span className="shrink-0">Inspect deal</span>
              <select
                aria-label="Inspect deal in Intelligence Lab"
                className="field !w-auto max-w-full py-1.5 text-meta"
                value={lab.data.subject.dealId}
                onChange={(e) => setPickedDealId(e.target.value)}
              >
                {lab.data.deals.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.creator_name} × {d.brand_name}
                  </option>
                ))}
              </select>
            </label>
            <a className="link text-meta" href={paths.decision(lab.data.subject.dealId)}>
              Open decision
            </a>
          </div>
        )}
      </header>

      {lab.error ? (
        <div className="mt-6">
          <Failure error={lab.error} what="the lab" retry={lab.retry} />
        </div>
      ) : !lab.data ? (
        <div className="mt-6">
          <Loading what="the lab" />
        </div>
      ) : lab.data.subject ? (
        <div className="mt-6 space-y-6">
          {/* Two Distinct Adaptation Pillars */}
          <div className="grid gap-6 xl:grid-cols-2 xl:items-start">
            <FactsChanged dealId={lab.data.subject.dealId} />
            <PreferencesChanged
              snapshot={lab.data.snapshot}
              decision={lab.data.subject.decision}
            />
          </div>

          <WhatIf
            key={`${lab.data.subject.decision.id}:${lab.data.subject.decision.weights_version}`}
            decision={lab.data.subject.decision}
          />

          <Checks {...lab.data.subject} />

          <Benchmark report={lab.data.report} />
        </div>
      ) : (
        <div className="mt-6 space-y-6">
          <Empty title="No decision to examine yet">
            <p>Open a deal and run a decision, then come back.</p>
          </Empty>
          <Benchmark report={lab.data.report} />
        </div>
      )}
    </>
  );
}

/** Things that can be verified here, against the payloads themselves. */
function Checks({
  state,
  events,
  decision,
}: {
  state: DealState;
  events: Event[];
  decision: Decision;
}) {
  const quotes: EvidenceRef[] = uniqueRefs([
    ...(state.claims ?? []).flatMap((c) => c.evidence ?? []),
    ...(state.dependencies ?? []).flatMap((d) => d.evidence ?? []),
    ...(decision.diagnosis.hypotheses ?? []).flatMap((h) => h.evidence ?? []),
    ...decision.candidates.flatMap((c) => c.evidence ?? []),
  ]);
  const found = quotes.filter((q) => quoteIsVerified(q, events)).length;
  const rankedBlocked = (decision.ranking.ranked ?? []).filter((s) =>
    isBlocked(decision, s.candidate_id),
  );
  const recommended = decision.ranking.recommended_candidate_id;
  const { blocked } = groupCandidates(decision);

  const rows: [ok: boolean, label: string, detail: string][] = [
    [
      found === quotes.length,
      'Quotes are word for word',
      `${found} of ${quotes.length} quotes appear exactly in the event they cite.`,
    ],
    [
      !recommended || !isBlocked(decision, recommended),
      'Recommendation passes hard policies',
      recommended
        ? 'No blocking check fails on the recommended option.'
        : 'No option is recommended.',
    ],
    [
      rankedBlocked.length === 0,
      'Blocked options are not ranked',
      `${blocked.length} blocked in this decision.`,
    ],
  ];

  return (
    <section className="sheet p-5 sm:p-6" aria-labelledby="checks">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <p className="eyebrow flex items-center gap-1.5">
            <ShieldCheck className="size-3.5 text-pass" aria-hidden="true" />
            <span>Checked in your browser</span>
          </p>
          <h2 id="checks" className="mt-0.5">
            Checks you can verify
          </h2>
        </div>
        <p className="text-meta text-muted">These checks run in your browser against the data on screen.</p>
      </div>

      <ul className="m-0 mt-4 grid list-none gap-3 p-0 md:grid-cols-3">
        {rows.map(([ok, label, detail]) => (
          <li
            key={label}
            className={`rounded-xl border p-4 ${
              ok
                ? 'border-pass-border/75 bg-pass-bg/35'
                : 'border-block-border bg-block-bg/45'
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <StatusTag tone={ok ? 'pass' : 'block'}>{ok ? 'Holds' : 'Fails'}</StatusTag>
              {ok && <CheckCircle2 className="size-4 text-pass" aria-hidden="true" />}
            </div>
            <p className="mt-2.5 font-semibold text-ink">{label}</p>
            <p className="mt-1 text-meta text-muted">{detail}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}

function formatMetricValue(value: number): string {
  if (!Number.isFinite(value)) return String(value);
  if (Number.isInteger(value)) return String(value);
  return value.toFixed(3).replace(/0+$/, '').replace(/\.$/, '');
}

function Benchmark({ report }: { report: EvalReport | null }) {
  const [systemFilter, setSystemFilter] = useState<string>('all');
  const metrics = report?.metrics ?? [];
  const systems = [...new Set(metrics.map((m) => m.system))];
  const visibleMetrics =
    systemFilter === 'all' ? metrics : metrics.filter((m) => m.system === systemFilter);

  return (
    <section className="sheet p-5 sm:p-6" aria-labelledby="benchmark">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow flex items-center gap-1.5">
            <BarChart3 className="size-3.5 text-accent-soft" aria-hidden="true" />
            <span>Internal evaluation</span>
          </p>
          <h2 id="benchmark" className="mt-0.5">
            Benchmark
          </h2>
        </div>

        {systems.length > 1 && (
          <div className="pill-group" role="group" aria-label="Filter benchmark systems">
            <button
              type="button"
              className="pill"
              aria-pressed={systemFilter === 'all'}
              onClick={() => setSystemFilter('all')}
            >
              All systems
            </button>
            {systems.map((sys) => (
              <button
                key={sys}
                type="button"
                className="pill"
                aria-pressed={systemFilter === sys}
                onClick={() => setSystemFilter(sys)}
              >
                {sentenceCase(sys)}
              </button>
            ))}
          </div>
        )}
      </div>

      {!metrics.length ? (
        <p className="mt-3 rounded-lg border border-line bg-sunk/65 p-4 text-meta text-muted">
          No internal evaluation has been run for this build, so there are no results to show.
        </p>
      ) : (
        <>
          <p className="mt-2 text-meta text-muted tabular-nums">
            Run <strong className="font-medium text-ink">{report!.run_id}</strong> on synthetic data
            set <code className="rounded bg-sunk px-1.5 py-0.5 text-ink">{report!.dataset_hash}</code>.
          </p>
          <div className="mt-4 overflow-x-auto">
            <table className="table">
              <caption className="sr-only">Internal synthetic metrics by system</caption>
              <thead>
                <tr>
                  <th scope="col">Metric</th>
                  <th scope="col">System</th>
                  <th scope="col">Value</th>
                  <th scope="col">Sample size</th>
                </tr>
              </thead>
              <tbody>
                {visibleMetrics.map((m) => (
                  <tr key={`${m.metric}${m.system}`}>
                    <th scope="row" className="font-normal">
                      {sentenceCase(m.metric)}
                    </th>
                    <td>
                      <StatusTag tone="plain">{sentenceCase(m.system)}</StatusTag>
                    </td>
                    <td className="font-semibold text-accent-bright tabular-nums">
                      {formatMetricValue(m.value)}
                    </td>
                    <td className="text-muted tabular-nums">{m.sample_size}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!!report!.limitations?.length && (
            <div className="mt-5 rounded-xl border border-warn-border/75 bg-warn-bg/45 p-4">
              <h3 className="text-body font-semibold text-warn">Limitations</h3>
              <ul className="m-0 mt-2 list-disc space-y-1 pl-5 text-meta text-ink">
                {report!.limitations.map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </section>
  );
}
