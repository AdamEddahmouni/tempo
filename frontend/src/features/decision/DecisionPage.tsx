/** "What next, and what else is possible?" Ranked options beside the full decision workspace and tradeoff matrix. */
import { ArrowLeft, CheckCircle2, Compass, GitCompare, Sparkles } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import type { Decision, DecisionStatus, Event } from '../../api/contracts.gen';
import type { Provenance } from '../../api/source';
import { useDeal, useDecision } from '../../app/data';
import { rescueState, type RescueContext } from '../../app/rescue';
import { paths } from '../../app/router';
import { useDesk } from '../../app/store';
import { Empty, Failure, Loading } from '../../components/AsyncState';
import { CaveatNotes } from '../../components/Caveats';
import { EngineNotice } from '../../components/EngineNotice';
import { partiesOf, type Parties } from '../../components/EvidenceQuote';
import { StaleNotice } from '../../components/StaleNotice';
import { StatusTag } from '../../components/StatusTag';
import { groupCandidates, recommendedAction } from '../../lib/decision';
import { dayTime, strength } from '../../lib/format';
import { actionLabel, engineText, reasonLabels } from '../../lib/labels';
import { feedbackChanges } from '../../lib/ranking';
import { diagnosisHeadline } from '../deal/summary';
import { ActionDetail } from './ActionDetail';
import { ActionList } from './ActionList';
import { ApprovalBar, type ScopeTargets } from './ApprovalBar';
import { RecommendationPlan } from './RecommendationPlan';
import { Tradeoff } from './Tradeoff';

const provenance: Record<Provenance, [tag: string, detail: string]> = {
  'contract-fixture': ['Demo data', 'A shared sample decision, not produced by a running engine.'],
  illustrative: ['Illustrative', 'Written for this demo. No engine produced it.'],
  recomputed: ['Recomputed here', 'The sample scores, re-weighted in your browser after your feedback.'],
  live: ['Live', 'Produced by the decision engine.'],
};

const statusBadge: Record<
  Exclude<DecisionStatus, 'proposed'>,
  { label: string; tone: 'pass' | 'warn' | 'info' }
> = {
  approved: { label: 'Approved (simulated)', tone: 'pass' },
  edited: { label: 'Edited (simulated)', tone: 'pass' },
  rejected: { label: 'Rejected', tone: 'warn' },
  superseded: { label: 'Superseded', tone: 'info' },
};

export function DecisionPage({ dealId }: { dealId: string }) {
  const { source, pin, pins } = useDesk();
  const deal = useDeal(dealId);
  const decision = useDecision(dealId);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string>();

  if (deal.error) return <Failure error={deal.error} what="this deal" retry={deal.retry} />;
  if (decision.error) return <Failure error={decision.error} what="the decision" retry={decision.retry} />;
  if (!deal.data || !decision.data) return <Loading what="the decision" />;

  const { detail, events } = deal.data;
  const { shown, latest } = decision.data;

  if (!shown) {
    const run = async () => {
      setRunning(true);
      setRunError(undefined);
      try {
        pin(dealId, (await source.runDecision(dealId)).id);
      } catch (cause) {
        setRunError(cause instanceof Error ? cause.message : 'The recommendation could not be produced.');
      } finally {
        setRunning(false);
      }
    };
    return (
      <Empty title="No recommendation yet">
        <p>Tempo will diagnose this deal and rank the options for you.</p>
        {runError && (
          <p role="alert" className="mt-2 text-block">
            {runError}
          </p>
        )}
        <button type="button" className="btn btn-primary mt-4" onClick={run} disabled={running}>
          <Sparkles className="size-4" aria-hidden="true" />
          <span>{running ? 'Running…' : 'Get a recommendation'}</span>
        </button>
      </Empty>
    );
  }

  const rescue = rescueState({ source, pins }, dealId, detail, events, decision.data);
  const scopeTargets: ScopeTargets = {
    dealId: detail.deal.id,
    creatorId: detail.creator.id,
    brandId: detail.brand.id,
  };

  return (
    <>
      <StaleNotice
        dealId={dealId}
        view={decision.data}
        events={events}
        serverStale={rescue.serverStale}
        detail={detail}
      />
      <Body
        key={shown.id}
        decision={shown}
        latestDecisionId={latest?.id}
        events={events}
        parties={partiesOf(detail)}
        scopeTargets={scopeTargets}
        stale={rescue.stale}
        refreshing={rescue.refreshing}
        rescue={rescue.context}
      />
    </>
  );
}

interface BodyProps {
  decision: Decision;
  latestDecisionId?: string | null;
  events: Event[];
  parties: Parties;
  scopeTargets: ScopeTargets;
  stale: boolean;
  refreshing: boolean;
  rescue: RescueContext | null;
}

function Body({
  decision,
  latestDecisionId,
  events,
  parties,
  scopeTargets,
  stale,
  refreshing,
  rescue,
}: BodyProps) {
  const { source } = useDesk();
  const notes = source.notesFor(decision);
  const { ranked, blocked } = groupCandidates(decision);
  const recommended = recommendedAction(decision);
  const [selected, setSelected] = useState(recommended?.id ?? decision.candidates[0]?.id ?? '');
  const candidate = decision.candidates.find((c) => c.id === selected);
  const [tag, origin] = provenance[notes.provenance];
  const triggers = decision.explanation.what_would_change ?? [];
  const complex = (decision.diagnosis.hypotheses?.length ?? 0) > 1;
  const status = decision.status ?? 'proposed';
  const terminal = status !== 'proposed' ? statusBadge[status] : null;
  const paretoCount = (decision.ranking.pareto_candidate_ids ?? []).length;

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-3 text-meta">
        <a className="link" href={paths.deal(decision.deal_id)}>
          <ArrowLeft className="size-3.5" aria-hidden="true" />
          <span>Back to deal</span>
        </a>
        <span aria-hidden="true" className="text-line-strong">
          /
        </span>
        <a className="link" href={paths.operations}>
          Operations queue
        </a>
      </div>

      {/* Executive Decision Brief Header */}
      <header className="sheet-accent p-5 sm:p-6">
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5 text-meta">
          <span className="inline-flex items-center gap-1.5 font-medium text-creator-text">
            <span className="marker-inline marker-creator" aria-hidden="true" />
            {parties.creatorName}
          </span>
          <span className="text-subtle">with</span>
          <span className="inline-flex items-center gap-1.5 font-medium text-brand">
            <span className="marker-inline marker-brand" aria-hidden="true" />
            {parties.brandName}
          </span>
          <span aria-hidden="true" className="text-line-strong">
            ·
          </span>
          <a className="link" href={paths.deal(decision.deal_id)}>
            {diagnosisHeadline(decision)}
          </a>
        </div>

        <h1 className="mt-2">
          {recommended ? `${actionLabel(recommended.type)} next` : 'No action is recommended'}
        </h1>
        <p className="mt-2.5 text-lead text-ink/95">{engineText(decision.explanation.summary)}</p>
        <CaveatNotes text={decision.explanation.summary} />
        <EngineNotice decision={decision} />

        {/* Telemetry & Governance Strip */}
        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-line pt-4 text-meta">
          {terminal && <StatusTag tone={terminal.tone}>{terminal.label}</StatusTag>}
          <StatusTag tone="info">{tag}</StatusTag>
          <span className="text-muted">{origin}</span>
          <span className="text-muted tabular-nums">Made {dayTime(decision.created_at)}</span>
          <span className="inline-flex items-center gap-2 text-muted tabular-nums">
            <span>Evidence: {strength(decision.confidence)}</span>
            <span className="meter w-16" aria-hidden="true">
              <span
                className="meter-fill"
                style={{ width: `${Math.round(decision.confidence * 100)}%` }}
              />
            </span>
          </span>
          <span className="ml-auto hidden items-center gap-3 text-micro text-muted tabular-nums md:inline-flex">
            <span>{ranked.length} ranked</span>
            {paretoCount > 0 && (
              <span className="text-accent-bright">{paretoCount} Pareto-efficient</span>
            )}
            {blocked.length > 0 && <span className="text-block">{blocked.length} blocked</span>}
          </span>
        </div>
      </header>

      <Outcome dealId={decision.deal_id} />

      {/* Main Split Intelligence Workstation */}
      <div className="mt-6 grid items-start gap-6 wide:grid-cols-[minmax(0,4.5fr)_minmax(0,7.5fr)]">
        <ActionList decision={decision} selectedId={selected} onSelect={setSelected} />

        <div className="min-w-0 space-y-6">
          {candidate && (
            <>
              {/* Non-overlapping in-flow Command Dock — always reachable above detail */}
              <ApprovalBar
                key={`bar-${candidate.id}`}
                decision={decision}
                candidate={candidate}
                notes={notes}
                parties={parties}
                stale={stale}
                refreshing={refreshing}
                latestDecisionId={latestDecisionId}
                scopeTargets={scopeTargets}
              />

              <div className="sheet p-5 sm:p-6">
                <ActionDetail
                  key={candidate.id}
                  decision={decision}
                  candidate={candidate}
                  notes={notes}
                  events={events}
                  parties={parties}
                />
              </div>

              <Tradeoff ranked={ranked} selectedId={candidate.id} open={complex} />
            </>
          )}

          {rescue && (
            <RecommendationPlan context={rescue} selectedId={selected} onShowRecommended={setSelected} />
          )}

          {triggers.length > 0 && (
            <section className="sheet p-5 sm:p-6" aria-labelledby="change-title">
              <div className="flex items-center gap-2">
                <Compass className="size-4 text-accent-soft" aria-hidden="true" />
                <p className="eyebrow">
                  {stale ? 'Watch for · from an out-of-date recommendation' : 'Watch for'}
                </p>
              </div>
              <h2 id="change-title" className="mt-0.5">
                What would change this
              </h2>
              <ul className="m-0 mt-4 list-none space-y-3 p-0">
                {triggers.map((t) => (
                  <li
                    key={t.description}
                    className="rounded-lg border border-line bg-sunk/70 p-4"
                  >
                    <p className="font-semibold text-ink">{t.description}</p>
                    <dl className="m-0 mt-2 grid gap-2 text-meta sm:grid-cols-2">
                      <div>
                        <dt className="text-micro font-semibold tracking-[0.04em] text-muted uppercase">
                          Watch for
                        </dt>
                        <dd className="m-0 mt-0.5 text-ink">{t.if_observed}</dd>
                      </div>
                      <div>
                        <dt className="text-micro font-semibold tracking-[0.04em] text-accent-soft uppercase">
                          Then
                        </dt>
                        <dd className="m-0 mt-0.5 text-ink">{t.effect}</dd>
                      </div>
                    </dl>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </div>
    </>
  );
}

/** What the last piece of feedback did, stated plainly. */
function Outcome({ dealId }: { dealId: string }) {
  const { feedback, source } = useDesk();
  const ref = useRef<HTMLDivElement>(null);
  const recorded = feedback?.dealId === dealId ? feedback.response.feedback.id : undefined;
  // The button that was pressed may be gone, so focus lands on what it did.
  useEffect(() => {
    if (recorded) ref.current?.focus();
  }, [recorded]);
  if (!feedback || feedback.dealId !== dealId) return null;
  const { response, before, previous } = feedback;
  const after = response.preferences;
  const learned = after.version !== before.version;
  const verdict = response.feedback.verdict;
  const verb = { approve: 'approved', reject: 'rejected', edit: 'edited' }[verdict];
  const reordered = feedbackChanges(previous, response).some((c) => c.before_rank !== c.after_rank);
  const appliedScope = after.updates?.[0]?.scope;
  const terminalNoFollowup = response.next_decision === null && response.diff === null;

  return (
    <div
      ref={ref}
      tabIndex={-1}
      className="changed mt-5 rounded-xl border border-pass-border border-l-4 border-l-pass-solid bg-pass-bg/60 p-4"
      role="status"
    >
      <div className="flex items-start gap-3">
        <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-pass" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-ink">
            Recorded: you {verb} an option
            {verdict === 'approve'
              ? ''
              : ` (${reasonLabels[response.feedback.reason_code].toLowerCase()})`}
            . Nothing was sent.
          </p>
          {learned ? (
            <p className="mt-1.5 text-meta text-ink">
              Your ranking weights moved from {before.version} to {after.version}
              {appliedScope ? ` (${appliedScope} scope)` : ''}.{' '}
              {reordered ? 'The order of options changed.' : 'The order of options did not change.'}{' '}
              Hard policies are unaffected.{' '}
              <a className="link inline-flex items-center gap-1" href={paths.lab}>
                <GitCompare className="size-3.5" aria-hidden="true" />
                <span>See what changed</span>
              </a>
            </p>
          ) : (
            <p className="mt-1.5 text-meta text-muted">
              {source.kind === 'fixtures'
                ? 'The demo data holds one learned update, for rejecting the limited-usage proposal because your preference changed. No weights changed here.'
                : terminalNoFollowup && (verdict === 'approve' || verdict === 'edit')
                  ? verdict === 'edit'
                    ? 'Your edit passed every hard policy check and is recorded as a simulated decision. No new recommendation was created, and no weights changed.'
                    : 'Your approval is recorded as a simulated decision. No new recommendation was created, and no weights changed.'
                  : 'No weights changed.'}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
