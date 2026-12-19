/** Side-by-side objective tradeoff matrix with disambiguated option labels and delta lead cues. */
import { ChevronDown, GitCompare } from 'lucide-react';
import { useId, useState } from 'react';
import type { RankedAction } from '../../lib/decision';
import { actionLabel, objectiveLabel } from '../../lib/labels';

interface Props {
  ranked: RankedAction[];
  selectedId: string;
  open: boolean;
}

function shortSnippet(text: string, max = 46): string {
  const clean = text.replace(/\s+/g, ' ').trim();
  return clean.length > max ? `${clean.slice(0, max - 1)}…` : clean;
}

export function Tradeoff({ ranked, selectedId, open }: Props) {
  const [other, setOther] = useState<string>();
  const selectId = useId();
  const first = ranked.find((r) => r.candidate.id === selectedId) ?? ranked[0];
  const rest = ranked.filter((r) => r !== first);
  if (!first || !rest.length) return null;
  const second = rest.find((r) => r.candidate.id === other) ?? rest[0];

  const rankOf = (row: RankedAction) => ranked.indexOf(row) + 1;
  const typeCounts = ranked.reduce<Record<string, number>>((acc, r) => {
    acc[r.candidate.type] = (acc[r.candidate.type] ?? 0) + 1;
    return acc;
  }, {});

  const optionLabel = (row: RankedAction, includeSnippet = false) => {
    const base = `#${rankOf(row)} ${actionLabel(row.candidate.type)}`;
    if (!includeSnippet && (typeCounts[row.candidate.type] ?? 0) <= 1) return base;
    return `${base} — ${shortSnippet(row.candidate.description, 38)}`;
  };

  const value = (row: RankedAction, key: string) =>
    row.score.components?.find((c) => c.name === key)?.normalized;
  const keys = [
    ...new Set([first, second].flatMap((r) => (r.score.components ?? []).map((c) => c.name))),
  ];

  const cell = (amount: number | undefined, tone: 'primary' | 'secondary') =>
    amount === undefined ? (
      <span className="text-muted">Not scored</span>
    ) : (
      <span className="flex items-center gap-2.5 tabular-nums">
        <span className="w-9 font-medium text-ink">{amount.toFixed(2)}</span>
        <span className="meter hidden w-20 sm:block" aria-hidden="true">
          <span
            className={`meter-fill ${tone === 'secondary' ? 'meter-fill-creator' : ''}`}
            style={{ width: `${Math.round(amount * 100)}%` }}
          />
        </span>
      </span>
    );

  return (
    <details className="sheet group p-5 sm:p-6" open={open}>
      <summary className="flex cursor-pointer list-none items-center justify-between gap-3">
        <div>
          <p className="eyebrow flex items-center gap-1.5">
            <GitCompare className="size-3.5 text-accent-soft" aria-hidden="true" />
            <span>Trade-offs</span>
          </p>
          <span className="mt-0.5 block text-title font-bold text-ink">What you trade off</span>
        </div>
        <ChevronDown
          className="size-5 shrink-0 text-muted transition-transform group-open:rotate-180"
          aria-hidden="true"
        />
      </summary>

      <div className="mt-4 flex flex-wrap items-center gap-2.5 text-meta">
        <label htmlFor={selectId} className="text-muted">
          Compare <strong className="font-semibold text-accent-bright">{optionLabel(first)}</strong>{' '}
          with
        </label>
        <select
          id={selectId}
          className="field !w-auto max-w-full text-meta"
          value={second.candidate.id}
          onChange={(e) => setOther(e.target.value)}
        >
          {rest.map((r) => (
            <option key={r.candidate.id} value={r.candidate.id}>
              {optionLabel(r, true)}
            </option>
          ))}
        </select>
      </div>

      <div className="mt-4 overflow-x-auto">
        <table className="table min-w-[26rem]">
          <caption className="sr-only">Objective values for both options, from 0 to 1</caption>
          <thead>
            <tr>
              <th scope="col">Objective</th>
              <th scope="col">
                <span className="text-accent-bright">{optionLabel(first)}</span>
              </th>
              <th scope="col">
                <span className="text-creator-text">{optionLabel(second)}</span>
              </th>
              <th scope="col">Delta</th>
            </tr>
          </thead>
          <tbody>
            {keys.map((key) => {
              const a = value(first, key);
              const b = value(second, key);
              const diff = a !== undefined && b !== undefined ? a - b : undefined;
              return (
                <tr key={key}>
                  <th scope="row" className="font-normal">
                    {objectiveLabel(key)}
                  </th>
                  <td>{cell(a, 'primary')}</td>
                  <td>{cell(b, 'secondary')}</td>
                  <td className="tabular-nums text-meta">
                    {diff === undefined ? (
                      <span className="text-subtle">—</span>
                    ) : Math.abs(diff) < 0.005 ? (
                      <span className="text-subtle">Even</span>
                    ) : diff > 0 ? (
                      <span className="font-semibold text-pass">+{diff.toFixed(2)}</span>
                    ) : (
                      <span className="font-semibold text-warn">{diff.toFixed(2)}</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </details>
  );
}
