# P1 · Run a one-component Semantic Engineering pilot

As the pilot owner, I need a reproducible demonstration from a selected request through review, implementation, release and observed outcome, with a clear account of what remains unverified.

Use one authorized repository with its canonical Backstage component, GitHub slug, DevLake project and SKG service alias. Identify the reporting cutoff, follow-up window, source refresh target and accountable reviewers. Run the synthetic rehearsal first. Keep all real inputs and outputs outside the checkout.

## Runbook

1. Inventory F1–F6 capabilities against the checked-out revision. Record gaps before the run. Use the sample sprint and delivery feed to test the two projections independently. They have no established request-to-release mapping. Create a separate explicitly synthetic mapping to exercise F1.
2. Rehearse from the repository root.

```sh
python3 -B semantic/spec_sprint.py --json semantic/spec_sprint.example.json
python3 -B semantic/skg.py context --component github:example/demo --feed semantic/delivery.example.json --snapshot semantic/spec_sprint.example.json
python3 -B semantic/skg.py query --component devlake:demo-platform --feed semantic/delivery.example.json --ecl delivery_impact --version 1 --anchor outcome:find-products --as-of 2026-06-12T09:11:00Z --samples 100 --require-fresh
```

3. For the real run, use approved read-only exports or the configured read-only connector. Collect a sprint snapshot, review registry, trace mapping, deployment events and optional outcome observations. Check aliases, timestamps, duplicates and permissions. If a source is unavailable, complete the rehearsal and list the exact missing input. Never substitute demo data for real observations.
4. Verify one accepted request against its source records by hand. Trace Functional → Design → Architecture → Code → deployment. Compare a returned request and an unlinked request when available. Replay the archive at a fixed cutoff and reconcile every difference.
5. Generate the report in a fresh private directory using the existing freshness gate. Inspect the component in a local Backstage instance and verify another component cannot see it. Exercise a stale feed and a changed approval in isolated test copies. Preserve the last good report. Do not deploy or publish.
6. Produce a private pilot memo with revision, source inventory, cutoff, test outcomes, actual counts, manual reconciliation, trace gaps, reviewer actions and a proceed, revise or blocked recommendation. Provide a sanitized reproduction guide suitable for the repository.

## Acceptance

- [ ] Each reported claim is marked observed, derived, synthetic or unavailable. A real pilot requires at least one independently reconciled request-to-production path. No data is fabricated to complete it.
- [ ] The reviewer can reproduce the results at the same cutoff. Stale inputs, mismatched evidence and cross-component links cannot produce a trusted report.
- [ ] Compare productivity only when two comparable cohorts exist. A single cohort establishes a baseline. List the next measurement date and remaining evidence gaps.

## Working agreement for Claude Code

Work in the personal OpenDORA fork. Read AGENTS.md, semantic/README.md, semantic/sprints/README.md and semantic/SKG.md. Inspect current implementations and tests before proposing a change. Preserve existing behavior outside this story. Use an isolated branch, synthetic fixtures and backward-compatible report changes. Keep private inputs, graph exports and credentials outside Git.

Before editing, run `python3 -B semantic/graph.py impact spec_sprint` and repeat for each affected metric or path. Review shared dependencies. Maintain semantic/metrics.json where mappings change. Run the following checks plus the affected application tests. For Backstage changes run the plugin coverage suite, TypeScript, lint, Prettier and build from backstage-plugin.

```sh
python3 -B semantic/graph.py check
python3 -B -m unittest discover -s semantic -v
```

Start with a short gap analysis and proceed through verification. Add a failing regression test for changed behavior, implement the smallest complete change and document how to reproduce it. Keep changes in focused local micro-commits. Do not push, open a PR or publish artifacts. Return the commit IDs, changed files, checks run, evidence for each acceptance criterion, skipped checks and remaining risks.
