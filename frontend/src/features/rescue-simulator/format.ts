/** Pure formatting and form-to-request helpers for the rescue simulator. */
import type {
  ConditionStatus,
  PaidUsageChange,
  SimulationChanges,
} from './types';

export interface SimulationForm {
  /** Dollars as typed by the manager; converted to exact cents. */
  brandBudget: string;
  brandOffer: string;
  usageCompensation: string;
  usageDuration: string;
  paidUsage: PaidUsageChange;
  exclusivityDuration: string;
  carveout: string;
}

export const EMPTY_FORM: SimulationForm = {
  brandBudget: '',
  brandOffer: '',
  usageCompensation: '',
  usageDuration: '',
  paidUsage: 'unchanged',
  exclusivityDuration: '',
  carveout: '',
};

export interface BuiltChanges {
  changes: SimulationChanges;
  errors: string[];
}

function parseAmount(raw: string, label: string): { value?: number; error?: string } {
  const text = raw.trim();
  if (!text) return {};
  const amount = Number(text);
  if (!Number.isFinite(amount) || amount < 0) {
    return { error: `${label} must be a non-negative amount.` };
  }
  return { value: Math.round(amount * 100) };
}

function parseWholeDays(raw: string, label: string): { value?: number; error?: string } {
  const text = raw.trim();
  if (!text) return {};
  const days = Number(text);
  if (!Number.isInteger(days) || days < 0) {
    return { error: `${label} must be a whole, non-negative number of days.` };
  }
  return { value: days };
}

/**
 * Turn the form into the typed allowlist.
 *
 * Blank fields are omitted, never sent as null: the backend distinguishes
 * "unchanged" from "set to zero". Invalid values are collected, not coerced.
 */
export function buildChanges(form: SimulationForm): BuiltChanges {
  const changes: SimulationChanges = {};
  const errors: string[] = [];

  const budget = parseAmount(form.brandBudget, 'Brand budget');
  if (budget.error) errors.push(budget.error);
  else if (budget.value !== undefined) changes.brand_budget_cents = budget.value;

  const offer = parseAmount(form.brandOffer, 'Brand offer');
  if (offer.error) errors.push(offer.error);
  else if (offer.value !== undefined) changes.brand_offer_cents = offer.value;

  const usageCompensation = parseAmount(
    form.usageCompensation,
    'Additional usage compensation',
  );
  if (usageCompensation.error) errors.push(usageCompensation.error);
  else if (usageCompensation.value !== undefined) {
    changes.usage_compensation_cents = usageCompensation.value;
  }

  const usage = parseWholeDays(form.usageDuration, 'Usage duration');
  if (usage.error) errors.push(usage.error);
  else if (usage.value !== undefined) changes.usage_duration_days = usage.value;

  if (form.paidUsage !== 'unchanged') changes.paid_usage = form.paidUsage;

  const exclusivity = parseWholeDays(form.exclusivityDuration, 'Exclusivity duration');
  if (exclusivity.error) errors.push(exclusivity.error);
  else if (exclusivity.value !== undefined) {
    changes.exclusivity_duration_days = exclusivity.value;
  }

  const carveout = form.carveout.trim();
  if (carveout) changes.existing_partner_carveout = carveout;

  return { changes, errors };
}

export function money(cents: number | null | undefined, currency = 'USD'): string {
  if (cents === null || cents === undefined) return 'not on record';
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency,
      maximumFractionDigits: 0,
    }).format(cents / 100);
  } catch {
    return `${(cents / 100).toFixed(2)} ${currency}`;
  }
}

export const conditionStatusLabel: Record<ConditionStatus, string> = {
  satisfied: 'Satisfied',
  blocked: 'Blocked',
  warning: 'Needs sign-off',
  unknown: 'Unknown',
  not_applicable: 'Not applicable',
};

export const conditionStatusTone: Record<
  ConditionStatus,
  'pass' | 'block' | 'warn' | 'info' | 'plain'
> = {
  satisfied: 'pass',
  blocked: 'block',
  warning: 'warn',
  unknown: 'info',
  not_applicable: 'plain',
};

export const directionLabel: Record<string, string> = {
  resolved: 'Resolved',
  worsened: 'Worsened',
  changed: 'Changed',
  unchanged: 'Unchanged',
};

export interface SnapshotIdentity {
  dealId: string;
  decisionId: string;
  stateHash: string | null;
  reconstructedAt?: string;
  policyVersion?: string | null;
  weightsVersion?: string | null;
}

/** A preview is only current for the exact snapshot it was computed from. */
export function snapshotSignature(identity: SnapshotIdentity): string {
  return [
    identity.dealId,
    identity.decisionId,
    identity.stateHash ?? 'no-state-hash',
    identity.reconstructedAt ?? 'no-reconstructed-at',
    identity.policyVersion ?? 'no-policy-version',
    identity.weightsVersion ?? 'no-weights-version',
  ].join('|');
}

export function shortHash(value: string | null | undefined, length = 12): string {
  if (!value) return 'not declared';
  return value.length <= length ? value : `${value.slice(0, length)}…`;
}
