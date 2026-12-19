/**
 * Everything the UI knows about the world comes through this interface, so live data
 * replaces fixtures without page changes. Payloads are the W0 contracts.
 */
import type {
  CreateEventRequest,
  CreateEventResponse,
  DealDetailResponse,
  Decision,
  EvalSummaryResponse,
  FeedbackRequest,
  FeedbackResponse,
  OperationsQueueResponse,
  Policy,
  PolicyListResponse,
  PreferenceResponse,
  TimelineResponse,
} from './contracts.gen';

export type SourceKind = 'fixtures' | 'http';

/** Where a decision came from. Shown next to every decision so nothing passes as live by accident. */
export type Provenance = 'contract-fixture' | 'illustrative' | 'recomputed' | 'live';

/** A statement in a payload that the record does not support. */
export interface Caveat {
  /** Exact text being questioned; the caveat disappears if the text changes. */
  match: string;
  note: string;
}

export interface DecisionNotes {
  provenance: Provenance;
  /** Demo-only draft messages by candidate id, used when the engine supplies none. */
  illustrativeDrafts: Record<string, string>;
}

/** Fixture-only controls that stand in for the outside world. */
export interface DemoControls {
  /** The deal the scripted reply belongs to. */
  dealId: string;
  scriptedEvent: CreateEventRequest;
  /** The one feedback the shared fixtures record a learned update for. */
  sampleFeedback: { decisionId: string; request: FeedbackRequest; candidateId: string };
  /** Sample statements the record does not support. */
  caveats: Caveat[];
  /** Known problems in the sample data, stated to the reader. */
  dataNotes: { title: string; detail: string }[];
  reset(): void;
}

/** One parameter a supported policy type accepts (W8 catalog, read-only). */
export interface EffectivePolicyParam {
  name: string;
  description: string;
  minimum: number;
  maximum: number;
  default: number | null;
  unit: string;
  kind: string;
  stricter: string;
}

/** One supported policy type the engine can enforce. */
export interface EffectivePolicyCatalogEntry {
  rule_key: string;
  title: string;
  description: string;
  hard: boolean;
  default_severity: string;
  can_disable: boolean;
  params: EffectivePolicyParam[];
}

/** What happened to one stored policy row (`applied`, `overridden`, `ignored`, `inherent`). */
export interface EffectivePolicyStatus {
  policy_id: string;
  rule_key: string;
  status: string;
  note: string;
}

/** Response of the additive W8 `GET /api/policies/effective` endpoint. */
export interface EffectivePoliciesResponse {
  deal_id: string | null;
  engine: string;
  enforced_by_engine: boolean;
  policy_version: string;
  catalog: EffectivePolicyCatalogEntry[];
  effective: Policy[];
  statuses: EffectivePolicyStatus[];
}

export interface PreferenceQuery {
  dealId?: string;
  creatorId?: string;
  brandId?: string;
}

export interface DealCommercialValue {
  currentValueCents: number | null;
  initialValueCents: number | null;
}

export interface DataSource {
  readonly kind: SourceKind;
  readonly demo?: DemoControls;
  getQueue(): Promise<OperationsQueueResponse>;
  getDeal(dealId: string): Promise<DealDetailResponse>;
  getTimeline(dealId: string): Promise<TimelineResponse>;
  /** null when the source does not know a current decision for the deal. */
  getLatestDecision(dealId: string): Promise<Decision | null>;
  getDecision(decisionId: string): Promise<Decision>;
  runDecision(dealId: string): Promise<Decision>;
  createEvent(dealId: string, request: CreateEventRequest): Promise<CreateEventResponse>;
  getPolicies(): Promise<PolicyListResponse>;
  getEffectivePolicies(dealId?: string): Promise<EffectivePoliciesResponse>;
  updatePolicy(policy: Policy): Promise<PolicyListResponse>;
  /** candidateId is the option the manager was looking at; the v1 API cannot receive it. */
  submitFeedback(
    decisionId: string,
    request: FeedbackRequest,
    candidateId: string,
  ): Promise<FeedbackResponse>;
  getPreferences(query?: PreferenceQuery): Promise<PreferenceResponse>;
  getEvalSummary(): Promise<EvalSummaryResponse>;
  /** True when the backend flagged the deal's latest decision as stale (e.g. X-ADI-Decision-Stale). */
  isDealDecisionStale?(dealId: string): boolean;
  /** Latest reconstructed state value vs initial deal record value observed from /deals/:id or /events. */
  getKnownDealValue?(dealId: string): DealCommercialValue | null;
  notesFor(decision: Decision): DecisionNotes;
}

export class SourceError extends Error {
  constructor(
    public readonly code: string,
    message: string,
    /** The API error envelope's details, when it sent any (e.g. event_persisted). */
    public readonly details?: Record<string, unknown>,
  ) {
    super(message);
    this.name = 'SourceError';
  }
}
