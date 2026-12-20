/**
 * Local types for the W17 rescue simulator.
 *
 * These mirror the backend simulation payload (app/rescue_simulation) without
 * editing the shared generated contracts. The component's props are
 * structurally compatible with DealDetailResponse, Decision and Event, and the
 * simulation call is injected, so this feature can be wired in later without a
 * shared route or global configuration change.
 */
import type {
  DealDetailResponse,
  Decision,
  Event,
  EvidenceRef,
} from '../../api/contracts.gen';

export type SimulationProvenance =
  | 'live'
  | 'contract-fixture'
  | 'illustrative'
  | 'recomputed';

export type PaidUsageChange = 'unchanged' | 'included' | 'removed';

/** The typed allowlist. Nothing outside these seven assumptions is simulated. */
export interface SimulationChanges {
  brand_budget_cents?: number;
  brand_offer_cents?: number;
  usage_compensation_cents?: number;
  usage_duration_days?: number;
  paid_usage?: PaidUsageChange;
  exclusivity_duration_days?: number;
  existing_partner_carveout?: string;
}

export interface SimulationRequest {
  changes: SimulationChanges;
  snapshot: {
    deal_id: string;
    decision_id: string;
    state_hash: string | null;
    captured_at: string;
  };
}

export type ConditionStatus =
  | 'satisfied'
  | 'blocked'
  | 'warning'
  | 'unknown'
  | 'not_applicable';

export interface SimulationCondition {
  id: string;
  label: string;
  status: ConditionStatus;
  detail: string;
  hypothetical: boolean;
  affects: string[];
  evidence: EvidenceRef[];
}

export interface ConditionDelta {
  condition: string;
  label: string;
  before: ConditionStatus;
  after: ConditionStatus;
  direction: 'resolved' | 'worsened' | 'changed' | 'unchanged';
}

export interface AppliedChangeView {
  field: string;
  label: string;
  before: unknown;
  after: unknown;
  unit: string | null;
  hypothetical: boolean;
  affects: string[];
}

export interface EngineCheckView {
  candidate_id: string;
  candidate_label: string;
  policy_id: string;
  severity: 'block' | 'warn' | 'info';
  passed: boolean;
  reason: string;
}

/** The actual recalculated engine result, when the policy stage ran. */
export interface PolicyReplayView {
  engine_name: string;
  stage_scope: string;
  policy_version: string;
  rule_ids: string[];
  checks_after: EngineCheckView[];
  blocked_before: string[];
  blocked_after: string[];
  newly_blocked: string[];
  newly_unblocked: string[];
  baseline_matches_submitted: boolean | null;
  llm_attached: boolean;
  store_attached: boolean;
}

export interface SimulationGuardsView {
  original_state_hash: string | null;
  canonical_state_hash_before: string;
  canonical_state_hash_after: string;
  state_preserved: boolean;
  snapshot_context_preserved: boolean;
  preference_state_unchanged: boolean;
  llm_attached: boolean;
  database_attached: boolean;
  decision_recorded: boolean;
  external_action_taken: boolean;
  paid_calls: number;
}

export interface SimulationResultView {
  mode: 'isolated_policy_replay' | 'commercial_preview';
  delivery_tier: string;
  stage_scope: string;
  original_state_id: string;
  original_state_hash: string | null;
  snapshot_fingerprint: string;
  evaluated_at: string;
  stale: boolean;
  stale_reasons: string[];
  changes_requested: string[];
  changes_applied: AppliedChangeView[];
  conditions_before: SimulationCondition[];
  conditions: SimulationCondition[];
  conditions_affected: ConditionDelta[];
  conditions_unresolved: SimulationCondition[];
  evidence: EvidenceRef[];
  assumptions: string[];
  engine_result: PolicyReplayView | null;
  guards: SimulationGuardsView;
  warnings: string[];
  limitations: string[];
  simulation_tier?: string;
  capabilities?: string[];
  policy_parity?: PolicyParityView | null;
  compensation?: CompensationPositionView | null;
  ranked_replay?: CandidateRankingReplayView | null;
  recommendation_comparison?: RecommendationComparisonView | null;
  agreement?: AgreementAnalysisView | null;
  sensitivity?: SensitivityAnalysisView | null;
}

export interface PolicyParityView {
  status: string;
  policy_version: string | null;
  configured_policies: number;
  active_obligations: string[];
  unverifiable_rule_keys: string[];
  state_policy_constraints: string[];
  restricted: boolean;
  detail: string;
}

/** Mirrors W16's distinct commercial concepts without importing W16 source. */
export interface CompensationPositionView {
  currency: string;
  creator_base_rate_cents: number | null;
  additional_usage_compensation_cents: number | null;
  creator_package_minimum_cents: number | null;
  creator_package_minimum_basis: string;
  manager_target_cents: number | null;
  brand_offer_cents: number | null;
  brand_budget_ceiling_cents: number | null;
  brand_rights_compensation_cents: number | null;
  current_offer_cents: number | null;
  missing: string[];
  notes: string[];
}

export interface ReplayScoreView {
  candidate_id: string;
  candidate_type: string;
  label: string;
  blocked: boolean;
  rank: number | null;
  total: number | null;
  top_components: string[];
}

export interface CandidateRankingReplayView {
  engine_name: string;
  stage_scope: string;
  candidates_generated: number;
  admissible: string[];
  blocked: string[];
  ranked: ReplayScoreView[];
  recommended_candidate_id: string | null;
  weights_version: string;
  weights_source: string;
  original_recommended_candidate_id: string | null;
  original_candidate_ids: string[];
  candidate_set_matches_original: boolean | null;
  recommended_matches_original: boolean | null;
  unchanged_inputs: boolean;
}

export interface RecommendationComparisonView {
  original_recommended_candidate_id: string | null;
  baseline_recommended_candidate_id: string | null;
  hypothetical_recommended_candidate_id: string | null;
  recommendation_changed: boolean;
  original_primary_blocker: string | null;
  hypothetical_primary_blocker: string | null;
  blocker_basis: string;
  newly_admissible: string[];
  newly_blocked: string[];
  unchanged_hard_constraints: string[];
  reasons: string[];
}

export interface AgreementAlternativeView {
  changes: SimulationChanges;
  changed_fields: string[];
  outcome: string;
  blocked_policies: string[];
  unresolved_conditions: string[];
  detail: string;
}

export interface AgreementAnalysisView {
  examined: number;
  generated: number;
  bounded_by: number;
  truncated: boolean;
  alternatives: AgreementAlternativeView[];
  infeasible_examples: AgreementAlternativeView[];
  recommendation: string;
  no_solution_reason: string | null;
  search_basis: string[];
  notes: string[];
}

export interface SensitivityMoveView {
  label: string;
  changes: SimulationChanges;
  changed_fields: string[];
  derived_from: string[];
  resolved: string[];
  worsened: string[];
  newly_admissible: string[];
  newly_blocked: string[];
  material: boolean;
}

export interface SensitivityAnalysisView {
  baseline_recommended: string | null;
  baseline_blocked: string[];
  one_at_a_time: SensitivityMoveView[];
  interactions: SensitivityMoveView[];
  notes: string[];
}

export interface RescueSimulatorProps {
  detail: DealDetailResponse;
  decision: Decision;
  events: readonly Event[];
  stale: boolean;
  provenance: SimulationProvenance;
  /** Injected integration point: the backend simulator, a fixture or a test double. */
  simulate: (request: SimulationRequest) => Promise<SimulationResultView>;
  onReset?: () => void;
}
