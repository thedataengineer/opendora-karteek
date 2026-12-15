# F1 · Follow accepted specifications into production

As a Product Owner, I want to know which accepted requests reached production within an agreed window and how long that took. Keep workshop productivity and production delivery separately visible.

Read `semantic/spec_sprint.py`, `delivery.py`, `skg.py` and their examples. Today the delivery paths belong to a component. A sprint and a release on the same component do not establish a request-level relationship.

## Implementation

1. Introduce an optional, versioned mapping between canonical component, project, sprint attempt, stable request ID, spec ID and release trace. Require a source citation and observation time. Require evidence of successful production deployment and its actual timestamp. Establish whether existing events provide that evidence before reusing them.
2. Take a UTC reporting cutoff and configurable follow-up window. Include only decisions and releases known by the cutoff. For each accepted attempt with a full window, count its first qualifying deployment from acceptance through the inclusive window end. Deduplicate releases and preserve cancelled acceptance semantics.
3. Report eligible requests, confirmed deliveries, confirmed misses where observation is complete, unknowns and immature cohorts. Report the confirmed count divided by eligible count as a lower bound when coverage is incomplete. Show median elapsed hours from acceptance to first qualifying deployment with its sample size. A zero denominator yields null.
4. Add an optional aggregate to the report and Backstage. Keep raw mappings private. Older snapshots still render. Never infer a match from a shared title, component or date.

## Acceptance

- [ ] For a 14-day window, three mature accepted requests with one delivered after 48 hours, one confirmed late and one lacking linkage show 1/3 confirmed, one unknown, one late and a median of 48 hours. A fourth request accepted yesterday is immature.
- [ ] A second deployment adds no credit. A pre-acceptance deployment, a conflicting trace, a return and a future observation cannot inflate the numerator.
- [ ] The existing sample still yields 2 accepted specs per 40 person-hours, 20% rework and 50% returns. Demonstrate the new report with a separate synthetic mapping.

## Working agreement for Claude Code

Work in the personal OpenDORA fork. Read AGENTS.md, semantic/README.md, semantic/sprints/README.md and semantic/SKG.md. Inspect current implementations and tests before proposing a change. Preserve existing behavior outside this story. Use an isolated branch, synthetic fixtures and backward-compatible report changes. Keep private inputs, graph exports and credentials outside Git.

Before editing, run `python3 -B semantic/graph.py impact spec_sprint` and repeat for each affected metric or path. Review shared dependencies. Maintain semantic/metrics.json where mappings change. Run the following checks plus the affected application tests. For Backstage changes run the plugin coverage suite, TypeScript, lint, Prettier and build from backstage-plugin.

```sh
python3 -B semantic/graph.py check
python3 -B -m unittest discover -s semantic -v
```

Start with a short gap analysis and proceed through verification. Add a failing regression test for changed behavior, implement the smallest complete change and document how to reproduce it. Keep changes in focused local micro-commits. Do not push, open a PR or publish artifacts. Return the commit IDs, changed files, checks run, evidence for each acceptance criterion, skipped checks and remaining risks.
