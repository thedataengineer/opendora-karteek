import { InfoCard, Progress } from '@backstage/core-components';
import { configApiRef, fetchApiRef, useApi } from '@backstage/core-plugin-api';
import { Box, Button, Grid, TextField, Typography } from '@material-ui/core';
import React, { useState } from 'react';
import { useAsyncRetry } from 'react-use';
import { z } from 'zod';
import { CohortComparison, comparisonSchema } from './CohortComparison';
import { DeliveryExplorer, deliverySchema } from './DeliveryExplorer';
import { DeliveryFollowUp, followUpSchema } from './DeliveryFollowUp';
import {
  LifecyclePhases,
  ReviewActions,
  actionSchema,
  phaseSchema,
} from './ReviewGuidance';

const count = z.number().int().nonnegative();
const percent = z.number().min(0).max(100).nullable();
const reportSchema = z.object({
  version: z.literal(1),
  delivery: deliverySchema.optional(),
  comparison: comparisonSchema.optional(),
  project: z.string(),
  sprints: z.array(
    z.object({
      sprint: z.string(),
      context: z.object({
        anchor: z.string(),
        view: z.literal('failed_checks'),
        version: z.literal(1),
        recorded_at: z.string().nullable(),
        citations: z.array(z.string()),
      }),
      start: z.string(),
      end: z.string(),
      accepted_per_40h: z.number().nonnegative().nullable(),
      accepted: count,
      pending: count,
      person_hours: z.number().positive().nullable(),
      rework_pct: percent,
      ready: count,
      selected: count,
      returned: count,
      follow_up: followUpSchema.optional(),
      alignment: z
        .array(
          z.object({
            name: z.string(),
            actions: z.array(actionSchema).default([]),
            phases: z.array(phaseSchema).optional(),
            verified_decisions: count.optional(),
            score: percent,
            applicable: count,
            counts: z.object({
              pass: count,
              fail: count,
              missing: count,
              na: count,
            }),
            checks: z.array(
              z.object({
                id: z.string(),
                description: z.string(),
                status: z.enum(['pass', 'fail', 'missing', 'na']),
              }),
            ),
          }),
        )
        .length(3),
    }),
  ),
});

const statusLabel = {
  pass: 'Passed',
  fail: 'Failed',
  missing: 'Missing or unverified evidence',
  na: 'Excluded',
};

const SprintResults = ({
  sprints,
}: Pick<z.infer<typeof reportSchema>, 'sprints'>) => {
  const [index, setIndex] = useState(0);
  const row = sprints[index];
  if (!row) return <Typography>No Spec Sprints recorded.</Typography>;

  return (
    <>
      <Box display="flex" flexWrap="wrap" alignItems="center" mb={2}>
        <TextField
          select
          id="open-dora-spec-sprint"
          SelectProps={{ native: true }}
          label="Spec Sprint"
          value={index}
          onChange={event => setIndex(Number(event.target.value))}
          variant="outlined"
          size="small"
        >
          {sprints.map((sprint, i) => (
            <option key={sprint.sprint} value={i}>
              {sprint.sprint} · {sprint.start.slice(0, 10)} –{' '}
              {sprint.end.slice(0, 10)}
            </option>
          ))}
        </TextField>
        <Box ml={2}>
          <Typography variant="h6">
            {row.accepted_per_40h ?? '—'} accepted specs per 40 person-hours
          </Typography>
          <Typography variant="body2">
            {row.ready}/{row.selected} ready · {row.accepted} accepted ·{' '}
            {row.returned} returned · {row.pending} pending ·{' '}
            {row.person_hours ?? '—'} person-hours ·{' '}
            {row.rework_pct === null ? '—' : `${row.rework_pct}%`} rework
          </Typography>
          {row.accepted_per_40h === null && (
            <Typography variant="caption">
              Productivity requires a component reference, team hours and a
              decision on every handoff.
            </Typography>
          )}
        </Box>
      </Box>
      <Typography variant="body2">
        {row.context.anchor} ·{' '}
        {row.context.recorded_at ?? 'Snapshot time unrecorded'}
      </Typography>
      {row.follow_up && <DeliveryFollowUp data={row.follow_up} />}
      <Grid container spacing={2} key={row.sprint}>
        {row.alignment.map(group => (
          <Grid item xs={12} md={4} key={group.name}>
            <Box border={1} borderColor="divider" borderRadius={6} p={2}>
              <Typography variant="subtitle2">{group.name}</Typography>
              <Typography variant="h5">
                {group.score === null ? 'N/A' : `${group.score}%`} ·{' '}
                {group.counts.pass}/{group.applicable} passed
              </Typography>
              <Typography
                variant="body2"
                color={group.counts.fail ? 'error' : 'textSecondary'}
              >
                {group.counts.fail} failed · {group.counts.missing} missing ·{' '}
                {group.counts.na} excluded
              </Typography>
              {group.verified_decisions !== undefined && (
                <Typography variant="body2" color="textSecondary">
                  {group.verified_decisions}/{group.checks.length} decisions
                  independently verified
                </Typography>
              )}
              {group.name.startsWith('AI-DLC') ? (
                <LifecyclePhases
                  phases={group.phases}
                  actions={group.actions}
                />
              ) : (
                group.actions.length > 0 && (
                  <details>
                    <summary style={{ cursor: 'pointer' }}>
                      Review actions ({group.actions.length})
                    </summary>
                    <ReviewActions actions={group.actions} />
                  </details>
                )
              )}
              <details>
                <summary style={{ cursor: 'pointer' }}>Review checks</summary>
                {group.checks.map(check => (
                  <Box key={check.id} mt={1}>
                    <Typography
                      variant="body2"
                      color={check.status === 'fail' ? 'error' : 'textPrimary'}
                    >
                      <strong>
                        {check.id} · {statusLabel[check.status]}
                      </strong>{' '}
                      {check.description}
                    </Typography>
                  </Box>
                ))}
              </details>
            </Box>
          </Grid>
        ))}
      </Grid>
      {row.context.citations.length > 0 && (
        <details>
          <summary style={{ cursor: 'pointer' }}>
            Failed check sources · {row.context.view} v{row.context.version}
          </summary>
          {row.context.citations.map(citation => (
            <Typography key={citation} variant="body2">
              {row.context.anchor} → {row.sprint} → {citation}
            </Typography>
          ))}
        </details>
      )}
      <Typography variant="caption">
        Only independently verified passes and exclusions earn credit. Missing
        or unverified evidence counts against the score.
      </Typography>
    </>
  );
};

const ProjectReport = ({
  base,
  project,
  entityRef,
}: {
  base: string;
  entityRef?: string;
  project: string;
}) => {
  const api = useApi(fetchApiRef);
  const { value, loading, error, retry } = useAsyncRetry(async () => {
    if (!/^[a-zA-Z0-9][a-zA-Z0-9._-]*$/.test(project))
      throw new Error('Invalid project');
    const result = await api.fetch(
      `${base.replace(/\/$/, '')}/${project}.json`,
    );
    if (!result.ok) throw new Error('Report unavailable');
    const report = reportSchema.parse(await result.json());
    const delivery = report.delivery;
    if (
      delivery &&
      ((entityRef && delivery.entity !== entityRef) ||
        report.sprints.some(row => row.context.anchor !== delivery.entity))
    )
      throw new Error('Unexpected delivery scope');
    const compared = report.comparison?.component;
    if (compared && report.sprints.some(row => row.context.anchor !== compared))
      throw new Error('Unexpected comparison scope');
    if (report.project !== project) throw new Error('Unexpected project');
    if (
      entityRef &&
      report.sprints.some(row => row.context.anchor !== entityRef)
    )
      throw new Error('Unexpected entity');
    return report;
  }, [api, base, project, entityRef]);

  return (
    <Box mb={2}>
      <InfoCard title={`Semantic Engineering · ${project}`}>
        {loading && <Progress />}
        {error && (
          <Box role="alert">
            Unable to load this project’s semantic report.{' '}
            <Button onClick={retry}>Retry</Button>
          </Box>
        )}
        {value && <SprintResults sprints={value.sprints} />}
        {value?.comparison && <CohortComparison data={value.comparison} />}
        {value?.delivery && <DeliveryExplorer delivery={value.delivery} />}
      </InfoCard>
    </Box>
  );
};

export const SemanticReport = ({
  project,
  entityRef,
}: {
  project?: string;
  entityRef?: string;
}) => {
  const config = useApi(configApiRef);
  const base = config.getOptionalString('open-dora.semanticReportsUrl');
  const selected =
    project ?? config.getOptionalString('open-dora.semanticProject');
  if (!base || !selected) return null;
  return (
    <ProjectReport
      key={JSON.stringify([base, selected, entityRef])}
      entityRef={entityRef}
      base={base}
      project={selected}
    />
  );
};
