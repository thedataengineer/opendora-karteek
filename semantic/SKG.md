# OpenDORA and the enterprise knowledge graph

OpenDORA projects a slice of [Accion’s SKG](https://www.accionlabs.com/our-core/skg)
into a portable JSON graph. The model follows the [four SDLC ontologies](https://semantic-engineering.ai/sdlc/methodology/)
and the shared *Semantic knowledge graphs* briefing, slides 11–12, 19 and 27–28.
Run the commands from the repository root with Python 3.9 or newer.

| Ontology | OpenDORA example | Review responsibility |
| --- | --- | --- |
| Functional | Product Owner reviews sprint outcomes | Product Owner |
| Design | Backstage report page and chart widgets | UX designer |
| Architecture | Report generator and metric services | Architect |
| Code | Alignment module and DevLake SQL files | Engineering team |

A Backstage component reference such as `component:default/demo` identifies
a service in this projection. Use the same canonical ID in every input.
Sprint measurements, alerts and review results provide context for these
entities. The projection covers the paths below and does not reconstruct an
entire application from source.

## Ask a question

The [Entity Context Linkage catalog](ecl.json) defines seven versioned,
read-only queries. Each entry specifies an owner, temporal rule, edge sequence,
types, hop cap and proposed service targets. Changes to target definitions require review. Query timings cover in-memory
traversal and exclude database, network and rendering costs.

| ECL | Anchor | Answer |
| --- | --- | --- |
| `delivery_release` | Outcome plus component | Specification, design page, service, module and deployment |
| `delivery_impact` | Outcome plus component | The release path followed by a linked incident and business effect |
| `metric_lineage` | `opendora:metric:df` | Chart, metric service and SQL file paths |
| `spec_review` | `opendora:persona:product-owner` | Scenario, page, report service and implementation module |
| `spec_productivity` | Component reference | Sprint and accepted output per 40 person-hours |
| `failed_checks` | Component reference | Failed checks with pointers into the sprint snapshot |
| `incident_blast_radius` | Alert ID | Personas reached via services, modules and scenarios at alert time |

Try the synthetic data. The first query returns A03, the second reaches
the buyer persona. A missing path means insufficient linked data.

```sh
python3 semantic/skg.py query --ecl failed_checks --version 1 \
  --anchor component:default/demo --snapshot semantic/spec_sprint.example.json
python3 semantic/skg.py query --ecl incident_blast_radius --anchor alert:demo:42 \
  --crosswalk semantic/crosswalk.example.json --as-of 2026-06-11T00:00:00Z
python3 semantic/skg.py query --ecl metric_lineage --anchor opendora:metric:df
python3 semantic/skg.py export > /tmp/opendora-skg.json
python3 semantic/skg.py query --archive /tmp/opendora-skg.json \
  --ecl metric_lineage --anchor opendora:metric:df
```

## Exchange data

Without explicit `--snapshot` arguments the exporter reads `semantic/sprints/*.json`.
Use [the crosswalk example](crosswalk.example.json) for additional reviewed facts
from an enterprise graph. Supply one JSON array to `--crosswalk`. Each endpoint
is a pair of type and stable ID. The catalog restricts allowed relationship
signatures. Every edge records a citation, owner, confidence, valid-from and
known-at timestamps. An optional valid-to is exclusive. For AFFECTS,
valid-from is the alert's raised time. The incident query excludes relationships
learned later, even if retroactively effective. Queries stop with an error
above 500 intermediate paths. Results retain individual paths, so count
distinct persona IDs when estimating affected groups.

Set `recorded_at` to the timestamp when the complete sprint snapshot was
known, updating it for late returns. The exporter uses build time for undated
snapshots and current source mappings. Save timestamped exports in trusted storage for historical replay. An
`--archive` query preserves original knowledge times and requires matching
ontology and catalog versions. It cannot recover facts before the first export.
Keep historical snapshots outside
the active input set for replay. A confidence of 1 on generated edges denotes
an exact mapping to the supplied record. It says nothing about the quality
of an underlying review. Supply only trusted, authorized crosswalks.

The JSON export contains a node ID to type map, typed edges, the four type
groups and the ECL catalog. Resolve input identities upstream before importing
the export into an enterprise graph. The optional connector reads a Neo4j projection. Check the labels and properties
against the target deployment before enabling it. It never writes to the graph.
Keep raw crosswalks and exports within the authorized project boundary.
Use the [aggregate report](../backstage-plugin/plugins/open-dora/README.md#semantic-engineering)
for Backstage.

## Trace a delivery

The [example feed](delivery.example.json) contains two synthetic releases
that use the same page, service and module. Only change-42 has an incident.
Run this example from the repository root.

```sh
python3 semantic/skg.py context --component github:example/demo \
  --feed semantic/delivery.example.json --snapshot semantic/spec_sprint.example.json

python3 semantic/skg.py query --component devlake:demo-platform \
  --feed semantic/delivery.example.json --ecl delivery_impact --version 1 \
  --anchor outcome:find-products --as-of 2026-06-12T09:11:00Z --samples 100 --require-fresh

python3 semantic/skg.py publish --feed semantic/delivery.example.json \
  --snapshot semantic/spec_sprint.example.json --backstage-dir /tmp/opendora-delivery
```

The output directory must be empty. The context query includes the component's
sprint measurements and failed reviews. Delivery paths are component-wide,
independent of individual sprints. The GitHub slug, DevLake identifier and SKG
service ID are explicit aliases of the Backstage component, with prefixes
`github:`, `devlake:` and `skg:`. Only GitHub slugs are case insensitive.
Ambiguous aliases stop the import. Neither names nor dates establish causal
links. Each delivery path must retain the same canonical component and
change trace at every hop. Use one trace per release path.

Release edges use the deployment's citation, confidence and dates. The
incident and business effect use the linked impact record's citation and
dates. When a consequence is absent the explorer stops at deployment.
This does not establish that a release was incident-free. Identifiers and
citation labels are visible to authorized dashboard readers. Use opaque
references suitable for that audience. Never include secrets or raw incident
details. Exports retain aliases and refresh times for archive replay.

## Explain and replay an answer

Add `--explain` to a delivery query to see why it answered as it did. The
default output is unchanged.

```sh
python3 semantic/skg.py export --feed semantic/delivery.example.json \
  --snapshot semantic/spec_sprint.example.json > /tmp/opendora-delivery.json
python3 semantic/skg.py query --component component:default/demo \
  --feed semantic/delivery.example.json --ecl delivery_impact \
  --anchor outcome:find-products --as-of 2026-06-10T10:00:00Z \
  --explain --compare-archive /tmp/opendora-delivery.json --samples 100
```

| Status | Meaning |
| --- | --- |
| `linked_consequence` | A release reaches a recorded incident and business effect |
| `linked_release` | A release is linked, for the `delivery_release` query |
| `release_without_known_consequence` | A release is linked and no consequence was known by the cutoff. It may still have caused an incident |
| `no_linked_release` | Nothing is linked for this component and cutoff |

Each path lists its trace and ordered edges with source, confidence and
effective and known times. Freshness is separate from the status. Invalid
input stops the command. An anchor that is unknown, belongs to another
component or was learned later gives the same `no_linked_release` answer.

The example incident took effect at 08:00 UTC and was learned at 10:00, so it
is absent at 09:59. `--compare-archive` replays the same question from an
export and fails if any ID, citation or time differs. The traversal p95 and the
graph size go to standard error. They exclude loading, network and rendering.

## Audit expected work

A delivery feed holds only complete release paths, so counting its rows hides
missing work. List what you expected to find in an inventory and audit that.

```sh
python3 semantic/traceability.py --inventory semantic/inventory.example.json \
  --feed semantic/delivery.example.json --evidence semantic/evidence.example.json \
  --as-of 2026-06-12T09:11:00Z
```

The synthetic [inventory](inventory.example.json) has four items. Two are
complete, one lacks design evidence and one is unlinked, giving 2/4. Add
`--json` for machine-readable output.

| Ontology | First missing relationship | Reviewer |
| --- | --- | --- |
| Functional | Outcome `SPECIFIED_BY` Specification | Product Owner |
| Design | Specification `DESIGNED_AS` Page | UX designer |
| Architecture | Page `SERVED_BY` Service | Architect |
| Code | Service `IMPLEMENTED_BY` Module | Engineering representative |

Each item counts once, at its first missing relationship. Every hop must share
the component and trace and be valid and known at the cutoff. Deployment
belongs to none of the four ontologies and is reported separately. Incident
and impact links are optional.

Record partial traces in the [evidence file](evidence.example.json), one typed
hop per entry with a component and trace. An item can name a `sprint` and
`request` and take its specification from a [release mapping](follow_up.example.json)
supplied with `--releases`. Without an inventory, coverage is unknown and only
observed paths are counted. A source that fails validation is rejected whole:
the audit reports invalid input, exits with status 1 and withholds coverage.
Details of the rejection go to standard error because they can name other records.

## Read a live SKG projection

The connector uses the [Neo4j Query API](https://neo4j.com/docs/query-api/current/query/).
It was exercised with Neo4j 5.26 Community. The fixed, parameterized Cypher
query in [delivery.py](delivery.py) defines the expected read projection.
This is an OpenDORA integration contract. It requires a matching projection
or an adapter at the target enterprise deployment.

| Source | Required properties |
| --- | --- |
| Every node | Stable, typed, unique `id` |
| Service | `entity_ref`, `github`, `devlake`, `refreshed_at` |
| Deployment | `trace`, `owner`, `citation`, `confidence`, `valid_from`, `known_at` |
| Every relationship | The same `trace` as its deployment |
| HAS_IMPACT | `citation`, `valid_from`, `known_at` |

Use ISO timestamps with offsets. Map the node labels and relationships to
the two delivery patterns in [ecl.json](ecl.json). A read returns at most
500 records and 4 MiB. Excess input causes an error instead of partial
results. The CLI queries one canonical component at a time. Provide
`OPENDORA_SKG_URL` as an HTTPS origin and `OPENDORA_SKG_DATABASE` as the
database name (default `neo4j`). Supply `OPENDORA_SKG_USER` and
`OPENDORA_SKG_PASSWORD` from the publishing job's secret store using a
read-only account. Unauthenticated HTTP is limited to loopback testing.
Never expose these credentials to the plugin or pull request builds.

```sh
python3 semantic/skg.py publish --live --component component:default/demo \
  --snapshot /secure/sprint.json --trusted-evidence /secure/evidence \
  --require-fresh --backstage-dir /tmp/report-build
```

Only replace the hosted report after a successful publication. Use a trusted
job at a cadence shorter than the delivery refresh target. No background
process or external publication is enabled by default. Backstage reads the
report snapshot through its configured Fetch API.

## Monitor the view

Delivery freshness measures the age of the source refresh, independent
of how old the deployment is. The demo is intentionally historical.
`--require-fresh` blocks stale or unknown delivery data during publication.
For other queries the oldest known-at time on a returned path provides a
conservative measure of evidence age. A result without evidence has unknown
freshness. The UI shows the refresh timestamp and target when rendered.

Use `query --samples 100` for the nearest-rank p95 of repeated local traversals.
Compare the measured time with the catalog target in `governance`. This is a
diagnostic sample, not a production service-level measurement.
