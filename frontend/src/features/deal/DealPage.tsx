/** "What is preventing movement?" Lens, diagnosis, facts, policies, and source timeline. */
import { ArrowLeft, ArrowRight, CheckCheck, Clock, Shield, Sparkles } from 'lucide-react';
import type { Claim, DealStatus, EvidenceRef } from '../../api/contracts.gen';
import { useDeal, useDecision } from '../../app/data';
import { rescueState } from '../../app/rescue';
import { paths, type Route } from '../../app/router';
import { useDesk } from '../../app/store';
import { Failure, Loading } from '../../components/AsyncState';
import { EngineNotice } from '../../components/EngineNotice';
import { partiesOf } from '../../components/EvidenceQuote';
import { StaleNotice } from '../../components/StaleNotice';
import { StatusTag, type Tone } from '../../components/StatusTag';
import { uniqueRefs } from '../../lib/evidence';
import { ViabilityPanel } from '../viability';
import { money, sentenceCase, strength } from '../../lib/format';
import { Blockers } from './Blockers';
import { EventRecord } from './EventRecord';
import { Facts } from './Facts';
import { Lenses } from './Lenses';
import { Policies } from './Policies';
import { RecordMessage } from './RecordMessage';
import { diagnosisHeadline, dueText, nextDue } from './summary';

const statusTone = (status: DealStatus): Tone => {
  if (status === 'at_risk' || status === 'lost') return 'block';
  if (status === 'stalled') return 'warn';
  if (status === 'active' || status === 'won') return 'pass';
  return 'plain';
};

export function DealPage({ route }: { route: Extract<Route, { page: 'deal' }> }) {
  const { dealId } = route;
  const deal = useDeal(dealId);
  const decision = useDecision(dealId);
  const { markSeen, changed, source, pins } = useDesk();

  if (deal.error) return <Failure error={deal.error} what="this deal" retry={deal.retry} />;
  if (decision.error) return <Failure error={decision.error} what="the diagnosis" retry={decision.retry} />;
  if (!deal.data || !decision.data) return <Loading what="the deal" />;

  const { detail, events } = deal.data;
  const { shown } = decision.data;
  const rescue = rescueState({ source, pins }, dealId, detail, events, decision.data);
  const { state, creator, brand } = detail;
  const parties = partiesOf(detail);
  const due = nextDue(state);
  const initialValue = detail.deal.value_cents ?? null;
  const value = state.value_cents ?? initialValue;
  const valueRevised = value != null && initialValue != null && value !== initialValue;

  const quotes: EvidenceRef[] = uniqueRefs([
    ...(state.claims ?? []).flatMap((c: Claim) => c.evidence ?? []),
    ...(state.dependencies ?? []).flatMap((d) => d.evidence ?? []),
    ...(shown?.diagnosis.hypotheses ?? []).flatMap((h) => h.evidence ?? []),
  ]);

  const healthyWait = shown?.diagnosis.status === 'no_active_blocker';
  const abstaining = shown?.diagnosis.status === 'insufficient_evidence';

  return (
    <>
      {/* Breadcrumb navigation */}
      <div className="mb-4 flex flex-wrap items-center gap-3 text-meta">
        {route.fromDecision ? (
          <a className="link" href={paths.decision(dealId)}>
            <ArrowLeft className="size-3.5" aria-hidden="true" />
            <span>Back to the decision</span>
          </a>
        ) : (
          <a className="link" href={paths.operations}>
            <ArrowLeft className="size-3.5" aria-hidden="true" />
            <span>Back to Operations</span>
          </a>
        )}
      </div>

      <StaleNotice
        dealId={dealId}
        view={decision.data}
        events={events}
        serverStale={rescue.serverStale}
        detail={detail}
      />

      {/* Executive Deal Hero Banner */}
      <header className="sheet-accent p-5 sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2 text-meta">
              <span className="inline-flex items-center gap-1.5 font-medium text-creator-text">
                <span className="marker-inline marker-creator" aria-hidden="true" />
                {creator.name}
              </span>
              <span className="text-subtle">with</span>
              <span className="inline-flex items-center gap-1.5 font-medium text-brand">
                <span className="marker-inline marker-brand" aria-hidden="true" />
                {brand.name}
              </span>
              {detail.deal.title && (
                <>
                  <span className="text-line-strong" aria-hidden="true">
                    /
                  </span>
                  <span className="text-muted">{detail.deal.title}</span>
                </>
              )}
            </div>

            <h1 className="mt-2">{diagnosisHeadline(shown)}</h1>

            {healthyWait && (
              <p className="mt-2 text-body text-pass">
                Healthy progress state — no active blocker requires intervention right now.
              </p>
            )}
            {abstaining && (
              <p className="mt-2 text-body text-warn">
                Abstaining from naming a root cause until missing facts are confirmed on the record.
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {shown && (
              <a className="btn btn-primary" href={paths.decision(dealId)}>
                <Sparkles className="size-4" aria-hidden="true" />
                <span>Review the decision</span>
                <ArrowRight className="size-4" aria-hidden="true" />
              </a>
            )}
            {changed.has(dealId) && (
              <button
                type="button"
                className="btn btn-quiet"
                onClick={() => markSeen(dealId)}
              >
                <CheckCheck className="size-4 text-accent-soft" aria-hidden="true" />
                <span>Mark new message as read</span>
              </button>
            )}
          </div>
        </div>

        {/* Structured Commercial Telemetry Strip */}
        <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-2.5 border-t border-line pt-4 text-meta">
          <StatusTag tone={statusTone(state.status)}>{sentenceCase(state.status)}</StatusTag>
          <span className="text-muted">
            Stage: <strong className="font-medium text-ink">{sentenceCase(state.stage).toLowerCase()}</strong>
          </span>
          {value != null && (
            <span className="text-muted tabular-nums">
              {valueRevised ? 'Current value: ' : 'Value: '}
              <strong className="font-semibold text-ink">{money(value)}</strong>
              {valueRevised && initialValue != null && (
                <span className="ml-1.5 text-subtle">(initial offer {money(initialValue)})</span>
              )}
            </span>
          )}
          {creator.rate_floor_cents != null && (
            <span className="text-muted tabular-nums">
              Rate floor: <strong className="font-medium text-ink">{money(creator.rate_floor_cents)}</strong>
            </span>
          )}
          {due && (
            <span className="inline-flex items-center gap-1.5 text-warn tabular-nums">
              <Clock className="size-3.5" aria-hidden="true" />
              <span>{dueText(due)}</span>
            </span>
          )}
          {shown && (
            <span className="inline-flex items-center gap-2 text-muted tabular-nums">
              <span>Evidence: {strength(shown.confidence)}</span>
              <span className="meter w-16" aria-hidden="true">
                <span
                  className="meter-fill"
                  style={{ width: `${Math.round(shown.confidence * 100)}%` }}
                />
              </span>
            </span>
          )}
          {source.kind === 'http' && (
            <a
              href="#policies-title"
              onClick={(e) => {
                e.preventDefault();
                document.getElementById('policies-title')?.scrollIntoView({ behavior: 'smooth' });
              }}
              className="link ml-auto text-meta"
            >
              <Shield className="size-3.5" aria-hidden="true" />
              <span>Jump to policies</span>
            </a>
          )}
        </div>

        <EngineNotice decision={shown} />
      </header>

      {/* Main Split Workspace: Analysis left, Source Timeline + Recorder right */}
      <div className="mt-6 grid items-start gap-6 wide:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <div className="min-w-0 space-y-6">
          <Lenses key={shown?.id ?? 'none'} detail={detail} events={events} decision={shown} />
          <ViabilityPanel
            detail={detail}
            events={events}
            decision={shown}
            stale={rescue.stale}
            provenance={rescue.context?.provenance ?? (source.kind === 'http' ? 'live' : 'contract-fixture')}
          />
          {shown && (
            <Blockers diagnosis={shown.diagnosis} events={events} parties={parties} dealId={dealId} />
          )}
          <Facts detail={detail} events={events} />
          <Policies dealId={dealId} />
        </div>
        <div className="min-w-0 space-y-6">
          <EventRecord events={events} quotes={quotes} parties={parties} highlight={route.event} />
          {source.kind === 'http' && <RecordMessage dealId={dealId} />}
        </div>
      </div>
    </>
  );
}
