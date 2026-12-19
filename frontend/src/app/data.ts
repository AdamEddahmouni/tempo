/** Loading data through the source, keeping the last good value on screen while refreshing. */
import { useCallback, useEffect, useState } from 'react';
import type { DealDetailResponse, Decision, Event } from '../api/contracts.gen';
import { SourceError } from '../api/source';
import { useDesk } from './store';

export interface Async<T> {
  data: T | undefined;
  error: SourceError | undefined;
  loading: boolean;
  retry(): void;
}

export function useAsync<T>(load: () => Promise<T>, key: string): Async<T> {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ key: string; data?: T; error?: SourceError }>({ key: '' });
  const [settled, setSettled] = useState('');
  const request = `${key}#${attempt}`;

  useEffect(() => {
    let current = true;
    load().then(
      (data) => {
        if (!current) return;
        setResult({ key, data });
        setSettled(request);
      },
      (error: unknown) => {
        if (!current) return;
        setResult({
          key,
          error:
            error instanceof SourceError
              ? error
              : new SourceError('unknown', error instanceof Error ? error.message : 'Something failed.'),
        });
        setSettled(request);
      },
    );
    return () => {
      current = false;
    };
    // `request` stands for everything `load` reads.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [request]);

  // Data for another subject (a different deal) must never show under this one.
  const sameSubject = result.key.split('@')[0] === key.split('@')[0];
  const loading = settled !== request;
  return {
    data: sameSubject ? result.data : undefined,
    error: sameSubject && !loading ? result.error : undefined,
    loading,
    retry: useCallback(() => setAttempt((n) => n + 1), []),
  };
}

export interface DealBundleView {
  detail: DealDetailResponse;
  events: Event[];
}

export function useDeal(dealId: string): Async<DealBundleView> {
  const { source, revision } = useDesk();
  return useAsync(async () => {
    const [detail, timeline] = await Promise.all([source.getDeal(dealId), source.getTimeline(dealId)]);
    return { detail, events: timeline.events };
  }, `deal:${dealId}@${revision}`);
}

export interface DecisionView {
  /** The decision on screen. */
  shown: Decision | null;
  /** The newest one the source knows about. */
  latest: Decision | null;
}

export function useDecision(dealId: string): Async<DecisionView> {
  const { source, revision, pins, pin } = useDesk();
  const pinned = pins[dealId];
  const state = useAsync(async () => {
    const latest = await source.getLatestDecision(dealId);
    const shown = pinned && pinned !== latest?.id ? await source.getDecision(pinned) : latest;
    return { shown, latest };
  }, `decision:${dealId}@${revision}:${pinned ?? ''}`);

  const shownId = state.data?.shown?.id;
  useEffect(() => {
    if (!pinned && shownId) pin(dealId, shownId);
  }, [pinned, shownId, dealId, pin]);

  return state;
}
