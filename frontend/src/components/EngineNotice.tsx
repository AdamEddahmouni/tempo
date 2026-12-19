/** A decision made with part of the engine missing or running deterministically discloses its mode plainly. */
import type { Decision } from '../api/contracts.gen';
import {
  degradedReasonLabel,
  engineModeLabel,
  isRoutineRulesOnlyReason,
} from '../lib/labels';
import { StatusTag } from './StatusTag';

export function EngineNotice({ decision }: { decision: Decision | null | undefined }) {
  const mode = decision?.engine_mode;
  if (!mode || mode === 'full') return null;
  const reasons = decision.degraded_reasons ?? [];
  const intentionalRulesOnly =
    mode === 'rules_only' && reasons.length > 0 && reasons.every(isRoutineRulesOnlyReason);

  if (intentionalRulesOnly) {
    return (
      <div className="mt-4 rounded-lg border border-info-border/80 bg-info-bg/55 px-3.5 py-2.5 text-meta">
        <p className="flex flex-wrap items-center gap-2 text-ink">
          <StatusTag tone="info">{engineModeLabel(mode)}</StatusTag>
          <span className="text-muted">
            Produced by Tempo’s rules-based analysis. Model assistance is off for this run.
          </span>
        </p>
      </div>
    );
  }

  return (
    <div className="mt-4 rounded-lg border border-warn-border border-l-4 border-l-warn-solid bg-warn-bg/70 px-4 py-3">
      <p className="flex flex-wrap items-center gap-2">
        <StatusTag tone="warn">{engineModeLabel(mode)}</StatusTag>
        <span className="font-semibold text-warn">Not a full analysis.</span>
        <span className="text-ink">
          {mode === 'rules_only'
            ? 'Model assistance was unavailable, so Tempo’s rules produced this recommendation.'
            : 'Part of the analysis could not run for this recommendation.'}
        </span>
      </p>
      {reasons.length > 0 && (
        <p className="mt-1.5 text-meta text-muted">
          Reported reason: {reasons.map(degradedReasonLabel).join(' ')}
        </p>
      )}
    </div>
  );
}
