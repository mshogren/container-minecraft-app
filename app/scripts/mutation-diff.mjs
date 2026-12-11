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

const BASE_REF = process.env.BASE_REF ?? 'origin/main';
const BREAK = Number(process.env.MUTATION_BREAK ?? 60);
const REPORT_ONLY = Boolean(process.env.MUTATION_REPORT_ONLY);
const MAX_FILES = Number(process.env.MUTATION_MAX_FILES ?? 25);
const REPORT = 'reports/mutation.json';

const MUTABLE = /^app\/src\/.*\.(ts|tsx)$/;
const EXCLUDED = /(\.test\.(ts|tsx)$)|(^app\/src\/main\.tsx$)|(^app\/src\/vite-env\.d\.ts$)/;

function changedFiles() {
  const base = execFileSync('git', ['merge-base', 'HEAD', BASE_REF], { encoding: 'utf8' }).trim();
  const out = execFileSync('git', ['diff', '--name-only', '--diff-filter=ACMR', base, 'HEAD'], { encoding: 'utf8' });
  return out
    .split('\n')
    .map((line) => line.trim())
    .filter((file) => file && MUTABLE.test(file) && !EXCLUDED.test(file))
    .map((file) => file.replace(/^app\//, ''));
}

function runStryker(files) {
  execFileSync('npx', ['stryker', 'run', `--mutate=${files.join(',')}`], { stdio: 'inherit' });
}

function summarise() {
  if (!existsSync(REPORT)) return null;
  const report = JSON.parse(readFileSync(REPORT, 'utf8'));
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

function main() {
  const files = changedFiles();
  if (!files.length) {
    console.log('## Mutation testing (changed files)\n\nNo mutable app files changed; nothing to mutate.');
    return 0;
  }
  if (files.length > MAX_FILES) {
    console.error(`${files.length} files changed, more than the cap of ${MAX_FILES}`);
    console.log(`## Mutation testing (changed files)\n\n${files.length} files changed, more than the cap of ${MAX_FILES}.`);
    console.log('Raise MUTATION_MAX_FILES if this is expected; a change this wide is better reviewed than gated.');
    return 0;
  }
  console.error(`Mutating ${files.length} changed file(s): ${files.join(', ')}`);
  runStryker(files);
  const result = summarise();
  if (!result) {
    console.log('## Mutation testing (changed files)\n\nNo mutation report was produced.');
    return 1;
  }
  const { counts, total, detected, score } = result;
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
  if (score < BREAK) {
    lines.push('', `Below the threshold of ${BREAK}%. Survivors in the changed code are tests not written yet.`);
  }
  console.log(lines.join('\n'));
  if (REPORT_ONLY) return 0;
  return score < BREAK ? 1 : 0;
}

process.exit(main());
