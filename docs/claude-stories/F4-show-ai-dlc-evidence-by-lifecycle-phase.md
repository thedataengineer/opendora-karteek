# F4 · Show AI-DLC evidence by lifecycle phase

As a delivery lead, I want to see which lifecycle decisions have independent evidence and which are awaiting review before I decide whether a release is ready.

Inspect `semantic/checks.json`, `alignment.py`, `evidence.py`, `spec_sprint.py` and `SemanticReport.tsx`. Existing AI-DLC checks are local practices. Build on the existing scorer and trusted registry.

## Implementation

1. Group INC-1 and INC-2 under inception, CON-1 and CON-2 under construction, and OPS-1 and OPS-2 under operations. Validate complete, unique catalog membership. Reuse existing check outcomes.
2. For each phase show verified passes, recorded failures, missing or unverified decisions, verified exclusions, applicable count and alignment. Show what evidence the reviewer needs next. Preserve the overall score from applicable checks across phases.
3. Bind approvals to the exact snapshot digest and check ID. Require reasons for exclusions. Keep registry access outside the browser and untrusted CI. Expose only safe aggregate fields and approved labels.
4. Render an unavailable state for older reports. Keep the view advisory and independent of productivity and merge policy.

## Acceptance

- [ ] With inception pass/pass, construction pass/fail and operations missing/verified exclusion, display 100%, 50%, 0% and overall 3/5 or 60%. An entirely excluded phase is undefined.
- [ ] Without a registry, self-reported passes receive no credit. Failures stay visible. A modified snapshot cannot inherit approval, and an approved artifact with mismatched bytes stops publication.
- [ ] Tests cover CLI JSON, an older report and the Backstage view. No reviewer names, raw evidence locations or artifact contents appear in the public report.

## Working agreement for Claude Code

Work in the personal OpenDORA fork. Read AGENTS.md, semantic/README.md, semantic/sprints/README.md and semantic/SKG.md. Inspect current implementations and tests before proposing a change. Preserve existing behavior outside this story. Use an isolated branch, synthetic fixtures and backward-compatible report changes. Keep private inputs, graph exports and credentials outside Git.

Before editing, run `python3 -B semantic/graph.py impact spec_sprint` and repeat for each affected metric or path. Review shared dependencies. Maintain semantic/metrics.json where mappings change. Run the following checks plus the affected application tests. For Backstage changes run the plugin coverage suite, TypeScript, lint, Prettier and build from backstage-plugin.

```sh
python3 -B semantic/graph.py check
python3 -B -m unittest discover -s semantic -v
```

Start with a short gap analysis and proceed through verification. Add a failing regression test for changed behavior, implement the smallest complete change and document how to reproduce it. Keep changes in focused local micro-commits. Do not push, open a PR or publish artifacts. Return the commit IDs, changed files, checks run, evidence for each acceptance criterion, skipped checks and remaining risks.
