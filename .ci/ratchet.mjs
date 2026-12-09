#!/usr/bin/env node
// Raise the floors in .ci/thresholds.json when a measured score beats them.
//
// Runs on master only, after the test jobs. Floors never go down: a lower
// measurement is a regression to look at, not a floor to move. A raise needs a
// margin, because mutation scores move a point or two between runs and a lucky
// run should not lock in.
import { readFileSync, writeFileSync } from 'node:fs';

export const MARGIN = 1; // points

/**
 * @param current floors as stored
 * @param measured { app: { coverage: {lines,...}, mutation }, api: { coverage, mutation } }
 * @returns {{ next: object, report: string[], changed: boolean }}
 */
export function ratchet(current, measured) {
  const next = structuredClone(current);
  const report = [];

  const raise = (where, name, value) => {
    const floor = where[name];
    if (value === undefined || Number.isNaN(value)) {
      report.push(`${name}: no measurement`);
      return;
    }
    const whole = Math.floor(value);
    if (whole >= floor + MARGIN) {
      where[name] = whole;
      report.push(`${name}: ${floor} -> ${whole} (measured ${value.toFixed(2)})`);
    } else if (whole < floor) {
      report.push(`${name}: BELOW FLOOR (${whole} < ${floor}) — not lowered, fix the regression`);
    } else {
      report.push(`${name}: ${floor} unchanged (measured ${value.toFixed(2)})`);
    }
  };

  for (const key of ['lines', 'statements', 'functions', 'branches']) {
    raise(next.app.coverage, key, measured?.app?.coverage?.[key]);
  }
  raise(next.app, 'mutation', measured?.app?.mutation);
  raise(next.api, 'coverage', measured?.api?.coverage);
  raise(next.api, 'mutation', measured?.api?.mutation);

  return { next, report, changed: JSON.stringify(current) !== JSON.stringify(next) };
}

const root = new URL('../', import.meta.url);
const read = (path) => JSON.parse(readFileSync(new URL(path, root), 'utf8'));
const exists = (path) => {
  try { readFileSync(new URL(path, root)); return true; } catch { return false; }
};

export function measure() {
  const measured = { app: { coverage: {}, mutation: undefined }, api: {} };
  if (exists('app/coverage/coverage-summary.json')) {
    const total = read('app/coverage/coverage-summary.json').total;
    for (const key of ['lines', 'statements', 'functions', 'branches']) {
      measured.app.coverage[key] = total?.[key]?.pct;
    }
  }
  if (exists('app/reports/mutation.json')) {
    const files = read('app/reports/mutation.json').files ?? {};
    let total = 0;
    let detected = 0;
    for (const entry of Object.values(files)) {
      for (const mutant of entry.mutants ?? []) {
        total += 1;
        if (mutant.status === 'Killed' || mutant.status === 'Timeout') detected += 1;
      }
    }
    measured.app.mutation = total ? (100 * detected) / total : undefined;
  }
  if (exists('api/coverage.json')) {
    measured.api.coverage = read('api/coverage.json').totals?.percent_covered;
  }
  if (exists('api/mutants/mutmut-cicd-stats.json')) {
    const s = read('api/mutants/mutmut-cicd-stats.json');
    const tested = Math.max(Number(s.total ?? 0) - Number(s.skipped ?? 0), 1);
    measured.api.mutation = (100 * (Number(s.killed ?? 0) + Number(s.timeout ?? 0))) / tested;
  }
  return measured;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const current = read('.ci/thresholds.json');
  const { next, report, changed } = ratchet(current, measure());
  console.log(report.join('\n'));
  console.log(changed ? 'thresholds raised' : 'no change');
  if (changed) writeFileSync(new URL('.ci/thresholds.json', root), `${JSON.stringify(next, null, 2)}\n`);
  if (process.argv.includes('--github-output') && process.env.GITHUB_OUTPUT) {
    writeFileSync(process.env.GITHUB_OUTPUT, `changed=${changed}\n`, { flag: 'a' });
  }
}
