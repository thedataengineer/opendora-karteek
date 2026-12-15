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
4. A missing canonical component reference, missing effort or any pending handoff leaves the productivity rate blank.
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

## Follow accepted requests into production

A sprint and a release on the same component do not show that a particular
request shipped. Supply a private, reviewed mapping with `--releases`. The
[synthetic mapping](../follow_up.example.json) and [its sprint](../follow_up.sprint.example.json)
show every field.

```sh
python3 semantic/spec_sprint.py semantic/follow_up.sprint.example.json \
  --releases semantic/follow_up.example.json --as-of 2026-07-20T00:00:00Z
```

Each link joins one sprint attempt and request to a spec ID and a release
trace. It carries a tracker citation, an observation time and the deployment's
environment, status, finish time and source. Only `production` with `success`
qualifies. The [delivery feed](../delivery.example.json) records neither
environment nor result, so it cannot replace this evidence. When both are
given to `skg.py publish`, a shared trace must agree on spec and deployment.

| Result | Rule |
| --- | --- |
| Confirmed | First qualifying deployment from acceptance through the end of the window, both inclusive |
| Missed | No such deployment, and an `observations` entry shows the record was complete through the window end. `late` counts misses that shipped afterwards |
| Unknown | No such deployment and no complete observation, even if a late release is known |
| Immature | The window has not ended by the cutoff. Excluded from eligible requests |

**Confirmed share = confirmed ÷ (confirmed + missed + unknown).** It is a lower
bound while anything is unknown, and blank with no eligible requests. The
median covers confirmed requests only. The window defaults to 14 days, set it
with `--follow-up-days`. Facts learned after the cutoff are ignored, a return
cancels the attempt, and conflicting traces stop the report. Reports publish
the counts and never the mapping.

## Compare two cohorts

Use `compare.py` to set a baseline period against a later one for the same team
and component. The [synthetic example](../comparison.example/comparison.json)
shows productivity rising from 2 to 2.4 while rework rises from 10% to 25%.

```sh
E=semantic/comparison.example
python3 semantic/compare.py $E/comparison.json $E/ss-31.json $E/ss-32.json \
  $E/ss-33.json --releases $E/releases.json
```

- **Cohorts.** Give each a period, its sprints and its work mix. The periods
  cannot overlap. Every supplied sprint inside a period must be listed, and the
  work mix must count every selected request. A request accepted twice stops
  the comparison.
- **Pooling.** Rates divide totals: accepted requests by hours, rework by hours
  and returns by handoffs. Elapsed time is the median of all confirmed
  requests. Sprint medians and percentages are never averaged.
- **Gaps.** A pending decision or missing hours blanks the affected rate and its
  change. A delivery share with unknown requests is a lower bound, so its
  change is withheld. So is the alignment change of a cohort with no verified
  decisions, because a first review is not an improvement. Shares change in percentage points. A zero baseline has
  no relative change.
- **Comparability.** The report flags pending decisions, an incomplete follow-up
  window and work mix shares that differ by more than 20 percentage points.
  That tolerance is a local default. The values stay visible with the reasons.
- **DORA indicators.** Optional `operations` values describe the whole period.
  Copy them from the dashboard with a sample count and source. They are not
  tied to the cohort's requests.
- **Business outcomes.** The business owner supplies an ID, unit, direction,
  evidence reference and one observation per cohort. Without evidence the
  outcome is unknown. Incident descriptions from the delivery feed are not
  business KPIs and are not used here.

The report contains no composite score, individual ranking, savings estimate or
causal claim. Add `--backstage-dir` to publish it with the sprint report, or
pass `--comparison` to `skg.py publish` to include delivery paths as well.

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

## Measure secure coding and AI-DLC alignment

Use one review per check for the project and sprint. Scope the evidence to
the work being assessed. A score describes recorded review outcomes, not
a vulnerability scan or a certification. The [check catalog](../checks.json)
uses three independent groups.

- [OWASP Top 10 for web applications, 2025](https://top10.owasp.org/) has
  one local review prompt per category.
- [MITRE ATLAS](https://atlas.mitre.org/) covers five selected mitigations
  for AI access, query limits, guardrails and tool permissions. The IDs
  follow [MITRE's ATLAS data](https://github.com/mitre-atlas/atlas-data).
- [AWS AI-DLC](https://aws.amazon.com/blogs/devops/building-with-ai-dlc-using-amazon-q-developer/)
  informs six local checks across inception, construction and operations.

Add a `reviews` object to the sprint snapshot. Use `pass`, `fail` or `na`.
Every entry requires a reviewer and an evidence reference. Exclusions also
require a reason. Leave unreviewed checks out. Only independently registered passes and exclusions earn credit.
Failures stay visible even if the independent record is absent.

```json
{
  "reviews": {
    "A03": {"status": "fail", "reviewer": "appsec", "evidence": "build-42/dependency-review"},
    "INC-1": {"status": "pass", "reviewer": "product", "evidence": "decision-22"}
  }
}
```

**Alignment = 100 × passed / (catalog checks − justified exclusions).**
Missing and unverified checks stay in the denominator. If every check is excluded the
score is undefined. A completely unreviewed group scores zero with all
checks marked missing. Inspect individual failures regardless of the score.
Scores have no effect on the productivity numerator and do not block merges.

### Lifecycle phases

The report splits the six AI-DLC checks into inception (`INC-1`, `INC-2`),
construction (`CON-1`, `CON-2`) and operations (`OPS-1`, `OPS-2`). Each phase
uses the alignment rule above on its own checks, and the overall score uses
all applicable checks rather than an average of phases. For example, pass and
pass, pass and fail, then missing and excluded give 100%, 50% and 0%, with 3/5
or 60% overall. A phase with every check excluded has no score.

[review_guidance.json](../review_guidance.json) holds the phases and, for each
check, the reviewer role and the evidence that would settle it. It is versioned
and must cover the check catalog exactly. The phase view is advisory.

Set `entity_ref` to the canonical Backstage component reference and
`recorded_at` to the observation time for [SKG queries](../SKG.md).

### Work through a review

The report lists open actions per framework, failures first, then missing or
unverified checks. Each names the reviewer role, the evidence that would settle
the check, its scope and the only condition that justifies an exclusion. Two
examples from [review_guidance.json](../review_guidance.json):

- **A03, dependencies.** The application security reviewer needs the lockfile
  diff, the source of each new package and a decision on every open finding.
- **AML.M0028, agent permissions.** The AI security reviewer needs the tool
  allowlist per agent role and a test that an unlisted call is refused.

**Verified decisions** counts checks whose pass, failure or exclusion has an
independent record. It shows how much was reviewed. Alignment shows how much
passed. Six verified passes, one verified failure, two missing checks and one
verified exclusion give 8/10 verified decisions and 6/9 or 66.7% alignment.

A scanner result is an input to a review. It earns no credit until an
independent reviewer registers a decision on it. A project without AI features
still needs a reviewer to confirm the five ATLAS exclusions. Until then they
count as missing. Once all five are confirmed the group has no score. These are
local review prompts and do not establish certification.

### Trusted evidence

Use `--trusted-evidence /path/to/registry` with the sprint or SKG command.
The operator supplies this directory from a trusted review system, outside
the checkout and read-only to the reporting job. Never use an untrusted PR
to select or populate it. Without the option, claimed passes and exclusions
count as missing. The sample and unprivileged CI intentionally receive
zero verified credit.

After verifying the reviewer, scope and evidence, the independent publisher
stores the nonempty artifact under its lowercase SHA-256 digest. The publisher
also stores a JSON object named `<sha256 of exact snapshot bytes>.json`,
mapping approved check IDs to their respective artifact digests. The snapshot
digest binds the decision to the project, sprint, reviewer, status, evidence
reference and exclusion reason. Any edit needs a new approval. Missing or
tampered artifacts referenced by an existing record stop publication.
The registry is the trust boundary. The exporter checks byte integrity and
approval binding. It does not judge the content of test reports.

Use exactly one project name per canonical component and one component per
project across a report run. Request IDs and sprint IDs are compared without
case distinctions. Include all relevant snapshots in one run for cross-sprint
deduplication. Future observations and events are rejected. For an undated
snapshot the current reporting time is the latest permitted event time.
