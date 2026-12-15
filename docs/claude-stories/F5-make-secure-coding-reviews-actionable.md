# F5 · Make secure coding reviews actionable

As an application security reviewer, I need separately explainable OWASP and MITRE ATLAS results so I can prioritize missing evidence and failed controls.

Read `semantic/checks.json`, `alignment.py`, `evidence.py`, `test_alignment.py`, `test_integrity.py` and the sprint guide. Use the ten existing OWASP Top 10 (2025) categories and five selected ATLAS mitigations. Preserve their identifiers. These are local review prompts and do not establish certification.

## Implementation

1. For each check document the expected defensive artifact, responsible reviewer role, scope and conditions for a justified exclusion. Use versioned metadata validated against the catalog. Give concrete examples for dependency review A03 and agent permissions AML.M0028.
2. Produce an actionable list grouped by framework and status with failed reviews first. Show applicable, passed, failed, unverified or missing, and excluded counts. Keep verified review coverage distinct from alignment. Define which decisions meet the independent verification rule.
3. Reuse the trusted approval path. A scanner result alone cannot approve itself. Apply the current failure and exclusion rules. Make clear when a project with no AI capability still needs a reviewed exclusion.
4. Emit redacted summaries to Backstage and keep private evidence in the authorized review environment. Supply synthetic review artifacts only for tests.

## Acceptance

- [ ] Six verified passes, one failure, two missing and one verified exclusion yield OWASP alignment 6/9 or 66.7% to one decimal. An ATLAS group with five verified exclusions has no applicable score. An unreviewed group has zero credit.
- [ ] A reasonless exclusion, approval from a different sprint and altered artifact each exercise the appropriate rejection or missing-credit path. Keep failures visible even without independent approval.
- [ ] Verify no sensitive data leaks into generated reports, logs or error messages. Changing security outcomes must leave Spec Sprint productivity unchanged.

## Working agreement for Claude Code

Work in the personal OpenDORA fork. Read AGENTS.md, semantic/README.md, semantic/sprints/README.md and semantic/SKG.md. Inspect current implementations and tests before proposing a change. Preserve existing behavior outside this story. Use an isolated branch, synthetic fixtures and backward-compatible report changes. Keep private inputs, graph exports and credentials outside Git.

Before editing, run `python3 -B semantic/graph.py impact spec_sprint` and repeat for each affected metric or path. Review shared dependencies. Maintain semantic/metrics.json where mappings change. Run the following checks plus the affected application tests. For Backstage changes run the plugin coverage suite, TypeScript, lint, Prettier and build from backstage-plugin.

```sh
python3 -B semantic/graph.py check
python3 -B -m unittest discover -s semantic -v
```

Start with a short gap analysis and proceed through verification. Add a failing regression test for changed behavior, implement the smallest complete change and document how to reproduce it. Keep changes in focused local micro-commits. Do not push, open a PR or publish artifacts. Return the commit IDs, changed files, checks run, evidence for each acceptance criterion, skipped checks and remaining risks.
