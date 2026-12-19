/** Preference adaptation: facts and hard policies stay identical; bounded scoped weights move. */
import { ArrowDown, ArrowUp, Play, SlidersHorizontal } from 'lucide-react';
import { useState } from 'react';
import type { Decision, FeedbackResponse, PreferenceSnapshot } from '../../api/contracts.gen';
import { useDesk } from '../../app/store';
import { StatusTag } from '../../components/StatusTag';
import { groupCandidates } from '../../lib/decision';
import { sentenceCase } from '../../lib/format';
import { actionLabel, objectiveLabel } from '../../lib/labels';
import { feedbackChanges, objectiveKeys } from '../../lib/ranking';

export function PreferencesChanged({
  snapshot,
  decision,
}: {
  snapshot: PreferenceSnapshot;
  decision: Decision;
}) {
  const { source, feedback, recordFeedback, announce } = useDesk();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const updates = snapshot.updates ?? [];
  const sample = source.demo?.sampleFeedback;
  const canReplay =
    !!sample &&
    updates.length === 0 &&
    decision.id === sample.decisionId &&
    (decision.status ?? 'proposed') === 'proposed' &&
    decision.candidates.some((c) => c.id === sample.candidateId);

  const replay = async () => {
    if (!sample) return;
    setBusy(true);
    setError(undefined);
    try {
      const response = await source.submitFeedback(decision.id, sample.request, sample.candidateId);
      recordFeedback({
        dealId: decision.deal_id,
        candidateId: sample.candidateId,
        previous: decision,
        before: snapshot,
        response,
      });
      announce('Sample feedback recorded. Ranking weights changed.');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'The feedback could not be recorded.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="sheet min-w-0 p-5 sm:p-6" aria-labelledby="preferences-changed">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="eyebrow flex items-center gap-1.5 text-accent-bright">
            <SlidersHorizontal className="size-3.5" aria-hidden="true" />
            <span>Adjusted to your preferences</span>
          </p>
          <h2 id="preferences-changed" className="mt-0.5">
            Preferences changed
          </h2>
        </div>
        <StatusTag tone={updates.length > 0 ? 'accent' : 'plain'}>
          {snapshot.version}
        </StatusTag>
      </div>
      <p className="mt-1.5 text-meta text-muted">
        Your feedback moves ranking weights. It never changes a fact or a hard policy.
      </p>

      {/* Current Weight Distribution Bar */}
      <div className="mt-4 rounded-xl border border-line bg-sunk/70 p-3.5">
        <div className="flex items-baseline justify-between gap-2 text-micro text-muted">
          <span className="font-semibold uppercase tracking-[0.05em]">
            Active weight allocation
          </span>
          <span className="tabular-nums">6 objectives · sum = 1.00</span>
        </div>
        <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
          {objectiveKeys.map((key) => {
            const w = snapshot.weights[key];
            return (
              <div key={key} className="text-micro">
                <div className="flex justify-between gap-2">
                  <span className="truncate text-muted">{objectiveLabel(key)}</span>
                  <span className="font-semibold text-ink tabular-nums">
                    {(w * 100).toFixed(0)}%
                  </span>
                </div>
                <div className="meter mt-1" aria-hidden="true">
                  <div className="meter-fill" style={{ width: `${Math.round(w * 100)}%` }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {updates.length === 0 ? (
        <div className="mt-4 rounded-xl border border-dashed border-line-strong bg-sunk/60 p-4">
          <p className="text-body text-ink">
            No feedback has moved the weights yet (version {snapshot.version}).
          </p>
          {canReplay && (
            <>
              {sample.request.note && (
                <p className="mt-2 text-meta text-muted">Sample reason: {sample.request.note}</p>
              )}
              <button
                type="button"
                className="btn btn-primary mt-3"
                onClick={replay}
                disabled={busy}
              >
                <Play className="size-4" aria-hidden="true" />
                <span>Replay the sample feedback: weigh revenue above speed</span>
              </button>
            </>
          )}
          {sample && !canReplay && (
            <p className="mt-2 text-meta text-muted">
              The sample feedback applies to the first recommendation. Reset the demo to replay it.
            </p>
          )}
          {error && (
            <p role="alert" className="mt-2 text-meta text-block">
              {error}
            </p>
          )}
        </div>
      ) : (
        <>
          <div className="mt-4 overflow-x-auto">
            <table className="table">
              <caption className="pb-2 text-left text-meta text-muted">
                Weights, now version {snapshot.version}. The six always add to 1.
              </caption>
              <thead>
                <tr>
                  <th scope="col">Objective</th>
                  <th scope="col">Before</th>
                  <th scope="col">Now</th>
                  <th scope="col">Why &amp; scope</th>
                </tr>
              </thead>
              <tbody>
                {objectiveKeys.map((key) => {
                  const update = updates.filter((u) => u.key === key);
                  const before = update[0]?.before ?? snapshot.weights[key];
                  const after = snapshot.weights[key];
                  const delta = after - before;
                  const moved = Math.abs(delta) >= 0.0005;
                  const scopes = [...new Set(update.map((u) => u.scope).filter(Boolean))];
                  return (
                    <tr key={key}>
                      <th scope="row" className="font-normal">
                        {objectiveLabel(key)}
                      </th>
                      <td className="text-muted tabular-nums">{before.toFixed(2)}</td>
                      <td className="tabular-nums">
                        <span className={moved ? 'font-semibold text-accent-bright' : 'text-ink'}>
                          {after.toFixed(2)}
                        </span>
                        {moved && (
                          <span
                            className={`ml-1.5 text-micro font-semibold ${
                              delta > 0 ? 'text-pass' : 'text-warn'
                            }`}
                          >
                            ({delta > 0 ? '+' : ''}
                            {delta.toFixed(2)})
                          </span>
                        )}
                      </td>
                      <td className="text-meta">
                        {update.length > 0 ? (
                          <div className="space-y-1">
                            {scopes.length > 0 && (
                              <div className="flex flex-wrap gap-1">
                                {scopes.map((sc) => (
                                  <StatusTag key={sc} tone="info">
                                    {sentenceCase(sc!)} scope
                                  </StatusTag>
                                ))}
                              </div>
                            )}
                            <p className="text-ink">
                              {update.map((u) => u.explanation).join(' ')}
                            </p>
                          </div>
                        ) : (
                          <span className="text-subtle">Unchanged</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {feedback?.response.next_decision ? (
            <OrderChange
              before={feedback.previous}
              after={feedback.response.next_decision}
              response={feedback.response}
            />
          ) : (
            <p className="mt-4 text-meta text-muted">
              The before and after order is shown when the feedback is given in this session.
            </p>
          )}
        </>
      )}
    </section>
  );
}

interface OrderChangeProps {
  before: Decision;
  after: Decision;
  response: FeedbackResponse;
}

function OrderChange({ before, after, response }: OrderChangeProps) {
  const { source } = useDesk();
  const changes = feedbackChanges(before, response);
  const diff = response.diff;
  const reordered = changes.some((c) => c.before_rank !== c.after_rank);
  const nameOf = new Map(
    groupCandidates(after).ranked.map((r) => [r.candidate.id, actionLabel(r.candidate.type)]),
  );
  const score = (value: number | null | undefined) => (value == null ? '—' : value.toFixed(3));

  return (
    <div className="mt-5 border-t border-line pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-body font-semibold">Order of options</h3>
        <StatusTag tone={reordered ? 'accent' : 'info'}>
          {reordered ? 'Order changed' : 'Order unchanged'}
        </StatusTag>
      </div>
      <p className="mt-1.5 text-meta text-ink">
        {reordered
          ? 'At least one option moved.'
          : 'Scores moved, but this one update is too small to swap any two options.'}
      </p>
      {diff && <p className="mt-1.5 text-meta text-muted">{diff.summary}</p>}
      {diff?.change_kind === 'preference' && (
        <p className="mt-1 text-micro text-subtle">
          A preference change only: the engine reports the same deal record before and after.
        </p>
      )}
      {diff?.change_kind === 'mixed' && (
        <p className="mt-1 text-micro text-warn">
          Deal facts also changed between these two decisions.
        </p>
      )}

      <div className="mt-3 overflow-x-auto">
        <table className="table">
          <caption className="sr-only">Ranking score and position before and after</caption>
          <thead>
            <tr>
              <th scope="col">Option</th>
              <th scope="col">Position</th>
              <th scope="col">Score before</th>
              <th scope="col">Score now</th>
            </tr>
          </thead>
          <tbody>
            {changes.map((c) => {
              const movedUp =
                c.before_rank != null && c.after_rank != null && c.after_rank < c.before_rank;
              const movedDown =
                c.before_rank != null && c.after_rank != null && c.after_rank > c.before_rank;
              return (
                <tr key={c.candidate_id}>
                  <th scope="row" className="font-normal">
                    {nameOf.get(c.candidate_id) ?? c.candidate_id}
                  </th>
                  <td className="tabular-nums">
                    <span className="inline-flex items-center gap-1">
                      <span>
                        {c.before_rank ?? '—'} to {c.after_rank ?? '—'}
                      </span>
                      {movedUp && <ArrowUp className="size-3.5 text-pass" aria-hidden="true" />}
                      {movedDown && <ArrowDown className="size-3.5 text-warn" aria-hidden="true" />}
                    </span>
                  </td>
                  <td className="text-muted tabular-nums">{score(c.before_score)}</td>
                  <td className="font-medium text-ink tabular-nums">{score(c.after_score)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {source.notesFor(after).provenance === 'recomputed' && (
        <p className="mt-2 text-micro text-subtle">
          Recomputed in your browser from the sample component scores. No engine ran.
        </p>
      )}
    </div>
  );
}
