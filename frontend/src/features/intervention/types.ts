/**
 * W19 intervention planner: the context a plan is derived from and the plan itself.
 *
 * Everything here is read-only. A plan arranges what the existing decision already
 * contains; it never introduces a new action, approval or commercial term.
 */
import type {
  ActionCandidate,
  ActionType,
  ApprovalTier,
  ChangeTrigger,
  CommitmentStatus,
  ConstraintCheck,
  DealDetailResponse,
  Decision,
  DependencyKind,
  DependencyStatus,
  Event,
  EvidenceRef,
  PartyRole,
} from '../../api/contracts.gen';

/**
 * The same four values as the app's `Provenance`, restated so this module is
 * self-contained and can be mounted without the app store or router.
 */
export type RescueProvenance = 'live' | 'contract-fixture' | 'illustrative' | 'recomputed';

/**
 * The shared structural contract a host passes in.
 *
 * No `RescueContext` existed in the pinned base, so this module owns the
 * structural definition. Any caller object with these fields is accepted;
 * nothing here depends on the app store, the router or the data source.
 */
export interface RescueContext {
  readonly detail: DealDetailResponse;
  readonly decision: Decision;
  readonly events: readonly Event[];
  /** True when the decision predates the latest facts, policies or recommendation. */
  readonly stale: boolean;
  readonly provenance: RescueProvenance;
}

/** Props are the context itself, so a host can spread its own compatible object. */
export interface InterventionPlanProps extends RescueContext {
  /** Optional outer class. This module ships no global styles of its own. */
  readonly className?: string;
  /**
   * The host already lists the decision's own change triggers (`what_would_change`). The plan
   * then shows only its own triggers and points to the host's list instead of repeating it.
   */
  readonly engineTriggersShownElsewhere?: boolean;
  /** The host already lists the recommended candidate's policy checks next to the action. */
  readonly policyChecksShownElsewhere?: boolean;
}

/**
 * The plan's posture:
 * - `act`: the engine's recommended option is admissible; carry it out.
 * - `wait`: no active blocker or the engine recommends waiting.
 * - `inquire`: the record cannot name the blocker yet; ask before acting.
 * - `stop`: terminal rejection or an already settled recommendation.
 * - `blocked`: every generated option fails a hard policy.
 * - `reassess`: the decision is stale; only reassessment guidance is shown.
 */
export type PlanMode = 'act' | 'wait' | 'inquire' | 'stop' | 'blocked' | 'reassess';

/** The one operative step. `candidateId` is present only when it is an existing engine candidate. */
export interface PlanStep {
  readonly label: string;
  readonly title: string;
  readonly body: string;
  readonly candidateId?: string;
  readonly actionType?: ActionType;
  readonly expectedEffect?: string;
}

/** An outstanding dependency, with absence preserved instead of filled in. */
export interface PlanDependency {
  readonly id: string;
  readonly summary: string;
  readonly kind: DependencyKind;
  readonly status: DependencyStatus | 'unknown';
  /** null when the record names no owner. It is never guessed. */
  readonly owner: PartyRole | null;
  readonly ownerLabel: string;
  /** null when no deadline is recorded. */
  readonly dueAt: string | null;
  /** null when no evidence is attached; false when a quote cannot be found in its source. */
  readonly evidenceVerified: boolean | null;
  readonly evidence: readonly EvidenceRef[];
}

/** An open or missed promise made in the thread. */
export interface PlanCommitment {
  readonly id: string;
  readonly party: PartyRole;
  readonly partyLabel: string;
  readonly description: string;
  readonly dueAt: string | null;
  readonly status: CommitmentStatus | 'unknown';
}

/** At most one question, chosen by what currently blocks safe planning. */
export interface ClarificationQuestion {
  readonly question: string;
  readonly basis:
    | 'conflict'
    | 'unknown_claim'
    | 'unknown'
    | 'dependency_owner'
    | 'approval_level'
    | 'creator_consent';
  readonly detail: string;
}

/** A conditional planning statement. It is not a new action or a promised outcome. */
export interface Contingency {
  readonly condition: string;
  readonly outcome: string;
  readonly basis: 'engine_trigger' | 'creator_consent' | 'dependency';
}

/** Evidence, grouped by the material claim it supports. */
export interface EvidenceGroup {
  readonly label: string;
  readonly refs: readonly EvidenceRef[];
}

/** Existing policy state around the operative option. Unknowns stay null. */
export interface PlanGuardrails {
  readonly approvalTier: ApprovalTier | null;
  /** null means the decision does not state a requirement; it is not "no consent needed". */
  readonly creatorConsentRequired: boolean | null;
  readonly blockChecks: readonly ConstraintCheck[];
  readonly warnChecks: readonly ConstraintCheck[];
  readonly policyVersion: string | null;
}

/** Everything the planner derived, in the order the interface reads it. */
export interface InterventionPlan {
  readonly mode: PlanMode;
  readonly headline: string;
  readonly now: PlanStep;
  readonly whyItMatters: string;
  readonly dependencies: readonly PlanDependency[];
  readonly commitments: readonly PlanCommitment[];
  readonly informationRequired: readonly string[];
  readonly clarification: ClarificationQuestion | null;
  readonly reassessWhen: readonly ChangeTrigger[];
  readonly stopWhen: readonly string[];
  readonly contingencies: readonly Contingency[];
  readonly evidenceGroups: readonly EvidenceGroup[];
  readonly guardrails: PlanGuardrails;
  /** The existing recommended candidate this plan is about, if there is one. */
  readonly candidate: ActionCandidate | null;
  readonly provenance: RescueProvenance;
  readonly stale: boolean;
  readonly limits: readonly string[];
}
