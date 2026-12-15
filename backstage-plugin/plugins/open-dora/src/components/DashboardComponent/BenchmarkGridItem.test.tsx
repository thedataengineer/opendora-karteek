import { act } from '@testing-library/react';
import { rest } from 'msw';
import React from 'react';
import {
  delayRequest,
  renderComponentWithApis,
} from '../../../testing/component-test-utils';
import { benchmarkUrl } from '../../../testing/mswHandlers';
import '../../i18n';
import { MetricContext } from '../../services/MetricContext';
import { server } from '../../setupTests';
import { BenchmarkGridItem } from './BenchmarkGridItem';

describe('BenchmarkGridItem', () => {
  function renderBenchmarkGridItem() {
    return renderComponentWithApis(<BenchmarkGridItem type="df" />);
  }

  it('should show the benchmark returned from the server', async () => {
    const { queryByText } = await renderBenchmarkGridItem();

    expect(queryByText('On-demand', { exact: false })).not.toBeNull();
  });

  it.each(['50.0', '50.0%'])(
    'scopes the CFR benchmark to the component and renders %s once',
    async value => {
      server.use(
        rest.get(benchmarkUrl, (req, res, ctx) => {
          return res(
            ctx.json({
              key:
                req.url.searchParams.get('project') === 'app_one'
                  ? 'low'
                  : 'high',
              value,
            }),
          );
        }),
      );
      const view = await renderComponentWithApis(
        <MetricContext.Provider
          value={{ aggregation: 'weekly', project: 'app_one' }}
        >
          <BenchmarkGridItem type="cfr" />
        </MetricContext.Provider>,
      );
      expect(await view.findByText('50.0% (low)')).toBeInTheDocument();
    },
  );

  it('should show loading indicator when waiting on the benchmark to return', async () => {
    delayRequest({ key: 'week-elite', value: '3' }, benchmarkUrl);

    const { queryByText, queryByRole, findByRole } =
      await renderBenchmarkGridItem();

    expect(await findByRole('progressbar')).not.toBeNull();
    expect(queryByText('3 deployment days per week(elite)')).toBeNull();

    await act(async () => {
      jest.runAllTimers();
    });

    expect(queryByRole('progressbar')).toBeNull();
    expect(queryByText('3 deployment days per week(elite)')).not.toBeNull();
  });

  it('should show the error returned from the service', async () => {
    server.use(
      rest.get(benchmarkUrl, (_, res, ctx) => {
        return res(ctx.status(401));
      }),
    );
    const { queryByText } = await renderBenchmarkGridItem();
    expect(queryByText('Error: Unauthorized')).not.toBeNull();
  });
});
