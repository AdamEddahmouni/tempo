/**
 * W19 intervention planner.
 *
 * Mount it beside an existing decision:
 *
 * ```tsx
 * import { InterventionPlan } from '../../features/intervention';
 *
 * <InterventionPlan
 *   detail={detail}
 *   decision={shown}
 *   events={events}
 *   stale={stale}
 *   provenance={notes.provenance}
 * />
 * ```
 *
 * The module owns no routes, styles or global state.
 */
export { InterventionPlan } from './InterventionPlan';
export {
  deriveInterventionPlan,
  provenanceLabel,
} from './deriveInterventionPlan';
export type {
  ClarificationQuestion,
  Contingency,
  EvidenceGroup,
  InterventionPlan as InterventionPlanModel,
  InterventionPlanProps,
  PlanCommitment,
  PlanDependency,
  PlanGuardrails,
  PlanMode,
  PlanStep,
  RescueContext,
  RescueProvenance,
} from './types';
