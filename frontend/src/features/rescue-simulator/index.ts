/** Public surface of the W17 rescue-simulator feature (not wired into the app). */
export { RescueSimulator } from './RescueSimulator';
export {
  buildChanges,
  conditionStatusLabel,
  conditionStatusTone,
  directionLabel,
  EMPTY_FORM,
  money,
  shortHash,
  snapshotSignature,
} from './format';
export type { SimulationForm } from './format';
export type {
  AppliedChangeView,
  ConditionDelta,
  ConditionStatus,
  EngineCheckView,
  PaidUsageChange,
  PolicyReplayView,
  RescueSimulatorProps,
  SimulationChanges,
  SimulationCondition,
  SimulationGuardsView,
  SimulationProvenance,
  SimulationRequest,
  SimulationResultView,
} from './types';
