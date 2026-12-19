/**
 * Interactive What-If weight sandbox: rebalance objective weights in the browser
 * on this decision's heuristic component scores. Nothing is saved, and hard-blocked
 * options remain permanently excluded behind the Hard-Policy Wall.
 */
import { ArrowDown, ArrowUp, Lock, RotateCcw, Sliders } from 'lucide-react';
import { useId, useState } from 'react';
import type { Decision } from '../../api/contracts.gen';
import { StatusTag } from '../../components/StatusTag';
import { groupCandidates } from '../../lib/decision';
import { actionLabel, objectiveLabel } from '../../lib/labels';
import { objectiveKeys, rebalance, scoreWith } from '../../lib/ranking';

export function WhatIf({ decision }: { decision: Decision }) {
  const [weights, setWeights] = useState(decision.ranking.weights);
  const id = useId();
  const { ranked, blocked } = groupCandidates(decision);
  const rows = ranked
    .map((r, i) => ({
      candidate: r.candidate,
      was: i + 1,
      total: scoreWith(r.score, weights).total,
    }))
    .sort((a, b) => b.total - a.total);
  if (rows.length < 2) return null;
  const changedTop = rows[0].was !== 1;
  const isModified = objectiveKeys.some(
    (key) => Math.abs(weights[key] - decision.ranking.weights[key]) > 0.001,
  );

  return (
    <section className="sheet min-w-0 p-5 sm:p-6" aria-labelledby="what-if">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="eyebrow flex items-center gap-1.5 text-accent-soft">
            <Sliders className="size-3.5" aria-hidden="true" />
            <span>Try different priorities</span>
          </p>
          <h2 id="what-if" className="mt-0.5">
            What if you weighed it differently?
          </h2>
        </div>
        <button
          type="button"
          className="btn btn-quiet btn-small"
          disabled={!isModified}
          onClick={() => setWeights(decision.ranking.weights)}
        >
          <RotateCcw className="size-3.5" aria-hidden="true" />
          <span>Reset to the decision&apos;s weights</span>
        </button>
      </div>
      <p className="mt-1.5 text-meta text-muted">
        A calculation in your browser on this decision&apos;s heuristic scores. It is not saved and
        no engine runs.
      </p>

      <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        {/* Sliders Panel */}
        <fieldset className="sheet-sunk m-0 min-w-0 p-4">
          <legend className="eyebrow px-1">Weights (always add to 1.00)</legend>
          <div className="mt-2 space-y-3.5">
            {objectiveKeys.map((key) => {
              const pct = Math.round(weights[key] * 100);
              return (
                <div key={key} className="min-w-0">
                  <label
                    htmlFor={`${id}-${key}`}
                    className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5 text-meta"
                  >
                    <span className="min-w-0 font-medium text-ink">{objectiveLabel(key)}</span>
                    <span className="shrink-0 font-semibold text-accent-bright tabular-nums">
                      {weights[key].toFixed(2)}{' '}
                      <span className="text-micro font-normal text-subtle">({pct}%)</span>
                    </span>
                  </label>
                  <input
                    id={`${id}-${key}`}
                    type="range"
                    min={0}
                    max={1}
                    step={0.05}
                    value={weights[key]}
                    onChange={(e) => setWeights(rebalance(weights, key, Number(e.target.value)))}
                    className="tempo-range mt-2 w-full"
                  />
                </div>
              );
            })}
          </div>
        </fieldset>

        {/* Live Re-ranked Results + Hard Policy Wall */}
        <div className="min-w-0 space-y-4">
          <div
            aria-live="polite"
            className={`flex flex-wrap items-center justify-between gap-2 rounded-xl border px-4 py-3 ${
              changedTop
                ? 'border-accent-border bg-accent-bg/45'
                : 'border-line bg-sunk/70'
            }`}
          >
            <div className="flex min-w-0 flex-wrap items-center gap-2">
              <StatusTag tone={changedTop ? 'accent' : 'info'}>
                {changedTop ? 'Top option changes' : 'Same top option'}
              </StatusTag>
              <span className="font-semibold text-ink">{actionLabel(rows[0].candidate.type)}</span>
            </div>
            <span className="text-meta font-semibold text-accent-bright tabular-nums">
              {rows[0].total.toFixed(3)}
            </span>
          </div>

          <ol className="m-0 list-none space-y-2 p-0">
            {rows.map((row, index) => {
              const rank = index + 1;
              const delta = row.was - rank;
              return (
                <li
                  key={row.candidate.id}
                  className={`min-w-0 rounded-lg border px-3.5 py-2.5 transition-colors ${
                    rank === 1
                      ? 'border-accent-border/75 bg-elevated/80'
                      : 'border-line bg-sunk/55'
                  }`}
                >
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <span className="min-w-0 font-medium text-ink">
                      <span className="mr-1.5 text-muted tabular-nums">{rank}.</span>
                      {actionLabel(row.candidate.type)}
                    </span>
                    <div className="flex shrink-0 items-center gap-2.5 tabular-nums">
                      {delta > 0 ? (
                        <span className="inline-flex items-center gap-0.5 text-micro font-semibold text-pass">
                          <ArrowUp className="size-3" aria-hidden="true" />
                          Was #{row.was}
                        </span>
                      ) : delta < 0 ? (
                        <span className="inline-flex items-center gap-0.5 text-micro font-semibold text-warn">
                          <ArrowDown className="size-3" aria-hidden="true" />
                          Was #{row.was}
                        </span>
                      ) : (
                        <span className="text-micro text-subtle">Same position</span>
                      )}
                      <span className="font-semibold text-ink">{row.total.toFixed(3)}</span>
                    </div>
                  </div>
                  <p className="mt-0.5 truncate text-meta text-muted">
                    {row.candidate.description}
                  </p>
                </li>
              );
            })}
          </ol>

          {blocked.length > 0 && (
            <div className="rounded-xl border border-block-border border-l-4 border-l-block-solid bg-block-bg/35 p-3.5">
              <p className="eyebrow flex items-center gap-1.5 text-block">
                <Lock className="size-3.5" aria-hidden="true" />
                <span>Blocked by policy</span>
              </p>
              <div className="mt-2 space-y-2">
                {blocked.map((c) => (
                  <p key={c.id} className="flex flex-wrap items-center gap-2 text-meta text-ink">
                    <StatusTag tone="block">Still blocked</StatusTag>
                    <span>
                      <strong>{actionLabel(c.type)}:</strong> no weight can rank it.
                    </span>
                  </p>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
