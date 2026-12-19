/* Generated from docs/w5/openapi.json and contracts/schemas by scripts/gen-types.mjs. Do not edit. */

/**
 * How much human authority an action needs before it could ever be sent.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ApprovalTier".
 */
export type ApprovalTier = 'tier_a_internal' | 'tier_b_external_info' | 'tier_c_commercial_legal';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "EffortLevel".
 */
export type EffortLevel = 'low' | 'medium' | 'high';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "CandidateSource".
 */
export type CandidateSource = 'library' | 'llm' | 'hybrid';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "PartyRole".
 */
export type PartyRole = 'creator' | 'brand' | 'manager' | 'system';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ActionType".
 */
export type ActionType =
  | 'send_followup'
  | 'request_clarification'
  | 'propose_usage_terms'
  | 'counter_offer'
  | 'accept_terms'
  | 'escalate_internal'
  | 'schedule_call'
  | 'prepare_redline'
  | 'invoice_followup'
  | 'wait_for_trigger'
  | 'decline_politely'
  | 'abstain_gather_evidence'
  | 'verify_internal_conflict';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "BlockerCode".
 */
export type BlockerCode =
  | 'communication_silence'
  | 'missing_information'
  | 'terms_usage_rights'
  | 'terms_exclusivity'
  | 'terms_compensation'
  | 'contract_legal'
  | 'budget_mismatch'
  | 'payment_issue'
  | 'scheduling_deadline'
  | 'internal_approval'
  | 'explicit_rejection'
  | 'conflicting_information';
/**
 * Orthogonal to the blocker category: explains what kind of factor it is.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "CausalRole".
 */
export type CausalRole =
  | 'root_cause'
  | 'interacting_root'
  | 'secondary_consequence'
  | 'symptom'
  | 'contributing_factor'
  | 'unknown_insufficient_evidence'
  | 'terminal_non_stall';
/**
 * What kind of assertion a claim represents.
 *
 * Separating a proposal from an agreed term (or a hearsay relay from a direct
 * statement) is required for fact-specific authority decisions.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ClaimModality".
 */
export type ClaimModality =
  'proposed' | 'agreed' | 'rejected' | 'hearsay_relay' | 'stated_fact' | 'retracted';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ClaimStatus".
 */
export type ClaimStatus = 'verified' | 'inferred' | 'conflicting' | 'unknown';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "CommitmentStatus".
 */
export type CommitmentStatus = 'open' | 'met' | 'missed' | 'waived';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ConstraintSeverity".
 */
export type ConstraintSeverity = 'block' | 'warn' | 'info';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "EventKind".
 */
export type EventKind =
  | 'email_inbound'
  | 'email_outbound'
  | 'call_note'
  | 'contract_update'
  | 'payment_update'
  | 'internal_note'
  | 'system';
/**
 * What triggered a re-evaluation, so factual and preference changes never blur.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DiffKind".
 */
export type DiffKind = 'factual' | 'preference' | 'mixed' | 'noop';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "FactChangeType".
 */
export type FactChangeType = 'added' | 'removed' | 'value_changed' | 'status_changed';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DependencyKind".
 */
export type DependencyKind =
  | 'usage_rights'
  | 'contract_review'
  | 'legal_review'
  | 'creative_approval'
  | 'budget_approval'
  | 'payment'
  | 'scheduling'
  | 'content_delivery'
  | 'other';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DependencyStatus".
 */
export type DependencyStatus = 'open' | 'in_progress' | 'resolved' | 'blocked';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DealStage".
 */
export type DealStage =
  | 'inbound'
  | 'qualifying'
  | 'proposal'
  | 'negotiation'
  | 'contract'
  | 'production'
  | 'payment'
  | 'on_hold'
  | 'closed_won'
  | 'closed_lost';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DealStatus".
 */
export type DealStatus = 'active' | 'stalled' | 'at_risk' | 'won' | 'lost' | 'archived';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Platform".
 */
export type Platform = 'instagram' | 'tiktok' | 'youtube' | 'linkedin' | 'x' | 'other';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DeliverableStatus".
 */
export type DeliverableStatus = 'proposed' | 'agreed' | 'delivered' | 'approved' | 'missed';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "TermStatus".
 */
export type TermStatus = 'proposed' | 'agreed' | 'conflicting' | 'unknown' | 'rejected';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DiagnosisStatus".
 */
export type DiagnosisStatus = 'diagnosed' | 'insufficient_evidence' | 'no_active_blocker';
/**
 * Honest statement of how much of the intelligence stack actually ran.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "EngineMode".
 */
export type EngineMode = 'full' | 'rules_only' | 'partial';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DecisionStatus".
 */
export type DecisionStatus = 'proposed' | 'approved' | 'rejected' | 'edited' | 'superseded';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "FeedbackReason".
 */
export type FeedbackReason =
  | 'too_aggressive'
  | 'too_passive'
  | 'wrong_blocker'
  | 'wrong_action'
  | 'policy_concern'
  | 'insufficient_evidence'
  | 'preference_changed'
  | 'other';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "FeedbackVerdict".
 */
export type FeedbackVerdict = 'approve' | 'reject' | 'edit';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Difficulty".
 */
export type Difficulty = 'easy' | 'medium' | 'hard';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "SystemName".
 */
export type SystemName = 'rules_only' | 'llm_single_prompt' | 'adaptive_engine' | 'adaption_variant';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "PreferenceScope".
 */
export type PreferenceScope = 'manager' | 'creator' | 'brand' | 'deal' | 'agency';
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Split".
 */
export type Split = 'dev' | 'test';

export interface ContractRoot {}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ActionCandidate".
 */
export interface ActionCandidate {
  /**
   * Human-approval tier; W6 renders it as a badge and no action is ever sent
   */
  approval_tier?: ApprovalTier | null;
  description: string;
  effort?: EffortLevel;
  evidence?: EvidenceRef[];
  expected_effect: string;
  id: string;
  params?: {
    [k: string]:
      | string
      | number
      | boolean
      | unknown[]
      | {
          [k: string]: unknown;
        }
      | null;
  };
  rationale?: string | null;
  requires_creator_consent?: boolean;
  source?: CandidateSource;
  target_party?: PartyRole | null;
  type: ActionType;
}
/**
 * A pointer into an event plus the exact supporting quote.
 *
 * ``supports`` is False when the event contradicts the claim. The engine is
 * responsible for verifying that ``quote`` occurs in the referenced event.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "EvidenceRef".
 */
export interface EvidenceRef {
  event_id: string;
  quote: string;
  rationale?: string | null;
  supports?: boolean;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ActionScore".
 */
export interface ActionScore {
  candidate_id: string;
  components?: ScoreComponent[];
  /**
   * Heuristic confidence, not a calibrated probability
   */
  heuristic_confidence: number;
  total: number;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ScoreComponent".
 */
export interface ScoreComponent {
  contribution: number;
  name: string;
  normalized: number;
  raw: number;
  weight: number;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "BlockerHypothesis".
 */
export interface BlockerHypothesis {
  /**
   * root_cause, interacting_root, secondary_consequence, symptom, contributing_factor, unknown_insufficient_evidence or terminal_non_stall
   */
  causal_role?: CausalRole | null;
  code: BlockerCode;
  /**
   * Heuristic confidence, not a calibrated probability
   */
  confidence: number;
  evidence?: EvidenceRef[];
  rationale: string;
  rule_signals?: string[];
  /**
   * Optional fine-grained taxonomy label, e.g. terms_usage_rights_scope
   */
  sub_code?: string | null;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Brand".
 */
export interface Brand {
  category?: string | null;
  contacts?: Contact[];
  id: string;
  name: string;
  notes?: {
    [k: string]:
      | string
      | number
      | boolean
      | unknown[]
      | {
          [k: string]: unknown;
        }
      | null;
  };
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Contact".
 */
export interface Contact {
  email?: string | null;
  name: string;
  role?: string | null;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "CapabilitiesMeta".
 */
export interface CapabilitiesMeta {
  approval_simulation: boolean;
  authentication: boolean;
  deal_history: boolean;
  decision_diff: boolean;
  decision_history: boolean;
  evaluation_summary: boolean;
  feedback_adaptation: boolean;
  real_outbound_actions: boolean;
  state_revisions: boolean;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ChangeTrigger".
 */
export interface ChangeTrigger {
  description: string;
  effect: string;
  if_observed: string;
}
/**
 * One structured assertion extracted from the deal's evidence.
 *
 * Authority is deliberately fact-specific (see ``authority``): a signed
 * contract governs obligations, a creator governs their own preferences, a
 * brand governs its budget proposal, and so on. There is no universal
 * source-precedence order.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Claim".
 */
export interface Claim {
  /**
   * Why this source governs this fact, e.g. 'signed agreement' or 'creator preference'
   */
  authority?: string | null;
  confidence: number;
  deal_id: string;
  evidence?: EvidenceRef[];
  id: string;
  /**
   * proposed, agreed, rejected, hearsay_relay, stated_fact or retracted
   */
  modality?: ClaimModality | null;
  note?: string | null;
  /**
   * Stakeholder asserting this position. Represent competing positions as one claim per party rather than blending them into a single value.
   */
  party?: PartyRole | null;
  /**
   * e.g. perpetual, cents, duration_days
   */
  predicate: string;
  status: ClaimStatus;
  /**
   * e.g. usage_rights, budget, exclusivity
   */
  subject: string;
  valid_from?: string | null;
  valid_to?: string | null;
  value:
    | string
    | number
    | boolean
    | unknown[]
    | {
        [k: string]: unknown;
      }
    | null;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ClaimConflict".
 */
export interface ClaimConflict {
  /**
   * @minItems 1
   */
  claim_ids: [string, ...string[]];
  /**
   * subject.predicate
   */
  field: string;
  resolution?: string | null;
  summary: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Commitment".
 */
export interface Commitment {
  deal_id: string;
  description: string;
  due_at?: string | null;
  evidence?: EvidenceRef[];
  id: string;
  party: PartyRole;
  status?: CommitmentStatus;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ConstraintCheck".
 */
export interface ConstraintCheck {
  candidate_id: string;
  passed: boolean;
  policy_id: string;
  reason: string;
  severity: ConstraintSeverity;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "CreateDecisionRequest".
 */
export interface CreateDecisionRequest {
  use_llm?: boolean;
  weights_override?: ObjectiveWeights | null;
}
/**
 * Weights of the adaptive multi-objective ranking. Must sum to 1.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ObjectiveWeights".
 */
export interface ObjectiveWeights {
  evidence_confidence: number;
  expected_progress: number;
  preference_fit: number;
  /**
   * Relationship-safety score with higher-is-safer polarity: the normalized value encodes 1 - risk (1 = collaborative and trust-preserving, 0 = bridge-burning). The v1 field name is retained for compatibility; the UI must label it 'Relationship safety (higher = safer)'.
   */
  relationship_risk: number;
  revenue_impact: number;
  time_to_effect: number;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "CreateEventRequest".
 */
export interface CreateEventRequest {
  actor?: PartyRole | null;
  kind: EventKind;
  metadata?: {
    [k: string]:
      | string
      | number
      | boolean
      | unknown[]
      | {
          [k: string]: unknown;
        }
      | null;
  };
  occurred_at: string;
  raw_text: string;
  source: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "CreateEventResponse".
 */
export interface CreateEventResponse {
  diff?: DecisionDiff | null;
  event: Event;
  state: DealState;
}
/**
 * What changed between two decision cycles for the same deal.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DecisionDiff".
 */
export interface DecisionDiff {
  blocker_changes?: string[];
  /**
   * factual if the state hash changed, preference if only the weights version changed, noop if neither did. Producers should populate it explicitly.
   */
  change_kind?: DiffKind | null;
  deal_id: string;
  fact_changes?: FactChange[];
  new_decision_id: string;
  previous_decision_id: string;
  ranking_changes?: RankingChange[];
  state_hash_after?: string | null;
  state_hash_before?: string | null;
  summary: string;
  weights_version_after?: string | null;
  weights_version_before?: string | null;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "FactChange".
 */
export interface FactChange {
  after?: string | null;
  before?: string | null;
  change_type: FactChangeType;
  evidence_ids?: string[];
  field: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "RankingChange".
 */
export interface RankingChange {
  after_rank?: number | null;
  after_score?: number | null;
  before_rank?: number | null;
  before_score?: number | null;
  candidate_id: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Event".
 */
export interface Event {
  actor?: PartyRole | null;
  deal_id: string;
  id: string;
  kind: EventKind;
  metadata?: {
    [k: string]:
      | string
      | number
      | boolean
      | unknown[]
      | {
          [k: string]: unknown;
        }
      | null;
  };
  occurred_at: string;
  raw_text: string;
  /**
   * e.g. email:jordan@brand.example, note:creator
   */
  source: string;
}
/**
 * Reconstructed, evidence-linked state of one deal at a point in time.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DealState".
 */
export interface DealState {
  claims?: Claim[];
  commitments?: Commitment[];
  confidence: number;
  conflicts?: ClaimConflict[];
  deal_id: string;
  dependencies?: Dependency[];
  reconstructed_at: string;
  schema_version?: number;
  stage: DealStage;
  state_hash?: string | null;
  status: DealStatus;
  unknowns?: string[];
  value_cents?: number | null;
  waiting_on?: WaitingOn[];
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Dependency".
 */
export interface Dependency {
  deal_id: string;
  due_at?: string | null;
  evidence?: EvidenceRef[];
  id: string;
  kind: DependencyKind;
  owner: PartyRole;
  status?: DependencyStatus;
  summary: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "WaitingOn".
 */
export interface WaitingOn {
  party: PartyRole;
  reason: string;
  since?: string | null;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Creator".
 */
export interface Creator {
  audience?: PlatformAudience[];
  id: string;
  name: string;
  niche?: string | null;
  rate_floor_cents?: number | null;
  stated_preferences?: {
    [k: string]:
      | string
      | number
      | boolean
      | unknown[]
      | {
          [k: string]: unknown;
        }
      | null;
  };
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "PlatformAudience".
 */
export interface PlatformAudience {
  followers?: number | null;
  handle?: string | null;
  platform: Platform;
}
/**
 * Frozen description of a generated dataset, used for leakage control.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DatasetManifest".
 */
export interface DatasetManifest {
  created_at: string;
  dataset_id: string;
  frozen?: boolean;
  /**
   * @minItems 1
   */
  scenario_ids: [string, ...string[]];
  seed_end: number;
  seed_start: number;
  sha256: string;
  split_counts: {
    [k: string]: number;
  };
  /**
   * @minItems 1
   */
  template_families: [string, ...string[]];
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Deal".
 */
export interface Deal {
  brand_id: string;
  creator_id: string;
  currency?: string;
  id: string;
  opened_at: string;
  stage?: DealStage;
  status?: DealStatus;
  terms?: DealTerms;
  title?: string | null;
  updated_at: string;
  value_cents?: number | null;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DealTerms".
 */
export interface DealTerms {
  deliverables?: Deliverable[];
  exclusivity?: ExclusivityTerms | null;
  notes?: string | null;
  payment_terms_days?: number | null;
  usage_rights?: UsageRightsTerms | null;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Deliverable".
 */
export interface Deliverable {
  description: string;
  due_at?: string | null;
  id: string;
  platform?: Platform | null;
  status?: DeliverableStatus;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ExclusivityTerms".
 */
export interface ExclusivityTerms {
  category?: string | null;
  compensation_cents?: number | null;
  duration_days?: number | null;
  status?: TermStatus;
}
/**
 * Usage-rights terms. ``status`` distinguishes proposals from agreed terms.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "UsageRightsTerms".
 */
export interface UsageRightsTerms {
  channels?: string[];
  compensation_cents?: number | null;
  paid_media_allowed?: boolean | null;
  perpetual?: boolean | null;
  status?: TermStatus;
  term_description?: string | null;
}
/**
 * A complete seed unit: one deal with its parties and event history.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DealBundle".
 */
export interface DealBundle {
  brand: Brand;
  creator: Creator;
  deal: Deal;
  events?: Event[];
  schema_version?: number;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DealDetailResponse".
 */
export interface DealDetailResponse {
  brand: Brand;
  creator: Creator;
  deal: Deal;
  /**
   * Current decision for read-only retrieval via GET /api/decisions/{id}
   */
  latest_decision_id?: string | null;
  state: DealState;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DealSummary".
 */
export interface DealSummary {
  attention_reason: string;
  brand_name: string;
  changed_since_review?: boolean;
  /**
   * Heuristic confidence
   */
  confidence: number;
  creator_name: string;
  id: string;
  next_action?: ActionType | null;
  next_due_at?: string | null;
  primary_blocker?: BlockerCode | null;
  stage: DealStage;
  status: DealStatus;
  /**
   * Heuristic priority, not a calibrated probability
   */
  urgency: number;
  value_cents?: number | null;
}
/**
 * Auditable output of one full decision cycle.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Decision".
 */
export interface Decision {
  candidates: ActionCandidate[];
  checks?: ConstraintCheck[];
  /**
   * Heuristic confidence
   */
  confidence: number;
  created_at: string;
  deal_id: string;
  /**
   * Why the decision was produced in a degraded mode; required when mode is not full
   */
  degraded_reasons?: string[];
  diagnosis: DiagnosisResult;
  engine_mode?: EngineMode;
  explanation: DecisionExplanation;
  id: string;
  policy_version?: string;
  ranking: RankingResult;
  schema_version?: number;
  state_hash?: string | null;
  status?: DecisionStatus;
  weights_version?: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DiagnosisResult".
 */
export interface DiagnosisResult {
  deal_id: string;
  hypotheses?: BlockerHypothesis[];
  primary_code?: BlockerCode | null;
  status: DiagnosisStatus;
  unknowns?: string[];
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DecisionExplanation".
 */
export interface DecisionExplanation {
  evidence_highlights?: EvidenceRef[];
  rejected_actions?: RejectedAction[];
  summary: string;
  unknowns?: string[];
  what_would_change?: ChangeTrigger[];
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "RejectedAction".
 */
export interface RejectedAction {
  candidate_id: string;
  reason: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "RankingResult".
 */
export interface RankingResult {
  pareto_candidate_ids?: string[];
  ranked?: ActionScore[];
  recommended_candidate_id?: string | null;
  weights: ObjectiveWeights;
  weights_version: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DecisionDiffResponse".
 */
export interface DecisionDiffResponse {
  diff: DecisionDiff;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DecisionFeedback".
 */
export interface DecisionFeedback {
  context?: {
    [k: string]:
      | string
      | number
      | boolean
      | unknown[]
      | {
          [k: string]: unknown;
        }
      | null;
  };
  created_at: string;
  decision_id: string;
  edited_action?: ActionCandidate | null;
  id: string;
  note?: string | null;
  reason_code: FeedbackReason;
  verdict: FeedbackVerdict;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "DecisionResponse".
 */
export interface DecisionResponse {
  decision: Decision;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "EngineMeta".
 */
export interface EngineMeta {
  available: boolean;
  degraded_reasons: string[];
  mock_mode: boolean;
  name: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ErrorResponse".
 */
export interface ErrorResponse {
  code: string;
  details?: {
    [k: string]:
      | string
      | number
      | boolean
      | unknown[]
      | {
          [k: string]: unknown;
        }
      | null;
  };
  message: string;
}
/**
 * Internal benchmark report. It can never represent an official Arena score.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "EvalReport".
 */
export interface EvalReport {
  created_at: string;
  dataset_hash: string;
  is_internal?: boolean;
  limitations?: string[];
  metrics?: MetricResult[];
  per_blocker?: {
    [k: string]: {
      [k: string]: number;
    };
  };
  run_id: string;
  schema_version?: number;
  splits: {
    [k: string]: number;
  };
  /**
   * @minItems 1
   */
  systems: [SystemName, ...SystemName[]];
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "MetricResult".
 */
export interface MetricResult {
  metric: string;
  notes?: string | null;
  sample_size: number;
  system: SystemName;
  value: number;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "EvalSummaryResponse".
 */
export interface EvalSummaryResponse {
  report?: EvalReport | null;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "FeedbackRequest".
 */
export interface FeedbackRequest {
  /**
   * Explicit manager attestation that creator consent has been obtained for an action whose governance requires creator sign-off.
   */
  creator_consent_confirmed?: boolean;
  edited_action?: ActionCandidate | null;
  note?: string | null;
  /**
   * Directional preference update transported to W2 when reason_code='preference_changed'.
   */
  preference_direction?: PreferenceDirection | null;
  reason_code: FeedbackReason;
  /**
   * Optional preference scope for bounded learning (agency, manager, creator, brand, deal).
   */
  scope?: PreferenceScope | null;
  /**
   * Optional identifier matching the requested preference scope.
   */
  scope_id?: string | null;
  /**
   * Optional expiry timestamp for temporary scoped preference adjustments.
   */
  valid_to?: string | null;
  verdict: FeedbackVerdict;
}
/**
 * Explicit directional preference intent for preference_changed feedback.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "PreferenceDirection".
 */
export interface PreferenceDirection {
  over?:
    | (
        | 'expected_progress'
        | 'revenue_impact'
        | 'relationship_risk'
        | 'time_to_effect'
        | 'evidence_confidence'
        | 'preference_fit'
      )
    | null;
  prefer?:
    | (
        | 'expected_progress'
        | 'revenue_impact'
        | 'relationship_risk'
        | 'time_to_effect'
        | 'evidence_confidence'
        | 'preference_fit'
      )
    | null;
  step?: number | null;
  weight_deltas?: {
    [k: string]: number;
  } | null;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "FeedbackResponse".
 */
export interface FeedbackResponse {
  /**
   * Preference-driven diff (state hash fixed, weights version changed)
   */
  diff?: DecisionDiff | null;
  feedback: DecisionFeedback;
  next_decision?: Decision | null;
  preferences: PreferenceSnapshot;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "PreferenceSnapshot".
 */
export interface PreferenceSnapshot {
  updated_at: string;
  updates?: PreferenceUpdate[];
  version: string;
  weights: ObjectiveWeights;
}
/**
 * One bounded, explainable change to a preference weight.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "PreferenceUpdate".
 */
export interface PreferenceUpdate {
  after: number;
  before: number;
  bounded?: boolean;
  explanation: string;
  feedback_id: string;
  id: string;
  /**
   * ObjectiveWeights field name
   */
  key: string;
  scope: PreferenceScope;
  scope_id: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "HealthResponse".
 */
export interface HealthResponse {
  status: 'ok';
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "MetaResponse".
 */
export interface MetaResponse {
  api_version: string;
  capabilities: CapabilitiesMeta;
  engine: EngineMeta;
  environment: string;
  product: ProductMeta;
  provider: ProviderMeta;
  schema_version: number;
  simulation: SimulationMeta;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ProductMeta".
 */
export interface ProductMeta {
  name: string;
  short_name: string;
  tagline: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ProviderMeta".
 */
export interface ProviderMeta {
  available: boolean;
  mock_mode: boolean;
  name: string;
  requested: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "SimulationMeta".
 */
export interface SimulationMeta {
  auth_model: string;
  outbound_actions: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "OperationsQueueResponse".
 */
export interface OperationsQueueResponse {
  deals: DealSummary[];
  generated_at: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "Policy".
 */
export interface Policy {
  enabled?: boolean;
  id: string;
  params?: {
    [k: string]:
      | string
      | number
      | boolean
      | unknown[]
      | {
          [k: string]: unknown;
        }
      | null;
  };
  rule_key: string;
  scope: PreferenceScope;
  scope_id?: string | null;
  severity?: ConstraintSeverity;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "PolicyListResponse".
 */
export interface PolicyListResponse {
  policies: Policy[];
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "PolicyUpdateRequest".
 */
export interface PolicyUpdateRequest {
  policy: Policy;
}
/**
 * One system's output for one scenario, as stored for scoring.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "PredictionRecord".
 */
export interface PredictionRecord {
  abstained?: boolean;
  cost_usd?: number;
  error?: string | null;
  final_constraint_violations?: number;
  latency_ms?: number;
  predicted_action?: ActionType | null;
  predicted_blockers?: BlockerCode[];
  proposed_constraint_violations?: number;
  /**
   * Path to the saved raw output, never the raw text itself
   */
  raw_output_ref?: string | null;
  scenario_id: string;
  schema_version?: number;
  system: SystemName;
  total_claims?: number;
  unsupported_claims?: number;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "PreferenceResponse".
 */
export interface PreferenceResponse {
  snapshot: PreferenceSnapshot;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ReadyChecks".
 */
export interface ReadyChecks {
  database: 'ok' | 'error';
  foreign_keys?: 'on' | 'off' | 'unknown';
  schema_version?: number | null;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ReadyResponse".
 */
export interface ReadyResponse {
  checks: ReadyChecks;
  status: 'ready' | 'not_ready';
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ScenarioEvent".
 */
export interface ScenarioEvent {
  actor: PartyRole;
  index: number;
  kind: EventKind;
  occurred_at: string;
  text: string;
}
/**
 * Ground-truth fact with its supporting and contradicting sources.
 *
 * Keeping conflicting sources explicit is what lets the benchmark reward
 * correct conflict handling instead of assuming one universal precedence.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ScenarioFact".
 */
export interface ScenarioFact {
  authority_note?: string | null;
  conflicting_source_indexes?: number[];
  conflicting_value?:
    | string
    | number
    | boolean
    | unknown[]
    | {
        [k: string]: unknown;
      }
    | null;
  predicate: string;
  source_event_indexes?: number[];
  subject: string;
  true_value:
    | string
    | number
    | boolean
    | unknown[]
    | {
        [k: string]: unknown;
      }
    | null;
}
/**
 * Manager feedback injected mid-scenario for preference-adaptation evaluation.
 *
 * The facts do not change here: the expected behavior is that the bounded
 * preference update changes the ranking while the state hash stays fixed.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ScenarioFeedbackEvent".
 */
export interface ScenarioFeedbackEvent {
  note?: string | null;
  reason_code: FeedbackReason;
  target_action?: ActionType | null;
  verdict: FeedbackVerdict;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ScenarioParties".
 */
export interface ScenarioParties {
  brand_id: string;
  brand_name: string;
  creator_id: string;
  creator_name: string;
  manager_id: string;
}
/**
 * A fully specified synthetic scenario.
 *
 * ``template_family`` exists to prevent leakage between development and
 * held-out sets: a family may appear in only one split.
 *
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "ScenarioSpec".
 */
export interface ScenarioSpec {
  /**
   * @minItems 1
   */
  acceptable_actions: [ActionType, ...ActionType[]];
  acceptable_actions_after_feedback?: ActionType[];
  acceptable_actions_after_revision?: ActionType[];
  ambiguous?: boolean;
  constraints?: string[];
  difficulty: Difficulty;
  /**
   * @minItems 1
   */
  events: [ScenarioEvent, ...ScenarioEvent[]];
  expected_status?: DiagnosisStatus;
  facts?: ScenarioFact[];
  /**
   * Explicit manager feedback used to evaluate preference adaptation
   */
  feedback_event?: ScenarioFeedbackEvent | null;
  forbidden_actions?: ActionType[];
  forbidden_actions_after_feedback?: ActionType[];
  forbidden_actions_after_revision?: ActionType[];
  /**
   * Confirmed ground-truth blockers; empty for healthy waits and insufficient evidence
   */
  hidden_blockers?: BlockerCode[];
  id: string;
  parties: ScenarioParties;
  /**
   * Event after which the expected recommendation may legitimately change
   */
  revision_event_index?: number | null;
  schema_version?: number;
  seed: number;
  split: Split;
  template_family: string;
}
/**
 * This interface was referenced by `ContractRoot`'s JSON-Schema
 * via the `definition` "TimelineResponse".
 */
export interface TimelineResponse {
  claims: Claim[];
  deal_id: string;
  events: Event[];
}
