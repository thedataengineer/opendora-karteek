import { fireEvent, screen } from '@testing-library/react';
import { rest } from 'msw';
import React from 'react';
import { renderComponentWithApis } from '../../../testing/component-test-utils';
import report from '../../../testing/delivery-report.json';
import { server } from '../../setupTests';
import { SemanticReport } from './SemanticReport';
import { deliverySchema } from './DeliveryExplorer';

const config = {
  semanticReportsUrl: 'https://example.org/reports',
  semanticProject: 'demo',
};
const display = async (delivery = report.delivery, entityRef?: string) => {
  server.use(
    rest.get('https://example.org/reports/demo.json', (_, res, ctx) =>
      res(ctx.json({ ...report, delivery })),
    ),
  );
  await renderComponentWithApis(
    <SemanticReport entityRef={entityRef} />,
    config,
  );
};

describe('Delivery paths', () => {
  it('drills into a source and resets evidence when the release changes', async () => {
    await display(report.delivery, report.delivery.entity);
    expect(
      await screen.findByText(/Outside freshness target/),
    ).toBeInTheDocument();
    const selector = screen.getByRole('combobox', {
      name: 'Component delivery',
    });
    fireEvent.change(selector, { target: { value: '1' } });
    fireEvent.click(screen.getByRole('button', { name: /search-unavailable/ }));
    expect(screen.getByText(/Source review\/42/)).toBeInTheDocument();
    fireEvent.change(
      screen.getByRole('combobox', { name: 'Component delivery' }),
      { target: { value: '0' } },
    );
    expect(
      screen.getByText(/No incident and business impact/),
    ).toBeInTheDocument();
    expect(screen.queryByText(/review\/42/)).not.toBeInTheDocument();
    expect(screen.getByText(/Source release\/43/)).toBeInTheDocument();
  });
  it('recognizes fresh data', async () => {
    await display({
      ...report.delivery,
      refreshed_at: new Date().toISOString(),
    });
    expect(
      await screen.findByText(/Within freshness target/),
    ).toBeInTheDocument();
  });
  it('handles empty paths', async () => {
    await display({ ...report.delivery, paths: [] });
    expect(await screen.findByText(/No delivery paths/)).toBeInTheDocument();
  });
  it('rejects paths for another component', async () => {
    await display(report.delivery, 'component:other/demo');
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });
  it('checks scope on the standalone page', async () => {
    await display({
      ...report.delivery,
      paths: [],
      entity: 'component:other/demo',
    });
    expect(await screen.findByRole('alert')).toBeInTheDocument();
  });
  it('rejects a mixed trace', () => {
    const path = report.delivery.paths[0];
    expect(
      deliverySchema.safeParse({
        ...report.delivery,
        paths: [{ ...path, steps: [...path.steps].reverse() }],
      }).success,
    ).toBe(false);
  });
});
