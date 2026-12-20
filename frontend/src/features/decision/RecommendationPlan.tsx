/**
 * The W19 intervention plan, bound to the recommended action. When another option is being
 * inspected the plan is not re-labelled for it: Tempo has no plan for that option, and says so.
 */
import { ChevronDown, FileText } from 'lucide-react';
import type { RescueContext } from '../../app/rescue';
import { groupCandidates, isBlocked, recommendedAction } from '../../lib/decision';
import { actionLabel } from '../../lib/labels';
import { InterventionPlan } from '../intervention';

export function RecommendationPlan({
  context,
  selectedId,
  onShowRecommended,
}: {
  context: RescueContext;
  selectedId: string;
  onShowRecommended: (id: string) => void;
}) {
  const recommended = recommendedAction(context.decision);
  const selected = context.decision.candidates.find((c) => c.id === selectedId);
  const inspectingOther = recommended != null && selected != null && selected.id !== recommended.id;

  if (!inspectingOther) {
    return (
      <InterventionPlan
        {...context}
        engineTriggersShownElsewhere
        policyChecksShownElsewhere={recommended != null}
      />
    );
  }

  // Two options can share an action type, so name them the way the option list numbers them.
  const { ranked } = groupCandidates(context.decision);
  const optionName = (id: string, type: Parameters<typeof actionLabel>[0]) => {
    const rank = ranked.findIndex((r) => r.candidate.id === id) + 1;
    const label = actionLabel(type);
    if (rank > 0) return `option ${rank} (${label})`;
    return isBlocked(context.decision, id) ? `the blocked option ${label}` : `the unranked option ${label}`;
  };
  const recommendedLabel = optionName(recommended.id, recommended.type);
  const selectedLabel = optionName(selected.id, selected.type);
  return (
    <section className="sheet p-5 sm:p-6" aria-labelledby="plan-other-title">
      <p className="eyebrow flex items-center gap-1.5">
        <FileText className="size-3.5 text-accent-soft" aria-hidden="true" />
        <span>Intervention plan</span>
      </p>
      <h2 id="plan-other-title" className="mt-1.5">
        This plan covers {recommendedLabel}, not {selectedLabel}
      </h2>
      <p className="mt-2 max-w-[68ch] text-body text-ink/95">
        You are inspecting {selectedLabel}. Tempo plans only the recommended action and has no
        plan for this option.
      </p>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <button
          type="button"
          className="btn btn-quiet"
          onClick={() => onShowRecommended(recommended.id)}
        >
          Back to {recommendedLabel}
        </button>
      </div>
      <details className="group mt-4">
        <summary className="flex cursor-pointer list-none items-center gap-2 text-meta font-semibold text-ink">
          <ChevronDown
            className="size-4 shrink-0 text-muted transition-transform group-open:rotate-180"
            aria-hidden="true"
          />
          <span>Show the plan for {recommendedLabel}</span>
        </summary>
        <div className="mt-3">
          <InterventionPlan {...context} engineTriggersShownElsewhere />
        </div>
      </details>
    </section>
  );
}
