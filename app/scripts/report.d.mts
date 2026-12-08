// Types for report.mjs, so the test in src/ can import it under `tsc --noEmit`.
export interface CoverageMetric {
  pct: number;
  covered: number;
  total: number;
}

export interface CoverageSummary {
  total: {
    lines: CoverageMetric;
    statements: CoverageMetric;
    functions: CoverageMetric;
    branches: CoverageMetric;
  };
}

export interface Mutant {
  status: string;
}

export interface MutationReport {
  files?: Record<string, { mutants?: Mutant[] }>;
}

export function renderCoverage(summary: CoverageSummary): string;
export function renderMutation(report: MutationReport): string;
