import { Box, Button, TextField, Typography } from '@material-ui/core';
import React, { useState } from 'react';
import { z } from 'zod';

const nodeOrder = [
  'Outcome',
  'Specification',
  'Page',
  'Service',
  'Module',
  'Deployment',
  'Incident',
  'BusinessImpact',
];
const relations = [
  'SPECIFIED_BY',
  'DESIGNED_AS',
  'SERVED_BY',
  'IMPLEMENTED_BY',
  'SHIPPED_IN',
  'LINKED_INCIDENT',
  'HAS_IMPACT',
];
const instant = z.string().refine(value => Number.isFinite(Date.parse(value)));
const pathSchema = z.object({
  trace: z.string().min(1),
  view: z.enum(['delivery_release', 'delivery_impact']),
  version: z.literal(1),
  owner: z.string().min(1),
  fresh_minutes: z.number().int().positive(),
  nodes: z.array(z.object({ type: z.string(), id: z.string().min(1) })),
  steps: z.array(
    z.object({
      relation: z.string(),
      citation: z.string().min(1),
      confidence: z.number().min(0).max(1),
      known_at: instant,
      valid_from: instant.optional(),
    }),
  ),
});

export const deliverySchema = z
  .object({
    entity: z.string(),
    as_of: instant.optional(),
    refreshed_at: instant,
    paths: z.array(pathSchema).max(500),
  })
  .refine(data =>
    data.paths.every(
      path =>
        path.nodes.length === (path.view === 'delivery_impact' ? 8 : 6) &&
        path.nodes[3].id === data.entity &&
        path.nodes.every((node, i) => node.type === nodeOrder[i]) &&
        path.steps.length === path.nodes.length - 1 &&
        path.steps.every(
          (step, i) =>
            step.relation === relations[i] &&
            Date.parse(step.known_at) <= Date.parse(data.refreshed_at),
        ),
    ),
  );

const PathExplanation = ({
  path,
  asOf,
}: {
  path: z.infer<typeof pathSchema>;
  asOf: string;
}) => {
  const consequence = path.view === 'delivery_impact';
  const last = path.steps[path.steps.length - 1];
  return (
    <Box mt={1} role="note" aria-label="Path explanation">
      <Typography variant="body2">
        As of {asOf}, {path.nodes[0].id} reached {path.nodes[5].id}
        {consequence
          ? ` and is linked to ${path.nodes[6].id} and ${path.nodes[7].id}.`
          : '. No consequence was recorded by then, which does not show the release was incident-free.'}
        {last.valid_from &&
          ` The last link took effect at ${last.valid_from} and was known at ${last.known_at}.`}
      </Typography>
    </Box>
  );
};

const EvidencePath = ({ path }: { path: z.infer<typeof pathSchema> }) => {
  const [selection, select] = useState(0);
  const edge = path.steps[selection];
  return (
    <>
      <Box
        display="flex"
        flexWrap="wrap"
        alignItems="center"
        mt={1}
        mb={1}
        role="group"
        aria-label="Delivery path"
      >
        {path.nodes.map((node, i) => (
          <React.Fragment key={node.type}>
            {i > 0 && (
              <Box mx={0.5} aria-hidden="true">
                →
              </Box>
            )}
            <Box my={0.5}>
              <Button
                size="small"
                color="primary"
                style={{
                  textTransform: 'none',
                  maxWidth: 210,
                  overflowWrap: 'anywhere',
                }}
                variant={
                  selection === i || selection + 1 === i
                    ? 'contained'
                    : 'outlined'
                }
                onClick={() => select(Math.max(i - 1, 0))}
              >
                <span>
                  {node.type}
                  <br />
                  <strong>{node.id}</strong>
                </span>
              </Button>
            </Box>
          </React.Fragment>
        ))}
      </Box>
      <Box aria-live="polite" borderLeft={3} borderColor="primary.main" pl={2}>
        <Typography variant="subtitle2">
          {path.nodes[selection].id} → {edge.relation} →{' '}
          {path.nodes[selection + 1].id}
        </Typography>
        <Typography variant="body2">
          Source {edge.citation} ·{' '}
          {edge.valid_from && `Effective ${edge.valid_from} · `}
          Known {edge.known_at} · Confidence {Math.round(edge.confidence * 100)}
          %
        </Typography>
      </Box>
      {path.view === 'delivery_release' && (
        <Typography variant="caption">
          No incident and business impact path is recorded for this release.
        </Typography>
      )}
    </>
  );
};

export const DeliveryExplorer = ({
  delivery,
}: {
  delivery: z.infer<typeof deliverySchema>;
}) => {
  const [index, setIndex] = useState(0);
  const path = delivery.paths[index];
  if (!path)
    return (
      <Typography>No delivery paths available for this component.</Typography>
    );
  const age = Date.now() - Date.parse(delivery.refreshed_at);
  const stale = age < 0 || age > path.fresh_minutes * 60000;
  return (
    <Box mt={2} pt={2} borderTop={1} borderColor="divider">
      <Typography variant="h6" gutterBottom>
        Business impact explorer
      </Typography>
      <TextField
        select
        SelectProps={{ native: true }}
        label="Component delivery"
        id="open-dora-delivery"
        fullWidth
        variant="outlined"
        size="small"
        value={index}
        onChange={event => setIndex(Number(event.target.value))}
      >
        {delivery.paths.map((item, i) => (
          <option key={i} value={i}>
            {item.trace} · {item.nodes[0].id} →{' '}
            {item.nodes[item.nodes.length - 1].id}
          </option>
        ))}
      </TextField>
      <Box mt={1}>
        <Typography variant="body2">
          {path.view} v{path.version} · {path.owner} · Refreshed{' '}
          {delivery.refreshed_at}
        </Typography>
        <Typography variant="body2" color={stale ? 'error' : 'textSecondary'}>
          {stale ? 'Outside freshness target' : 'Within freshness target'} ·{' '}
          {path.fresh_minutes} min
        </Typography>
      </Box>
      {delivery.as_of && <PathExplanation path={path} asOf={delivery.as_of} />}
      <EvidencePath key={index} path={path} />
    </Box>
  );
};
