/// <reference types="vitest" />
import { defineConfig, UserConfig } from 'vite';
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
        // Scripts are measured too: they run in CI and decide whether a build
        // fails, so a change to one has to be visible to the coverage gate.
        include: ['src/**/*.{ts,tsx}', 'scripts/**/*.ts'],
        exclude: [
          'src/**/*.test.tsx',
          'src/main.tsx',
          'src/vite-env.d.ts',
          'src/gql/**',
        ],
        // lcov is what Codecov reads; json-summary and html stay for the job
        // summary and for humans.
        reporter: ['text-summary', 'html', 'json-summary', 'lcov'],
        // Report only, like mutation testing: no threshold fails a build until
        // the baseline is understood.
        thresholds: {},
      },
    },
    plugins: [
      react(),
      mode !== 'test' &&
        checker({
          typescript: true,
          eslint: {
            lintCommand: 'eslint "./src/**/*.{ts,tsx,graphql}"',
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
