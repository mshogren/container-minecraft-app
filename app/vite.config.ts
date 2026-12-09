/// <reference types="vitest" />
import { defineConfig, UserConfig } from 'vite';
import { readFileSync } from 'node:fs';

// The floors live in .ci/thresholds.json, which the ratchet raises. Read rather
// than import: Vite cannot resolve a JSON import from outside the app root.
// The fallback matters because Stryker loads this config from a sandbox copy
// where the repository path does not exist.
const FALLBACK_COVERAGE = { lines: 91, statements: 90, functions: 85, branches: 70 };

function coverageFloors(): Record<string, number> {
  try {
    const raw = readFileSync(new URL('../.ci/thresholds.json', import.meta.url), 'utf8');
    return JSON.parse(raw).app.coverage;
  } catch {
    return FALLBACK_COVERAGE;
  }
}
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
        thresholds: coverageFloors(),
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
