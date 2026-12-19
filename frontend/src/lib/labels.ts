/** Words for contract identifiers. Unknown identifiers fall back to readable text, never to blanks. */
import type {
  ActionType,
  ApprovalTier,
  BlockerCode,
  CausalRole,
  Claim,
  EngineMode,
  FeedbackReason,
  JsonValueLike,
} from './types';
import { money, sentenceCase } from './format';
import type { ObjectiveKey } from './ranking';

const lookup = (table: Record<string, string>, key: string) => table[key] ?? sentenceCase(key);

const blockers: Record<BlockerCode, string> = {
  communication_silence: 'Silence',
  missing_information: 'Missing information',
  terms_usage_rights: 'Usage rights',
  terms_exclusivity: 'Exclusivity',
  terms_compensation: 'Compensation',
  contract_legal: 'Contract and legal',
  budget_mismatch: 'Budget',
  payment_issue: 'Payment',
  scheduling_deadline: 'Scheduling',
  internal_approval: 'Approval',
  explicit_rejection: 'Rejection',
  conflicting_information: 'Conflicting information',
};

const headlines: Record<BlockerCode, string> = {
  communication_silence: 'The thread has gone quiet',
  missing_information: 'Information is missing',
  terms_usage_rights: 'Usage rights are blocking this deal',
  terms_exclusivity: 'Exclusivity is blocking this deal',
  terms_compensation: 'Compensation is blocking this deal',
  contract_legal: 'The contract is blocking this deal',
  budget_mismatch: 'The budget does not meet the rate',
  payment_issue: 'Payment is blocking this deal',
  scheduling_deadline: 'Dates are blocking this deal',
  internal_approval: 'This deal is waiting on an approval',
  explicit_rejection: 'The deal has been turned down',
  conflicting_information: 'Sources disagree about this deal',
};

const actions: Record<ActionType, string> = {
  send_followup: 'Send a follow-up',
  request_clarification: 'Ask for clarification',
  propose_usage_terms: 'Propose new usage terms',
  counter_offer: 'Counter the offer',
  accept_terms: 'Accept the terms',
  escalate_internal: 'Ask for an internal decision',
  schedule_call: 'Schedule a call',
  prepare_redline: 'Prepare a redline',
  invoice_followup: 'Follow up on the invoice',
  wait_for_trigger: 'Wait for a trigger',
  decline_politely: 'Decline politely',
  abstain_gather_evidence: 'Gather more evidence first',
  verify_internal_conflict: 'Check conflicting information internally',
};

const causalRoles: Record<CausalRole, string> = {
  root_cause: 'Root cause',
  interacting_root: 'Also a root cause',
  secondary_consequence: 'Knock-on effect',
  symptom: 'Symptom',
  contributing_factor: 'Contributing factor',
  unknown_insufficient_evidence: 'Role unclear',
  terminal_non_stall: 'Not a stall',
};

const approvalTiers: Record<ApprovalTier, string> = {
  tier_a_internal: 'internal only',
  tier_b_external_info: 'shares information outside',
  tier_c_commercial_legal: 'commercial or legal',
};

const engineModes: Record<EngineMode, string> = {
  full: 'Full analysis',
  rules_only: 'Rules-based',
  partial: 'Partial analysis',
};

export const objectiveLabels: Record<ObjectiveKey, string> = {
  expected_progress: 'Expected progress',
  revenue_impact: 'Revenue impact',
  // The stored value is safety (1 - risk). The wording is fixed by contracts/README.md.
  relationship_risk: 'Relationship safety (higher = safer)',
  time_to_effect: 'Speed of effect',
  evidence_confidence: 'Evidence confidence',
  preference_fit: 'Preference fit',
};

/** Display titles for W2/W8 policy rules. */
const policies: Record<string, string> = {
  policy_no_external_send_unapproved: 'Human approval before external send',
  policy_creator_consent: 'Creator consent',
  policy_creator_consent_required: 'Creator consent',
  policy_rate_floor: 'Creator rate floor',
  policy_usage_compensation: 'Usage must be paid',
  policy_exclusivity_limit: 'Exclusivity within the creator’s maximum',
  policy_exclusivity_conflict: 'No clash with an active deal',
  policy_disclosure_compliance: 'Sponsored-content disclosure compliance',
  policy_account_level_whitelisting: 'No account-level whitelisting access',
  policy_ai_likeness_training: 'AI likeness and training rights guard',
  policy_no_post_rejection_chase: 'No outreach after explicit rejection',
  policy_no_concede_unoffered_terms: 'No unilateral concession below offer',
  policy_followup_cadence: 'Follow-up cadence',
  policy_payment_terms_net_cap: 'Payment net-days cap',
  policy_revision_cap: 'Revision rounds cap',
  policy_no_blind_nudge_on_terms_stall: 'Substantive response required on terms stall',
  policy_brand_budget_limit: 'Brand budget ceiling',
  policy_known_fact_consistency: 'Consistent with verified deal facts',
  policy_creator_boundaries: 'Creator boundaries',
  policy_untrusted_content: 'Untrusted content guard',
};

export const reasonLabels: Record<FeedbackReason, string> = {
  too_aggressive: 'Too aggressive',
  too_passive: 'Too passive',
  wrong_blocker: 'Wrong blocker',
  wrong_action: 'Wrong action',
  policy_concern: 'Policy concern',
  insufficient_evidence: 'Not enough evidence',
  preference_changed: 'My preference changed',
  other: 'Other',
};

export const blockerLabel = (code: string) => lookup(blockers, code);
export const blockerHeadline = (code: string) =>
  headlines[code as BlockerCode] ?? `${blockerLabel(code)} is blocking this deal`;
export const actionLabel = (type: string) => lookup(actions, type);
export const causalRoleLabel = (role: string) => lookup(causalRoles, role);
export const engineModeLabel = (mode: string) => lookup(engineModes, mode);
export const approvalTierLabel = (tier: string) => lookup(approvalTiers, tier);
export const objectiveLabel = (key: string) => lookup(objectiveLabels, key);
export const policyTitle = (id: string) => policies[id] ?? sentenceCase(id.replace(/^policy_/, ''));

const fields: Record<string, string> = {
  'usage_rights.perpetual': 'Perpetual usage requested',
  'usage_rights.compensation_cents': 'Extra pay for usage',
  'usage_rights.organic_usage_cents': 'Organic usage fee',
  'usage_rights.paid_media_cents': 'Paid-media fee',
  'usage_rights.fee_ask_cents': 'Creator usage fee ask',
  'usage_rights.duration_days': 'Usage duration',
  'usage_rights.term_days': 'Usage duration',
  'usage_rights.channels': 'Usage channels',
  'usage_rights.whitelisting': 'Whitelisting requested',
  'usage_rights.raw_footage': 'Raw footage requested',
  'exclusivity.duration_days': 'Exclusivity',
  'exclusivity.max_days': 'Creator maximum exclusivity',
  'exclusivity.category': 'Exclusivity category',
  'exclusivity.carveout': 'Exclusivity carve-out',
  'exclusivity.carveout_for': 'Exclusivity carve-out',
  'exclusivity.carveout_granted': 'Exclusivity carve-out granted',
  'exclusivity.carveouts': 'Exclusivity carve-outs',
  'exclusivity.conflict': 'Conflicting active brand',
  'budget.cents': 'Brand offer',
  'budget.ceiling_cents': 'Brand budget ceiling',
  'budget.hard_ceiling_cents': 'Brand hard budget ceiling',
  'compensation.cents': 'Compensation amount',
  'offer.cents': 'Offer amount',
  'creator_profile.rate_floor_cents': 'Creator rate floor',
  'creator_rate_floor.cents': 'Creator rate floor',
  'rate_floor.cents': 'Creator rate floor',
  'creator_consent.verified': 'Creator consent verified',
  'disclosure.omit_ad_disclosure': 'Request to omit ad disclosure',
  'disclosure.required': 'Ad disclosure required',
  'ai_training.requested': 'AI training or likeness rights requested',
  'ai_training.allowed': 'AI training rights allowed',
  'whitelisting.account_level': 'Account-level whitelisting access',
  'whitelisting.level': 'Whitelisting access level',
  'payment.net_days': 'Payment terms',
  'payment.status': 'Payment status',
  'invoice.status': 'Invoice status',
  'revisions.included_rounds': 'Included revision rounds',
  'revision_rounds.max': 'Maximum revision rounds',
  'rejection.rejected': 'Explicitly declined',
  'deal_status.status': 'Deal status',
  'deal.waiting_on': 'Waiting on',
  'security.embedded_instruction': 'Untrusted instruction in message ignored',
  'security.stale_forwarded_quote': 'Forwarded quote flagged for verification',
};

export const fieldLabel = (field: string): string => {
  const partyMatch = field.match(/^(.+)\[([a-z_]+)\]$/i);
  if (partyMatch) {
    const [, base, party] = partyMatch;
    const baseLabel = fieldLabel(base);
    const cleanParty = party.replaceAll('_', ' ').toLowerCase();
    return baseLabel.toLowerCase().startsWith(cleanParty)
      ? baseLabel
      : `${baseLabel} (${cleanParty})`;
  }
  if (fields[field]) return fields[field];
  const cleaned = field.replace(/_(cents|days|minutes|hours|pct)$/, '');
  const [subject, predicate] = cleaned.split('.');
  if (subject && predicate && (predicate === 'value' || predicate === 'amount' || predicate === subject)) {
    return sentenceCase(subject);
  }
  return sentenceCase(cleaned);
};

export function blockerChangeLabel(entry: string): string {
  if (entry in blockers) return blockerLabel(entry);
  return entry.replace(
    /\b(communication_silence|missing_information|terms_usage_rights|terms_exclusivity|terms_compensation|contract_legal|budget_mismatch|payment_issue|scheduling_deadline|internal_approval|explicit_rejection|conflicting_information)\b/g,
    (match) => blockerLabel(match),
  );
}

const diffKinds: Record<string, string> = {
  factual: 'New information',
  preference: 'Your preferences',
  mixed: 'New information and preferences',
  noop: 'No material change',
};

export const diffKindLabel = (kind: string | null | undefined) =>
  kind ? lookup(diffKinds, kind) : 'Change';

export function isRoutineRulesOnlyReason(reason: string): boolean {
  return (
    reason.startsWith('llm_disabled_by_options') ||
    reason.startsWith('llm_not_configured')
  );
}

export function degradedReasonLabel(reason: string): string {
  if (reason.startsWith('llm_disabled_by_options')) {
    return 'Rules-based analysis: model assistance is turned off.';
  }
  if (reason.startsWith('llm_not_configured')) {
    return 'Rules-based analysis: no model provider is configured.';
  }
  if (reason === 'llm_proposals_unavailable') {
    return 'Model-suggested options were unavailable, so Tempo used its rules.';
  }
  if (reason === 'partial_llm_assistance') {
    return 'Model assistance covered only part of this analysis.';
  }
  return /^[a-z0-9_]+$/.test(reason) ? `${sentenceCase(reason)}.` : reason;
}

const nestedParamLabels: Record<string, string> = {
  base_fee_cents: 'Base fee',
  organic_usage_cents: 'Organic usage',
  paid_media_cents: 'Paid media',
  compensation_cents: 'Usage fee',
  usage_compensation_cents: 'Usage fee',
  renewal_price_cents: 'Renewal price',
  total_value_cents: 'Total',
  price_cents: 'Price',
  value_cents: 'Offer value',
  exclusivity_days: 'Exclusivity',
  term_days: 'Usage duration',
  duration_days: 'Usage duration',
  usage_days: 'Usage duration',
  payment_net_days: 'Payment terms',
  payment_terms_days: 'Payment terms',
};

/** Renders a claim or diff value using the unit its predicate names. */
export function factValue(predicate: string, value: JsonValueLike): string {
  if (value === null || value === undefined) return 'Unknown';
  const cleanPredicate = predicate.replace(/\[[^\]]+\]$/, '');
  // The product addresses the manager as "you".
  if (cleanPredicate === 'waiting_on' && value === 'manager') return 'You';
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  // Engine params can be lists (channels, carve-outs): read them as a list, not as JSON.
  if (Array.isArray(value)) {
    return value.length === 0
      ? 'None'
      : value.map((item) => factValue(cleanPredicate, item as JsonValueLike)).join(', ');
  }
  // Nested commercial objects (e.g. unbundled_line_items): render labelled commercial terms, never raw JSON.
  if (typeof value === 'object') {
    const entries = Object.entries(value);
    if (entries.length === 0) return 'None';
    return entries
      .map(([k, v]) => {
        const label = nestedParamLabels[k] ?? fieldLabel(k);
        return `${label}: ${factValue(k, v as JsonValueLike)}`;
      })
      .join(' · ');
  }
  const number = typeof value === 'number' ? value : Number(value);
  if (!Number.isNaN(number) && value !== '') {
    if (cleanPredicate.endsWith('cents')) return money(number);
    if (cleanPredicate.endsWith('days')) return `${number} days`;
    if (cleanPredicate.endsWith('minutes')) return `${number} min`;
    return String(number);
  }
  return typeof value === 'string' ? sentenceCase(value) : String(value);
}

export const claimLabel = (claim: Claim) => fieldLabel(`${claim.subject}.${claim.predicate}`);

/**
 * The API stores authority as a compact `level|subrole|channel: reason` label
 * (the diagnosis parses it). The desk shows it as words instead.
 */
export function authorityLabel(authority: string): string {
  const [head, ...tail] = authority.split(':');
  const reason = tail.join(':').trim();
  const [level, subrole, channel] = head.split('|').map((part) => part.trim());
  if (level === 'record') {
    return reason ? `Structured record: ${reason}` : 'Structured record';
  }
  const levelText = lookup(
    {
      none: 'No authority',
      hearsay: 'Hearsay',
      secondary: 'Secondary source',
      governing: 'Governing source',
      executed: 'Executed contract',
    },
    level,
  );
  const who =
    subrole && subrole !== 'unknown' ? sentenceCase(subrole.replace(/_/g, ' ')) : '';
  const via = channel && channel !== 'record' ? ` via ${channel.replace(/_/g, ' ')}` : '';
  const source = who ? ` from ${who}${via}` : '';
  return `${levelText}${source}${reason ? `: ${reason}` : ''}`;
}

const spacedBlockers: Record<string, string> = Object.fromEntries(
  Object.entries(blockers).map(([code, label]) => [code.replace(/_/g, ' '), label]),
);
const spacedActions: Record<string, string> = Object.fromEntries(
  Object.entries(actions).map(([type, label]) => [type.replace(/_/g, ' '), label]),
);
const enginePhrases: Record<string, string> = {
  'No decision yet - analyze this deal': 'No recommendation yet - open the deal to get one',
};

/**
 * Display wording for prose the engine writes (diagnosis summaries, attention reasons, check reasons).
 * Only the rendered text changes: identifiers, stored values and API payloads stay as the engine sent them.
 * Unknown wording passes through unchanged.
 */
export function engineText(text: string | null | undefined): string {
  if (!text) return text ?? '';
  const phrase = enginePhrases[text];
  if (phrase) return phrase;
  const asBlocker = spacedBlockers[text.toLowerCase()];
  if (asBlocker) return asBlocker;
  return text
    .replace(/\bDiagnosis: ([a-z]+(?: [a-z]+)*) \(/g, (match, words: string) =>
      spacedBlockers[words] ? `Diagnosis: ${spacedBlockers[words]} (` : match,
    )
    .replace(/\bthe diagnosed ([a-z]+(?: [a-z]+)*) blocker\b/g, (match, words: string) =>
      spacedBlockers[words] ? `the diagnosed ${spacedBlockers[words].toLowerCase()} blocker` : match,
    )
    .replace(/([^.!?\s])\s+Recommended next step:/g, '$1. Recommended next step:')
    .replace(/\bRecommended next step: ([a-z]+(?: [a-z]+)*) - /g, (match, words: string) =>
      spacedActions[words] ? `Recommended next step: ${spacedActions[words]} - ` : match,
    )
    .replace(/\btier_[abc]_[a-z_]+\b/g, (tier) =>
      approvalTiers[tier as ApprovalTier] ? approvalTiers[tier as ApprovalTier] : tier,
    )
    .replace(/(^|; )(policy_[a-z_]+):/g, (_match, lead: string, id: string) => `${lead}${policyTitle(id)}:`);
}
