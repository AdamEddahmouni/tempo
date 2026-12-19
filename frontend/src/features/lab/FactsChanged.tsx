/** Factual adaptation: a new event changed what is true, while objective weights stayed constant. */
import { ArrowDown, ArrowRight, ArrowUp, FileDiff, Play } from 'lucide-react';
import type { Decision, DecisionDiff } from '../../api/contracts.gen';
import { useAsync } from '../../app/data';
import { useDesk } from '../../app/store';
import { Failure, Loading } from '../../components/AsyncState';
import { StatusTag } from '../../components/StatusTag';
import { blockingChecks, groupCandidates, recommendedAction } from '../../lib/decision';
import { actionLabel, blockerChangeLabel, factValue, fieldLabel } from '../../lib/labels';
import type { JsonValueLike } from '../../lib/types';

export function FactsChanged({ dealId }: { dealId: string }) {
  const { source, diffs, playReply, demoBusy, demoError, replied } = useDesk();
  const diff = diffs[dealId];

  return (
    <section className="sheet min-w-0 p-5 sm:p-6" aria-labelledby="facts-changed">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="eyebrow flex items-center gap-1.5 text-creator-text">
            <FileDiff className="size-3.5" aria-hidden="true" />
            <span>Updated based on new information</span>
          </p>
          <h2 id="facts-changed" className="mt-0.5">
            Facts changed
          </h2>
        </div>
        <StatusTag tone={diff ? 'creator' : 'plain'}>
          {diff ? 'Change recorded' : 'Preferences unchanged'}
        </StatusTag>
      </div>
      <p className="mt-1.5 text-meta text-muted">
        New information changes what Tempo knows about the deal. Your preferences stay the same.
      </p>

      {diff ? (
        <Diff diff={diff} />
      ) : (
        <div className="mt-4 rounded-xl border border-dashed border-line-strong bg-sunk/60 p-4">
          <p className="text-body text-ink">No new event has arrived in this session.</p>
          <p className="mt-1 text-meta text-muted">
            {source.demo
              ? 'Play the scripted brand reply below to see how Tempo re-evaluates the deal.'
              : 'Record a simulated message in the Deal workspace to see how Tempo re-evaluates it here.'}
          </p>
          {source.demo && !replied && (
            <button
              type="button"
              className="btn btn-primary mt-3"
              onClick={() => playReply(dealId)}
              disabled={demoBusy}
            >
              <Play className="size-4" aria-hidden="true" />
              <span>Play the scripted brand reply</span>
            </button>
          )}
          {demoError && (
            <p role="alert" className="mt-2 text-meta text-block">
              {demoError}
            </p>
          )}
        </div>
      )}
    </section>
  );
}

const change: Record<string, string> = {
  added: 'Added',
  removed: 'Removed',
  value_changed: 'Value changed',
  status_changed: 'Standing changed',
};

function Diff({ diff }: { diff: DecisionDiff }) {
  const { source } = useDesk();
  const pair = useAsync(async () => {
    const [before, after] = await Promise.all([
      source.getDecision(diff.previous_decision_id),
      source.getDecision(diff.new_decision_id),
    ]);
    return { before, after };
  }, `diff:${diff.new_decision_id}`);

  if (pair.error) return <Failure error={pair.error} what="the comparison" retry={pair.retry} />;
  if (!pair.data) return <Loading what="the comparison" rows={1} />;
  const { before, after } = pair.data;
  const stripParty = (field: string) => field.replace(/\[[^\]]+\]$/, '');
  const predicate = (field: string) => stripParty(field).split('.').at(-1) ?? stripParty(field);
  const parseDiffValue = (raw: string): JsonValueLike => {
    if (raw === 'true') return true;
    if (raw === 'false') return false;
    if (raw.startsWith('"') && raw.endsWith('"')) {
      try {
        const parsed: unknown = JSON.parse(raw);
        if (typeof parsed === 'string') return parsed;
      } catch {
        // retain literal string
      }
    }
    return raw;
  };
  const show = (field: string, value: string | null | undefined) =>
    value == null ? 'Not on record' : factValue(predicate(field), parseDiffValue(value));
  const illustrative = source.notesFor(after).provenance === 'illustrative';

  return (
    <div className="mt-4 space-y-5">
      <p className="rounded-lg border border-line bg-sunk/75 p-3.5 text-body text-ink">
        {diff.summary}
      </p>

      {illustrative && (
        <p className="flex flex-wrap items-center gap-2 text-meta">
          <StatusTag tone="info">Illustrative</StatusTag>
          <span className="text-muted">
            The reply and the second decision were written for this demo. No engine produced them.
          </span>
        </p>
      )}

      {!!diff.fact_changes?.length && (
        <div className="overflow-x-auto">
          <table className="table">
            <caption className="sr-only">Facts before and after the new event</caption>
            <thead>
              <tr>
                <th scope="col">Fact</th>
                <th scope="col">Before</th>
                <th scope="col">After</th>
                <th scope="col">Kind of change</th>
              </tr>
            </thead>
            <tbody>
              {diff.fact_changes.map((f, index) => (
                <tr key={`${f.field}:${f.change_type}:${index}`}>
                  <th scope="row" className="font-normal">
                    {fieldLabel(f.field)}
                  </th>
                  <td className="text-muted tabular-nums">{show(f.field, f.before)}</td>
                  <td className="font-semibold text-creator-text tabular-nums">
                    {show(f.field, f.after)}
                  </td>
                  <td>
                    <StatusTag tone="plain">{change[f.change_type] ?? f.change_type}</StatusTag>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {!!diff.blocker_changes?.length && (
        <div>
          <p className="eyebrow mb-2">How the blockers changed</p>
          <ul className="m-0 flex list-none flex-wrap gap-2 p-0">
            {diff.blocker_changes.map((b) => (
              <li key={b}>
                <StatusTag tone="warn">{blockerChangeLabel(b)}</StatusTag>
              </li>
            ))}
          </ul>
        </div>
      )}

      <Recommendation before={before} after={after} />
    </div>
  );
}

const title = (decision: Decision) => {
  const action = recommendedAction(decision);
  return action ? actionLabel(action.type) : 'No action';
};

function Recommendation({ before, after }: { before: Decision; after: Decision }) {
  const places = (decision: Decision) =>
    new Map(groupCandidates(decision).ranked.map((r, i) => [r.candidate.id, { rank: i + 1, ...r }]));
  const was = places(before);
  const now = places(after);
  const ids = [...new Set([...now.keys(), ...was.keys()])];
  const blocked = after.candidates.filter((c) => blockingChecks(after, c.id).length > 0);
  const swapped = title(before) !== title(after);

  return (
    <div className="space-y-4 border-t border-line pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-body font-semibold">Recommendation</h3>
        <StatusTag tone={swapped ? 'accent' : 'info'}>
          {swapped ? 'Top recommendation shifted' : 'Same top recommendation'}
        </StatusTag>
      </div>

      <dl className="m-0 grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl border border-line bg-sunk/70 p-3.5">
          <dt className="eyebrow">Before</dt>
          <dd className="m-0 mt-1 font-semibold text-muted">{title(before)}</dd>
          <dd className="m-0 mt-1 text-meta text-muted">
            {recommendedAction(before)?.description}
          </dd>
        </div>
        <div className="changed rounded-xl border border-accent-border bg-accent-bg/35 p-3.5">
          <dt className="eyebrow flex items-center gap-1 text-accent-bright">
            <ArrowRight className="size-3" aria-hidden="true" />
            <span>After</span>
          </dt>
          <dd className="m-0 mt-1 font-semibold text-ink">{title(after)}</dd>
          <dd className="m-0 mt-1 text-meta text-ink/90">
            {recommendedAction(after)?.description}
          </dd>
        </div>
      </dl>

      <div className="overflow-x-auto">
        <table className="table">
          <caption className="sr-only">Position of each option before and after</caption>
          <thead>
            <tr>
              <th scope="col">Option</th>
              <th scope="col">Position before</th>
              <th scope="col">Position after</th>
              <th scope="col">Move</th>
            </tr>
          </thead>
          <tbody>
            {ids.map((id) => {
              const candidate = (now.get(id) ?? was.get(id))!.candidate;
              const prev = was.get(id);
              const next = now.get(id);
              const cell = (entry: ReturnType<typeof was.get>) =>
                entry ? `#${entry.rank}, score ${entry.score.total.toFixed(2)}` : 'Not offered';
              const delta = prev && next ? prev.rank - next.rank : null;
              return (
                <tr key={id}>
                  <th scope="row" className="font-normal">
                    {candidate.description}
                  </th>
                  <td className="text-muted tabular-nums">{cell(prev)}</td>
                  <td className="font-medium text-ink tabular-nums">{cell(next)}</td>
                  <td className="tabular-nums text-meta">
                    {delta === null ? (
                      <span className="text-subtle">{next ? 'New' : 'Removed'}</span>
                    ) : delta > 0 ? (
                      <span className="inline-flex items-center gap-0.5 font-semibold text-pass">
                        <ArrowUp className="size-3.5" aria-hidden="true" />+{delta}
                      </span>
                    ) : delta < 0 ? (
                      <span className="inline-flex items-center gap-0.5 font-semibold text-warn">
                        <ArrowDown className="size-3.5" aria-hidden="true" />
                        {delta}
                      </span>
                    ) : (
                      <span className="text-subtle">—</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <p className="flex flex-wrap items-center gap-2 text-meta">
        <StatusTag tone="pass">Hard rules held</StatusTag>
        <span className="text-muted">
          {blocked.length
            ? `${blocked.length} blocked ${blocked.length === 1 ? 'option is' : 'options are'} kept out of the ranking.`
            : 'No option in the new decision fails a hard policy.'}
        </span>
      </p>
    </div>
  );
}
