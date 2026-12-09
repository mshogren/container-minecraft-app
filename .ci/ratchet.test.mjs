import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ratchet } from './ratchet.mjs';

const floors = () => ({
  app: { coverage: { lines: 91, statements: 90, functions: 85, branches: 70 }, mutation: 56 },
  api: { coverage: 68, mutation: 10 },
});

test('raises a floor that beats it by the margin', () => {
  const { next, changed } = ratchet(floors(), {
    app: { coverage: { lines: 93.2, statements: 92.1, functions: 86.5, branches: 71.0 }, mutation: 60 },
    api: { coverage: 70.4, mutation: 12 },
  });

  assert.equal(changed, true);
  assert.equal(next.app.coverage.lines, 93);
  assert.equal(next.app.mutation, 60);
  assert.equal(next.api.coverage, 70);
  assert.equal(next.api.mutation, 12);
});

test('does not move a floor for a gain inside the margin', () => {
  const { next, changed } = ratchet(floors(), {
    app: { coverage: { lines: 91.5, statements: 90.5, functions: 85.5, branches: 70.5 }, mutation: 56.4 },
    api: { coverage: 68.5, mutation: 10.5 },
  });

  assert.equal(changed, false);
  assert.deepEqual(next, floors());
});

test('never lowers a floor', () => {
  const { next, changed, report } = ratchet(floors(), {
    app: { coverage: { lines: 80, statements: 80, functions: 80, branches: 60 }, mutation: 40 },
    api: { coverage: 60, mutation: 5 },
  });

  assert.equal(changed, false);
  assert.deepEqual(next, floors());
  assert.ok(report.some((line) => line.includes('BELOW FLOOR')));
});

test('missing measurements leave the floors alone', () => {
  const { next, changed } = ratchet(floors(), { app: {}, api: {} });

  assert.equal(changed, false);
  assert.deepEqual(next, floors());
});
