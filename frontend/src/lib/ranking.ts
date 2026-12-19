/**
 * The only ranking arithmetic in the UI, and it is the contract's own invariant:
 * contribution = normalized x weight, total = sum of contributions (ActionScore).
 * Used for fixture re-ranking and the what-if tool, never to overrule a live engine.
 */
import type {
  ActionScore,
  Decision,
  FeedbackResponse,
  ObjectiveWeights,
  RankingChange,
  RankingResult,
} from '../api/contracts.gen';

export type ObjectiveKey = keyof ObjectiveWeights;

export const objectiveKeys: ObjectiveKey[] = [
  'expected_progress',
  'revenue_impact',
  'relationship_risk',
  'time_to_effect',
  'evidence_confidence',
  'preference_fit',
];

export function scoreWith(score: ActionScore, weights: ObjectiveWeights): ActionScore {
  const components = (score.components ?? []).map((component) => {
    const weight = weights[component.name as ObjectiveKey] ?? component.weight;
    return { ...component, weight, contribution: component.normalized * weight };
  });
  const total = components.reduce((sum, c) => sum + c.contribution, 0);
  return { ...score, components, total: components.length ? total : score.total };
}

export function rerank(ranking: RankingResult, weights: ObjectiveWeights, version: string): RankingResult {
  const ranked = (ranking.ranked ?? [])
    .map((score) => scoreWith(score, weights))
    // Array sort is stable, so ties keep the previous order.
    .sort((a, b) => b.total - a.total);
  return {
    ...ranking,
    ranked,
    weights,
    weights_version: version,
    recommended_candidate_id: ranked[0]?.candidate_id ?? null,
  };
}

/** Sets one weight and rescales the others proportionally so the six still sum to 1. */
export function rebalance(weights: ObjectiveWeights, key: ObjectiveKey, value: number): ObjectiveWeights {
  const next = Math.min(1, Math.max(0, value));
  const others = objectiveKeys.filter((k) => k !== key);
  const rest = others.reduce((sum, k) => sum + weights[k], 0);
  const out = { ...weights, [key]: next };
  for (const k of others) out[k] = rest > 0 ? (weights[k] / rest) * (1 - next) : (1 - next) / others.length;
  return out;
}

export function rankingChanges(before: RankingResult, after: RankingResult): RankingChange[] {
  const place = (ranking: RankingResult, id: string) => {
    const index = (ranking.ranked ?? []).findIndex((s) => s.candidate_id === id);
    return index < 0
      ? { rank: null, score: null }
      : { rank: index + 1, score: ranking.ranked![index].total };
  };
  const ids = new Set([...(after.ranked ?? []), ...(before.ranked ?? [])].map((s) => s.candidate_id));
  return [...ids].map((id) => {
    const was = place(before, id);
    const now = place(after, id);
    return {
      candidate_id: id,
      before_rank: was.rank,
      after_rank: now.rank,
      before_score: was.score,
      after_score: now.score,
    };
  });
}

/** What feedback did to the order: the API's own diff when it sends one. */
export function feedbackChanges(previous: Decision, response: FeedbackResponse): RankingChange[] {
  if (response.diff?.ranking_changes?.length) return response.diff.ranking_changes;
  return response.next_decision ? rankingChanges(previous.ranking, response.next_decision.ranking) : [];
}
