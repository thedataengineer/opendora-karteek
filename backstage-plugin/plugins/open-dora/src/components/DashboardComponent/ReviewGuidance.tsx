import { Box, Typography } from '@material-ui/core';
import React from 'react';
import { z } from 'zod';

const count = z.number().int().nonnegative();
const tally = {
  score: z.number().min(0).max(100).nullable(),
  applicable: count,
  counts: z.object({ pass: count, fail: count, missing: count, na: count }),
};

export const actionSchema = z.object({
  id: z.string(),
  status: z.enum(['fail', 'missing']),
  role: z.string(),
  artifact: z.string(),
  scope: z.string().optional(),
  exclusion: z.string().optional(),
});

export const phaseSchema = z.object({
  name: z.string(),
  check_ids: z.array(z.string()).min(1),
  ...tally,
});

export const ReviewActions = ({
  actions,
}: {
  actions: z.infer<typeof actionSchema>[];
}) => (
  <>
    {actions.map(action => (
      <Typography
        key={action.id}
        variant="body2"
        color={action.status === 'fail' ? 'error' : 'textPrimary'}
      >
        <strong>
          {action.id} · {action.status === 'fail' ? 'Failed' : 'Needs evidence'}
        </strong>{' '}
        {action.role}: {action.artifact}
        {action.status === 'missing' &&
          action.exclusion &&
          ` Exclude only if: ${action.exclusion}`}
      </Typography>
    ))}
  </>
);

export const LifecyclePhases = ({
  phases,
  actions,
}: {
  phases?: z.infer<typeof phaseSchema>[];
  actions: z.infer<typeof actionSchema>[];
}) =>
  phases ? (
    <Box mt={1}>
      {phases.map(phase => (
        <Box key={phase.name} mb={1} role="group" aria-label={phase.name}>
          <Typography variant="subtitle2">
            {phase.name} · {phase.score === null ? 'N/A' : `${phase.score}%`} ·{' '}
            {phase.counts.pass}/{phase.applicable} passed
          </Typography>
          <Typography variant="body2" color="textSecondary">
            {phase.counts.fail} failed · {phase.counts.missing} missing or
            unverified · {phase.counts.na} excluded
          </Typography>
          <ReviewActions
            actions={actions.filter(({ id }) => phase.check_ids.includes(id))}
          />
        </Box>
      ))}
      <Typography variant="caption">
        Advisory only. Phases do not affect productivity or merges.
      </Typography>
    </Box>
  ) : (
    <Typography variant="caption">
      Phase breakdown unavailable in this report.
    </Typography>
  );
