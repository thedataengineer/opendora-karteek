# F6 · Compare productivity with quality and business outcomes

As an engineering leader, I want to compare two comparable cohorts and see whether faster specification work coincides with more rework, delivery failures or a change in customer outcomes.

Read the measurement rules in `semantic/sprints/README.md`, the current report schema, `spec_sprint.py` and Backstage’s `SemanticReport.tsx`. Use F1 for delivery linkage. Use F4 and F5 when available. Keep unavailable dimensions explicit.

## Implementation

1. Accept a baseline and comparison period for one canonical team and component. Record cohort dates, work mix, follow-up duration and evidence cutoff. Reject overlap and duplicate accepted requests. Flag incomparable cohorts and explain why.
2. Calculate accepted specs per 40 person-hours from totals. Pool rework hours over effort and returns over handoffs. Keep pending outcomes and missing effort visible. Preserve the current blank-rate rules. Display numerators, denominators, units and absolute changes.
3. Show confirmed delivery share, elapsed time, DORA indicators and review outcomes beside productivity. Keep period-level operational data distinct from request-level links. Never average precomputed medians or percentages. Show sample counts and missing coverage.
4. Allow a business owner to supply a measured outcome with an ID, unit, observation window, direction of improvement and evidence reference. Keep incident descriptions separate from measured business KPIs. Display unknown when evidence is absent. Avoid individual rankings, composite scores, causal claims or inferred savings.

## Acceptance

- [ ] Two completed sprints with 2 acceptances in 10 hours and 3 in 90 hours yield 2 accepted specs per 40 hours. A comparison with 6 in 100 yields 2.4, up 0.4 or 20%. A zero baseline has no relative delta.
- [ ] When rework rises from 10% to 25%, show the 15 percentage point increase alongside throughput. Missing rework hours must never display as zero.
- [ ] A pending handoff suppresses the affected productivity comparison. Missing business evidence leaves the outcome unknown. A synthetic report and UI test demonstrate both cases.

## Working agreement for Claude Code

Work in the personal OpenDORA fork. Read AGENTS.md, semantic/README.md, semantic/sprints/README.md and semantic/SKG.md. Inspect current implementations and tests before proposing a change. Preserve existing behavior outside this story. Use an isolated branch, synthetic fixtures and backward-compatible report changes. Keep private inputs, graph exports and credentials outside Git.

Before editing, run `python3 -B semantic/graph.py impact spec_sprint` and repeat for each affected metric or path. Review shared dependencies. Maintain semantic/metrics.json where mappings change. Run the following checks plus the affected application tests. For Backstage changes run the plugin coverage suite, TypeScript, lint, Prettier and build from backstage-plugin.

```sh
python3 -B semantic/graph.py check
python3 -B -m unittest discover -s semantic -v
```

Start with a short gap analysis and proceed through verification. Add a failing regression test for changed behavior, implement the smallest complete change and document how to reproduce it. Keep changes in focused local micro-commits. Do not push, open a PR or publish artifacts. Return the commit IDs, changed files, checks run, evidence for each acceptance criterion, skipped checks and remaining risks.
