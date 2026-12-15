import { Box, Typography } from '@material-ui/core';
import React from 'react';
import { z } from 'zod';

const count = z.number().int().nonnegative();

export const followUpSchema = z
  .object({
    window_days: z.number().int().positive(),
    cutoff: z.string(),
    eligible: count,
    delivered: count,
    missed: count,
    late: count,
    unknown: count,
    immature: count,
    confirmed_pct: z.number().min(0).max(100).nullable(),
    lower_bound: z.boolean(),
    median_hours: z.number().nonnegative().nullable(),
    sample: count,
  })
  .refine(
    data =>
      data.eligible === data.delivered + data.missed + data.unknown &&
      data.late <= data.missed &&
      (data.eligible === 0) === (data.confirmed_pct === null),
  );

export const DeliveryFollowUp = ({
  data,
}: {
  data: z.infer<typeof followUpSchema>;
}) => (
  <Box mt={2} mb={2} role="group" aria-label="Production follow-up">
    <Typography variant="subtitle2">
      Production follow-up · {data.window_days} days after acceptance
    </Typography>
    <Typography variant="body1">
      {data.confirmed_pct === null
        ? 'No accepted request has a complete follow-up window.'
        : `${data.lower_bound ? 'At least ' : ''}${data.confirmed_pct}% · ${
            data.delivered
          }/${data.eligible} confirmed in production`}
    </Typography>
    <Typography variant="body2">
      {data.missed} missed ({data.late} delivered late) · {data.unknown} unknown
      · {data.immature} immature ·{' '}
      {data.median_hours === null
        ? 'No elapsed time'
        : `Median ${data.median_hours} hours to first deployment (n = ${data.sample})`}
    </Typography>
    <Typography variant="caption">
      Measured at {data.cutoff}. Unknown requests lack complete deployment
      evidence. This is separate from workshop productivity.
    </Typography>
  </Box>
);
