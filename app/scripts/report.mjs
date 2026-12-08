// Render the CI reports as Markdown for $GITHUB_STEP_SUMMARY.
//
// Kept out of the workflow file so it can be read, tested and changed without
// editing YAML. Usage from the app workspace:
//   npm run report:coverage
//   npm run report:mutation

import { existsSync, readFileSync } from 'node:fs';

const COVERAGE_PATH = 'coverage/coverage-summary.json';
const MUTATION_PATH = 'reports/mutation.json';

export function renderCoverage(summary) {
  const total = summary.total;
  const row = (key, label) =>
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

export function renderMutation(report) {
  const counts = {};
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
  for (const status of ['Killed', 'Survived', 'NoCoverage', 'Timeout', 'RuntimeError', 'CompileError', 'Ignored']) {
    if (counts[status]) lines.push(`| ${status} | ${counts[status]} |`);
  }
  lines.push(`| **Score** | **${score.toFixed(2)}%** (killed + timeout / all) |`);
  return lines.join('\n');
}

function main([kind]) {
  if (kind === 'coverage') {
    if (!existsSync(COVERAGE_PATH)) return '## Coverage (app)\n\nNo coverage summary was produced.';
    return renderCoverage(JSON.parse(readFileSync(COVERAGE_PATH, 'utf8')));
  }
  if (kind === 'mutation') {
    if (!existsSync(MUTATION_PATH)) return '## Mutation testing (app)\n\nNo mutation report was produced.';
    return renderMutation(JSON.parse(readFileSync(MUTATION_PATH, 'utf8')));
  }
  throw new Error('usage: report.mjs coverage|mutation');
}

if (import.meta.url === `file://${process.argv[1]}`) {
  console.log(main(process.argv.slice(2)));
}
