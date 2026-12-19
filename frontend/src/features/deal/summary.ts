/** Sentences about a deal, built from structured fields. */
import type { DealState, Decision, Dependency } from '../../api/contracts.gen';
import { dayTime } from '../../lib/format';
import { blockerHeadline } from '../../lib/labels';

export function diagnosisHeadline(decision: Decision | null): string {
  if (!decision) return 'No diagnosis yet';
  const { status, primary_code } = decision.diagnosis;
  if (status === 'no_active_blocker') return 'Nothing is blocking this deal';
  if (status === 'insufficient_evidence' || !primary_code) {
    return 'Not enough evidence to name what is blocking this';
  }
  return blockerHeadline(primary_code);
}

/** The unresolved dependency that falls due first. */
export function nextDue(state: DealState): Dependency | undefined {
  return (state.dependencies ?? [])
    .filter((d) => d.status !== 'resolved' && d.due_at)
    .sort((a, b) => Date.parse(a.due_at!) - Date.parse(b.due_at!))[0];
}

export const dueText = (dependency: Dependency) => `Due ${dayTime(dependency.due_at!)}`;
