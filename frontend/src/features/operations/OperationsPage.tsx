/**
 * "What should I do first, and why?" A ranked queue and executive preview of the selected deal.
 * J/K and the arrows work only while the queue has focus.
 */
import {
  ArrowRight,
  Clock,
  DollarSign,
  Search,
  SlidersHorizontal,
  Sparkles,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import type {
  DealDetailResponse,
  DealStatus,
  DealSummary,
  Decision,
  EngineMode,
  Event,
} from '../../api/contracts.gen';
import type { DataSource } from '../../api/source';
import { useAsync } from '../../app/data';
import { navigate, paths } from '../../app/router';
import { useDesk } from '../../app/store';
import { Empty, Failure, Loading } from '../../components/AsyncState';
import { CaveatNotes } from '../../components/Caveats';
import { EngineNotice } from '../../components/EngineNotice';
import { partiesOf } from '../../components/EvidenceQuote';
import { isStale } from '../../components/StaleNotice';
import { StatusTag, type Tone } from '../../components/StatusTag';
import { recommendedAction } from '../../lib/decision';
import { dayTime, money, sentenceCase, strength } from '../../lib/format';
import { actionLabel, blockerHeadline, engineModeLabel, engineText } from '../../lib/labels';
import { termPositions } from '../../lib/positions';
import { diagnosisHeadline, dueText, nextDue } from '../deal/summary';
import { TermGap } from '../deal/TermGap';

interface DealRecord {
  detail: DealDetailResponse;
  events: Event[];
  decision: Decision | null;
  /** The decision predates the newest information, so its cause and next step are not repeated. */
  outdated: boolean;
}

interface Row {
  summary: DealSummary;
  record: DealRecord | null;
  /** Why there is no record. */
  missing?: string;
}

type SortKey = 'urgency' | 'value' | 'due' | 'status';

const statusTone = (status: DealStatus): Tone => {
  if (status === 'at_risk' || status === 'lost') return 'block';
  if (status === 'stalled') return 'warn';
  if (status === 'active' || status === 'won') return 'pass';
  return 'plain';
};

const statusRank: Record<string, number> = {
  at_risk: 0,
  stalled: 1,
  active: 2,
  won: 3,
  lost: 4,
  archived: 5,
};

function resolveRowValue(row: Row, source: DataSource) {
  if (row.record) {
    const initial = row.record.detail.deal.value_cents ?? row.summary.value_cents ?? null;
    const current = row.record.detail.state.value_cents ?? initial;
    return {
      current,
      initial,
      revised: current != null && initial != null && current !== initial,
    };
  }
  const known = source.getKnownDealValue?.(row.summary.id) ?? null;
  const initial = known?.initialValueCents ?? row.summary.value_cents ?? null;
  // Reconcile against summary.value_cents (initial record value) so a re-seeded DB never shows stale storage.
  const consistent =
    known != null &&
    (known.initialValueCents == null ||
      row.summary.value_cents == null ||
      known.initialValueCents === row.summary.value_cents);
  const current = consistent ? (known.currentValueCents ?? initial) : (row.summary.value_cents ?? null);
  const baseInitial = row.summary.value_cents ?? initial;
  return {
    current,
    initial: baseInitial,
    revised: current != null && baseInitial != null && current !== baseInitial,
  };
}

async function loadDealRecord(
  source: DataSource,
  dealId: string,
  pinned: string | undefined,
): Promise<{ record: DealRecord | null; missing?: string }> {
  try {
    const [detail, timeline, latest] = await Promise.all([
      source.getDeal(dealId),
      source.getTimeline(dealId),
      source.getLatestDecision(dealId),
    ]);
    const decision = pinned && pinned !== latest?.id ? await source.getDecision(pinned) : latest;
    const { events } = timeline;
    const serverStale = source.isDealDecisionStale?.(dealId) === true && decision?.id === latest?.id;
    const outdated = isStale({ shown: decision, latest }, events, serverStale);
    return { record: { detail, events, decision, outdated } };
  } catch (error) {
    return { record: null, missing: error instanceof Error ? error.message : undefined };
  }
}

export function OperationsPage() {
  const { source, revision, pins, changed, setCurrentDeal } = useDesk();
  const isHttp = source.kind === 'http';
  const recordCache = useRef(
    new Map<string, { tag: string; record: DealRecord | null; missing?: string }>(),
  );

  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | DealStatus>('all');
  const [sortBy, setSortBy] = useState<SortKey>('urgency');

  const queue = useAsync(async () => {
    const response = await source.getQueue();
    // In HTTP mode, consume DealSummary directly for queue rows instead of fanning out 3N requests.
    if (isHttp) {
      const rows: Row[] = response.deals.map((summary) => ({ summary, record: null }));
      return { generatedAt: response.generated_at, rows };
    }
    const rows = await Promise.all(
      response.deals.map(async (summary): Promise<Row> => {
        const loaded = await loadDealRecord(source, summary.id, pins[summary.id]);
        return { summary, ...loaded };
      }),
    );
    return { generatedAt: response.generated_at, rows };
  }, `queue@${revision}:${isHttp ? 'http' : Object.values(pins).join()}`);

  const baseRows = queue.data?.rows;

  const filteredBaseRows = useMemo(() => {
    if (!baseRows) return [];
    const trimmed = query.trim().toLowerCase();
    const list = baseRows.filter((row) => {
      if (statusFilter !== 'all' && row.summary.status !== statusFilter) return false;
      if (!trimmed) return true;
      const haystack = [
        row.summary.creator_name,
        row.summary.brand_name,
        row.summary.attention_reason,
        engineText(row.summary.attention_reason),
        row.summary.primary_blocker ? blockerHeadline(row.summary.primary_blocker) : '',
        row.summary.next_action ? actionLabel(row.summary.next_action) : '',
        row.summary.stage,
      ]
        .join(' ')
        .toLowerCase();
      return haystack.includes(trimmed);
    });
    if (sortBy === 'urgency') return list;
    return [...list].sort((a, b) => {
      if (sortBy === 'value') {
        return (resolveRowValue(b, source).current ?? -1) - (resolveRowValue(a, source).current ?? -1);
      }
      if (sortBy === 'due') {
        const aDue = a.summary.next_due_at ? Date.parse(a.summary.next_due_at) : Number.POSITIVE_INFINITY;
        const bDue = b.summary.next_due_at ? Date.parse(b.summary.next_due_at) : Number.POSITIVE_INFINITY;
        return aDue - bDue;
      }
      return (statusRank[a.summary.status] ?? 9) - (statusRank[b.summary.status] ?? 9);
    });
  }, [baseRows, query, statusFilter, sortBy, source]);

  const [chosen, setChosen] = useState<string>();
  const current = (
    filteredBaseRows.find((r) => r.summary.id === chosen) ??
    filteredBaseRows[0] ??
    baseRows?.[0]
  )?.summary.id;
  const currentPin = current ? (pins[current] ?? '') : '';
  const cacheTag = `${revision}:${currentPin}`;

  const selectedPreview = useAsync(async () => {
    if (!isHttp || !current) return null;
    const cached = recordCache.current.get(current);
    if (cached && cached.tag === cacheTag) {
      return { record: cached.record, missing: cached.missing };
    }
    const loaded = await loadDealRecord(source, current, pins[current]);
    recordCache.current.set(current, { tag: cacheTag, ...loaded });
    return loaded;
  }, `preview:${current ?? 'none'}@${cacheTag}:${isHttp ? '1' : '0'}`);

  // The navigation follows the row being previewed.
  useEffect(() => {
    if (current) setCurrentDeal(current);
  }, [current, setCurrentDeal]);

  if (queue.error) return <Failure error={queue.error} what="the queue" retry={queue.retry} />;
  if (!queue.data) return <Loading what="the queue" />;
  const { rows: allBaseRows, generatedAt } = queue.data;
  if (!allBaseRows.length) {
    return (
      <Empty title="No deal needs you">
        <p>Last checked {dayTime(generatedAt)}. New events will bring deals back here.</p>
      </Empty>
    );
  }

  const hydrate = (row: Row): Row => {
    if (!isHttp) return row;
    if (row.summary.id === current && selectedPreview.data) {
      return {
        summary: row.summary,
        record: selectedPreview.data.record,
        missing: selectedPreview.data.missing,
      };
    }
    const cached = recordCache.current.get(row.summary.id);
    if (cached && cached.tag === `${revision}:${pins[row.summary.id] ?? ''}`) {
      return { summary: row.summary, record: cached.record, missing: cached.missing };
    }
    return row;
  };

  const rows = allBaseRows.map(hydrate);
  const visibleRows = filteredBaseRows.map(hydrate);
  const selected = visibleRows.find((r) => r.summary.id === current) ?? visibleRows[0] ?? rows[0];
  const previewLoading = isHttp && selectedPreview.loading && !selected.record && !selected.missing;

  const statusCounts = rows.reduce<Partial<Record<DealStatus, number>>>((acc, row) => {
    acc[row.summary.status] = (acc[row.summary.status] ?? 0) + 1;
    return acc;
  }, {});
  const presentStatuses = (['at_risk', 'stalled', 'active', 'won', 'lost', 'archived'] as DealStatus[]).filter(
    (s) => (statusCounts[s] ?? 0) > 0,
  );

  const totalValueCents = rows.reduce((sum, r) => sum + (resolveRowValue(r, source).current ?? 0), 0);
  const valuedDealsCount = rows.filter((r) => resolveRowValue(r, source).current != null).length;
  const atRiskCount = statusCounts.at_risk ?? 0;
  const stalledCount = statusCounts.stalled ?? 0;
  const updatesCount = rows.filter(
    (r) => changed.has(r.summary.id) || r.summary.changed_since_review || r.record?.outdated,
  ).length;

  const onKeyDown = (event: KeyboardEvent<HTMLOListElement>) => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
    const step = { j: 1, ArrowDown: 1, k: -1, ArrowUp: -1 }[key];
    const buttons = [...event.currentTarget.querySelectorAll<HTMLButtonElement>('button[data-row]')];
    const at = buttons.indexOf(event.target as HTMLButtonElement);
    if (at < 0) return;
    if (step) {
      event.preventDefault();
      buttons[Math.min(buttons.length - 1, Math.max(0, at + step))].focus();
    } else if (event.key === 'Enter' && visibleRows[at]) {
      event.preventDefault();
      navigate(paths.deal(visibleRows[at].summary.id));
    }
  };

  const first = rows[0].summary;
  const hasFilters = query.trim().length > 0 || statusFilter !== 'all' || sortBy !== 'urgency';

  return (
    <>
      {/* Editorial Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <p className="eyebrow flex items-center gap-2">
            <span>Operations queue</span>
            <span aria-hidden="true" className="text-line-strong">
              /
            </span>
            <span className="font-normal tracking-normal normal-case text-subtle">
              Updated {dayTime(generatedAt)}
            </span>
          </p>
          <h1 className="mt-1.5">
            Start with {first.creator_name} and {first.brand_name}
          </h1>
          <p className="mt-2 text-lead text-muted">{engineText(first.attention_reason)}.</p>
          <CaveatNotes text={first.attention_reason} />
        </div>
      </div>

      {/* Architectural Portfolio Telemetry Rail */}
      <dl
        aria-label="Queue summary"
        className="sheet mt-6 grid grid-cols-2 divide-y divide-line overflow-hidden sm:grid-cols-4 sm:divide-x sm:divide-y-0"
      >
        <div className="p-4">
          <dt className="eyebrow">Active queue</dt>
          <dd className="m-0 mt-1.5 flex items-baseline gap-2 tabular-nums">
            <span className="text-title font-bold text-ink">{rows.length}</span>
            <span className="text-meta text-muted">
              {atRiskCount > 0 ? `${atRiskCount} at risk` : `${stalledCount} stalled`}
              {atRiskCount > 0 && stalledCount > 0 ? `, ${stalledCount} stalled` : ''}
            </span>
          </dd>
        </div>
        <div className="p-4">
          <dt className="eyebrow">Pipeline value</dt>
          <dd className="m-0 mt-1.5 flex items-baseline gap-2 tabular-nums">
            <span className="text-title font-bold text-ink">
              {valuedDealsCount > 0 ? money(totalValueCents) : '—'}
            </span>
            <span className="text-meta text-muted">
              {valuedDealsCount} of {rows.length} priced
            </span>
          </dd>
        </div>
        <div className="p-4">
          <dt className="eyebrow">Lead urgency</dt>
          <dd className="m-0 mt-1.5 flex items-baseline gap-2 tabular-nums">
            <span className="text-title font-bold text-accent-bright">
              {first.urgency.toFixed(2)}
            </span>
            <span className="text-meta text-muted">heuristic priority</span>
          </dd>
        </div>
        <div className="p-4">
          <dt className="eyebrow">Fresh activity</dt>
          <dd className="m-0 mt-1.5 flex items-baseline gap-2 tabular-nums">
            <span
              className={`text-title font-bold ${
                updatesCount > 0 ? 'text-warn' : 'text-pass'
              }`}
            >
              {updatesCount}
            </span>
            <span className="text-meta text-muted">
              {updatesCount === 1 ? 'deal updated' : updatesCount > 1 ? 'deals updated' : 'all reviewed'}
            </span>
          </dd>
        </div>
      </dl>

      {/* Main Split Workstation */}
      <div className="mt-6 grid gap-6 wide:grid-cols-[minmax(0,5.2fr)_minmax(0,6.8fr)] wide:items-start">
        <section aria-labelledby="queue-title" className="min-w-0">
          <h2 id="queue-title" className="sr-only">
            Deals needing attention
          </h2>

          {/* Search, Status Filter & Sort Bar */}
          <div className="mb-3 space-y-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative min-w-[12rem] flex-1">
                <Search
                  className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  className="field pl-9 pr-8 text-meta"
                  aria-label="Search deals"
                  placeholder="Search creator, brand, or blocker…"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
                {query && (
                  <button
                    type="button"
                    aria-label="Clear search"
                    onClick={() => setQuery('')}
                    className="absolute top-1/2 right-2 inline-flex size-6 -translate-y-1/2 items-center justify-center rounded text-muted hover:text-ink"
                  >
                    <X className="size-3.5" aria-hidden="true" />
                  </button>
                )}
              </div>

              <label className="inline-flex items-center gap-1.5 text-meta text-muted">
                <SlidersHorizontal className="size-3.5 text-accent-soft" aria-hidden="true" />
                <span className="sr-only">Sort deals</span>
                <select
                  aria-label="Sort deals"
                  className="field !w-auto py-1.5 pr-7 text-meta"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as SortKey)}
                >
                  <option value="urgency">Sort: Urgency</option>
                  <option value="value">Sort: Deal value</option>
                  <option value="due">Sort: Next due</option>
                  <option value="status">Sort: Status</option>
                </select>
              </label>
            </div>

            {presentStatuses.length > 1 && (
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="pill-group" role="group" aria-label="Filter by deal status">
                  <button
                    type="button"
                    className="pill"
                    aria-pressed={statusFilter === 'all'}
                    onClick={() => setStatusFilter('all')}
                  >
                    All <span className="tabular-nums text-subtle">{rows.length}</span>
                  </button>
                  {presentStatuses.map((status) => (
                    <button
                      key={status}
                      type="button"
                      className="pill"
                      aria-pressed={statusFilter === status}
                      onClick={() => setStatusFilter(status)}
                    >
                      {sentenceCase(status)}{' '}
                      <span className="tabular-nums text-subtle">{statusCounts[status]}</span>
                    </button>
                  ))}
                </div>
                {hasFilters && (
                  <button
                    type="button"
                    className="link text-meta"
                    onClick={() => {
                      setQuery('');
                      setStatusFilter('all');
                      setSortBy('urgency');
                    }}
                  >
                    Reset filters
                  </button>
                )}
              </div>
            )}
          </div>

          {visibleRows.length === 0 ? (
            <Empty title="No deals match this filter">
              <p>Try clearing the search query or switching back to all statuses.</p>
              <button
                type="button"
                className="btn btn-small mt-3"
                onClick={() => {
                  setQuery('');
                  setStatusFilter('all');
                  setSortBy('urgency');
                }}
              >
                Clear filters
              </button>
            </Empty>
          ) : (
            <ol className="sheet m-0 list-none overflow-hidden p-0" onKeyDown={onKeyDown}>
              {visibleRows.map((row, index) => (
                <QueueRow
                  key={row.summary.id}
                  row={row}
                  valueInfo={resolveRowValue(row, source)}
                  rank={index + 1}
                  selected={row.summary.id === selected.summary.id}
                  changed={changed.has(row.summary.id)}
                  onSelect={() => setChosen(row.summary.id)}
                />
              ))}
            </ol>
          )}

          <p className="mt-2.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-meta text-muted">
            <span>
              {sortBy === 'urgency'
                ? 'Ordered by urgency.'
                : sortBy === 'value'
                  ? 'Ordered by deal value.'
                  : sortBy === 'due'
                    ? 'Ordered by nearest deadline.'
                    : 'Ordered by deal status.'}
            </span>
            <span>
              With a deal focused:{' '}
              <kbd className="rounded border border-line bg-sunk px-1.5 py-0.5 text-micro text-ink">
                J
              </kbd>{' '}
              and{' '}
              <kbd className="rounded border border-line bg-sunk px-1.5 py-0.5 text-micro text-ink">
                K
              </kbd>{' '}
              move,{' '}
              <kbd className="rounded border border-line bg-sunk px-1.5 py-0.5 text-micro text-ink">
                Enter
              </kbd>{' '}
              opens,{' '}
              <kbd className="rounded border border-line bg-sunk px-1.5 py-0.5 text-micro text-ink">
                Space
              </kbd>{' '}
              previews.
            </span>
          </p>
        </section>

        <Preview row={selected} valueInfo={resolveRowValue(selected, source)} loading={previewLoading} />
      </div>
    </>
  );
}

interface RowValueInfo {
  current: number | null;
  initial: number | null;
  revised: boolean;
}

interface RowProps {
  row: Row;
  valueInfo: RowValueInfo;
  rank: number;
  selected: boolean;
  changed: boolean;
  onSelect(): void;
}

function QueueRow({ row, valueInfo, rank, selected, changed, onSelect }: RowProps) {
  const { summary, record, missing } = row;
  const decision = record && !record.outdated ? record.decision : null;
  // The queue's own fields stand in while no decision is loaded, never beside an outdated one.
  const entry = decision || record?.outdated ? null : summary;
  const headline = decision
    ? diagnosisHeadline(decision)
    : entry?.primary_blocker
      ? blockerHeadline(entry.primary_blocker)
      : engineText(summary.attention_reason);
  const next = decision ? recommendedAction(decision)?.type : entry?.next_action;
  const dueAt = (record && nextDue(record.detail.state)?.due_at) ?? summary.next_due_at;
  const mode: EngineMode | undefined = decision?.engine_mode;

  return (
    <li
      className={`border-b border-line transition-colors last:border-b-0 ${
        selected ? 'bg-elevated/90' : 'hover:bg-elevated/45'
      }`}
    >
      <button
        type="button"
        data-row
        aria-current={selected ? 'true' : undefined}
        onFocus={onSelect}
        onClick={onSelect}
        className={`grid w-full grid-cols-[2rem_minmax(0,1fr)] gap-x-2.5 border-0 border-l-[3px] bg-transparent px-3.5 py-3.5 text-left transition-colors ${
          selected ? 'border-l-accent-soft' : 'border-l-transparent'
        }`}
      >
        <span
          className={`mt-0.5 inline-flex size-6 items-center justify-center rounded-md text-meta font-bold tabular-nums ${
            selected
              ? 'bg-accent-bg text-accent-bright shadow-[inset_0_0_0_1px_var(--color-accent-border)]'
              : 'bg-sunk text-muted'
          }`}
          aria-label={`Priority ${rank}`}
        >
          {rank}
        </span>
        <span className="block min-w-0">
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1.5">
            <span className="font-semibold text-ink">
              {summary.creator_name} with {summary.brand_name}
            </span>
            <StatusTag tone={statusTone(summary.status)}>{sentenceCase(summary.status)}</StatusTag>
            {changed ? (
              <StatusTag tone="accent">New message</StatusTag>
            ) : (
              summary.changed_since_review && (
                <StatusTag tone="info">Changed since your review</StatusTag>
              )
            )}
            {mode && mode !== 'full' && (
              <StatusTag tone="warn">{engineModeLabel(mode)}</StatusTag>
            )}
          </span>

          <span className="mt-1.5 block text-body text-ink/95">{headline}</span>

          {next && (
            <span className="mt-1 inline-flex items-center gap-1 text-meta text-accent-bright">
              <Sparkles className="size-3.5 shrink-0 text-accent-soft" aria-hidden="true" />
              <span>Next: {actionLabel(next)}</span>
            </span>
          )}

          {record?.outdated && (
            <span className="mt-1.5 block">
              <StatusTag tone="warn">Diagnosis out of date</StatusTag>
            </span>
          )}

          <span className="mt-2 flex flex-wrap items-center gap-x-3.5 gap-y-1 text-meta text-muted tabular-nums">
            {valueInfo.current != null && (
              <span className="inline-flex flex-wrap items-baseline gap-1.5 font-medium text-ink">
                <span>{money(valueInfo.current)}</span>
                {valueInfo.revised && valueInfo.initial != null && (
                  <span className="text-micro font-normal text-subtle">
                    (initial {money(valueInfo.initial)})
                  </span>
                )}
              </span>
            )}
            <span>{sentenceCase(summary.stage)}</span>
            {dueAt && (
              <span className="inline-flex items-center gap-1">
                <Clock className="size-3.5 text-subtle" aria-hidden="true" />
                Due {dayTime(dueAt)}
              </span>
            )}
            {missing && <span className="text-warn">No record in this data</span>}
            <span
              className="ml-auto hidden items-center gap-1.5 text-micro text-subtle sm:inline-flex"
              title={`Heuristic urgency ${summary.urgency.toFixed(2)}`}
            >
              <span className="meter w-14 shrink-0" aria-hidden="true">
                <span
                  className={`meter-fill ${
                    summary.urgency >= 0.72
                      ? 'meter-fill-block'
                      : summary.urgency >= 0.5
                        ? 'meter-fill-warn'
                        : ''
                  }`}
                  style={{ width: `${Math.round(summary.urgency * 100)}%` }}
                />
              </span>
              <span>{summary.urgency.toFixed(2)}</span>
            </span>
          </span>
        </span>
      </button>

      {selected && (record || !missing) && (
        <div className="flex flex-wrap items-center gap-3 px-3.5 pb-3.5 pl-14 wide:hidden">
          {record?.decision && (
            <a className="btn btn-primary btn-small" href={paths.decision(summary.id)}>
              Review the decision
            </a>
          )}
          <a className="link text-meta" href={paths.deal(summary.id)}>
            Open the deal
          </a>
        </div>
      )}
    </li>
  );
}

function Preview({
  row,
  valueInfo,
  loading,
}: {
  row: Row;
  valueInfo: RowValueInfo;
  loading: boolean;
}) {
  const { summary, record, missing } = row;
  const title = `${summary.creator_name} with ${summary.brand_name}`;

  if (loading) {
    return (
      <section className="sheet self-start p-6" aria-label={title}>
        <Loading what="the deal preview" rows={2} />
      </section>
    );
  }
  if (!record) {
    return (
      <section className="sheet self-start p-6" aria-label={title}>
        <p className="eyebrow">Queue summary only</p>
        <h2 className="mt-1">{title}</h2>
        <p className="mt-2 text-ink">{engineText(summary.attention_reason)}.</p>
        {summary.next_action && (
          <p className="mt-3 text-meta">
            <span className="text-muted">Next step on the queue entry: </span>
            <span className="font-semibold text-ink">{actionLabel(summary.next_action)}</span>
          </p>
        )}
        <p className="mt-3 text-meta text-muted">
          {missing ?? 'The record for this deal could not be loaded.'} Only the queue entry is known,
          so no positions or evidence are shown.
        </p>
      </section>
    );
  }

  const { detail, events, decision, outdated } = record;
  const { state } = detail;
  const next = decision && !outdated ? recommendedAction(decision) : null;
  const due = nextDue(state);
  const terms = termPositions({
    deal: detail.deal,
    creator: detail.creator,
    claims: state.claims ?? [],
    events,
  });

  return (
    <section
      className="sheet-accent self-start p-5 sm:p-6 wide:sticky wide:top-[5.25rem]"
      aria-label={title}
    >
      {/* Top Deal Context Metadata */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-meta font-medium text-muted">{title}</span>
          <StatusTag tone={statusTone(summary.status)}>{sentenceCase(summary.status)}</StatusTag>
          <StatusTag>{sentenceCase(state.stage)}</StatusTag>
        </div>
        {valueInfo.current != null && (
          <span className="inline-flex items-center gap-1.5 rounded-md border border-line bg-sunk px-2.5 py-0.5 text-meta font-semibold text-ink tabular-nums">
            <DollarSign className="size-3.5 text-accent-soft" aria-hidden="true" />
            <span>{money(valueInfo.current).replace(/^\$/, '')}</span>
            {valueInfo.revised && valueInfo.initial != null && (
              <span className="text-micro font-normal text-subtle">
                current · initial {money(valueInfo.initial)}
              </span>
            )}
          </span>
        )}
      </div>

      <h2 className="mt-3">
        {outdated ? 'This deal changed after its last diagnosis' : diagnosisHeadline(decision)}
      </h2>

      {outdated && (
        <p className="mt-3 rounded-lg border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/80 p-3.5 text-meta text-ink">
          The last diagnosis and next step were written before the newest message, so they are not
          repeated here. The positions below are current.
        </p>
      )}

      {decision && !outdated && (
        <div className="mt-2.5 flex flex-wrap items-center gap-3 text-meta text-muted">
          <span>Evidence for the diagnosis: {strength(decision.confidence)}</span>
          <span className="meter w-24 shrink-0" aria-hidden="true">
            <span
              className="meter-fill"
              style={{ width: `${Math.round(decision.confidence * 100)}%` }}
            />
          </span>
        </div>
      )}

      {!outdated && <EngineNotice decision={decision} />}

      {(state.waiting_on ?? []).map((w) => (
        <div
          key={`${w.party}${w.reason}`}
          className="mt-4 rounded-lg border border-line bg-sunk/80 px-3.5 py-2.5 text-meta"
        >
          <p className="text-ink">
            <span className="font-semibold text-accent-bright">
              Waiting on{' '}
              {w.party === 'brand'
                ? summary.brand_name
                : w.party === 'creator'
                  ? summary.creator_name
                  : 'you'}
              :
            </span>{' '}
            {w.reason}
            {w.since ? `, since ${dayTime(w.since)}` : ''}.
          </p>
          <CaveatNotes text={w.reason} />
        </div>
      ))}

      {terms.length > 0 && (
        <div className="sheet-sunk mt-4 p-4">
          <p className="eyebrow mb-3">Live negotiation positions</p>
          <TermGap
            terms={terms}
            parties={partiesOf(detail)}
            events={events}
            dealId={summary.id}
            compact
          />
        </div>
      )}

      <dl className="mt-4 space-y-3">
        {!outdated && (
          <div className="rounded-xl border border-accent-border/75 bg-accent-bg/45 p-4">
            <dt className="eyebrow text-accent-bright">Proposed next step</dt>
            <dd className="m-0 mt-1.5 font-semibold text-ink">
              {next
                ? next.description
                : 'No action is recommended. Open the decision for the reasons.'}
            </dd>
          </div>
        )}
        {due && (
          <div className="flex items-start gap-2.5 rounded-lg border border-line bg-sunk/70 px-3.5 py-2.5 text-meta">
            <Clock className="mt-0.5 size-4 shrink-0 text-warn" aria-hidden="true" />
            <div>
              <dt className="inline font-semibold text-muted">Deadline: </dt>
              <dd className="m-0 inline text-ink">
                {due.summary}. {dueText(due)}.
              </dd>
            </div>
          </div>
        )}
      </dl>

      <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-line pt-4">
        {decision && (
          <a className="btn btn-primary" href={paths.decision(summary.id)}>
            <span>Review the decision</span>
            <ArrowRight className="size-4" aria-hidden="true" />
          </a>
        )}
        <a className="btn btn-quiet" href={paths.deal(summary.id)}>
          Open the deal
        </a>
      </div>
    </section>
  );
}
