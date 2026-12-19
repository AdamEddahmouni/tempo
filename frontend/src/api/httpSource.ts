/** Live API, using the routes in docs/PROPOSAL.md and the payloads in docs/w5/openapi.json. */
import type {
  CreateDecisionRequest,
  CreateEventResponse,
  DealDetailResponse,
  Decision,
  DecisionResponse,
  ErrorResponse,
  EvalSummaryResponse,
  FeedbackResponse,
  MetaResponse,
  OperationsQueueResponse,
  Policy,
  PolicyListResponse,
  PreferenceResponse,
  TimelineResponse,
} from './contracts.gen';
import {
  SourceError,
  type DataSource,
  type DealCommercialValue,
  type EffectivePoliciesResponse,
  type PreferenceQuery,
} from './source';

export interface HttpOptions {
  baseUrl?: string;
  fetchImpl?: typeof fetch;
  /** Remembers the decision ids this browser produced, for an API that names none on the deal. */
  storage?: Pick<Storage, 'getItem' | 'setItem'> & Partial<Pick<Storage, 'removeItem'>>;
  timeoutMs?: number;
}

const isErrorResponse = (body: unknown): body is ErrorResponse =>
  typeof body === 'object' && body !== null && 'code' in body && 'message' in body;

export function createHttpSource(options: HttpOptions = {}): DataSource {
  const { baseUrl = '/api', timeoutMs = 15_000 } = options;
  const fetchImpl = options.fetchImpl ?? ((input, init) => fetch(input, init));
  const storage = options.storage ?? globalThis.sessionStorage;
  const id = encodeURIComponent;
  const key = (dealId: string) => `decision:${dealId}`;
  const valueKey = (dealId: string) => `deal_value:${dealId}`;
  const staleDeals = new Map<string, boolean>();
  const knownValues = new Map<string, DealCommercialValue>();
  const inflightDeals = new Map<string, Promise<DealDetailResponse>>();
  let cachedUseLlm: boolean | undefined;

  const readStoredValue = (dealId: string): DealCommercialValue | null => {
    const mem = knownValues.get(dealId);
    if (mem) return mem;
    const raw = storage?.getItem(valueKey(dealId));
    if (!raw) return null;
    try {
      const parsed = JSON.parse(raw) as DealCommercialValue;
      if (
        parsed &&
        typeof parsed === 'object' &&
        ('currentValueCents' in parsed || 'initialValueCents' in parsed)
      ) {
        knownValues.set(dealId, parsed);
        return parsed;
      }
    } catch {
      // ignore malformed storage entry
    }
    return null;
  };

  const writeStoredValue = (dealId: string, next: DealCommercialValue) => {
    knownValues.set(dealId, next);
    try {
      storage?.setItem(valueKey(dealId), JSON.stringify(next));
    } catch {
      // ignore storage quota errors
    }
  };

  async function requestRaw<T>(
    method: 'GET' | 'POST' | 'PUT',
    path: string,
    body?: unknown,
  ): Promise<{ payload: T; headers: Headers }> {
    let response: Response;
    try {
      response = await fetchImpl(`${baseUrl}${path}`, {
        method,
        headers: body === undefined ? undefined : { 'content-type': 'application/json' },
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: AbortSignal.timeout(timeoutMs),
      });
    } catch {
      throw new SourceError('unreachable', 'The API did not answer. Check that the backend is running.');
    }
    const payload: unknown = await response.json().catch(() => undefined);
    if (!response.ok) {
      if (isErrorResponse(payload)) {
        throw new SourceError(
          payload.code,
          payload.message,
          payload.details as Record<string, unknown> | undefined,
        );
      }
      throw new SourceError(`http_${response.status}`, `The API returned ${response.status}.`);
    }
    if (payload === undefined) throw new SourceError('bad_payload', 'The API response was not JSON.');
    return { payload: payload as T, headers: response.headers };
  }

  async function call<T>(method: 'GET' | 'POST' | 'PUT', path: string, body?: unknown): Promise<T> {
    return (await requestRaw<T>(method, path, body)).payload;
  }

  async function resolveUseLlm(): Promise<boolean> {
    if (cachedUseLlm !== undefined) return cachedUseLlm;
    try {
      const meta = await call<Partial<MetaResponse>>('GET', '/meta');
      if (meta?.provider && typeof meta.provider.available === 'boolean') {
        cachedUseLlm = meta.provider.available && !meta.provider.mock_mode;
        return cachedUseLlm;
      }
    } catch {
      // Fall back to default request contract if /meta is unavailable.
    }
    cachedUseLlm = true;
    return cachedUseLlm;
  }

  const remember = (decision: Decision) => {
    storage?.setItem(key(decision.deal_id), decision.id);
    staleDeals.set(decision.deal_id, false);
    return decision;
  };

  const fetchDeal = (dealId: string) => {
    const active = inflightDeals.get(dealId);
    if (active) return active;
    const pending = requestRaw<DealDetailResponse>('GET', `/deals/${id(dealId)}`)
      .then(({ payload, headers }) => {
        staleDeals.set(dealId, headers.get('x-adi-decision-stale') === 'true');
        if (payload?.deal || payload?.state) {
          const initial = payload.deal?.value_cents ?? null;
          const current = payload.state?.value_cents ?? initial;
          writeStoredValue(dealId, { currentValueCents: current, initialValueCents: initial });
        }
        return payload;
      })
      .finally(() => {
        inflightDeals.delete(dealId);
      });
    inflightDeals.set(dealId, pending);
    return pending;
  };

  const getDecision = async (decisionId: string) =>
    (await call<DecisionResponse>('GET', `/decisions/${id(decisionId)}`)).decision;

  return {
    kind: 'http',
    getQueue: () => call<OperationsQueueResponse>('GET', '/deals?view=attention'),
    getDeal: fetchDeal,
    getTimeline: (dealId) => call<TimelineResponse>('GET', `/deals/${id(dealId)}/timeline`),
    async getLatestDecision(dealId) {
      const detail = await fetchDeal(dealId);
      if (detail.latest_decision_id) return getDecision(detail.latest_decision_id);
      const remembered = storage?.getItem(key(dealId));
      if (!remembered) return null;
      try {
        return await getDecision(remembered);
      } catch (error) {
        // A browser tab kept open across a database reseed remembers a decision the API no longer
        // has. Forget it and show the deal as having no recommendation yet.
        if (error instanceof SourceError && error.code === 'decision_not_found') {
          storage?.removeItem?.(key(dealId));
          return null;
        }
        throw error;
      }
    },
    getDecision,
    async runDecision(dealId) {
      const useLlm = await resolveUseLlm();
      const body: CreateDecisionRequest = { use_llm: useLlm };
      const result = await call<DecisionResponse>('POST', `/deals/${id(dealId)}/decisions`, body);
      return remember(result.decision);
    },
    async createEvent(dealId, request) {
      const result = await call<CreateEventResponse>('POST', `/deals/${id(dealId)}/events`, request);
      if (result.state && 'value_cents' in result.state) {
        const prev = readStoredValue(dealId);
        const current = result.state.value_cents ?? prev?.currentValueCents ?? null;
        const initial = prev?.initialValueCents ?? null;
        writeStoredValue(dealId, { currentValueCents: current, initialValueCents: initial });
      }
      if (result.diff) {
        storage?.setItem(key(dealId), result.diff.new_decision_id);
        staleDeals.set(dealId, false);
      }
      return result;
    },
    async submitFeedback(decisionId, request) {
      const result = await call<FeedbackResponse>('POST', `/decisions/${id(decisionId)}/feedback`, request);
      if (result.next_decision) remember(result.next_decision);
      return result;
    },
    getPolicies: () => call<PolicyListResponse>('GET', '/policies'),
    getEffectivePolicies: (dealId?: string) =>
      call<EffectivePoliciesResponse>(
        'GET',
        `/policies/effective${dealId ? `?deal_id=${id(dealId)}` : ''}`,
      ),
    updatePolicy: (policy: Policy) =>
      call<PolicyListResponse>('PUT', '/policies', { policy }),
    getPreferences(query?: PreferenceQuery) {
      const params = new URLSearchParams();
      if (query?.dealId) params.set('deal_id', query.dealId);
      if (query?.creatorId) params.set('creator_id', query.creatorId);
      if (query?.brandId) params.set('brand_id', query.brandId);
      const qs = params.toString();
      return call<PreferenceResponse>('GET', `/preferences${qs ? `?${qs}` : ''}`);
    },
    getEvalSummary: () => call<EvalSummaryResponse>('GET', '/eval/summary'),
    isDealDecisionStale: (dealId: string) => staleDeals.get(dealId) === true,
    getKnownDealValue: (dealId: string) => readStoredValue(dealId),
    notesFor: () => ({ provenance: 'live', illustrativeDrafts: {} }),
  };
}
