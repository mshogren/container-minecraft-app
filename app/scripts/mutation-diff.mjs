// Mutation testing restricted to the files a pull request changes.
//
// Why not a score delta against main: Stryker's mutants are produced from the
// code, so the population changes whenever the code does. A new function adds
// mutants, and the score drops with no test getting worse. Scoping the run to
// changed files removes the comparison entirely: these mutants did not exist
// before the change, so their kill rate is a property of this pull request.
//
// Usage from the app workspace, on a pull request:
//   MUTATION_BREAK=60 node scripts/mutation-diff.mjs
//
// Environment:
//   BASE_REF             ref to compare against (default origin/main)
//   MUTATION_BREAK       minimum score in percent (default 60)
//   MUTATION_REPORT_ONLY any value: report, never fail
//   MUTATION_MAX_FILES   cap on files mutated (default 25)

import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';

const REPORT = 'reports/mutation.json';

const MUTABLE = /^app\/src\/.*\.(ts|tsx)$/;
const EXCLUDED = /(\.test\.(ts|tsx)$)|(^app\/src\/main\.tsx$)|(^app\/src\/vite-env\.d\.ts$)/;

/** Changed paths from `git diff --name-only`, reduced to the files Stryker mutates. */
export function mutableFiles(changedPaths) {
  return changedPaths
    .map((line) => line.trim())
    .filter((file) => file && MUTABLE.test(file) && !EXCLUDED.test(file))
    .map((file) => file.replace(/^app\//, ''));
}

/** Killed and timeout counts from Stryker's JSON report. */
export function summarise(report) {
  const counts = {};
  let total = 0;
  for (const entry of Object.values(report.files ?? {})) {
    for (const mutant of entry.mutants ?? []) {
      counts[mutant.status] = (counts[mutant.status] ?? 0) + 1;
      total += 1;
    }
  }
  const detected = (counts.Killed ?? 0) + (counts.Timeout ?? 0);
  return { counts, total, detected, score: total ? (100 * detected) / total : null };
}

/** The Markdown block for the job summary. */
export function renderSummary({ files, counts, total, score, threshold }) {
  const lines = [
    '## Mutation testing (changed files)',
    '',
    `Scope: ${files.map((f) => `\`${f}\``).join(', ')}`,
    '',
    '| | Mutants |',
    '|---|---|',
    `| Total | ${total} |`,
  ];
  for (const status of ['Killed', 'Survived', 'NoCoverage', 'Timeout', 'RuntimeError', 'CompileError', 'Ignored']) {
    if (counts[status]) lines.push(`| ${status} | ${counts[status]} |`);
  }
  lines.push(`| **Score** | **${score.toFixed(2)}%** (killed + timeout of ${total}) |`);
  if (score < threshold) {
    lines.push('', `Below the threshold of ${threshold}%. Survivors in the changed code are tests not written yet.`);
  }
  return lines.join('\n');
}

function changedFiles(baseRef, exec) {
  const base = exec('git', ['merge-base', 'HEAD', baseRef], { encoding: 'utf8' }).trim();
  const out = exec('git', ['diff', '--name-only', '--diff-filter=ACMR', base, 'HEAD'], { encoding: 'utf8' });
  return mutableFiles(out.split('\n'));
}

/** The whole run, with its inputs injectable so the decision logic can be tested. */
export function main({
  exec = execFileSync,
  exists = existsSync,
  read = readFileSync,
  env = process.env,
  out = console.log,
  err = console.error,
} = {}) {
  const baseRef = env.BASE_REF ?? 'origin/main';
  const threshold = Number(env.MUTATION_BREAK ?? 60);
  const reportOnly = Boolean(env.MUTATION_REPORT_ONLY);
  const maxFiles = Number(env.MUTATION_MAX_FILES ?? 25);

  const files = changedFiles(baseRef, exec);
  if (!files.length) {
    out('## Mutation testing (changed files)\n\nNo mutable app files changed; nothing to mutate.');
    return 0;
  }
  if (files.length > maxFiles) {
    err(`${files.length} files changed, more than the cap of ${maxFiles}`);
    out(`## Mutation testing (changed files)\n\n${files.length} files changed, more than the cap of ${maxFiles}.`);
    out('Raise MUTATION_MAX_FILES if this is expected; a change this wide is better reviewed than gated.');
    return 0;
  }

  err(`Mutating ${files.length} changed file(s): ${files.join(', ')}`);
  exec('npx', ['stryker', 'run', `--mutate=${files.join(',')}`], { stdio: 'inherit' });
  if (!exists(REPORT)) {
    out('## Mutation testing (changed files)\n\nNo mutation report was produced.');
    return 1;
  }

  const result = summarise(JSON.parse(read(REPORT, 'utf8')));
  out(renderSummary({ files, ...result, threshold }));
  if (reportOnly) return 0;
  return result.score < threshold ? 1 : 0;
}

if (import.meta.url === `file://${process.argv[1]}`) process.exitCode = main();
