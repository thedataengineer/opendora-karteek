# Semantic Engineering for OpenDORA

This repository applies [Accion Labs’ Semantic Engineering methodology](https://semantic-engineering.ai/)
to the four DORA metrics. Each metric ID connects a business definition to
the chart or charts that display it, the API calls they make, and the code
and tests behind those calls. Shared files and source tables connect metrics
to one another.

The separate [Spec Sprint process](sprints/README.md) measures how changes
reach the implementation backlog. Use `python3 semantic/graph.py impact spec_sprint`
to trace the report, snapshots and checks. The export keeps this process under
`processes` so it does not enter DORA benchmark or chart validation.

## Trace a change

Run these commands from the repository root with Python 3.9 or newer.
No packages, database or running services are needed.

```sh
python3 semantic/graph.py impact df_average
python3 semantic/graph.py impact issues
python3 semantic/graph.py impact devlake-go/api/sql_client/sql_queries/weekly_mltc.sql
python3 semantic/graph.py export > /tmp/opendora-graph.json
```

Impact accepts one or more metric IDs, chart IDs, selected DevLake table names
or exact repository-relative paths. It returns the union of the matching
metrics and lists their files by layer. For example, changing how DevLake
classifies an incident affects both change failure rate and recovery time.
An empty result means the target is unmapped. It cannot establish that a
change is safe.

## Maintain the model

[metrics.json](metrics.json) records the domain decisions. [graph.py](graph.py)
expands naming conventions into file links on each run. The JSON export
includes those links for tools and agents. Keep the generated export out of Git.

| Layer | What to review |
| --- | --- |
| Functional | Agree on the population, calculation and period. Update the definition and OpenAPI contract. |
| Design | Check chart IDs, English labels, benchmark tiles and their tests. |
| Architecture | Compare client routes, Go handler registrations, accepted parameters and response types. |
| Code | Trace service bindings to embedded SQL and verify results against representative data. |

The owners in the model identify review roles. The API handles come from
[CODEOWNERS](../.github/CODEOWNERS). Other roles are suggested responsibilities
until maintainers assign individuals. The model does not grant review access.

When adding a metric, use its benchmark ID as the key. Map each chart type to
its translation key. Set `query` to the filename stem following the period
and list the principal tables used by every time series query in `sources`.
For deployment frequency, `suffixes` maps each chart to the SQL appended to
the period query. Update the builder when introducing a new naming convention.

## Check before merging

```sh
python3 semantic/graph.py check
python3 -B -m unittest discover -s semantic -v
```

The GitHub Actions workflow runs both checks. It verifies linked files,
owner fields, dashboard identifiers and labels, OpenAPI enums, Go route
and validation lists, SQL bindings and selected table references. These
are static checks against the current source layout. Formatting or structural
refactors may require adapting the checks. Run the affected application tests
as well. SQL syntax, numeric results and the accuracy of prose definitions
require separate verification.

### Known differences

- The dashboard and mock contract expose all four benchmarks. Go currently
  accepts only `df` and `mltc`. The checker reports the two unavailable
  benchmarks and fails if Go support changes without updating the model.
- Recovery time is labeled as a mean while the period queries use a median.
  The model records this as a review note. Remove it when the team has
  reconciled the definition, labels, queries and tests.
