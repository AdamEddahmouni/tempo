/**
 * Session state the server does not hold: which decision the manager is reading, what
 * changed since they looked, and the last factual and preference changes.
 * Nothing re-orders under the reader: a newer decision waits behind a notice.
 */
import { createContext, use, useCallback, useMemo, useState, type ReactNode } from 'react';
import type {
  CreateEventRequest,
  CreateEventResponse,
  Decision,
  DecisionDiff,
  FeedbackResponse,
  PreferenceSnapshot,
} from '../api/contracts.gen';
import type { DataSource } from '../api/source';

export interface FeedbackOutcome {
  dealId: string;
  candidateId: string;
  /** The decision the feedback was given on. */
  previous: Decision;
  before: PreferenceSnapshot;
  response: FeedbackResponse;
}

interface Desk {
  source: DataSource;
  /** Bumps after every write, so views refetch. */
  revision: number;
  /** Refetch views after a write that did not go through recordEvent (e.g. a policy save). */
  refresh(): void;
  /** The deal the navigation's Deal and Decision links open. */
  currentDeal: string | undefined;
  setCurrentDeal(dealId: string): void;
  pins: Record<string, string>;
  pin(dealId: string, decisionId: string): void;
  diffs: Record<string, DecisionDiff>;
  changed: ReadonlySet<string>;
  markSeen(dealId: string): void;
  feedback: FeedbackOutcome | null;
  recordFeedback(outcome: FeedbackOutcome): void;
  replied: boolean;
  demoBusy: boolean;
  demoError: string | null;
  playReply(dealId: string): Promise<void>;
  /** Record a simulated message through the API and apply its result to the desk. */
  recordEvent(dealId: string, request: CreateEventRequest): Promise<CreateEventResponse>;
  resetDemo(): void;
  message: string;
  announce(message: string): void;
}

const DeskContext = createContext<Desk | null>(null);

export function DeskProvider({ source, children }: { source: DataSource; children: ReactNode }) {
  const [revision, setRevision] = useState(0);
  const [currentDeal, setCurrentDeal] = useState<string>();
  const [pins, setPins] = useState<Record<string, string>>({});
  const [diffs, setDiffs] = useState<Record<string, DecisionDiff>>({});
  const [changed, setChanged] = useState<ReadonlySet<string>>(new Set());
  const [feedback, setFeedback] = useState<FeedbackOutcome | null>(null);
  const [replied, setReplied] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [message, announce] = useState('');

  const pin = useCallback((dealId: string, decisionId: string) => {
    setPins((current) =>
      current[dealId] === decisionId ? current : { ...current, [dealId]: decisionId },
    );
  }, []);

  const refresh = useCallback(() => setRevision((n) => n + 1), []);

  const markSeen = useCallback((dealId: string) => {
    setChanged((current) => {
      if (!current.has(dealId)) return current;
      const next = new Set(current);
      next.delete(dealId);
      return next;
    });
  }, []);

  const recordFeedback = useCallback(
    (outcome: FeedbackOutcome) => {
      setFeedback(outcome);
      const next = outcome.response.next_decision;
      // The manager caused this change, so it applies at once.
      if (next) pin(outcome.dealId, next.id);
      setRevision((n) => n + 1);
    },
    [pin],
  );

  const recordEvent = useCallback(
    async (dealId: string, request: CreateEventRequest) => {
      const result = await source.createEvent(dealId, request);
      if (result.diff) setDiffs((current) => ({ ...current, [dealId]: result.diff! }));
      setChanged((current) => new Set(current).add(dealId));
      setReplied(true);
      setRevision((n) => n + 1);
      announce('A new message was recorded. There is an updated recommendation.');
      return result;
    },
    [source],
  );

  const playReply = useCallback(
    async (dealId: string) => {
      if (!source.demo) return;
      setDemoBusy(true);
      setDemoError(null);
      try {
        await recordEvent(dealId, source.demo.scriptedEvent);
      } catch (error) {
        setDemoError(error instanceof Error ? error.message : 'The demo reply could not be added.');
      } finally {
        setDemoBusy(false);
      }
    },
    [source, recordEvent],
  );

  const resetDemo = useCallback(() => {
    source.demo?.reset();
    setPins({});
    setDiffs({});
    setChanged(new Set());
    setFeedback(null);
    setReplied(false);
    setDemoError(null);
    setRevision((n) => n + 1);
    announce('Demo reset to the starting fixtures.');
  }, [source]);

  const value = useMemo<Desk>(
    () => ({
      source,
      revision,
      currentDeal,
      setCurrentDeal,
      pins,
      pin,
      refresh,
      diffs,
      changed,
      markSeen,
      feedback,
      recordFeedback,
      replied,
      demoBusy,
      demoError,
      playReply,
      recordEvent,
      resetDemo,
      message,
      announce,
    }),
    [source, revision, currentDeal, pins, pin, refresh, diffs, changed, markSeen, feedback, recordFeedback, replied, demoBusy, demoError, playReply, recordEvent, resetDemo, message],
  );

  return <DeskContext value={value}>{children}</DeskContext>;
}

export function useDesk() {
  const desk = use(DeskContext);
  if (!desk) throw new Error('useDesk needs a DeskProvider');
  return desk;
}
