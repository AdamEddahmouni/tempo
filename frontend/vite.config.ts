/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { brand } from './src/brand.ts';

const contracts = fileURLToPath(new URL('../contracts', import.meta.url));
const apiProxyTarget = process.env.VITE_API_PROXY_TARGET ?? 'http://127.0.0.1:8000';

export default defineConfig(({ mode }) => ({
  define:
    mode === 'live' && !process.env.VITE_DATA_SOURCE
      ? { 'import.meta.env.VITE_DATA_SOURCE': JSON.stringify('http') }
      : undefined,
  plugins: [
    react(),
    tailwindcss(),
    {
      name: 'brand-title',
      transformIndexHtml: (html: string) => html.replaceAll('%BRAND_NAME%', brand.name),
    },
  ],
  resolve: { alias: { '@contracts': contracts } },
  server: {
    port: 5173,
    strictPort: true,
    // Only the frontend and the shared contracts are readable, never the repo root.
    fs: { allow: ['.', contracts] },
    proxy: { '/api': apiProxyTarget },
  },
  preview: {
    port: 5173,
    strictPort: true,
  },
  test: {
    environment: 'node',
    // Feature modules keep their tests beside them (src/features/**); one run discovers both.
    include: ['tests/**/*.test.{ts,tsx}', 'src/**/*.test.{ts,tsx}'],
    setupFiles: ['tests/support/setup.ts'],
  },
}));
