/// <reference types="vitest" />
import { defineConfig, UserConfig } from 'vite';
import { readFileSync } from 'node:fs';

// Read rather than import: Vite cannot resolve a JSON import from outside the
// app root, and a plain import would need import attributes.
const thresholds = JSON.parse(
  readFileSync(new URL('../.ci/thresholds.json', import.meta.url), 'utf8'),
) as { app: { coverage: Record<string, number> } };
import react from '@vitejs/plugin-react';
import checker from 'vite-plugin-checker';
import purgeCSSPlugin from '@fullhuman/postcss-purgecss';
import { viteSingleFile } from 'vite-plugin-singlefile';

const purge = purgeCSSPlugin({
  content: ['./index.html', './src/**/*.tsx'],
});

export default defineConfig(({ mode }) => {
  return {
    test: {
      globals: true,
      environment: 'jsdom',
      setupFiles: ['./src/setup.ts'],
      // Vitest adds its github-actions reporter whenever GITHUB_ACTIONS is set,
      // and that reporter appends a "Vitest Test Report" block to the job
      // summary — once per test run. Under Stryker that is once per mutant, so
      // the summary became hundreds of near-identical blocks. Naming reporters
      // explicitly replaces the defaults, including that one; only do it in CI
      // so a local `npm test` keeps the normal reporter.
      ...(process.env.GITHUB_ACTIONS ? { reporters: ['dot'] } : {}),
      coverage: {
        provider: 'v8',
        // The include list is the denominator: without it, files no test
        // imports are simply absent and the percentage describes only the code
        // that was already tested.
        include: ['src/**/*.{ts,tsx}'],
        exclude: ['src/**/*.test.tsx', 'src/main.tsx', 'src/vite-env.d.ts'],
        reporter: ['text-summary', 'html', 'json-summary'],
        // Report only, like mutation testing: no threshold fails a build until
        // the baseline is understood.
        // Floors, not targets: they live in .ci/thresholds.json so the ratchet
        // can raise them, and a build fails if coverage drops below.
        thresholds: thresholds.app.coverage,
      },
    },
    plugins: [
      react(),
      mode !== 'test' &&
        checker({
          typescript: true,
          eslint: {
            lintCommand: 'eslint "./src/**/*.{ts,tsx}"',
          },
        }),
      viteSingleFile({
        inlinePattern: ['**/*.css'],
        useRecommendedBuildConfig: false,
      }),
    ],
    build: {
      cssCodeSplit: false,
      sourcemap: true,
    },
    css: {
      postcss: {
        plugins: mode === 'production' ? [...[purge]] : [],
      },
    },
  } as UserConfig;
});
