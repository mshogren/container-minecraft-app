import { renderCoverage, renderMutation } from '../scripts/report.mjs';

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
