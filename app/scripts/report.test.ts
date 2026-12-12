import { main, renderCoverage, renderMutation } from './report.ts';

describe('renderCoverage', () => {
  it('renders every metric with its covered count', () => {
    const md = renderCoverage({
      total: {
        lines: { pct: 91.09, covered: 225, total: 247 },
        statements: { pct: 90.69, covered: 234, total: 258 },
        functions: { pct: 85.88, covered: 73, total: 85 },
        branches: { pct: 70.07, covered: 89, total: 127 },
      },
    });

    expect(md).toContain('| Lines | 91.09% | 225/247 |');
    expect(md).toContain('| Branches | 70.07% | 89/127 |');
    expect(md).toContain('Report only');
  });
});

describe('renderMutation', () => {
  it('counts mutants by status and scores killed plus timeout', () => {
    const md = renderMutation({
      files: {
        'src/a.ts': {
          mutants: [
            { status: 'Killed' },
            { status: 'Killed' },
            { status: 'Timeout' },
            { status: 'Survived' },
            { status: 'NoCoverage' },
          ],
        },
      },
    });

    expect(md).toContain('| Total | 5 |');
    expect(md).toContain('| Killed | 2 |');
    expect(md).toContain('| NoCoverage | 1 |');
    expect(md).toContain('**60.00%**');
  });

  it('reports zero rather than dividing by zero', () => {
    expect(renderMutation({ files: {} })).toContain('**0.00%**');
  });
});

describe('main', () => {
  const coverage = JSON.stringify({
    total: {
      lines: { pct: 90, covered: 9, total: 10 },
      statements: { pct: 90, covered: 9, total: 10 },
      functions: { pct: 90, covered: 9, total: 10 },
      branches: { pct: 90, covered: 9, total: 10 },
    },
  });

  it('renders coverage from the summary file', () => {
    const md = main(['coverage'], { exists: () => true, read: () => coverage });

    expect(md).toContain('| Lines | 90% | 9/10 |');
  });

  it('says so when the coverage summary is missing', () => {
    expect(main(['coverage'], { exists: () => false })).toContain(
      'No coverage summary was produced'
    );
  });

  it('renders mutation from the report file', () => {
    const report = JSON.stringify({
      files: { 'src/a.ts': { mutants: [{ status: 'Killed' }] } },
    });

    expect(
      main(['mutation'], { exists: () => true, read: () => report })
    ).toContain('**100.00%**');
  });

  it('says so when the mutation report is missing', () => {
    expect(main(['mutation'], { exists: () => false })).toContain(
      'No mutation report was produced'
    );
  });

  it('refuses an unknown kind', () => {
    expect(() => main(['nonsense'], {})).toThrow(
      'usage: report.ts coverage|mutation'
    );
  });
});
