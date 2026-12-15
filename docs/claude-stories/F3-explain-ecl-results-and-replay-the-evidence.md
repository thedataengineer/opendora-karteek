# F3 · Explain ECL results and replay the evidence

As an incident reviewer, I want to reconstruct what was known at a particular time and identify the evidence supporting each hop.

Inspect the seven Entity Context Linkage definitions in `semantic/ecl.json`, the traversal in `ecl.py`, archive handling in `skg.py` and Backstage’s `DeliveryExplorer.tsx`. Extend an existing query where possible. Preserve current machine-readable results by default.

## Implementation

1. Add an opt-in explanation for `delivery_release` and `delivery_impact`. Include ECL ID and version, resolved component, anchor, cutoff, ordered typed edges, trace, safe citation, confidence and effective and known times. Reuse the same traversal for results and explanations.
2. Distinguish no linked release, a release without a known consequence, invalid input and stale source data. Never expose the existence or identifiers of another component’s records, or reveal a future fact in a historical explanation.
3. Compare a feed query with replay from a matching archive at a fixed cutoff. Validate versions and retain the existing hop and 500-intermediate-path protections. Keep the connector read-only.
4. Surface a concise accessible explanation in the explorer when available. Preserve prior reports. Measure local p95 with 100 samples against the catalog target, recording the graph size and excluding network and rendering.

## Acceptance

- [ ] For `outcome:find-products` in the example, the impact is effective at 08:00 UTC on June 10, 2026 and learned at 10:00. At 09:59 it is absent. At 10:00 it appears. Isolate historical visibility tests from the freshness gate.
- [ ] `outcome:compare-products` never inherits incident 42. Every returned edge belongs to the same component and trace.
- [ ] Replay reproduces ordered IDs and citations. A mismatched archive version or exceeded path cap fails explicitly. An empty answer never asserts absence of incidents.

## Working agreement for Claude Code

Work in the personal OpenDORA fork. Read AGENTS.md, semantic/README.md, semantic/sprints/README.md and semantic/SKG.md. Inspect current implementations and tests before proposing a change. Preserve existing behavior outside this story. Use an isolated branch, synthetic fixtures and backward-compatible report changes. Keep private inputs, graph exports and credentials outside Git.

Before editing, run `python3 -B semantic/graph.py impact spec_sprint` and repeat for each affected metric or path. Review shared dependencies. Maintain semantic/metrics.json where mappings change. Run the following checks plus the affected application tests. For Backstage changes run the plugin coverage suite, TypeScript, lint, Prettier and build from backstage-plugin.

```sh
python3 -B semantic/graph.py check
python3 -B -m unittest discover -s semantic -v
```

Start with a short gap analysis and proceed through verification. Add a failing regression test for changed behavior, implement the smallest complete change and document how to reproduce it. Keep changes in focused local micro-commits. Do not push, open a PR or publish artifacts. Return the commit IDs, changed files, checks run, evidence for each acceptance criterion, skipped checks and remaining risks.
