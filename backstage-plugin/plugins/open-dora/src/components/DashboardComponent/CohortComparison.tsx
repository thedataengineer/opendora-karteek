import {
  Box,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@material-ui/core';
import React from 'react';
import { z } from 'zod';

const count = z.number().int().nonnegative();
const nullable = z.number().nullable();
const sideSchema = z.object({
  value: nullable,
  numerator: nullable.optional(),
  denominator: nullable.optional(),
  sample: count.nullable().optional(),
  missing: z.string().nullable().optional(),
});
const changeSchema = z.object({
  id: z.string(),
  unit: z.string().nullable(),
  baseline: sideSchema,
  comparison: sideSchema,
  change: nullable,
  relative_pct: nullable,
});
const cohortSchema = z.object({
  start: z.string(),
  end: z.string(),
  sprints: count,
  selected: count,
  pending: count,
  work_mix: z.record(count),
});
const observationSchema = z
  .object({ value: z.number(), start: z.string(), end: z.string() })
  .nullable();

export const comparisonSchema = z.object({
  version: z.literal(1),
  team: z.string(),
  component: z.string(),
  cutoff: z.string(),
  follow_up_days: z.number().int().positive(),
  comparable: z.boolean(),
  reasons: z.array(z.string()),
  cohorts: z.object({ baseline: cohortSchema, comparison: cohortSchema }),
  measures: z.array(changeSchema.extend({ label: z.string() })),
  operations: z.array(changeSchema),
  outcomes: z.array(
    z.object({
      id: z.string(),
      unit: z.string(),
      direction: z.enum(['increase', 'decrease']),
      source: z.string().nullable(),
      baseline: observationSchema,
      comparison: observationSchema,
      change: nullable,
      assessment: z.enum(['improved', 'worsened', 'unchanged', 'unknown']),
    }),
  ),
});

type Side = z.infer<typeof sideSchema>;

const describe = (side: Side) => {
  if (side.value === null)
    return side.missing ? `Unknown, ${side.missing}` : 'Unknown';
  let basis = '';
  if (typeof side.numerator === 'number')
    basis = ` (${side.numerator}/${side.denominator})`;
  else if (typeof side.sample === 'number') basis = ` (n = ${side.sample})`;
  return `${side.value}${basis}${side.missing ? `, ${side.missing}` : ''}`;
};

const unitSuffix: Record<string, string> = {
  percent: ' (%)',
  hours: ' (hours)',
};

const plural = (value: number, noun: string) =>
  `${value} ${noun}${value === 1 ? '' : 's'}`;

const signed = (value: number) => `${value > 0 ? '+' : ''}${value}`;

const describeChange = (
  change: number | null,
  unit: string | null,
  relative: number | null = null,
) => {
  if (change === null) return '—';
  const points = unit === 'percent' ? ' points' : '';
  return `${signed(change)}${points}${
    relative === null ? '' : ` (${signed(relative)}%)`
  }`;
};

const ComparisonTable = ({
  title,
  rows,
}: {
  title: string;
  rows: string[][];
}) => (
  <TableContainer>
    <Table size="small" aria-label={title}>
      <TableHead>
        <TableRow>
          {[title, 'Baseline', 'Comparison', 'Change'].map(heading => (
            <TableCell key={heading}>{heading}</TableCell>
          ))}
        </TableRow>
      </TableHead>
      <TableBody>
        {rows.map(([name, ...cells]) => (
          <TableRow key={name}>
            <TableCell component="th" scope="row">
              {name}
            </TableCell>
            {cells.map((cell, i) => (
              <TableCell key={i}>{cell}</TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  </TableContainer>
);

export const CohortComparison = ({
  data,
}: {
  data: z.infer<typeof comparisonSchema>;
}) => {
  const { baseline, comparison } = data.cohorts;
  return (
    <Box mt={2} pt={2} borderTop={1} borderColor="divider">
      <Typography variant="h6">Cohort comparison · {data.team}</Typography>
      <Typography variant="body2">
        {[baseline, comparison]
          .map(
            cohort =>
              `${cohort.start.slice(0, 10)} – ${cohort.end.slice(
                0,
                10,
              )}, ${plural(cohort.sprints, 'sprint')}, ${plural(
                cohort.selected,
                'request',
              )}`,
          )
          .join(' compared with ')}
        {` · ${data.follow_up_days}-day follow-up, evidence to ${data.cutoff}`}
      </Typography>
      {!data.comparable && (
        <Box role="note" aria-label="Comparison limits" mt={1}>
          <Typography variant="body2" color="error">
            Not comparable. {data.reasons.join(' ')}
          </Typography>
        </Box>
      )}
      <ComparisonTable
        title="Request measures"
        rows={data.measures.map(row => [
          `${row.label}${unitSuffix[row.unit ?? ''] ?? ''}`,
          describe(row.baseline),
          describe(row.comparison),
          describeChange(row.change, row.unit, row.relative_pct),
        ])}
      />
      <ComparisonTable
        title="DORA indicators for the period"
        rows={data.operations.map(row => [
          row.unit ? `${row.id} (${row.unit})` : row.id,
          describe(row.baseline),
          describe(row.comparison),
          describeChange(row.change, row.unit, row.relative_pct),
        ])}
      />
      {data.outcomes.length > 0 ? (
        <ComparisonTable
          title="Business outcomes"
          rows={data.outcomes.map(row => [
            `${row.id} (${row.unit})`,
            row.baseline ? String(row.baseline.value) : 'Unknown',
            row.comparison ? String(row.comparison.value) : 'Unknown',
            `${describeChange(row.change, row.unit)} · ${row.assessment}`,
          ])}
        />
      ) : (
        <Typography variant="body2">
          No business outcome was supplied, so customer impact is unknown.
        </Typography>
      )}
      <Typography variant="caption">
        DORA indicators cover every release in the period, not only these
        requests. Changes over the same period do not show cause.
      </Typography>
    </Box>
  );
};
