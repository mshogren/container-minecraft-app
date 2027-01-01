import {
  main,
  mutableFiles,
  renderSummary,
  summarise,
} from './mutation-diff.ts';

describe('mutableFiles', () => {
  it('keeps changed source files and drops the app prefix', () => {
    expect(mutableFiles(['app/src/Servers.tsx', 'app/src/utils.tsx'])).toEqual([
      'src/Servers.tsx',
      'src/utils.tsx',
    ]);
  });

  it('drops tests, the entrypoint and files outside app/src', () => {
    expect(
      mutableFiles([
        'app/src/Servers.test.tsx',
        'app/src/main.tsx',
        'app/src/vite-env.d.ts',
        'app/scripts/report.mjs',
        'api/main.py',
        'docs/research/graphql-tooling.md',
      ])
    ).toEqual([]);
  });

  it('drops generated graphql files', () => {
    expect(
      mutableFiles([
        'app/src/gql/graphql.ts',
        'app/src/gql/fragment-masking.ts',
      ])
    ).toEqual([]);
  });

  it('ignores blank lines from git output', () => {
    expect(mutableFiles(['', '  ', 'app/src/App.tsx'])).toEqual([
      'src/App.tsx',
    ]);
  });
});

describe('summarise', () => {
  it('scores killed plus timeout over every mutant', () => {
    const summary = summarise({
      files: {
        'src/a.ts': { mutants: [{ status: 'Killed' }, { status: 'Survived' }] },
        'src/b.ts': {
          mutants: [{ status: 'Timeout' }, { status: 'NoCoverage' }],
        },
      },
    });

    expect(summary.total).toBe(4);
    expect(summary.detected).toBe(2);
    expect(summary.score).toBe(50);
    expect(summary.counts).toEqual({
      Killed: 1,
      Survived: 1,
      Timeout: 1,
      NoCoverage: 1,
    });
  });

  it('reports no score when nothing was mutated', () => {
    expect(summarise({}).score).toBeNull();
  });

  it('ignores files outside the changed list', () => {
    const summary = summarise(
      {
        files: {
          'src/App.tsx': { mutants: [{ status: 'Killed' }] },
          'src/Other.tsx': {
            mutants: [{ status: 'Survived' }, { status: 'Survived' }],
          },
        },
      },
      ['src/App.tsx']
    );

    expect(summary.total).toBe(1);
    expect(summary.detected).toBe(1);
    expect(summary.score).toBe(100);
  });
});

describe('renderSummary', () => {
  const base = {
    files: ['src/a.ts'],
    counts: { Killed: 2, Survived: 1 },
    total: 3,
    threshold: 60,
  };

  it('lists the scope, the counts and the score', () => {
    const md = renderSummary({ ...base, score: 66.67 });

    expect(md).toContain('Scope: `src/a.ts`');
    expect(md).toContain('| Total | 3 |');
    expect(md).toContain('| **Score** | **66.67%** (killed + timeout of 3) |');
    expect(md).not.toContain('Below the threshold');
  });

  it('says so when the score is below the threshold', () => {
    expect(renderSummary({ ...base, score: 33.33 })).toContain(
      'Below the threshold of 60%'
    );
  });

  it('omits statuses that did not occur', () => {
    expect(renderSummary({ ...base, score: 66.67 })).not.toContain(
      'RuntimeError'
    );
  });
});

describe('main', () => {
  const quiet = { out: () => {}, err: () => {} };
  // execFileSync with `encoding: 'utf8'` returns a string; the fake does the same
  // so the merge-base call and the diff call behave as they do in the workflow.
  const execWith = (diff: string) => (_cmd: string, args: string[]) =>
    args[0] === 'merge-base' ? 'base-sha' : diff;

  it('passes with a note when no mutable file changed', () => {
    const printed: string[] = [];
    const code = main({
      ...quiet,
      exec: execWith(''),
      out: (line: string) => printed.push(line),
    });

    expect(code).toBe(0);
    expect(printed.join('\n')).toContain('nothing to mutate');
  });

  it('passes with a note when more files changed than the cap', () => {
    const files = Array.from(
      { length: 30 },
      (_, i) => `app/src/File${i}.tsx`
    ).join('\n');
    const printed: string[] = [];
    const code = main({
      exec: execWith(files),
      env: {},
      out: (line: string) => printed.push(line),
    });

    expect(code).toBe(0);
    expect(printed.join('\n')).toContain('more than the cap of 25');
  });

  it('fails when Stryker produced no report', () => {
    const code = main({
      ...quiet,
      exec: execWith('app/src/App.tsx'),
      exists: () => false,
      env: {},
    });

    expect(code).toBe(1);
  });

  it('scores only the changed files when the report has cached others', () => {
    const report = JSON.stringify({
      files: {
        'src/App.tsx': { mutants: [{ status: 'Killed' }] },
        'src/Other.tsx': {
          mutants: [
            { status: 'Survived' },
            { status: 'Survived' },
            { status: 'Survived' },
          ],
        },
      },
    });
    const printed: string[] = [];
    const code = main({
      ...quiet,
      out: (line: string) => printed.push(line),
      exec: execWith('app/src/App.tsx'),
      exists: () => true,
      read: () => report,
      env: {},
    });

    expect(code).toBe(0);
    expect(printed.join('\n')).toContain('100.00%');
  });

  it('fails when the score is below the threshold', () => {
    const report = JSON.stringify({
      files: { 'src/App.tsx': { mutants: [{ status: 'Survived' }] } },
    });
    const code = main({
      ...quiet,
      exec: execWith('app/src/App.tsx'),
      exists: () => true,
      read: () => report,
      env: {},
    });

    expect(code).toBe(1);
  });

  it('passes at or above the threshold, and in report-only mode below it', () => {
    const report = JSON.stringify({
      files: { 'src/App.tsx': { mutants: [{ status: 'Killed' }] } },
    });
    const base = {
      ...quiet,
      exec: execWith('app/src/App.tsx'),
      exists: () => true,
      read: () => report,
    };

    expect(main({ ...base, env: {} })).toBe(0);
    expect(
      main({
        ...base,
        env: { MUTATION_REPORT_ONLY: '1', MUTATION_BREAK: '100' },
      })
    ).toBe(0);
  });
});
