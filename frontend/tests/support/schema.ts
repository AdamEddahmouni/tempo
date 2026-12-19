/** Validates payloads against the backend OpenAPI contract (falling back to W0 offline schemas) and invariants schemas cannot express. */
import Ajv2020 from 'ajv/dist/2020';
import addFormats from 'ajv-formats';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect } from 'vitest';
import type { Decision, Event, EvidenceRef } from '../../src/api/contracts.gen';
import { quoteIsVerified } from '../../src/lib/evidence';

const compiled = new Map<string, ReturnType<Ajv2020['compile']>>();
const repoRoot = resolve(process.cwd(), '..');
const openApi = JSON.parse(
  readFileSync(resolve(repoRoot, 'docs/w5/openapi.json'), 'utf8'),
) as { components?: { schemas?: Record<string, Record<string, unknown>> } };

const toPascal = (snake: string) =>
  snake
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join('');

export function expectValid(name: string, payload: unknown) {
  let validate = compiled.get(name);
  if (!validate) {
    const ajv = new Ajv2020({ strict: false, allErrors: true });
    addFormats(ajv);
    const pascal = toPascal(name);
    const openApiSchema = openApi.components?.schemas?.[pascal];
    if (openApiSchema) {
      validate = ajv.compile({
        ...openApiSchema,
        components: openApi.components,
      });
    } else {
      const path = resolve(repoRoot, `contracts/schemas/${name}.json`);
      validate = ajv.compile(JSON.parse(readFileSync(path, 'utf8')));
    }
    compiled.set(name, validate);
  }
  // Compare what would actually go over the wire.
  const ok = validate(JSON.parse(JSON.stringify(payload)));
  expect(ok ? [] : validate.errors, name).toEqual([]);
}

/** The rules the Pydantic models enforce beyond the JSON Schema. */
export function expectCoherentDecision(decision: Decision) {
  const { ranking, candidates } = decision;
  const ids = new Set(candidates.map((c) => c.id));
  const ranked = ranking.ranked ?? [];
  expect(Object.values(ranking.weights).reduce((a, b) => a + b, 0)).toBeCloseTo(1, 5);
  for (const score of ranked) {
    expect(ids.has(score.candidate_id)).toBe(true);
    const components = score.components ?? [];
    for (const c of components) expect(c.contribution).toBeCloseTo(c.normalized * c.weight, 5);
    if (components.length) {
      const sum = components.reduce((a, c) => a + c.contribution, 0);
      expect(Math.abs(sum - score.total)).toBeLessThanOrEqual(0.01);
    }
  }
  const totals = ranked.map((s) => s.total);
  expect(totals).toEqual([...totals].sort((a, b) => b - a));
  if (ranking.recommended_candidate_id) {
    expect(ranked.map((s) => s.candidate_id)).toContain(ranking.recommended_candidate_id);
  }
  for (const check of decision.checks ?? []) expect(ids.has(check.candidate_id)).toBe(true);
}

export function expectQuotesVerbatim(refs: EvidenceRef[], events: Event[]) {
  const missing = refs.filter((ref) => !quoteIsVerified(ref, events));
  expect(missing).toEqual([]);
}
