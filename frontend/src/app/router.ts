/** Four routes do not justify a router dependency. Hash-based, so any static host works. */
import { useSyncExternalStore } from 'react';

export type Route =
  | { page: 'operations' }
  | { page: 'deal'; dealId: string; event?: string; fromDecision?: boolean }
  | { page: 'decision'; dealId: string }
  | { page: 'lab' }
  | { page: 'not-found' };

export function parseRoute(hash: string): Route {
  const [path, query = ''] = hash.replace(/^#/, '').split('?');
  const parts = path.split('/').filter(Boolean).map(decodeURIComponent);
  const params = new URLSearchParams(query);
  if (parts.length === 0) return { page: 'operations' };
  if (parts[0] === 'lab' && parts.length === 1) return { page: 'lab' };
  if (parts[0] === 'deals' && parts[1]) {
    if (parts.length === 2) {
      return {
        page: 'deal',
        dealId: parts[1],
        event: params.get('event') ?? undefined,
        fromDecision: params.get('from') === 'decision',
      };
    }
    if (parts.length === 3 && parts[2] === 'decision') return { page: 'decision', dealId: parts[1] };
  }
  return { page: 'not-found' };
}

export const paths = {
  operations: '#/',
  lab: '#/lab',
  deal: (dealId: string, options: { event?: string; fromDecision?: boolean } = {}) => {
    const params = new URLSearchParams();
    if (options.event) params.set('event', options.event);
    if (options.fromDecision) params.set('from', 'decision');
    const query = params.toString();
    return `#/deals/${encodeURIComponent(dealId)}${query ? `?${query}` : ''}`;
  },
  decision: (dealId: string) => `#/deals/${encodeURIComponent(dealId)}/decision`,
};

const subscribe = (notify: () => void) => {
  window.addEventListener('hashchange', notify);
  return () => window.removeEventListener('hashchange', notify);
};

export function useRoute(): Route {
  return parseRoute(useSyncExternalStore(subscribe, () => window.location.hash));
}

export const navigate = (path: string) => {
  window.location.hash = path;
};
