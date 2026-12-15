import exported from '../../../testing/semantic-report.json';
import { EntityProvider } from '@backstage/plugin-catalog-react';
import { fireEvent, screen } from '@testing-library/react';
import { rest } from 'msw';
import React from 'react';
import { renderComponentWithApis } from '../../../testing/component-test-utils';
import { server } from '../../setupTests';
import { EntityDashboardComponent } from './DashboardComponent';
import { SemanticReport } from './SemanticReport';

const config = {
  semanticReportsUrl: 'https://reports.example.org/sprints/',
  semanticProject: 'demo',
};
const endpoint = `${config.semanticReportsUrl}demo.json`;
const check = { id: 'A01', description: 'Verify access', status: 'fail' };
const group = {
  name: 'OWASP',
  score: 0,
  applicable: 1,
  counts: { pass: 0, fail: 1, missing: 0, na: 0 },
  checks: [check],
};
const sprint = {
  sprint: 'SS-2',
  context: {
    anchor: 'component:default/other',
    view: 'failed_checks',
    version: 1,
    recorded_at: '2026-06-05T00:00:00Z',
    citations: ['opendora:sprint:demo:SS-2#/reviews/A01'],
  },
  start: '2026-06-01',
  end: '2026-06-03',
  accepted_per_40h: 2,
  accepted: 1,
  pending: 0,
  person_hours: 20,
  rework_pct: 20,
  ready: 1,
  selected: 1,
  returned: 0,
  alignment: [
    group,
    {
      ...group,
      name: 'ATLAS',
      applicable: 0,
      score: null,
      counts: { pass: 0, fail: 0, missing: 0, na: 1 },
      checks: [{ ...check, status: 'na' }],
    },
    {
      ...group,
      name: 'AI-DLC',
      counts: { pass: 0, fail: 0, missing: 1, na: 0 },
      checks: [{ ...check, status: 'missing' }],
    },
  ],
};
const report = {
  version: 1,
  project: 'demo',
  sprints: [
    sprint,
    {
      ...sprint,
      sprint: 'SS-1',
      context: { ...sprint.context, recorded_at: null, citations: [] },
      accepted_per_40h: null,
      pending: 1,
      person_hours: null,
      rework_pct: null,
    },
  ],
};

describe('Semantic Engineering', () => {
  it('renders the checked exporter fixture', async () => {
    server.use(rest.get(endpoint, (_, res, ctx) => res(ctx.json(exported))));
    await renderComponentWithApis(
      <SemanticReport entityRef="component:default/demo" />,
      config,
    );
    expect(await screen.findByText('0% · 0/10 passed')).toBeInTheDocument();
    expect(screen.getByText('0% · 0/5 passed')).toBeInTheDocument();
    expect(screen.getByText('0% · 0/6 passed')).toBeInTheDocument();
    expect(screen.getByText(/reviews\/A03/)).toBeInTheDocument();
  });

  it('uses the catalog override and switches sprints independently of DORA', async () => {
    server.use(rest.get(endpoint, (_, res, ctx) => res(ctx.json(report))));
    await renderComponentWithApis(
      <EntityProvider
        entity={{
          apiVersion: 'backstage.io/v1alpha1',
          kind: 'Component',
          metadata: {
            name: 'other',
            namespace: 'default',
            annotations: { 'opendora.io/semantic-project': 'demo' },
          },
        }}
      >
        <EntityDashboardComponent />
      </EntityProvider>,
      { ...config, semanticProject: 'different' },
    );
    expect(
      await screen.findByText('2 accepted specs per 40 person-hours'),
    ).toBeInTheDocument();
    expect(screen.getByText('N/A · 0/0 passed')).toBeInTheDocument();
    fireEvent.click(screen.getAllByText('Review checks')[0]);
    expect(screen.getByText('A01 · Failed')).toBeInTheDocument();
    expect(screen.getByText(/reviews\/A01/)).toBeInTheDocument();
    fireEvent.change(screen.getByRole('combobox', { name: 'Spec Sprint' }), {
      target: { value: '1' },
    });
    expect(screen.getByText(/Productivity requires/)).toBeInTheDocument();
  });

  it('rejects a mismatched project and retries without displaying its results', async () => {
    server.use(
      rest.get(endpoint, (_, res, ctx) =>
        res(ctx.json({ ...report, project: 'other' })),
      ),
    );
    await renderComponentWithApis(<SemanticReport />, config);
    expect(await screen.findByRole('alert')).toBeInTheDocument();
    expect(screen.queryByText(/accepted specs/)).not.toBeInTheDocument();
    server.use(
      rest.get(endpoint, (_, res, ctx) =>
        res(ctx.json({ ...report, sprints: [] })),
      ),
    );
    fireEvent.click(screen.getByText('Retry'));
    expect(
      await screen.findByText('No Spec Sprints recorded.'),
    ).toBeInTheDocument();
  });

  it.each(['../bad', 'demo'])(
    'handles an invalid path or unavailable report for %s',
    async project => {
      server.use(rest.get(endpoint, (_, res, ctx) => res(ctx.status(404))));
      await renderComponentWithApis(
        <SemanticReport project={project} />,
        config,
      );
      expect(await screen.findByRole('alert')).toBeInTheDocument();
    },
  );

  it('blocks reports for another catalog namespace', async () => {
    server.use(rest.get(endpoint, (_, res, ctx) => res(ctx.json(report))));
    await renderComponentWithApis(
      <SemanticReport entityRef="component:private/other" />,
      config,
    );
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });

  it('shows production follow-up apart from productivity', async () => {
    const followUp = {
      window_days: 14,
      cutoff: '2026-07-20T00:00:00+00:00',
      eligible: 3,
      delivered: 1,
      missed: 1,
      late: 1,
      unknown: 1,
      immature: 1,
      confirmed_pct: 33.3,
      lower_bound: true,
      median_hours: 48,
      sample: 1,
    };
    const empty = {
      ...followUp,
      eligible: 0,
      delivered: 0,
      missed: 0,
      late: 0,
      unknown: 0,
      confirmed_pct: null,
      lower_bound: false,
      median_hours: null,
      sample: 0,
    };
    server.use(
      rest.get(endpoint, (_, res, ctx) =>
        res(
          ctx.json({
            ...report,
            sprints: [
              { ...sprint, follow_up: followUp },
              { ...sprint, sprint: 'SS-1', follow_up: empty },
              { ...sprint, sprint: 'SS-0' },
            ],
          }),
        ),
      ),
    );
    await renderComponentWithApis(<SemanticReport />, config);
    expect(
      await screen.findByText('At least 33.3% · 1/3 confirmed in production'),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/1 missed \(1 delivered late\) · 1 unknown/),
    ).toHaveTextContent('Median 48 hours to first deployment (n = 1)');
    const select = screen.getByRole('combobox', { name: 'Spec Sprint' });
    fireEvent.change(select, { target: { value: '1' } });
    expect(
      screen.getByText(/No accepted request has a complete/),
    ).toBeInTheDocument();
    fireEvent.change(select, { target: { value: '2' } });
    expect(screen.queryByText(/Production follow-up/)).not.toBeInTheDocument();
  });

  it('rejects malformed reports', async () => {
    server.use(
      rest.get(endpoint, (_, res, ctx) => res(ctx.json({ version: 2 }))),
    );
    await renderComponentWithApis(<SemanticReport />, config);
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });
});
