import { useApi } from '@backstage/core-plugin-api';
import { useContext, useEffect, useState } from 'react';
import { doraDataServiceApiRef } from '../services/DoraDataService';

import { MetricContext } from '../services/MetricContext';

export const useMetricBenchmark = (type: string) => {
  const { project } = useContext(MetricContext);
  const doraDataService = useApi(doraDataServiceApiRef);
  const [benchmarkKey, setBenchmarkKey] = useState<string | undefined>();
  const [benchmarkValue, setBenchmarkValue] = useState<string | undefined>();
  const [error, setError] = useState<Error | undefined>();

  useEffect(() => {
    doraDataService.retrieveBenchmarkData({ type, project }).then(response => {
      setBenchmarkKey(response.key);
      setBenchmarkValue(response.value);
    }, setError);
  }, [doraDataService, type, project]);

  return { error: error, benchmarkKey, benchmarkValue };
};
