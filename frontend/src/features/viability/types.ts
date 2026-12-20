/**
 * Commercial viability: can the evidenced package clear the evidenced minimum?
 *
 * Every monetary value is integer cents. Every conclusion names the claims and
 * quotes behind it, or says what is missing. Nothing here grants permission or
 * creator consent: a number clearing a threshold is only a number clearing a
 * threshold.
 */
import type {
  DealDetailResponse,
  Decision,
  Event,
  EvidenceRef,
} from '../../api/contracts.gen';

/** Where the data on screen came from. `live` is only ever set by the host. */
export type ViabilityProvenance =
  | 'live'
  | 'contract-fixture'
  | 'illustrative'
  | 'recomputed';

/** Who stated a fact, or how it was obtained. */
export type FactBasis =
  | 'brand-stated'
  | 'creator-stated'
  | 'manager-stated'
  | 'agreed'
  | 'profile'
  | 'deal-terms'
  | 'derived'
  | 'host-provided'
  | 'unknown';

/** How much weight the number itself deserves. Never a probability. */
export type FactConfidence =
  | 'evidenced'
  | 'stated'
  | 'derived'
  | 'assumed'
  | 'unknown';

export type ViabilityStatus =
  | 'shortfall'
  | 'meets-minimum'
  | 'surplus'
  | 'unknown';

export interface MoneyFact {
  cents: number;
  currency: string;
  label: string;
  basis: FactBasis;
  confidence: FactConfidence;
  claimIds: string[];
  evidence: EvidenceRef[];
  /** What this number is not, or what it depends on. */
  caveat?: string;
}

export interface RightsOption {
  id: string;
  label: string;
  cents: number | null;
  /** Usage term this price was quoted for, when the record pairs one. */
  termDays: number | null;
  /**
   * `yes` only when the option demonstrably covers the requested package.
   * An alternative for another term is `no`; an unpaired option is `unknown`.
   */
  applicable: 'yes' | 'no' | 'unknown';
  basis: FactBasis;
  claimIds: string[];
  evidence: EvidenceRef[];
  caveat?: string;
}

export interface RightsGroup {
  id: string;
  label: string;
  options: RightsOption[];
  /** Why the options must not be added together. */
  reason: string;
}

export interface CarveOut {
  name: string;
  status: 'rival-obligation' | 'requested' | 'granted' | 'named' | 'covered' | 'outstanding';
  evidence: EvidenceRef[];
}

export interface ExclusivityComparison {
  requestedDays: number | null;
  capDays: number | null;
  overByDays: number | null;
  status: 'over' | 'within' | 'unknown';
  requestedBasis: FactBasis;
  capBasis: FactBasis;
  carveOuts: CarveOut[];
  outstandingCarveOuts: string[];
  /** Duration is within the cap and every named rival obligation is carved out. */
  clear: boolean;
  caveat?: string;
}

export interface MissingInformation {
  code: string;
  message: string;
}

export interface Assumption {
  code: string;
  message: string;
  cents?: number | null;
}

/** Audit row for one claim: what it said, and whether (and why) it was used. */
export interface SourceClaim {
  claimId: string;
  subject: string;
  predicate: string;
  party: string | null;
  value: string;
  status: string;
  modality: string | null;
  authority: string | null;
  evidence: EvidenceRef[];
  used: boolean;
  reason: string;
}

export interface RequirementOption {
  label: string;
  cents: number;
  rightsOptionId: string | null;
  caveat?: string;
}

export interface ViabilityContext {
  detail: DealDetailResponse;
  events?: readonly Event[];
  decision?: Decision | null;
  /** The host saw newer facts than the decision it is showing. */
  stale?: boolean;
  provenance?: ViabilityProvenance;
  /**
   * A manager target established outside the deal record. It is always shown
   * as a target, never folded into the creator's minimum.
   */
  managerTargetCents?: number | null;
}

export interface ViabilityAssessment {
  status: ViabilityStatus;
  headline: string;
  currency: string;
  brandOffer: MoneyFact | null;
  brandCeiling: MoneyFact | null;
  brandRightsCompensation: MoneyFact | null;
  creatorBaseRate: MoneyFact | null;
  creatorFloor: MoneyFact | null;
  managerTarget: MoneyFact | null;
  /** Stated all-in minimum when evidenced, otherwise the labelled computation. */
  packageMinimum: MoneyFact | null;
  /** True when no all-in total was stated and base + rights was used. */
  packageMinimumIsDerived: boolean;
  /** One requirement per applicable rights alternative; never summed together. */
  requirementOptions: RequirementOption[];
  rights: RightsGroup[];
  applicableRightsTotal: number | null;
  shortfallCents: number | null;
  surplusCents: number | null;
  exclusivity: ExclusivityComparison;
  missing: MissingInformation[];
  assumptions: Assumption[];
  sources: SourceClaim[];
  stale: boolean;
  staleReasons: string[];
  provenance: ViabilityProvenance;
  consent: { established: boolean; note: string };
}
