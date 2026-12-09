// Stryker configuration.
//
// The break threshold comes from .ci/thresholds.json so the ratchet can raise it
// without editing this file. It arrives as an environment variable because
// Stryker runs the config from a sandbox copy, where a relative path back to the
// repository does not exist.
const breakThreshold = Number(process.env.STRYKER_BREAK_THRESHOLD ?? 56);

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
  thresholds: { high: 80, low: 60, break: breakThreshold },
  logLevel: 'warn',
};
