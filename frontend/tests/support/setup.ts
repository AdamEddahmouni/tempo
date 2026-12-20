/**
 * Shared Vitest setup (W8-R8). The standard run now covers 13 files in parallel and the
 * Decision page renders the intervention plan, so DOM queries that wait for async UI get a
 * longer ceiling than Testing Library's 1 s default. No assertion is relaxed: a missing
 * element still fails, only later.
 */
import { configure } from '@testing-library/react';

configure({ asyncUtilTimeout: 4000 });
