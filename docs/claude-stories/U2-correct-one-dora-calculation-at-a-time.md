# U2 · Correct one DORA calculation at a time

As an engineering lead, I want the same delivery history to produce explainable weekly, monthly and quarterly results so I can investigate changes without guessing what a chart counts.

Use `devlake-go/api/sql_client/sql_queries/`, the corresponding service and the metric documentation. Start with deployment frequency. For later runs select the first remaining unverified row. Finish one metric per run and record the others in the handoff. Inspect the fork commits for context and independently validate the intended definition with upstream documentation.

| Metric and reference | Fixture to hand-calculate | Expected behavior to verify |
| --- | --- | --- |
| Deployment frequency, `3ca4fd5` | Two unique successful production releases, a duplicate join row and a failed run | Count two. For a separate series of 3, 0, 6 deployments, the cumulative means are 3, 1.5, 3 if the contract includes empty weeks. |
| Median lead time, `1d78162` | Eligible durations of 1, 3, 8 and 20 hours | Median 5.5 hours. Remove 20 and expect 3. Verify start and end events before computing durations. |
| Change failure rate, `3a719f9` | Four eligible deployments, two incidents linked to one deployment and an unrelated incident | One failed deployment divided by four gives 0.25. Check where conversion to 25% belongs. |
| Mean recovery time, `2bf8f97` | Resolved durations of 1, 2 and 9 hours plus an open incident and an unrelated board | Mean 4 hours. Disclose when multiple repositories share a project board. |

## Implementation

1. Write down the event grain, project predicate, timestamp, timezone, eligibility and empty-period rules. Flag disagreements with existing definitions before changing behavior.
2. Reproduce the discrepancy against MariaDB using the actual embedded query. Trace duplicate joins and denominator changes. Keep the fix consistent across all three periods.
3. Exercise the same data across a period boundary, a project with no qualifying data and a second project. Verify bound parameters and the chart unit.

## Acceptance

- [ ] Show hand arithmetic, observed baseline and corrected result per period. Include a duplicate and an out-of-range record.
- [ ] Unrelated projects cannot change a scoped result. Unfiltered requests still include eligible projects.
- [ ] Preserve distinctions between no observations and a measured zero under the agreed contract. Document unresolved definition choices and avoid changing benchmark bands.

## Working agreement for Claude Code

Work as an upstream OpenDORA contributor. Read CONTRIBUTING.md and the PR template. Inspect the latest upstream main and relevant open work. Use a clean, isolated branch based on upstream main. Preserve the fork checkout. Compare the referenced fork changes selectively. Exclude Accion-specific code, private data, semantic tooling and unrelated fixes. If the issue is already resolved, demonstrate that with a test and report the result.

For Go changes, run gofmt on touched files, then `go test -count=1 ./...`, `go vet ./...` and the repository lint and build checks from devlake-go. Use only a disposable database for integration tests. Confirm the test actually ran. For plugin changes, run the checks below from backstage-plugin.

```sh
yarn workspace @devoteam-nl/open-dora-backstage-plugin test:coverage --runInBand --watchAll=false
node_modules/.bin/tsc --pretty false
yarn lint:all
yarn prettier:check
yarn workspace @devoteam-nl/open-dora-backstage-plugin build
```

Start with a short gap analysis and proceed through verification. Add a failing regression test for changed behavior, implement the smallest complete change and document how to reproduce it. Keep changes in focused local micro-commits. Do not push, open a PR or publish artifacts. Return the commit IDs, changed files, checks run, evidence for each acceptance criterion, skipped checks and remaining risks. Include a proposed PR title and body with a relevant issue link when available.
