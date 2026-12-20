/**
 * Focused runner for the W16 viability tests.
 *
 * Kept inside the owned feature directory so the shared frontend
 * `vite.config.ts` (owned by W6) is not edited. Run from `frontend/`:
 *
 *   npx vitest run --config src/features/viability/vitest.config.ts
 */
import react from '@vitejs/plugin-react';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  root: fileURLToPath(new URL('../../..', import.meta.url)),
  plugins: [react()],
  test: {
    environment: 'jsdom',
    include: ['src/features/viability/**/*.test.{ts,tsx}'],
  },
});
