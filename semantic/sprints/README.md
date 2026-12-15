# Measure a Spec Sprint

The [Spec Sprint methodology](https://semantic-engineering.ai/sdlc/process/spec-sprint/)
describes a Product Owner–led workshop that prepares changes for implementation.
OpenDORA measures each selected cohort separately from the four DORA metrics.
These measures are local definitions. They have no performance thresholds.

## Measure team productivity

**Accepted specs per 40 person-hours = 40 × accepted requests ÷ total team person-hours.**

Count one request when the implementation team confirms it can proceed
without further specification work. A return removes that credit. Forty
hours is a reporting unit, not a quota or an assumed work week.

In the example, three requests entered the workshop. Two reached implementation,
one was accepted and one came back. The team spent 20 person-hours, including
four hours of rework. That gives **2 accepted specs per 40 person-hours**,
a **20% rework share** and a **50% return rate**. The median 16 hours to
handoff measures elapsed time and does not enter the productivity calculation.

### Record effort and outcomes

1. At sprint close, set `person_hours` to the sum of actual human hours spent
   preparing, analyzing, drafting, reviewing and revising specs. Include time
   spent on unfinished and returned requests. Four people in a two-hour
   workshop contribute eight hours. Exclude unattended agent time, waiting
   and implementation work. Record each hour once in the sprint it occurred.
2. Optionally set `rework_hours` to the portion of those hours spent correcting
   previously handed-off specs. Do not add it again. Omit it when unknown.
3. Set the item’s `accepted` timestamp when implementation explicitly accepts
   the handoff. A handoff without `accepted` or `returned` is pending. An
   acceptance may come after sprint close. A later return cancels acceptance.
   Record a subsequent attempt in a new sprint under the same project and
   request ID. The report rejects duplicate accepted IDs within a project
   across the supplied snapshots.
4. Missing effort or any pending handoff leaves the productivity rate blank.
   Recorded positive effort with no handoffs, or with every handoff returned,
   produces zero. Older snapshots still report the measures their data supports.

### Decide whether productivity improved

Compare the same team's completed sprints with similar request size, work mix
and time for feedback. Keep a stable request ID when a spec is split into
implementation tickets. For several sprints, divide **total accepted requests**
by **total person-hours** and multiply by 40. Averaging sprint rates gives
small workshops too much weight. Wait for pending decisions before comparing
periods. Investigate rising return rates or rework alongside any increase.
This measures specification output per human hour. It cannot establish
individual performance, shipped customer value or savings on its own.

## Run a report

From the repository root, try the synthetic example first.

```sh
python3 semantic/spec_sprint.py semantic/spec_sprint.example.json
python3 semantic/spec_sprint.py --json semantic/spec_sprint.example.json
python3 semantic/graph.py impact spec_sprint
```

Use [the example](../spec_sprint.example.json) as a template for a tracker
export. Replace all demo data. Keep one JSON file per project and sprint
in this directory for the GitHub Actions summary, or supply one or more
private file paths to the command for local reporting. With no arguments
the command reads only this directory. The example never enters that report.
Do not commit confidential tickets, names or links to a public repository.

## Record the cohort

- Give the snapshot a stable `project`, `sprint`, `start`, `end` and an
  `items` array. IDs use letters, digits, dots, underscores and hyphens and
  begin with a letter or digit. Use ISO 8601 timestamps with UTC offsets.
- Include every selected request once, even if it never gets a draft.
  Record its `id` and `selected` timestamp. The sprint includes the start
  instant and excludes the end.
- Record the final `spec` and `impact_report` references when available.
  Under `approvals`, record the reviewer ID for each completed review.
  The Product Owner covers `functional`, the UX designer `design`, the
  architect `architecture` and the engineering representative `code`.
  Omit pending fields. The report checks presence, not the contents or
  authenticity of referenced evidence.
- Record `handoff` when the reviewed pair enters the implementation
  backlog within the sprint. A handoff requires both references and all
  approvals. If implementation sends it back, add the first `returned`
  timestamp to this original snapshot, even after sprint close. Retain
  the original evidence. A later workshop may select the same request
  in a new sprint. Count each attempt in its own cohort.

## Interpret the report

| Measure | Calculation |
| --- | --- |
| Selected | Number of distinct requests in the sprint |
| Impact coverage | Requests with an impact report divided by selected |
| Readiness | Requests with both artifacts and four approvals divided by selected |
| Handoff throughput and rate | Count handed off during the sprint and its share of selected |
| Median hours | Median elapsed hours from selection to handoff, excluding unsent work |
| Return rate | Handoffs subsequently returned divided by all handoffs in this cohort |

Ready includes handed-off work. Returns are tracked separately and may grow
as implementation proceeds. Compare cohorts with similar follow-up time.
Missing denominators and missing durations display as a dash or JSON null.
The detail list distinguishes missing evidence, ready work waiting for
handoff, and requests needing another workshop.
