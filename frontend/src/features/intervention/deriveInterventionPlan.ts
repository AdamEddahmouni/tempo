/**
 * W19: turn an existing Tempo recommendation into a manager intervention plan.
 *
 * Pure and deterministic. The plan borrows the engine's diagnosis, recommended
 * candidate, policy checks, dependencies, commitments and evidence verbatim;
 * it never generates a new action, approval or commercial term, and it never
 * upgrades a missing fact into a confirmed one.
 */
import type {
  ActionCandidate,
  ChangeTrigger,
  ConstraintCheck,
  DealDetailResponse,
  Decision,
  Event,
  EvidenceRef,
  PartyRole,
} from '../../api/contracts.gen';
import {
  blockingChecks,
  isBlocked,
  recommendedAction,
  warningChecks,
} from '../../lib/decision';
import { quoteIsVerified, uniqueRefs } from '../../lib/evidence';
import { dayTime, money, sentenceCase } from '../../lib/format';
import { actionLabel, claimLabel, fieldLabel } from '../../lib/labels';
import { diagnosisHeadline } from '../deal/summary';
import type {
  ClarificationQuestion,
  Contingency,
  EvidenceGroup,
  InterventionPlan,
  PlanCommitment,
  PlanDependency,
  PlanGuardrails,
  PlanMode,
  PlanStep,
  RescueContext,
  RescueProvenance,
} from './types';

/** Wording for the provenance tag, matching the rest of the app. */
export const provenanceLabel: Record<RescueProvenance, string> = {
  live: 'Live',
  'contract-fixture': 'Demo data',
  illustrative: 'Illustrative',
  recomputed: 'Recomputed here',
};

interface TerminalRejection {
  readonly reason: string;
}

const refKey = (ref: EvidenceRef) => `${ref.event_id}|${ref.quote}`;

const dedupeBy = <T,>(items: readonly T[], keyOf: (item: T) => string): T[] => [
  ...new Map(items.map((item) => [keyOf(item), item])).values(),
];

/** Names a party from the record, or says Unassigned. Never guesses an owner. */
function partyLabel(party: PartyRole | null | undefined, detail: DealDetailResponse): string {
  switch (party) {
    case 'brand':
      return detail.brand.name;
    case 'creator':
      return detail.creator.name;
    case 'manager':
      return 'You (manager)';
    case 'system':
      return 'System';
    default:
      return 'Unassigned';
  }
}

/** The newest event recorded after the decision was written, if any. */
function newestEventAfter(decision: Decision, events: readonly Event[]): Event | undefined {
  const made = Date.parse(decision.created_at);
  return events
    .filter((event) => Date.parse(event.occurred_at) > made)
    .sort((a, b) => Date.parse(b.occurred_at) - Date.parse(a.occurred_at))[0];
}

function primaryHypothesis(decision: Decision) {
  const hypotheses = decision.diagnosis.hypotheses ?? [];
  return (
    hypotheses.find((h) => h.code === decision.diagnosis.primary_code) ??
    hypotheses.find((h) => h.causal_role === 'root_cause') ??
    hypotheses[0]
  );
}

/**
 * A rejection the other side has already stated, or a deal recorded as lost.
 * A diagnosis of `explicit_rejection` counts as terminal by taxonomy.
 */
function terminalRejection(
  detail: DealDetailResponse,
  decision: Decision,
): TerminalRejection | null {
  if (detail.deal.status === 'lost' || detail.deal.stage === 'closed_lost') {
    return { reason: 'The deal is recorded as lost.' };
  }
  const rejection = (detail.state.claims ?? []).find(
    (claim) =>
      claim.subject === 'rejection' &&
      claim.predicate === 'rejected' &&
      claim.value === true &&
      claim.status !== 'unknown',
  );
  if (rejection) return { reason: 'The record shows an explicit rejection.' };
  if (decision.diagnosis.primary_code === 'explicit_rejection') {
    const hypothesis = (decision.diagnosis.hypotheses ?? []).find(
      (h) => h.code === 'explicit_rejection',
    );
    return {
      reason: hypothesis?.rationale || 'The diagnosis is an explicit rejection.',
    };
  }
  return null;
}

function resolveMode(input: {
  decision: Decision;
  stale: boolean;
  terminal: boolean;
  recommended: ActionCandidate | null;
  allBlocked: boolean;
}): PlanMode {
  const { decision, stale, terminal, recommended, allBlocked } = input;
  // Staleness wins: the plan must not act on facts that may have moved.
  if (stale) return 'reassess';
  if (decision.status === 'superseded') return 'reassess';
  if (
    decision.status === 'approved' ||
    decision.status === 'edited' ||
    decision.status === 'rejected'
  ) {
    return 'stop';
  }
  if (terminal) return 'stop';
  if (allBlocked) return 'blocked';
  if (decision.diagnosis.status === 'insufficient_evidence') return 'inquire';
  if (recommended?.type === 'wait_for_trigger') return 'wait';
  if (decision.diagnosis.status === 'no_active_blocker' && !recommended) return 'wait';
  if (
    recommended?.type === 'abstain_gather_evidence' ||
    recommended?.type === 'request_clarification'
  ) {
    return 'inquire';
  }
  if (recommended?.type === 'decline_politely') return 'stop';
  if (recommended) return 'act';
  if (decision.candidates.length === 0) return 'inquire';
  // Options exist but none is recommended: a person must review them.
  return 'inquire';
}

function headlineFor(
  mode: PlanMode,
  recommended: ActionCandidate | null,
  status: Decision['status'],
): string {
  // W8-R8 (R8-F4): a recommendation the user settled is not a dead deal. Name its lifecycle.
  if (mode === 'stop') {
    if (status === 'approved') return 'Recommendation approved (simulated)';
    if (status === 'edited') return 'Edited recommendation approved (simulated)';
    if (status === 'rejected') return 'Recommendation rejected';
  }
  switch (mode) {
    case 'act':
      return recommended ? `Next move: ${actionLabel(recommended.type)}` : 'Review the options';
    case 'wait':
      return 'Hold and watch';
    case 'inquire':
      return recommended ? 'Ask before acting' : 'Review the options';
    case 'stop':
      return 'Stop pursuing';
    case 'blocked':
      return 'No admissible action';
    case 'reassess':
      return 'Reassess before acting';
  }
}

const stepFor = (candidate: ActionCandidate, label: string): PlanStep => ({
  label,
  title: actionLabel(candidate.type),
  body: candidate.description,
  candidateId: candidate.id,
  actionType: candidate.type,
  expectedEffect: candidate.expected_effect,
});

function buildNow(args: {
  mode: PlanMode;
  decision: Decision;
  detail: DealDetailResponse;
  recommended: ActionCandidate | null;
  terminal: TerminalRejection | null;
  newer?: Event;
  clarification: ClarificationQuestion | null;
}): PlanStep {
  const { mode, decision, detail, recommended, terminal, newer, clarification } = args;

  if (mode === 'reassess') {
    const reason = newer
      ? `New information arrived on ${dayTime(newer.occurred_at)} (${sentenceCase(newer.kind)} from ${newer.source}) after this recommendation was written.`
      : detail.latest_decision_id && detail.latest_decision_id !== decision.id
        ? 'A newer recommendation exists for this deal.'
        : decision.status === 'superseded'
          ? 'A newer recommendation replaced this one.'
          : 'Deal facts or active policies changed after this recommendation was generated.';
    return {
      label: 'Reassess',
      title: 'Reassess before acting',
      body: `${reason} Run the recommendation again; this plan is suppressed until it is current.`,
    };
  }

  if (mode === 'stop') {
    if (decision.status === 'rejected') {
      return {
        label: 'Stop',
        title: 'Recommendation rejected',
        body: 'You rejected this recommendation. No intervention is planned from it; run a new recommendation or choose another option.',
      };
    }
    if (decision.status === 'approved' || decision.status === 'edited') {
      return {
        label: 'Settled',
        title: 'Already settled',
        body: `This recommendation is recorded as ${decision.status}. A new recommendation is needed before anything else is planned.`,
      };
    }
    if (recommended?.type === 'decline_politely') return stepFor(recommended, 'Stop');
    if (terminal) {
      return {
        label: 'Stop',
        title: 'Stop pursuing',
        body: `${terminal.reason} Do not send another outreach message.`,
      };
    }
    return {
      label: 'Stop',
      title: 'Stop pursuing',
      body: 'The engine recommends closing this conversation rather than continuing to negotiate.',
    };
  }

  if (mode === 'blocked') {
    const blockCount = (decision.checks ?? []).filter(
      (check) => !check.passed && check.severity === 'block',
    ).length;
    return {
      label: 'Blocked',
      title: 'No admissible action',
      body: `Every generated option fails a hard policy (${blockCount} ${blockCount === 1 ? 'check' : 'checks'}). Read the blocked checks below and resolve the policy conflict before acting.`,
    };
  }

  if (mode === 'inquire') {
    if (recommended) return stepFor(recommended, 'Ask');
    return {
      label: 'Ask',
      title: 'Gather the missing information',
      body:
        clarification?.question ??
        'The record does not establish a blocker yet. Add the missing facts before choosing an intervention.',
    };
  }

  if (mode === 'wait') {
    const waiting = detail.state.waiting_on ?? [];
    if (waiting.length > 0) {
      return {
        label: 'Wait',
        title: `Waiting on ${waiting.map((w) => partyLabel(w.party, detail)).join(', ')}`,
        body: `${waiting.map((w) => `${partyLabel(w.party, detail)}: ${w.reason}`).join('; ')}. Do not nudge while the substantive answer is outstanding.`,
      };
    }
    if (recommended) return stepFor(recommended, 'Wait');
    return {
      label: 'Wait',
      title: 'Nothing to do yet',
      body: 'No blocker is active and no reply is owed by you. Wait for the next event.',
    };
  }

  if (recommended) return stepFor(recommended, 'Now');
  return {
    label: 'Now',
    title: 'Review the decision',
    body: 'No single action is recommended; review the options on the decision card before choosing one.',
  };
}

function buildWhy(args: {
  mode: PlanMode;
  decision: Decision;
  detail: DealDetailResponse;
  terminal: TerminalRejection | null;
  recommended: ActionCandidate | null;
}): string {
  const { mode, decision, detail, terminal } = args;

  if (mode === 'reassess') {
    return 'The recommendation predates the latest information in the record. Acting on it could commit to a term that has already changed, so this plan only shows how to reassess.';
  }

  if (mode === 'stop') {
    if (decision.status === 'rejected') {
      return 'The recommendation was rejected, so it is no longer a plan. A new recommendation is the only way to get an operative next move.';
    }
    if (decision.status === 'approved' || decision.status === 'edited') {
      return `The recommendation is settled as ${decision.status}. There is nothing left for this plan to do.`;
    }
    if (terminal) {
      return `${terminal.reason} Further outreach would ignore the other side's stated position and damage the relationship.`;
    }
    return 'The engine recommends closing the conversation politely rather than continuing to negotiate.';
  }

  if (mode === 'blocked') {
    return 'A hard agency policy blocks every generated option. Acting from this decision would break a guardrail, so the plan is to resolve the policy conflict rather than pick the least-bad blocked option.';
  }

  if (mode === 'inquire') {
    const status = decision.diagnosis.status.replaceAll('_', ' ');
    return `Tempo cannot name the blocker from the current record (${status}). A guessed reason would produce the wrong intervention, so one answer from the record is worth more than a nudge.`;
  }

  if (mode === 'wait') {
    const waiting = detail.state.waiting_on ?? [];
    if (waiting.length > 0) {
      return `The deal is not blocked for lack of action by you; it is waiting on ${waiting
        .map((w) => partyLabel(w.party, detail))
        .join(', ')}. Adding another message would not answer the outstanding item.`;
    }
    return 'No active blocker is recorded. The correct move is to hold until the next signal rather than add noise to the thread.';
  }

  const value = detail.state.value_cents ?? detail.deal.value_cents;
  const parts = [`${diagnosisHeadline(decision)}.`];
  const hypothesis = primaryHypothesis(decision);
  if (hypothesis?.rationale) parts.push(hypothesis.rationale);
  const conflict = (detail.state.conflicts ?? [])[0];
  if (conflict) {
    parts.push(`The record still conflicts on ${fieldLabel(conflict.field)}: ${conflict.summary}`);
  }
  if (value != null) parts.push(`${money(value)} is at stake.`);
  parts.push(
    `Heuristic confidence ${decision.confidence.toFixed(2)} is a ranking signal, not a probability of success.`,
  );
  return parts.join(' ');
}

function buildDependencies(
  detail: DealDetailResponse,
  events: readonly Event[],
): PlanDependency[] {
  const eventList = [...events];
  return (detail.state.dependencies ?? [])
    .filter((dependency) => dependency.status !== 'resolved')
    .map((dependency) => {
      const evidence = dependency.evidence ?? [];
      return {
        id: dependency.id,
        summary: dependency.summary,
        kind: dependency.kind,
        status: dependency.status ?? 'unknown',
        owner: dependency.owner ?? null,
        ownerLabel: partyLabel(dependency.owner, detail),
        dueAt: dependency.due_at ?? null,
        evidenceVerified:
          evidence.length === 0 ? null : evidence.every((ref) => quoteIsVerified(ref, eventList)),
        evidence,
      };
    });
}

function buildCommitments(detail: DealDetailResponse): PlanCommitment[] {
  return (detail.state.commitments ?? [])
    .filter((commitment) => !commitment.status || commitment.status === 'open' || commitment.status === 'missed')
    .map((commitment) => ({
      id: commitment.id,
      party: commitment.party,
      partyLabel: partyLabel(commitment.party, detail),
      description: commitment.description,
      dueAt: commitment.due_at ?? null,
      status: commitment.status ?? 'unknown',
    }));
}

function buildInformation(
  detail: DealDetailResponse,
  decision: Decision,
  dependencies: readonly PlanDependency[],
  recommended: ActionCandidate | null,
): string[] {
  const items: string[] = [
    ...(detail.state.unknowns ?? []),
    ...(decision.diagnosis.unknowns ?? []),
    ...(decision.explanation.unknowns ?? []),
  ]
    .map((item) => item.trim())
    .filter(Boolean);

  for (const claim of detail.state.claims ?? []) {
    if (claim.status === 'unknown') items.push(`${claimLabel(claim)} (current value unknown)`);
  }
  for (const conflict of detail.state.conflicts ?? []) {
    items.push(`${fieldLabel(conflict.field)}: which source governs`);
  }
  const openQuestions = recommended?.params?.open_questions;
  if (Array.isArray(openQuestions)) {
    for (const question of openQuestions) {
      if (typeof question === 'string') items.push(question);
    }
  }
  for (const dependency of dependencies) {
    if (dependency.status === 'blocked' && !dependency.owner) {
      items.push(`Who owns: ${dependency.summary}`);
    }
  }
  return [...new Set(items)];
}

/** Converts a recorded unknown into a question without inventing a fact. */
function questionFor(text: string): string {
  const clean = text.trim().replace(/[.?!]+$/, '');
  if (!clean) return 'What is still unknown here?';
  const lower = clean.charAt(0).toLowerCase() + clean.slice(1);
  if (/^whether\b/i.test(clean)) return `Can you confirm ${lower}?`;
  if (
    /^(what|who|when|where|why|how|which|is|are|does|do|did|has|have|will|can|could|should)\b/i.test(
      clean,
    )
  ) {
    return `${clean.charAt(0).toUpperCase()}${clean.slice(1)}?`;
  }
  return `What is known about this: ${clean}?`;
}

function buildClarification(args: {
  mode: PlanMode;
  detail: DealDetailResponse;
  decision: Decision;
  dependencies: readonly PlanDependency[];
  recommended: ActionCandidate | null;
}): ClarificationQuestion | null {
  const { mode, detail, decision, dependencies, recommended } = args;
  // A stale or terminal plan is not an intervention: no new question is posed.
  if (mode === 'reassess' || mode === 'stop') return null;

  const conflict = (detail.state.conflicts ?? [])[0];
  if (conflict) {
    return {
      question: `Which source should govern ${fieldLabel(conflict.field)}?`,
      basis: 'conflict',
      detail: conflict.summary,
    };
  }

  const unknownClaim = (detail.state.claims ?? []).find((claim) => claim.status === 'unknown');
  if (unknownClaim) {
    return {
      question: `What is the current value of ${claimLabel(unknownClaim)}?`,
      basis: 'unknown_claim',
      detail: `The record marks it unknown${
        unknownClaim.party ? ` for ${partyLabel(unknownClaim.party, detail)}` : ''
      }.`,
    };
  }

  const unknown = [
    ...(decision.diagnosis.unknowns ?? []),
    ...(decision.explanation.unknowns ?? []),
    ...(detail.state.unknowns ?? []),
  ][0];
  if (unknown) {
    return { question: questionFor(unknown), basis: 'unknown', detail: unknown };
  }

  const unowned = dependencies.find((dependency) => !dependency.owner);
  if (unowned) {
    return {
      question: `Who owns the ${unowned.kind.replaceAll('_', ' ')} dependency: ${unowned.summary}?`,
      basis: 'dependency_owner',
      detail: 'The dependency is open but the record names no owner.',
    };
  }

  const canAskAboutApproval = mode === 'act' || mode === 'inquire';
  if (canAskAboutApproval && recommended && recommended.approval_tier == null) {
    return {
      question: `What approval level applies to ${actionLabel(recommended.type)}?`,
      basis: 'approval_level',
      detail: 'The option does not state an approval tier.',
    };
  }

  if (
    canAskAboutApproval &&
    recommended?.approval_tier &&
    recommended.approval_tier !== 'tier_a_internal' &&
    recommended.requires_creator_consent == null
  ) {
    return {
      question: `Does ${detail.creator.name} need to agree before this is recorded?`,
      basis: 'creator_consent',
      detail: 'The option does not state whether creator consent is required.',
    };
  }

  return null;
}

function buildReassess(args: {
  mode: PlanMode;
  detail: DealDetailResponse;
  decision: Decision;
  newer?: Event;
}): ChangeTrigger[] {
  const { mode, detail, decision, newer } = args;
  // W8-R8 (R8-F7): plan-specific triggers first, and no silent cap, so a dependency deadline is
  // never pushed out by the engine's own list.
  const triggers: ChangeTrigger[] = [];
  if (newer) {
    triggers.push({
      description: 'New information arrived',
      if_observed: `${sentenceCase(newer.kind)} on ${dayTime(newer.occurred_at)} from ${newer.source}`,
      effect: 'Re-run the recommendation; the diagnosis and ranking may have moved.',
    });
  }
  for (const dependency of detail.state.dependencies ?? []) {
    if (dependency.status !== 'resolved' && dependency.due_at) {
      triggers.push({
        description: `The ${dependency.kind.replaceAll('_', ' ')} dependency falls due`,
        if_observed: `${dependency.summary} (due ${dayTime(dependency.due_at)})`,
        effect: 'Reassess rather than following up on the old plan.',
      });
    }
  }
  if (mode !== 'reassess') {
    triggers.push({
      description: 'A new message or contract update arrives',
      if_observed: 'Any new event is recorded for this deal',
      effect: 'Re-run before acting; do not keep nudging on the old facts.',
    });
    // W8-R8 (R8-F6): an out-of-date decision's own triggers are not current guidance.
    triggers.push(...(decision.explanation.what_would_change ?? []));
  }
  return dedupeBy(triggers, (trigger) => trigger.description);
}

function buildStop(args: {
  mode: PlanMode;
  decision: Decision;
  detail: DealDetailResponse;
  terminal: TerminalRejection | null;
  recommended: ActionCandidate | null;
}): string[] {
  const { mode, decision, detail, terminal, recommended } = args;
  // A stale decision gets reassessment guidance only.
  if (mode === 'reassess') return [];

  const items: string[] = [];
  if (terminal) items.push(terminal.reason);
  if (decision.status === 'rejected') items.push('You rejected this recommendation.');
  if (decision.status === 'approved' || decision.status === 'edited') {
    items.push(`This recommendation is already ${decision.status}; nothing else is planned from it.`);
  }
  if (mode === 'blocked') items.push('Every generated option is blocked by a hard policy.');
  if (recommended?.type === 'decline_politely') {
    items.push('The recommendation is a polite decline; do not counter it.');
  }
  if (detail.creator.rate_floor_cents != null) {
    items.push(
      `Stop if the only remaining path pays below ${detail.creator.name}'s ${money(
        detail.creator.rate_floor_cents,
      )} rate floor.`,
    );
  }
  items.push(`Stop if ${detail.brand.name} or ${detail.creator.name} rejects the deal in writing.`);
  if (recommended?.requires_creator_consent === true) {
    items.push(`Stop if ${detail.creator.name} withdraws consent for this commitment.`);
  }
  items.push('Stop if the deal is marked lost or closed.');
  if (mode !== 'blocked') {
    items.push('Stop if every option is blocked and no admissible alternative remains.');
  }
  return [...new Set(items)].slice(0, 5);
}

function buildContingencies(args: {
  mode: PlanMode;
  decision: Decision;
  detail: DealDetailResponse;
  recommended: ActionCandidate | null;
  dependencies: readonly PlanDependency[];
}): Contingency[] {
  const { mode, decision, detail, recommended, dependencies } = args;
  if (mode === 'reassess' || mode === 'stop') return [];

  const outcomes: Contingency[] = [];
  for (const trigger of decision.explanation.what_would_change ?? []) {
    if (outcomes.length >= 3) break;
    outcomes.push({
      condition: trigger.if_observed,
      outcome: trigger.effect,
      basis: 'engine_trigger',
    });
  }
  if (outcomes.length < 3 && recommended?.requires_creator_consent === true) {
    outcomes.push({
      condition: `If ${detail.creator.name} refuses the proposed commitment`,
      outcome: 'Stop; do not record or send it.',
      basis: 'creator_consent',
    });
  }
  const dependency = dependencies[0];
  if (outcomes.length < 3 && dependency) {
    outcomes.push({
      condition: dependency.owner
        ? `If ${dependency.ownerLabel} does not answer the ${dependency.kind.replaceAll('_', ' ')} dependency`
        : `If the ${dependency.kind.replaceAll('_', ' ')} dependency stays unassigned`,
      outcome: 'Reassess instead of repeating the same follow-up.',
      basis: 'dependency',
    });
  }
  return outcomes;
}

function buildEvidenceGroups(
  detail: DealDetailResponse,
  decision: Decision,
  recommended: ActionCandidate | null,
): EvidenceGroup[] {
  const seen = new Set<string>();
  const groups: EvidenceGroup[] = [];
  const add = (label: string, refs: readonly EvidenceRef[] | undefined) => {
    const fresh = uniqueRefs([...(refs ?? [])]).filter((ref) => !seen.has(refKey(ref)));
    if (fresh.length === 0) return;
    for (const ref of fresh) seen.add(refKey(ref));
    groups.push({ label, refs: fresh });
  };

  if (recommended) add('For the recommended action', recommended.evidence);
  add(
    'For the diagnosis',
    (decision.diagnosis.hypotheses ?? [])
      .filter(
        (hypothesis) =>
          hypothesis.code === decision.diagnosis.primary_code ||
          hypothesis.causal_role === 'interacting_root' ||
          hypothesis.causal_role === 'contributing_factor',
      )
      .flatMap((hypothesis) => hypothesis.evidence ?? []),
  );
  add(
    'For the dependency',
    (detail.state.dependencies ?? [])
      .filter((dependency) => dependency.status !== 'resolved')
      .flatMap((dependency) => dependency.evidence ?? []),
  );
  const conflictedClaims = new Set((detail.state.conflicts ?? []).flatMap((c) => c.claim_ids));
  add(
    'For the conflicting record',
    (detail.state.claims ?? [])
      .filter((claim) => claim.status === 'conflicting' || conflictedClaims.has(claim.id))
      .flatMap((claim) => claim.evidence ?? []),
  );
  add('From the decision', decision.explanation.evidence_highlights);
  return groups;
}

const dedupeChecks = (checks: readonly ConstraintCheck[]): ConstraintCheck[] =>
  dedupeBy(checks, (check) => `${check.candidate_id}|${check.policy_id}|${check.reason}`);

function buildGuardrails(
  decision: Decision,
  recommended: ActionCandidate | null,
): PlanGuardrails {
  return {
    approvalTier: recommended?.approval_tier ?? null,
    creatorConsentRequired: recommended?.requires_creator_consent ?? null,
    blockChecks: recommended
      ? blockingChecks(decision, recommended.id)
      : dedupeChecks((decision.checks ?? []).filter((c) => !c.passed && c.severity === 'block')),
    warnChecks: recommended
      ? warningChecks(decision, recommended.id)
      : dedupeChecks((decision.checks ?? []).filter((c) => !c.passed && c.severity === 'warn')),
    policyVersion: decision.policy_version ?? null,
  };
}

function buildLimits(
  provenance: RescueProvenance,
  decision: Decision,
  terminal: TerminalRejection | null,
  recommended: ActionCandidate | null,
): string[] {
  const items = [
    'A plan only: it adds no new action, approval or commercial term.',
    'Heuristic scores are ranking signals, not probabilities of success.',
    'Nothing is sent; every action in Tempo is simulated.',
  ];
  if (provenance !== 'live') {
    items.push(
      `The decision behind this plan is ${provenanceLabel[
        provenance
      ].toLowerCase()}, not live engine output.`,
    );
  }
  if (decision.engine_mode && decision.engine_mode !== 'full') {
    items.push(`The engine ran in ${decision.engine_mode.replaceAll('_', ' ')} mode.`);
  }
  if (terminal && recommended && recommended.type !== 'decline_politely') {
    items.push(
      `The decision still lists "${actionLabel(recommended.type)}"; it is not used as pursuit because the record is terminal.`,
    );
  }
  return items;
}

/**
 * Derive the plan. Pure: the same context always produces the same plan and
 * the context is never mutated.
 */
export function deriveInterventionPlan(context: RescueContext): InterventionPlan {
  const { detail, decision, events, stale, provenance } = context;
  const recommended = recommendedAction(decision);
  const terminal = terminalRejection(detail, decision);
  const effectiveStale =
    stale || (detail.latest_decision_id != null && detail.latest_decision_id !== decision.id);
  const allBlocked =
    decision.candidates.length > 0 &&
    decision.candidates.every((candidate) => isBlocked(decision, candidate.id));
  const mode = resolveMode({
    decision,
    stale: effectiveStale,
    terminal: terminal !== null,
    recommended,
    allBlocked,
  });
  const dependencies = buildDependencies(detail, events);
  const clarification = buildClarification({
    mode,
    detail,
    decision,
    dependencies,
    recommended,
  });
  const newer = newestEventAfter(decision, events);

  return {
    mode,
    headline: headlineFor(mode, recommended, decision.status),
    now: buildNow({ mode, decision, detail, recommended, terminal, newer, clarification }),
    whyItMatters: buildWhy({ mode, decision, detail, terminal, recommended }),
    dependencies,
    commitments: buildCommitments(detail),
    informationRequired: buildInformation(detail, decision, dependencies, recommended),
    clarification,
    reassessWhen: buildReassess({ mode, detail, decision, newer }),
    stopWhen: buildStop({ mode, decision, detail, terminal, recommended }),
    contingencies: buildContingencies({ mode, decision, detail, recommended, dependencies }),
    evidenceGroups: buildEvidenceGroups(detail, decision, recommended),
    guardrails: buildGuardrails(decision, recommended),
    candidate: recommended,
    provenance,
    stale: effectiveStale,
    limits: buildLimits(provenance, decision, terminal, recommended),
  };
}
