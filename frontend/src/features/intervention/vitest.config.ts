/**
 * Tests for this module live beside it, so they use their own runner config
 * instead of editing the shared frontend/vite.config.ts.
 *
 * From `frontend/`:
 *   npx vitest run --config src/features/intervention/vitest.config.ts
 */
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'node',
    include: ['src/features/intervention/**/*.test.{ts,tsx}'],
  },
});
