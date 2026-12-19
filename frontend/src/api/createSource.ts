/**
 * Picks the data source. Default is fixtures; set VITE_DATA_SOURCE=http (or add ?source=http)
 * once the API is running. ?demoState=error|empty|slow exercises the states on fixtures.
 */
import { createFixtureSource, type SimulatedState } from './fixtureSource';
import { createHttpSource } from './httpSource';
import type { DataSource } from './source';

const simulations: SimulatedState[] = ['error', 'empty', 'slow'];

export function createSource(search: string): DataSource {
  const params = new URLSearchParams(search);
  const kind = params.get('source') ?? import.meta.env.VITE_DATA_SOURCE ?? 'fixtures';
  if (kind === 'http') return createHttpSource({ baseUrl: import.meta.env.VITE_API_BASE ?? '/api' });
  const simulate = simulations.find((s) => s === params.get('demoState'));
  return createFixtureSource({ delayMs: 120, simulate });
}
