# F2 · Audit traceability across the four ontologies

As an architect, I need to see exactly where a delivery trace loses its supporting evidence so the responsible reviewer can repair it.

Read `semantic/SKG.md`, `skg.py`, `delivery.py`, `ecl.json`, `crosswalk.example.json` and `delivery.example.json`. Use the repository’s Functional, Design, Architecture and Code type groups. Confirm actual type membership before assigning a gap.

## Implementation

1. Start from an explicit inventory of expected specifications or approved requests. Use F1 mappings when present. Without an inventory, report observed paths and mark overall coverage unknown. Counting only complete feed rows would hide missing work.
2. For each expected item, validate the typed path from outcome and specification through design page, service and implementation module. Report deployment linkage separately and keep incident and business impact optional.
3. Check direction, allowed signatures, canonical component, trace, provenance and time validity. Distinguish an invalid import from absent evidence. Keep invalid inputs out of trusted output. Assign each gap to the documented ontology owner.
4. Produce deterministic JSON and a readable summary with counts by ontology, the first missing relationship and a safe remediation hint. Count each expected item once even when it has several paths.

## Acceptance

- [ ] An inventory of four items with two complete, one missing design evidence and one entirely unlinked shows 2/4 complete. A missing denominator displays unknown.
- [ ] The two sample releases share a page, service and module. Neither can borrow the other’s deployment or incident. Test a second component with identical labels.
- [ ] An expired edge and a fact learned after the cutoff cannot complete the historical path. Show one repaired trace and the resulting change in coverage.

## Working agreement for Claude Code

Work in the personal OpenDORA fork. Read AGENTS.md, semantic/README.md, semantic/sprints/README.md and semantic/SKG.md. Inspect current implementations and tests before proposing a change. Preserve existing behavior outside this story. Use an isolated branch, synthetic fixtures and backward-compatible report changes. Keep private inputs, graph exports and credentials outside Git.

Before editing, run `python3 -B semantic/graph.py impact spec_sprint` and repeat for each affected metric or path. Review shared dependencies. Maintain semantic/metrics.json where mappings change. Run the following checks plus the affected application tests. For Backstage changes run the plugin coverage suite, TypeScript, lint, Prettier and build from backstage-plugin.

```sh
python3 -B semantic/graph.py check
python3 -B -m unittest discover -s semantic -v
```

Start with a short gap analysis and proceed through verification. Add a failing regression test for changed behavior, implement the smallest complete change and document how to reproduce it. Keep changes in focused local micro-commits. Do not push, open a PR or publish artifacts. Return the commit IDs, changed files, checks run, evidence for each acceptance criterion, skipped checks and remaining risks.
