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
    expect(
      screen.getByText('0/10 decisions independently verified'),
    ).toBeInTheDocument();
    expect(screen.getByText('Review actions (10)')).toBeInTheDocument();
    const failed = screen.getByText('A03 · Failed', {
      selector: 'summary ~ p strong',
    });
    const missing = screen.getByText('A01 · Needs evidence');
    expect(failed.compareDocumentPosition(missing)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(missing.parentElement).toHaveTextContent(/Exclude only if/);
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

  it('shows AI-DLC evidence by lifecycle phase', async () => {
    const phase = (name: string, id: string, rest_: object) => ({
      name,
      check_ids: [id],
      ...rest_,
    });
    const lifecycle = {
      ...group,
      name: 'AI-DLC (local practices)',
      score: 60,
      applicable: 5,
      counts: { pass: 3, fail: 1, missing: 1, na: 1 },
      actions: [
        { id: 'CON-2', status: 'fail', role: 'Engineer', artifact: 'Results' },
        { id: 'OPS-1', status: 'missing', role: 'Release', artifact: 'Plan' },
      ],
      phases: [
        phase('Inception', 'INC-1', {
          score: 100,
          applicable: 2,
          counts: { pass: 2, fail: 0, missing: 0, na: 0 },
        }),
        phase('Construction', 'CON-2', {
          score: 50,
          applicable: 2,
          counts: { pass: 1, fail: 1, missing: 0, na: 0 },
        }),
        phase('Operations', 'OPS-1', {
          score: 0,
          applicable: 1,
          counts: { pass: 0, fail: 0, missing: 1, na: 1 },
        }),
        phase('Excluded', 'OPS-2', {
          score: null,
          applicable: 0,
          counts: { pass: 0, fail: 0, missing: 0, na: 1 },
        }),
      ],
    };
    server.use(
      rest.get(endpoint, (_, res, ctx) =>
        res(
          ctx.json({
            ...report,
            sprints: [
              {
                ...sprint,
                alignment: [...sprint.alignment.slice(0, 2), lifecycle],
              },
              { ...sprint, sprint: 'SS-1' },
            ],
          }),
        ),
      ),
    );
    await renderComponentWithApis(<SemanticReport />, config);
    expect(await screen.findByText('60% · 3/5 passed')).toBeInTheDocument();
    expect(
      screen.getByText('Inception · 100% · 2/2 passed'),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('group', { name: 'Construction' }),
    ).toHaveTextContent(
      'Construction · 50% · 1/2 passed1 failed · 0 missing or unverified · 0 excludedCON-2 · Failed Engineer: Results',
    );
    expect(screen.getByRole('group', { name: 'Operations' })).toHaveTextContent(
      'OPS-1 · Needs evidence Release: Plan',
    );
    expect(screen.getByText('Excluded · N/A · 0/0 passed')).toBeInTheDocument();
    fireEvent.change(screen.getByRole('combobox', { name: 'Spec Sprint' }), {
      target: { value: '1' },
    });
    expect(
      screen.getByText('Phase breakdown unavailable in this report.'),
    ).toBeInTheDocument();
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
              {
                ...sprint,
                sprint: 'SS-complete',
                follow_up: {
                  ...followUp,
                  eligible: 2,
                  unknown: 0,
                  confirmed_pct: 50,
                  lower_bound: false,
                },
              },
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
    fireEvent.change(select, { target: { value: '3' } });
    expect(
      screen.getByText('50% · 1/2 confirmed in production'),
    ).toBeInTheDocument();
  });

  it('rejects malformed reports', async () => {
    server.use(
      rest.get(endpoint, (_, res, ctx) => res(ctx.json({ version: 2 }))),
    );
    await renderComponentWithApis(<SemanticReport />, config);
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });
});
