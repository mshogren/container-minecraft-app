// Render the CI reports as Markdown for $GITHUB_STEP_SUMMARY.
//
// Kept out of the workflow file so it can be read, tested and changed without
// editing YAML. Usage from the app workspace:
//   npm run report:coverage
//   npm run report:mutation

import { existsSync, readFileSync } from 'node:fs';

const COVERAGE_PATH = 'coverage/coverage-summary.json';
const MUTATION_PATH = 'reports/mutation.json';

/** One metric in istanbul's coverage-summary.json. */
interface CoverageMetric {
  pct: number;
  covered: number;
  total: number;
}

/** The subset of coverage-summary.json this report reads. */
export interface CoverageSummary {
  total: Record<
    'lines' | 'statements' | 'functions' | 'branches',
    CoverageMetric
  >;
}

/** The subset of Stryker's mutation.json this report reads. */
export interface MutationReport {
  files?: Record<string, { mutants?: Array<{ status: string }> }>;
}

export function renderCoverage(summary: CoverageSummary) {
  const total = summary.total;
  const row = (key: keyof CoverageSummary['total'], label: string) =>
    `| ${label} | ${total[key].pct}% | ${total[key].covered}/${total[key].total} |`;
  return [
    '## Coverage (app)',
    '',
    'Report only: no threshold fails this job.',
    '',
    '| Metric | Percent | Covered |',
    '|---|---|---|',
    row('lines', 'Lines'),
    row('statements', 'Statements'),
    row('functions', 'Functions'),
    row('branches', 'Branches'),
  ].join('\n');
}

export function renderMutation(report: MutationReport) {
  const counts: Record<string, number> = {};
  let total = 0;
  for (const entry of Object.values(report.files ?? {})) {
    for (const mutant of entry.mutants ?? []) {
      counts[mutant.status] = (counts[mutant.status] ?? 0) + 1;
      total += 1;
    }
  }
  const detected = (counts.Killed ?? 0) + (counts.Timeout ?? 0);
  const score = total ? (100 * detected) / total : 0;
  const lines = [
    '## Mutation testing (app)',
    '',
    'Report only: a low score does not fail this job.',
    '',
    '| | Mutants |',
    '|---|---|',
    `| Total | ${total} |`,
  ];
  for (const status of [
    'Killed',
    'Survived',
    'NoCoverage',
    'Timeout',
    'RuntimeError',
    'CompileError',
    'Ignored',
  ]) {
    if (counts[status]) lines.push(`| ${status} | ${counts[status]} |`);
  }
  lines.push(
    `| **Score** | **${score.toFixed(2)}%** (killed + timeout / all) |`
  );
  return lines.join('\n');
}

/** The report for one kind, with its inputs injectable so it can be tested. */
export function main(
  [kind]: string[],
  {
    exists = existsSync,
    read = readFileSync,
  }: {
    exists?: (path: string) => boolean;
    read?: (path: string, encoding: 'utf8') => string;
  } = {}
) {
  if (kind === 'coverage') {
    if (!exists(COVERAGE_PATH))
      return '## Coverage (app)\n\nNo coverage summary was produced.';
    return renderCoverage(
      JSON.parse(read(COVERAGE_PATH, 'utf8')) as CoverageSummary
    );
  }
  if (kind === 'mutation') {
    if (!exists(MUTATION_PATH))
      return '## Mutation testing (app)\n\nNo mutation report was produced.';
    return renderMutation(
      JSON.parse(read(MUTATION_PATH, 'utf8')) as MutationReport
    );
  }
  throw new Error('usage: report.ts coverage|mutation');
}

// import.meta.main is Node's equivalent of Python's __main__: true only when this
// file is the entry point, false when a test imports it.
if (import.meta.main) console.log(main(process.argv.slice(2)));
