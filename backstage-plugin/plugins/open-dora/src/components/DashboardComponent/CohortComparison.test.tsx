import { screen, within } from '@testing-library/react';
import { rest } from 'msw';
import React from 'react';
import report from '../../../testing/comparison-report.json';
import { renderComponentWithApis } from '../../../testing/component-test-utils';
import { server } from '../../setupTests';
import { SemanticReport } from './SemanticReport';

const { comparison } = report;

const display = async (value: object) => {
  server.use(
    rest.get('https://example.org/reports/demo.json', (_, res, ctx) =>
      res(ctx.json({ ...report, comparison: value })),
    ),
  );
  await renderComponentWithApis(<SemanticReport />, {
    semanticReportsUrl: 'https://example.org/reports',
    semanticProject: 'demo',
  });
};

const row = (table: string, name: RegExp) =>
  within(screen.getByRole('table', { name: table })).getByRole('row', { name });

describe('Cohort comparison', () => {
  it('shows throughput beside rework with its basis', async () => {
    await display(comparison);
    expect(
      await screen.findByText('Cohort comparison · demo-team'),
    ).toBeInTheDocument();
    expect(row('Request measures', /^Accepted specs/)).toHaveTextContent(
      '2 (5/100)2.4 (6/100)+0.4 (+20%)',
    );
    expect(row('Request measures', /^Rework share/)).toHaveTextContent(
      '10 (10/100)25 (25/100)+15 points',
    );
    expect(row('Request measures', /^Median time/)).toHaveTextContent(
      '60 (n = 4)36 (n = 3)-24 (-40%)',
    );
    expect(row('DORA indicators for the period', /^mltc/)).toHaveTextContent(
      'Unknown, not supplied',
    );
    expect(row('Business outcomes', /^search-success/)).toHaveTextContent(
      '+2.5 · improved',
    );
    expect(row('Business outcomes', /^support-contacts/)).toHaveTextContent(
      'UnknownUnknown— · unknown',
    );
    expect(row('Request measures', /^OWASP/)).toHaveTextContent(
      '0 (0/20), no verified decisions0 (0/10), no verified decisions—',
    );
    expect(screen.getByText(/1 sprint, 8 requests/)).toBeInTheDocument();
    expect(screen.queryByRole('note')).not.toBeInTheDocument();
  });

  it('withholds productivity while a handoff is pending', async () => {
    const [productivity, rework, ...others] = comparison.measures;
    const gap = { numerator: null, missing: 'not recorded in 1 of 1 sprints' };
    await display({
      ...comparison,
      comparable: false,
      reasons: ['The comparison cohort has 1 pending decisions.'],
      outcomes: [],
      measures: [
        {
          ...productivity,
          comparison: {
            ...productivity.comparison,
            value: null,
            missing: '1 pending decisions',
          },
          change: null,
          relative_pct: null,
        },
        {
          ...rework,
          comparison: { ...rework.comparison, ...gap, value: null },
          change: null,
        },
        ...others,
      ],
    });
    expect(
      await screen.findByRole('note', { name: 'Comparison limits' }),
    ).toHaveTextContent('Not comparable. The comparison cohort has 1 pending');
    expect(row('Request measures', /^Accepted specs/)).toHaveTextContent(
      '2 (5/100)Unknown, 1 pending decisions—',
    );
    expect(row('Request measures', /^Rework share/)).toHaveTextContent(
      '10 (10/100)Unknown, not recorded in 1 of 1 sprints—',
    );
    expect(screen.getByText(/customer impact is unknown/)).toBeInTheDocument();
  });

  it('describes values without a recorded basis or reason', async () => {
    const [first, ...others] = comparison.measures;
    await display({
      ...comparison,
      measures: [
        {
          ...first,
          unit: null,
          baseline: { value: 2 },
          comparison: { value: null },
          change: null,
          relative_pct: null,
        },
        ...others,
      ],
    });
    await screen.findByText('Cohort comparison · demo-team');
    expect(row('Request measures', /^Accepted specs/)).toHaveTextContent(
      /person-hours2Unknown—$/,
    );
  });

  it('rejects a comparison for another component', async () => {
    await display({ ...comparison, component: 'component:other/demo' });
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });
});
