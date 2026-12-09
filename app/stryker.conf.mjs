// Stryker configuration.
//
// The break threshold lives in .ci/thresholds.json so that the ratchet can raise
// it without editing this file; everything else is static.
import { readFileSync } from 'node:fs';

const thresholds = JSON.parse(
  readFileSync(new URL('../.ci/thresholds.json', import.meta.url), 'utf8'),
);

export default {
  testRunner: 'vitest',
  mutate: [
    'src/**/*.ts',
    'src/**/*.tsx',
    '!src/**/*.test.ts',
    '!src/**/*.test.tsx',
    '!src/main.tsx',
    '!src/vite-env.d.ts',
  ],
  reporters: ['json', 'html'],
  htmlReporter: { fileName: 'reports/mutation.html' },
  jsonReporter: { fileName: 'reports/mutation.json' },
  coverageAnalysis: 'perTest',
  thresholds: { high: 80, low: 60, break: thresholds.app.mutation },
  logLevel: 'warn',
};
