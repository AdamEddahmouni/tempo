/** Reading a Decision. Policy outcomes come from the engine's checks and are never recomputed here. */
import type { ActionCandidate, ActionScore, ConstraintCheck, Decision, Event } from '../api/contracts.gen';

export const checksFor = (decision: Decision, candidateId: string): ConstraintCheck[] =>
  (decision.checks ?? []).filter((c) => c.candidate_id === candidateId);

const failed = (decision: Decision, candidateId: string, severity: ConstraintCheck['severity']) =>
  checksFor(decision, candidateId).filter((c) => c.severity === severity && !c.passed);

export const blockingChecks = (decision: Decision, candidateId: string) =>
  failed(decision, candidateId, 'block');

export const warningChecks = (decision: Decision, candidateId: string) =>
  failed(decision, candidateId, 'warn');

export const isBlocked = (decision: Decision, candidateId: string) =>
  blockingChecks(decision, candidateId).length > 0;

export interface RankedAction {
  candidate: ActionCandidate;
  score: ActionScore;
}

export function groupCandidates(decision: Decision) {
  const byId = new Map(decision.candidates.map((c) => [c.id, c]));
  // A failed hard policy wins over any ranking position the payload might claim.
  const ranked: RankedAction[] = (decision.ranking.ranked ?? [])
    .filter((score) => byId.has(score.candidate_id) && !isBlocked(decision, score.candidate_id))
    .map((score) => ({ candidate: byId.get(score.candidate_id)!, score }));
  const blocked = decision.candidates.filter((c) => isBlocked(decision, c.id));
  const unranked = decision.candidates.filter(
    (c) => !isBlocked(decision, c.id) && !ranked.some((r) => r.candidate.id === c.id),
  );
  return { ranked, blocked, unranked };
}

/** The recommendation, or null when there is none or it fails a hard policy. */
export function recommendedAction(decision: Decision): ActionCandidate | null {
  const id = decision.ranking.recommended_candidate_id;
  if (!id || isBlocked(decision, id)) return null;
  return decision.candidates.find((c) => c.id === id) ?? null;
}

/** The newest event that arrived after the decision was made, if any. */
export function newerEvent(decision: Decision, events: Event[]): Event | undefined {
  const made = Date.parse(decision.created_at);
  return events
    .filter((e) => Date.parse(e.occurred_at) > made)
    .sort((a, b) => Date.parse(b.occurred_at) - Date.parse(a.occurred_at))[0];
}
