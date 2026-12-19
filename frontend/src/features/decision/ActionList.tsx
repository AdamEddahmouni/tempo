/** Recommended, Pareto-efficient alternatives, and policy-blocked options. Ranking scores order options; never probabilities. */
import { Lock } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import type { ActionCandidate, Decision } from '../../api/contracts.gen';
import { StatusTag } from '../../components/StatusTag';
import {
  blockingChecks,
  groupCandidates,
  recommendedAction,
  warningChecks,
} from '../../lib/decision';
import { actionLabel, policyTitle } from '../../lib/labels';

interface Props {
  decision: Decision;
  selectedId: string;
  onSelect(id: string): void;
}

type ListFilter = 'all' | 'pareto' | 'blocked';

export function ActionList({ decision, selectedId, onSelect }: Props) {
  const { ranked, blocked, unranked } = groupCandidates(decision);
  const recommended = recommendedAction(decision);
  const paretoSet = new Set(decision.ranking.pareto_candidate_ids ?? []);
  const [filter, setFilter] = useState<ListFilter>('all');

  const top = ranked.find((r) => r.candidate.id === recommended?.id);
  const others = ranked.filter((r) => r.candidate.id !== recommended?.id);
  const paretoRankedCount = ranked.filter((r) => paretoSet.has(r.candidate.id)).length;

  const showRecommended =
    filter === 'all' || (filter === 'pareto' && !!recommended && paretoSet.has(recommended.id));
  const visibleOthers =
    filter === 'blocked'
      ? []
      : filter === 'pareto'
        ? others.filter((r) => paretoSet.has(r.candidate.id))
        : others;
  const visibleUnranked = filter === 'all' ? unranked : [];
  const visibleBlocked = filter === 'pareto' ? [] : blocked;

  const item = (
    candidate: ActionCandidate,
    score?: number,
    rank?: number,
    isBlockedCard = false,
  ) => {
    const warnings = warningChecks(decision, candidate.id).length;
    const blocks = blockingChecks(decision, candidate.id);
    const selected = candidate.id === selectedId;
    const isPareto = paretoSet.has(candidate.id);
    const isTop = rank === 1;

    return (
      <li key={candidate.id}>
        <button
          type="button"
          aria-current={selected ? 'true' : undefined}
          onClick={() => onSelect(candidate.id)}
          className={`block w-full rounded-xl border p-3.5 text-left transition-all ${
            selected
              ? isBlockedCard
                ? 'border-block-solid bg-block-bg/55 shadow-[inset_3px_0_0_var(--color-block-solid)]'
                : 'border-accent-border bg-elevated shadow-[inset_3px_0_0_var(--color-accent-soft)]'
              : isBlockedCard
                ? 'border-block-border/60 bg-block-bg/20 hover:border-block-border hover:bg-block-bg/35'
                : isTop
                  ? 'border-accent-border/60 bg-surface hover:border-accent-border hover:bg-elevated/70'
                  : 'border-line bg-surface hover:border-line-strong hover:bg-elevated/55'
          }`}
        >
          <span className="flex flex-wrap items-baseline justify-between gap-2">
            <span className="flex items-center gap-2 font-semibold text-ink">
              {isBlockedCard && <Lock className="size-3.5 shrink-0 text-block" aria-hidden="true" />}
              <span>
                {rank ? `${rank}. ` : ''}
                {actionLabel(candidate.type)}
              </span>
            </span>
            {score !== undefined && (
              <span className="text-micro font-medium text-muted tabular-nums">
                Ranking score {score.toFixed(2)}
              </span>
            )}
          </span>

          {score !== undefined && (
            <span className="meter mt-2 block" aria-hidden="true">
              <span
                className={`meter-fill ${isTop ? '' : 'bg-accent-soft/70'}`}
                style={{ width: `${Math.min(100, Math.max(4, Math.round(score * 100)))}%` }}
              />
            </span>
          )}

          <span className="mt-2 block text-meta text-muted">{candidate.description}</span>

          {(isPareto || warnings > 0 || blocks.length > 0 || candidate.requires_creator_consent) && (
            <span className="mt-2.5 flex flex-wrap gap-1.5">
              {isPareto && (
                <span title="No other option is better on every priority">
                  <StatusTag tone="accent">Pareto</StatusTag>
                </span>
              )}
              {candidate.requires_creator_consent && !isBlockedCard && (
                <StatusTag tone="info">Consent required</StatusTag>
              )}
              {blocks.map((c) => (
                <StatusTag key={c.policy_id} tone="block">
                  {policyTitle(c.policy_id)}
                </StatusTag>
              ))}
              {warnings > 0 && (
                <StatusTag tone="warn">
                  {warnings} {warnings === 1 ? 'warning' : 'warnings'}
                </StatusTag>
              )}
            </span>
          )}
        </button>
      </li>
    );
  };

  const group = (title: string, count: number, items: ReactNode[], accent?: 'accent' | 'block') =>
    items.length > 0 && (
      <div>
        <div className="mb-2.5 flex items-center justify-between gap-2">
          <h3
            className={`eyebrow ${
              accent === 'accent'
                ? 'text-accent-bright'
                : accent === 'block'
                  ? 'text-block'
                  : 'text-muted'
            }`}
          >
            {title}
          </h3>
          <span className="text-micro text-subtle tabular-nums">{count}</span>
        </div>
        <ul className="m-0 list-none space-y-2 p-0">{items}</ul>
      </div>
    );

  return (
    <nav aria-label="Options" className="space-y-5">
      {(paretoRankedCount > 0 || blocked.length > 0) && (
        <div className="pill-group w-full" role="group" aria-label="Filter ranked options">
          <button
            type="button"
            className="pill flex-1 justify-center"
            aria-pressed={filter === 'all'}
            onClick={() => setFilter('all')}
          >
            All <span className="tabular-nums text-subtle">{decision.candidates.length}</span>
          </button>
          {paretoRankedCount > 0 && (
            <button
              type="button"
              className="pill flex-1 justify-center"
              aria-pressed={filter === 'pareto'}
              title="Options where no other option is better on every priority"
              onClick={() => setFilter('pareto')}
            >
              Pareto <span className="tabular-nums text-subtle">{paretoRankedCount}</span>
            </button>
          )}
          {blocked.length > 0 && (
            <button
              type="button"
              className="pill flex-1 justify-center"
              aria-pressed={filter === 'blocked'}
              onClick={() => setFilter('blocked')}
            >
              Blocked <span className="tabular-nums text-subtle">{blocked.length}</span>
            </button>
          )}
        </div>
      )}

      {showRecommended &&
        (recommended && top ? (
          group('Recommended', 1, [item(recommended, top.score.total, 1)], 'accent')
        ) : (
          <p className="sheet p-4 text-meta text-muted">
            No action is recommended for this decision.
          </p>
        ))}

      {group(
        'Also possible',
        visibleOthers.length,
        visibleOthers.map((r) => item(r.candidate, r.score.total, ranked.indexOf(r) + 1)),
      )}

      {group(
        'Not ranked',
        visibleUnranked.length,
        visibleUnranked.map((c) => item(c)),
      )}

      {group(
        'Blocked by policy',
        visibleBlocked.length,
        visibleBlocked.map((c) => item(c, undefined, undefined, true)),
        'block',
      )}
    </nav>
  );
}
