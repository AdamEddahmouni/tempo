import { describe, expect, it } from 'vitest';
import {
  addCents,
  compareCents,
  isCents,
  maxCents,
  minCents,
  readCents,
  singleDecomposition,
  subtractCents,
  uniqueCents,
  type AmountRef,
} from './commercialMath';

describe('integer-cent validation', () => {
  it('accepts non-negative safe integers only', () => {
    expect(isCents(0)).toBe(true);
    expect(isCents(610_000)).toBe(true);
    expect(readCents(420_000)).toBe(420_000);
    expect(readCents(0)).toBe(0);
  });

  it('rejects negatives, fractions, NaN, Infinity, unsafe integers and non-numbers', () => {
    for (const value of [-1, -0.01, 12.5, Number.NaN, Number.POSITIVE_INFINITY, 2 ** 53, '900', null, undefined, true]) {
      expect(isCents(value), String(value)).toBe(false);
      expect(readCents(value), String(value)).toBeNull();
    }
  });
});

describe('cent arithmetic', () => {
  it('adds only valid values and refuses an invalid operand', () => {
    expect(addCents(400_000, 210_000)).toBe(610_000);
    expect(addCents(0, 0)).toBe(0);
    expect(addCents(400_000, null)).toBeNull();
    expect(addCents(400_000, -1)).toBeNull();
    expect(addCents(400_000, 12.5)).toBeNull();
  });

  it('subtracts without going negative', () => {
    expect(subtractCents(420_000, 190_000)).toBe(230_000);
    expect(subtractCents(100, 100)).toBe(0);
    expect(subtractCents(100, 101)).toBeNull();
    expect(subtractCents(null, 1)).toBeNull();
  });

  it('keeps distinct values once, in first-seen order', () => {
    expect(uniqueCents([900, 450, 900, null, -1, 450, 0])).toEqual([900, 450, 0]);
  });

  it('takes max and min over valid values only', () => {
    expect(maxCents([null, 900, 450, undefined, -5])).toBe(900);
    expect(minCents([null, 900, 450, undefined])).toBe(450);
    expect(maxCents([])).toBeNull();
  });

  it('compares without floating point', () => {
    expect(compareCents(100, 100)).toBe('equal');
    expect(compareCents(100, 99)).toBe('greater');
    expect(compareCents(99, 100)).toBe('less');
    expect(compareCents(null, 100)).toBe('unknown');
  });
});

describe('all-in decomposition', () => {
  const amount = (value: number, ref: string): AmountRef<string> => ({ value, ref });

  it('finds the one base + component split of a total', () => {
    const found = singleDecomposition(
      [amount(610_000, 'total')],
      [amount(400_000, 'base')],
      [amount(210_000, 'rights')],
    );
    expect(found?.total.value).toBe(610_000);
    expect(found?.base.value).toBe(400_000);
    expect(found?.component.value).toBe(210_000);
  });

  it('returns null when two distinct splits are possible', () => {
    const found = singleDecomposition(
      [amount(610_000, 'total-a'), amount(820_000, 'total-b')],
      [amount(400_000, 'base'), amount(610_000, 'chained')],
      [amount(210_000, 'rights')],
    );
    expect(found).toBeNull();
  });

  it('never lets a total be its own base or component', () => {
    expect(
      singleDecomposition([amount(610_000, 'x')], [amount(610_000, 'x')], [amount(210_000, 'r')]),
    ).toBeNull();
    expect(
      singleDecomposition([amount(610_000, 'x')], [amount(400_000, 'b')], [amount(610_000, 'x')]),
    ).toBeNull();
  });

  it('ignores a zero or negative component', () => {
    expect(
      singleDecomposition([amount(400_000, 't')], [amount(400_000, 'b')], [amount(0, 'r')]),
    ).toBeNull();
    expect(
      singleDecomposition([amount(400_000, 't')], [amount(500_000, 'b')], [amount(-100_000, 'r')]),
    ).toBeNull();
  });

  it('returns null when nothing adds up exactly', () => {
    expect(
      singleDecomposition([amount(610_000, 't')], [amount(400_000, 'b')], [amount(200_000, 'r')]),
    ).toBeNull();
  });
});
