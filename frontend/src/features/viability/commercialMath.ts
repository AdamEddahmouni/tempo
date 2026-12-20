/**
 * Integer-cent arithmetic for commercial viability.
 *
 * Money is never a float here: values are non-negative safe integers in cents.
 * A value that is not (negative, fractional, NaN, Infinity or beyond the safe
 * integer range) is treated as absent, never rounded into a plausible number.
 */

export const isCents = (value: unknown): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;

/** Reads a contract value as cents, or returns null when it is not valid money. */
export function readCents(value: unknown): number | null {
  return isCents(value) ? value : null;
}

/** Adds valid cents; returns null if any input is invalid or the sum overflows. */
export function addCents(...values: (number | null | undefined)[]): number | null {
  let total = 0;
  for (const value of values) {
    if (!isCents(value)) return null;
    total += value;
    if (!Number.isSafeInteger(total)) return null;
  }
  return total;
}

/** `amount - part`, both valid cents and non-negative. */
export function subtractCents(amount: number | null | undefined, part: number | null | undefined): number | null {
  if (!isCents(amount) || !isCents(part) || part > amount) return null;
  return amount - part;
}

export function maxCents(values: readonly (number | null | undefined)[]): number | null {
  let best: number | null = null;
  for (const value of values) {
    if (!isCents(value)) continue;
    if (best === null || value > best) best = value;
  }
  return best;
}

export function minCents(values: readonly (number | null | undefined)[]): number | null {
  let best: number | null = null;
  for (const value of values) {
    if (!isCents(value)) continue;
    if (best === null || value < best) best = value;
  }
  return best;
}

/** Distinct valid values, in first-seen order. */
export function uniqueCents(values: readonly (number | null | undefined)[]): number[] {
  const seen = new Set<number>();
  const out: number[] = [];
  for (const value of values) {
    if (!isCents(value) || seen.has(value)) continue;
    seen.add(value);
    out.push(value);
  }
  return out;
}

export type CentsOrder = 'less' | 'equal' | 'greater' | 'unknown';

export function compareCents(a: number | null | undefined, b: number | null | undefined): CentsOrder {
  if (!isCents(a) || !isCents(b)) return 'unknown';
  return a < b ? 'less' : a > b ? 'greater' : 'equal';
}

export interface AmountRef<T> {
  value: number;
  ref: T;
}

export interface Decomposition<T> {
  total: AmountRef<T>;
  base: AmountRef<T>;
  component: AmountRef<T>;
}

/**
 * Finds the one unambiguous way a total splits into a base plus a component.
 *
 * Used to tell an all-in creator minimum ($6,100) from the base ($4,000) and
 * the rights uplift ($2,100) it contains. Returns null when nothing matches or
 * when more than one distinct value triple matches, so chained or coincidental
 * totals never become a confirmed figure.
 */
export function singleDecomposition<T>(
  totals: readonly AmountRef<T>[],
  bases: readonly AmountRef<T>[],
  components: readonly AmountRef<T>[],
): Decomposition<T> | null {
  const found = new Map<string, Decomposition<T>>();
  for (const total of totals) {
    if (!isCents(total.value)) continue;
    for (const base of bases) {
      if (!isCents(base.value) || base.value >= total.value || base.ref === total.ref) continue;
      for (const component of components) {
        if (!isCents(component.value) || component.value <= 0) continue;
        if (component.ref === total.ref || component.ref === base.ref) continue;
        if (base.value + component.value !== total.value) continue;
        const key = `${total.value}|${base.value}|${component.value}`;
        if (!found.has(key)) found.set(key, { total, base, component });
      }
    }
  }
  if (found.size !== 1) return null;
  return [...found.values()][0] ?? null;
}
