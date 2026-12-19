/** The primary blocker with both sides' words, then what else is in play. */
import { ChevronDown } from 'lucide-react';
import type {
  BlockerHypothesis,
  DiagnosisResult,
  Event,
  EvidenceRef,
} from '../../api/contracts.gen';
import { CaveatNotes } from '../../components/Caveats';
import { EvidenceQuote, type Parties } from '../../components/EvidenceQuote';
import { StatusTag } from '../../components/StatusTag';
import { sentenceCase, strength } from '../../lib/format';
import { blockerLabel, causalRoleLabel } from '../../lib/labels';

interface Props {
  diagnosis: DiagnosisResult;
  events: Event[];
  parties: Parties;
  dealId: string;
}

export function Blockers({ diagnosis, events, parties, dealId }: Props) {
  const hypotheses = [...(diagnosis.hypotheses ?? [])].sort((a, b) => b.confidence - a.confidence);
  const healthy = diagnosis.status === 'no_active_blocker';
  const insufficient =
    healthy || diagnosis.status === 'insufficient_evidence' || !diagnosis.primary_code;
  const primary = insufficient
    ? undefined
    : hypotheses.find((h) => h.code === diagnosis.primary_code);
  const rest = hypotheses.filter((h) => h !== primary);
  const shared = { events, parties, dealId };

  return (
    <section aria-labelledby="blockers-title" className="sheet p-5 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <p className="eyebrow">Diagnosis</p>
          <h2 id="blockers-title" className="mt-0.5">
            What is blocking it
          </h2>
        </div>
        {healthy && <StatusTag tone="pass">Healthy wait</StatusTag>}
        {!healthy && insufficient && <StatusTag tone="warn">Insufficient evidence</StatusTag>}
      </div>

      {primary ? (
        <Hypothesis hypothesis={primary} primary {...shared} />
      ) : (
        <p className="mt-3 rounded-lg border border-line bg-sunk/70 p-3.5 text-body text-ink">
          {healthy
            ? 'Nothing is blocking this deal at the moment.'
            : 'No primary blocker is named, because the record does not support one yet.'}
        </p>
      )}

      {rest.length > 0 && (
        <div className="mt-6 border-t border-line pt-5">
          <h3 className="eyebrow">
            {primary ? 'Also in play' : healthy ? 'Also noted' : 'Possibilities, none established'}
          </h3>
          <div className="mt-3 space-y-2.5">
            {rest.map((h) => (
              <Hypothesis key={h.code} hypothesis={h} {...shared} />
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

type HypothesisProps = Omit<Props, 'diagnosis'> & {
  hypothesis: BlockerHypothesis;
  primary?: boolean;
};

function Hypothesis({ hypothesis, primary, events, parties, dealId }: HypothesisProps) {
  const actorOf = (ref: EvidenceRef) => events.find((e) => e.id === ref.event_id)?.actor;
  const evidence = hypothesis.evidence ?? [];
  const sides = [
    { key: 'brand', refs: evidence.filter((r) => actorOf(r) === 'brand') },
    { key: 'creator', refs: evidence.filter((r) => actorOf(r) === 'creator') },
  ];
  const other = evidence.filter((r) => !['brand', 'creator'].includes(actorOf(r) ?? ''));
  const quote = (ref: EvidenceRef) => (
    <EvidenceQuote
      key={`${ref.event_id}${ref.quote}`}
      reference={ref}
      events={events}
      parties={parties}
      dealId={dealId}
      showStance
    />
  );

  const body = (
    <div className="mt-3">
      <p className="text-body text-ink">{hypothesis.rationale}</p>
      <CaveatNotes text={hypothesis.rationale} />

      {sides.some((s) => s.refs.length > 0) && (
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {sides.map(
            (side) =>
              side.refs.length > 0 && (
                <div key={side.key} className="space-y-3">
                  {side.refs.map(quote)}
                </div>
              ),
          )}
        </div>
      )}
      {other.length > 0 && <div className="mt-3 space-y-3">{other.map(quote)}</div>}
      {!evidence.length && (
        <p className="mt-2 text-meta text-muted">No source quote is attached to this.</p>
      )}
      {!!hypothesis.rule_signals?.length && (
        <div className="mt-4 flex flex-wrap items-center gap-1.5 text-meta">
          <span className="text-subtle">Rules that fired:</span>
          {hypothesis.rule_signals.map((signal) => (
            <span
              key={signal}
              className="rounded border border-line bg-sunk px-2 py-0.5 text-micro text-muted"
            >
              {sentenceCase(signal.replace(':', ': ').replaceAll('_', ' ')).toLowerCase()}
            </span>
          ))}
        </div>
      )}
    </div>
  );

  const heading = (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span className="font-semibold text-ink">{blockerLabel(hypothesis.code)}</span>
      {hypothesis.causal_role && (
        <StatusTag tone={hypothesis.causal_role === 'root_cause' ? 'accent' : 'plain'}>
          {causalRoleLabel(hypothesis.causal_role)}
        </StatusTag>
      )}
      <span className="text-meta font-normal text-muted tabular-nums">
        {strength(hypothesis.confidence)}
      </span>
    </span>
  );

  if (primary) {
    return (
      <div className="mt-4 rounded-xl border border-accent-border/60 bg-accent-bg/25 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3>{heading}</h3>
          <span className="meter w-20" aria-hidden="true">
            <span
              className="meter-fill"
              style={{ width: `${Math.round(hypothesis.confidence * 100)}%` }}
            />
          </span>
        </div>
        {body}
      </div>
    );
  }

  return (
    <details className="group rounded-lg border border-line bg-sunk/50 px-4 py-3">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-2">
        {heading}
        <ChevronDown
          className="size-4 shrink-0 text-muted transition-transform group-open:rotate-180"
          aria-hidden="true"
        />
      </summary>
      {body}
    </details>
  );
}
